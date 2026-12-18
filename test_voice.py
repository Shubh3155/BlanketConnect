from io import BytesIO
import json
import unittest
from unittest.mock import Mock

import botocore.session
from botocore.exceptions import ClientError
from botocore.validate import validate_parameters

from src.inbound import consume
from src.voice import Voice, FALLBACK, poll_batch, scheduler
from test_inbound import record


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.aws = Mock()
        self.directory = {"sender": ("shelter", "s")}
        self.voice = Voice(social=self.aws, transcribe=self.aws, s3=self.aws, polly=self.aws,
                           bucket="synthetic-voice-bucket", phone="phone-number-id-" + "a"*32,
                           directory=self.directory, schedule=self.aws.queue, reply=self.aws.reply)

    def start(self):
        message = {"type": "audio", "id": "m1", "from": "sender",
                   "audio": {"id": "12345678", "mime_type": "audio/ogg; codecs=opus"}}
        result = consume({"Records": [record([message], True)]}, "business", Mock(), self.voice.start)
        self.assertEqual(result["batchItemFailures"], [])
        return self.aws.queue.call_args.args[0]

    def state(self, status):
        self.aws.get_transcription_job.return_value = {"TranscriptionJob": {"TranscriptionJobStatus": status}}

    def transcript(self, body):
        self.state("COMPLETED")
        payload = {"results": {"transcripts": [{"transcript": body}]}}
        self.aws.get_object.return_value = {"Body": BytesIO(json.dumps(payload).encode())}
        self.aws.synthesize_speech.return_value = {"AudioStream": BytesIO(b"mock-mp3")}

    def test_aws_shapes_and_delayed_hindi_confirmation(self):
        task = self.start()
        self.state("IN_PROGRESS")
        self.voice.poll(task)
        self.aws.reply.assert_not_called()
        self.transcript("हमें दादर में ५ कंबल चाहिए")
        self.voice.poll(self.aws.queue.call_args.args[0])
        job, recipient, answer, speech = self.aws.reply.call_args.args
        self.assertEqual((job, recipient, speech), (task["job"], "sender", b"mock-mp3"))
        self.assertTrue(answer.endswith("REQUEST 5 in Dadar"))
        self.assertEqual(self.aws.synthesize_speech.call_args.kwargs["LanguageCode"], "hi-IN")
        session = botocore.session.get_session()
        for service, operation, method in [
                ("socialmessaging", "GetWhatsAppMessageMedia", self.aws.get_whatsapp_message_media),
                ("transcribe", "StartTranscriptionJob", self.aws.start_transcription_job),
                ("transcribe", "GetTranscriptionJob", self.aws.get_transcription_job),
                ("s3", "GetObject", self.aws.get_object),
                ("polly", "SynthesizeSpeech", self.aws.synthesize_speech)]:
            shape = session.get_service_model(service).operation_model(operation).input_shape
            validate_parameters(method.call_args.kwargs, shape)

    def test_unsupported_and_unknown(self):
        self.voice.start("1", "sender", "a", "audio/aac")
        self.voice.start("2", "unknown", "a", "audio/ogg")
        self.aws.get_whatsapp_message_media.assert_not_called()
        self.assertEqual(self.aws.reply.call_count, 2)

    def test_timeout_failure_and_reassigned_number(self):
        task = self.start()
        for state in ("QUEUED", "FAILED"):
            self.state(state)
            self.voice.poll(dict(task, attempt=19))
            self.aws.reply.assert_called_with(task["job"], "sender", FALLBACK, None)
        self.directory["sender"] = ("shelter", "different")
        self.voice.poll(task)
        self.assertEqual(self.aws.reply.call_count, 2)

    def test_retry_and_polly_failure(self):
        task = self.start()
        self.aws.start_transcription_job.side_effect = ClientError(
            {"Error": {"Code": "ConflictException"}}, "StartTranscriptionJob")
        self.assertEqual(self.start(), task)
        self.transcript("Mujhe paanch kambal chahiye")
        self.aws.synthesize_speech.side_effect = OSError()
        self.voice.poll(task)
        self.assertTrue(self.aws.reply.call_args.args[2].endswith("REQUEST 5"))
        self.assertIsNone(self.aws.reply.call_args.args[3])

    def test_unrecognized_speech(self):
        task = self.start()
        self.transcript("")
        self.voice.poll(task)
        self.aws.reply.assert_called_once_with(task["job"], "sender", FALLBACK, None)

    def test_queue_partial_retry_and_english(self):
        self.voice.schedule = scheduler(self.aws, "queue")
        self.voice.start("1", "sender", "audio", "audio/mpeg")
        queued = self.aws.send_message.call_args.kwargs
        self.assertEqual(queued["DelaySeconds"], 15)
        self.transcript("We need four blankets")
        event = {"Records": [{"messageId": "ok", "body": queued["MessageBody"]},
                             {"messageId": "bad", "body": "?"}]}
        self.assertEqual(poll_batch(event, self.voice), {"batchItemFailures": [{"itemIdentifier": "bad"}]})
        self.assertTrue(self.aws.reply.call_args.args[2].endswith("REQUEST 4"))
