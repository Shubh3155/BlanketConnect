# Local WhatsApp intake

Run `python -m unittest -v test_inbound test_chat` with the development dependencies.
The fixtures simulate AWS Social → SNS (raw or wrapped) → SQS → consume → receiver → Moto.
No messages leave the tests. Use synthetic data only.

Donors send `DONATE 5`, shelters send `REQUEST 5`. Each new message ID adds quantity.
The trusted directory maps sender IDs to (role, pseudonymous actor). Never derive roles from text.
Volunteer replies are informational. Media and delivery receipts are ignored.
Free text gets instructions instead of changing inventory.

The Store uses the hashed WhatsApp message ID for transactional replay protection.
The injected reply sink must deduplicate by that same key across retries.
The in-memory test sink does not provide durable delivery.

## Before going live

Restrict SNS publication and SQS delivery to trusted sources. Configure a redrive queue,
alarms and ReportBatchItemFailures on the Lambda event mapping. Inspect failed records
with restricted access because raw queue bodies contain personal data. Correct the cause
before redriving. Keep the direct command Lambda private.

Supply verified registrations, a durable outbound queue and a sender that checks consent,
messaging windows and approved templates. Test real inbound and outbound delivery with
consenting participants before enabling production traffic.
