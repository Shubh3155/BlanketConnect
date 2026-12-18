# Local WhatsApp intake

Run `python -m unittest -v test_inbound test_chat` with the development dependencies.
The fixtures simulate AWS Social → SNS (raw or wrapped) → SQS → consume → receiver → Moto.
No messages leave the tests. Use synthetic data only.

Donors send `DONATE 5`, shelters send `REQUEST 5`. Each new message ID adds quantity.
The trusted directory maps sender IDs to (role, pseudonymous actor). Never derive roles from text.
Volunteer replies are informational. Media and delivery receipts are ignored.

## Multilingual text

The offline parser accepts explicit statements such as “I have five blankets to donate”,
“हमें १२ कंबल चाहिए” and “Main teen kambal de sakta hu”. It supports digits from
1 to 999999 and common number words from one to twenty. Send one command per message.
An accepted statement updates inventory immediately for the corresponding registered role.

Unrecognized wording, unsupported locations, ranges and extra clauses fall back to a
clarification with structured examples. Reply language uses Devanagari first, then
common Hinglish words, then English. These are limited rules, not a translation service.
Run `python -m unittest -v test_language test_chat` to check the examples and replay behavior.

The Store uses the hashed WhatsApp message ID for transactional replay protection.
The injected reply sink must deduplicate by that same key across retries.
The in-memory test sink does not provide durable delivery.

## Area and urgency

| Message | Area | Urgency |
| --- | --- | --- |
| We urgently need 5 blankets in Dadar | Dadar | urgent |
| हमें दादर में आज रात ५ कंबल चाहिए | Dadar | today |
| Bandra mein 5 kambal chahiye, jaldi nahi hai | Bandra | normal |

Use one area with in, near, at, from, में, से, के पास, mein, me, se or ke paas.
The pilot list covers Andheri, Bandra, Borivali, Dadar, Goregaon, Kurla, Malad,
Mumbai, Navi Mumbai, Powai, Thane, Delhi and Pune. It does not geocode addresses.

Explicit immediate cues override same-day cues. A conflicting no-rush cue asks for
clarification. Missing urgency stays unspecified. Today is a label, not a deadline.
Accepted messages store optional area and urgency under attributes on each event
receipt and echo them in the reply. Aggregate counts are unchanged in structure.
These labels do not dispatch volunteers or change allocation order.

## Before going live

Restrict SNS publication and SQS delivery to trusted sources. Configure a redrive queue,
alarms and ReportBatchItemFailures on the Lambda event mapping. Inspect failed records
with restricted access because raw queue bodies contain personal data. Correct the cause
before redriving. Keep the direct command Lambda private.

Supply verified registrations, a durable outbound queue and a sender that checks consent,
messaging windows and approved templates. Test real inbound and outbound delivery with
consenting participants before enabling production traffic.
