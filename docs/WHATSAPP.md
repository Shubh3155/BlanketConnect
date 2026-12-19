# Local WhatsApp intake

Run `python -m unittest -v test_inbound test_chat` with the development dependencies.
The fixtures simulate AWS Social → SNS (raw or wrapped) → SQS → consume → receiver → Moto.
No messages leave the tests. Use synthetic data only.

Donors send `DONATE 5`, shelters send `REQUEST 5`. Each new message ID adds quantity.
The trusted directory maps sender IDs to (role, pseudonymous actor). Never derive roles from text.
Volunteer replies are informational. Audio requires the optional [voice adapter](VOICE.md).
Other media and delivery receipts are ignored.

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
Intake alone does not dispatch volunteers. Run the local matching pass below.

## Coordinator matching pass

Use a trusted Store instance with the local Moto table. Each successful reserve call
creates one open job. Reuse its operation ID on retries and use a new ID for each
additional allocation. None means no eligible pair was found. Example synthetic costs
are directional and only comparable within a single configuration.

```python
from src.matching import dispatch, reserve

routes = {("Dadar", "Bandra"): 5, ("Kurla", "Dadar"): 7}
job_id = reserve(store, "run-001-job-01", routes)
assigned = dispatch(store, {"volunteer1": "Kurla"}, routes)
```

The greedy policy ranks urgent before today before normal or unspecified, then
lowest route cost, largest fill and stable receipt IDs. Same area costs zero.
Unknown areas and missing routes are skipped. Each job ties one offer to one
request. Unused quantities remain available. Manual jobs lack receipt links,
so actors whose totals cannot be reconciled need manual review.

Dispatch considers all open automatic jobs. Supply only eligible volunteers who
opted into automatic assignment for this pass. It prefers the closest pickup,
skips declined and busy volunteers, and leaves unmatched jobs open. New claims
lock a volunteer until shelter verification. Reconcile any pre-existing active
claims before rollout. No volunteer notifications are sent.

This is a local coordinator operation. It scans the development table and is
not wired to the deployed Lambda. Use indexed queues before scaling. Run
`python -m unittest -v test_matching test_chat` for simulated delivery tests.

## Before going live

Restrict SNS publication and SQS delivery to trusted sources. Configure a redrive queue,
alarms and ReportBatchItemFailures on the Lambda event mapping. Inspect failed records
with restricted access because raw queue bodies contain personal data. Correct the cause
before redriving. Keep the direct command Lambda private.

Supply verified registrations, a durable outbound queue and a sender that checks consent,
messaging windows and approved templates. Test real inbound and outbound delivery with
consenting participants before enabling production traffic.

## Dashboard inbox demo

Run `python dashboard.py` and select WhatsApp or append `#inbox` to the local dashboard URL. Select Andheri Collection Hub, choose Simulate incoming, click Try and then Receive. Open the availability link to find the new donation by its WA identifier. Review match uses the dashboard matching workflow. Coordinator replies stay in the transcript.

Use synthetic data only. Each new submission represents a separate message. The inbox resets when the demo server restarts. Live use requires a linked WhatsApp Business Account, inbound event routing, verified sender roles, durable storage and outbound messaging.
