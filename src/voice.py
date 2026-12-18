"""WhatsApp media intake and delayed Transcribe completion worker."""
from contextlib import closing
from hashlib import sha256
import json

from botocore.exceptions import BotoCoreError, ClientError

from .extraction import suggestion
from .language import language_index, response


FORMATS = {"audio/ogg": "ogg", "audio/mpeg": "mp3", "audio/mp4": "mp4",
           "audio/wav": "wav", "audio/x-wav": "wav", "audio/amr": "amr",
           "audio/webm": "webm", "audio/flac": "flac", "audio/x-m4a": "m4a"}
FALLBACK = "Please send text instead: DONATE 5 or REQUEST 5. कृपया लिखकर भेजें।"


def scheduler(sqs, queue_url):
    def enqueue(task, delay):
        sqs.send_message(QueueUrl=queue_url, MessageBody=json.dumps(task), DelaySeconds=delay)
    return enqueue


def poll_batch(event, voice):
    failures = []
    for record in event["Records"]:
        try:
            voice.poll(json.loads(record["body"]))
        except Exception:
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}


class Voice:
    def __init__(self, *, social, transcribe, s3, polly, bucket, phone, directory,
                 schedule, reply, extract=None):
        self.social, self.transcribe, self.s3, self.polly = social, transcribe, s3, polly
        self.bucket, self.phone, self.directory = bucket, phone, directory
        self.schedule, self.reply, self.extract = schedule, reply, extract

    def start(self, mid, sender, media, mime):
        token = sha256(json.dumps([self.bucket, self.phone, mid]).encode()).hexdigest()
        job = "voice-" + token
        role, actor = self.directory.get(sender, (None, None))
        if not actor or role not in ("donor", "shelter"):
            self.reply(job, sender, response("", "volunteer" if actor else "register", None), None)
            return
        fmt = FORMATS.get(mime.partition(";")[0].strip().lower())
        if not fmt:
            self.reply(job, sender, FALLBACK, None)
            return
        key = "input/" + job + "." + fmt
        self.social.get_whatsapp_message_media(
            mediaId=media, originationPhoneNumberId=self.phone, metadataOnly=False,
            destinationS3File={"bucketName": self.bucket, "key": key})
        try:
            self.transcribe.start_transcription_job(
                TranscriptionJobName=job, IdentifyLanguage=True, LanguageOptions=["hi-IN", "en-IN"],
                MediaFormat=fmt, Media={"MediaFileUri": f"s3://{self.bucket}/{key}"},
                OutputBucketName=self.bucket, OutputKey="output/" + job + ".json")
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ConflictException":
                raise
        self.schedule({"job": job, "sender": sender, "actor": actor, "attempt": 0}, 15)

    def poll(self, task):
        job, sender = task["job"], task["sender"]
        role, actor = self.directory.get(sender, (None, None))
        if not actor or actor != task["actor"] or role not in ("donor", "shelter"):
            return
        state = self.transcribe.get_transcription_job(
            TranscriptionJobName=job)["TranscriptionJob"]["TranscriptionJobStatus"]
        if state in ("QUEUED", "IN_PROGRESS") and task["attempt"] < 19:
            self.schedule(dict(task, attempt=task["attempt"] + 1), 15)
            return
        if state != "COMPLETED":
            self.reply(job, sender, FALLBACK, None)
            return
        obj = self.s3.get_object(Bucket=self.bucket, Key="output/" + job + ".json")
        with closing(obj["Body"]) as stream:
            try:
                body = json.loads(stream.read(1024 * 1024))["results"]["transcripts"][0]["transcript"]
            except (ValueError, TypeError, KeyError, IndexError):
                body = None
        if not isinstance(body, str) or not body.strip() or len(body) > 1500:
            self.reply(job, sender, FALLBACK, None)
            return
        answer = suggestion(body, role, self.extract)
        try:
            speech = self.polly.synthesize_speech(
                VoiceId="Aditi", Engine="standard", OutputFormat="mp3", Text=answer,
                LanguageCode="hi-IN" if language_index(body) == 1 else "en-IN")
            with closing(speech["AudioStream"]) as stream:
                audio = stream.read()
        except (BotoCoreError, ClientError, OSError):
            audio = None
        self.reply(job, sender, answer, audio)
