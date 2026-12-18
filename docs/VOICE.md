# AI and voice intake

Run `python -m unittest -v test_extraction test_voice` with the development dependencies.
These tests simulate service responses and validate voice request shapes against botocore.
They do not measure real audio quality, model accuracy or mixed-language recognition.

## Wiring the optional adapters

The host supplies boto3 clients, a verified directory and idempotent reply sinks.
Use the stack outputs VoiceBucket and VoiceQueueUrl. The AWS Social phone resource
ID differs from the Meta business phone ID used to filter inbound events.

```python
from src.chat import receiver
from src.extraction import bedrock
from src.inbound import consume
from src.voice import Voice, poll_batch, scheduler

extract = bedrock(session.client("bedrock-runtime"), model_id)
text = receiver(store, directory, send_text, extract)
voice = Voice(social=session.client("socialmessaging"), transcribe=session.client("transcribe"),
              s3=session.client("s3"), polly=session.client("polly"), phone=aws_phone_id,
              bucket=bucket, directory=directory, schedule=scheduler(session.client("sqs"), queue_url),
              reply=send_audio, extract=extract)

def intake(event, context):
    return consume(event, meta_phone_id, text, voice.start)

def check_voice(event, context):
    return poll_batch(event, voice)
```

The text sink accepts (key, sender, answer). The audio sink accepts (job, sender,
answer, mp3_bytes_or_none). Always include the exact text for confirmation.
Deduplicate deliveries durably by key. A replay may schedule another check for
the same Transcribe job. Neither speech nor a model proposal writes inventory.
A registered user submits the suggested text as a separate message. Existing
recognized text commands still apply immediately.

Transcribe identifies a dominant Hindi or Indian English language. Hinglish is
handled downstream as text. Mixed speech and Romanized pronunciation require
real evaluation. Polly uses Aditi and returns an MP3 attachment. OGG, MP3, MP4,
WAV, AMR, WebM, FLAC and M4A MIME mappings are accepted. Actual codecs still need
service testing. Checks run every 15 seconds up to 20 times. Failed or expired
jobs prompt a text retry. Polly errors fall back to text.

## Before a live pilot

The template defines private encrypted storage with one-day lifecycle expiry,
an encrypted check queue and a dead-letter queue. It does not deploy these two
handlers. Package them separately from the trusted command Lambda, grant scoped
service and bucket access, authorize AWS Social media writes, configure a
Converse-compatible model and enable SQS partial batch responses. Restrict queue
access because tasks contain routing identifiers. Obtain consent before cloud
processing and configure retention for transcripts, job history and reply logs.
Check supported voices, regional availability, media size limits and costs before
testing with consenting users. Use only synthetic inputs in the local suite.
