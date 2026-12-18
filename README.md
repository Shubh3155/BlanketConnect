# BlanketConnect

Winter relief coordination over WhatsApp. A donor offers blankets, a shelter requests them and a volunteer handles pickup. Only the shelter can verify receipt.

## Build process

Work through the [implementation plan](docs/PLAN.md) in small, independently testable commits. Push completed steps to main. Keep credentials, real contact details and donation evidence out of Git.

The implementation starts here. The earlier standalone mockup is outside this repository.

## Local milestone 1

Run `python3 -m unittest -v` with Python 3.9+ and no dependencies.
The in-memory model handles blanket reservations for a selected donor and shelter, volunteer claims and receipt verification. The lock covers one process only. Restarting loses state. Authentication, role checks, volunteer eligibility, matching policy, persistence and cloud messaging remain upstream work.
