# Implementation plan

Each milestone gets a separate commit after its checks pass. Record what runs locally, what was exercised on AWS and what remains unverified.

## First complete delivery

1. Model confirmed stock, demand, partial allocation, volunteer offers, decline, pickup and shelter receipt. Test duplicate events and competing claims.
2. Persist the model with DynamoDB conditional transactions. Deploy Lambda and least-privilege IAM using infrastructure as code. Test competing clients against the deployed table.
3. Connect AWS End User Messaging Social through SNS and SQS. Deduplicate by message ID, retry transient failures and inspect the dead-letter queue. Test real inbound and outbound messages with consenting users. Respect messaging windows and approved templates.
4. Coordinate offers, timeout, reassignment, cancellation and escalation using Step Functions. Keep workflow tokens server-side. Test late replies and abandoned jobs.
5. Add Bedrock extraction for Hindi, English and Hinglish. Confirm ambiguous quantities, support structured fallback and evaluate against labeled messages. Use private S3, Transcribe and Polly for voice notes and spoken replies. Test supported audio formats and languages.
6. Build the NGO console from scratch with Cognito, Amplify, AppSync and Amazon Location. Show stock, shelter demand, assignments and privacy-filtered routes. Correlate message IDs, Lambda logs, workflow history and CloudWatch metrics in a live operations view. Label synthetic inputs and restrict trace access.

## Extended field trials

7. Connect ESP32, load cell, HX711 and fill sensor over IoT Core. Include QR check-in and LEDs. Trigger one collection at 80% capacity and require manual item confirmation. Test sensor bounce, disconnect and refill.
8. Combine timestamped weather forecasts, occupancy, inventory and inbound deliveries. Run scheduled shortage checks. Map vulnerability, donations, boxes and routes. Emergency mode prepares outreach for NGO approval. Flag stale forecasts and avoid counting incoming items twice.
9. Optimize multi-stop volunteer routes under capacity, pickup windows and deadlines. Benchmark against nearest-first using the same inputs.
10. Suggest visible item types and damage from photos with multimodal Bedrock. Require human review. Limit evidence retention, redact identities and require independent receipt verification.
11. Add coordinator, donor, shelter, logistics, weather and verification tools with Strands. Evaluate AgentCore for hosting. Keep authorization and inventory writes deterministic. Require approval for reallocations and broadcasts. Generate daily impact reports via Athena and SES.

## Release evidence

- Document architecture, AWS responsibilities, hardware, security, agent boundaries, deployment, recovery, test results and per-delivery costs.
- Measure extraction accuracy, match latency, route savings and duplicate allocations under 100 concurrent requests. Record failures and sample sizes.
- Verify student eligibility, scan history for secrets, make the repo public for submission, credit external work and disclose AI tools including Codex. Record a YouTube demo under three minutes showing real AWS execution and verify links signed out.
