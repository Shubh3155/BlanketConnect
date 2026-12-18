# BlanketConnect

**[Volunteer GPS](docs/DASHBOARD.md#volunteer-gps)** · Share an approximate
position during an assigned trip and follow updates on the coordinator map.

**[Cold-wave simulator](docs/OUTLOOK.md)** · Load 24 hours of Mumbai weather or a
repeatable demo, adjust the temperature and preview a volunteer-constrained response.

**Winter Hacks demo** · [Two-minute walkthrough](docs/WINTER.md) ·
[Local Cedar policies](src/relief.cedar) · [Coordinator guide](docs/DASHBOARD.md)

When two shelters need the same batch, compare a nearby delivery with the
highest-priority one. See the shortage before approval, then count the blankets
only when the receiving shelter verifies them.

Run `python dashboard.py` after installing the development dependencies. Open the
[local NGO dashboard](http://localhost:8876/) to use synthetic data. See the
[coordinator guide](docs/DASHBOARD.md) for workflows and optional sign-in.

[AI and voice intake](docs/VOICE.md) covers Bedrock suggestions, WhatsApp audio,
Transcribe jobs, Polly replies and local test boundaries.

See [delivery orchestration](docs/DELIVERY.md) for timed offers, reassignment,
cancellation and the Step Functions development workflow.

Winter relief coordination over WhatsApp. A donor offers blankets, a shelter requests them and a volunteer handles pickup. Only the shelter can verify receipt.

## Build process

Work through the [implementation plan](docs/PLAN.md) in small, independently testable commits. Push completed steps to main. Keep credentials, real contact details and donation evidence out of Git.

The implementation starts here. The earlier standalone mockup is outside this repository.

## Local milestone 1

Run `python3 -m unittest test_relief -v` with Python 3.9+ and no dependencies.
The in-memory model handles blanket reservations for a selected donor and shelter, volunteer claims and receipt verification. The lock covers one process only. Restarting loses state. Authentication, role checks, volunteer eligibility, matching policy, persistence and cloud messaging remain upstream work.

## DynamoDB adapter

Use Python 3.12 in a virtual environment. Install with `python -m pip install -r requirements-dev.txt`, then run `python -m unittest -v`. Moto emulates DynamoDB locally. No AWS credentials required for tests.

Each command reads an event receipt and relevant stock, demand or job rows in one snapshot. A conditional transaction stores their new revisions and the receipt together. Replays return the previous result. Event IDs must be globally unique. Store only pseudonymous identifiers. Receipts currently persist indefinitely. This trusted internal adapter requires authenticated, authorized commands.

## Mumbai development stack

The generated CloudFormation stack creates an on-demand DynamoDB table, a Python 3.12 Lambda, its execution role and a log group with seven-day retention. The function has no public endpoint. Only trusted operators should have invoke permissions because callers supply the actor identity. Keep the data synthetic.

With AWS CLI v2 signed in under the development profile, verify the account before deployment. The stack can incur charges.

```sh
python -m unittest -v
python stack.py > stack.generated.json
cfn-lint stack.generated.json
aws sts get-caller-identity --profile blanketconnect-dev --region ap-south-1
aws cloudformation deploy --template-file stack.generated.json --stack-name blanketconnect-dev --capabilities CAPABILITY_IAM --region ap-south-1 --profile blanketconnect-dev
python smoke.py
```

The smoke test persists synthetic records, retries one donation and races two volunteers. Stack deletion retains the table. Review retained tables separately to avoid ongoing storage charges. No WhatsApp messages are sent.
