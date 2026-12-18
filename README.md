# BlanketConnect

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
