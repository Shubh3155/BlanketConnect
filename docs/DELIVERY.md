# Timed delivery offers

Use the local matcher to reserve one job. For timed offers, leave that job open
and skip immediate dispatch. A trusted coordinator supplies up to 20 eligible,
opted-in pseudonymous IDs in preferred order. The workflow skips busy volunteers,
participants, duplicates and prior declines. An offer reserves the volunteer slot.

## Local check

Run `python -m unittest -v test_delivery test_stack` with the development dependencies.
The tests use Moto and a simulated clock. They exercise the packaged Lambda and
check state transitions locally. They do not execute the AWS Step Functions service.

## Development protocol

After stack deployment, start one Standard execution on the DeliveryFlowArn output
for each reserved job. Use this synthetic input with a matching open job.

```json
{"job_id":"trip","candidates":["v1","v2"]}
```

The first tick saves the roster. Later ticks read current state and ignore
replacement rosters. The worker checks once per minute. Each offered job records
the volunteer, deadline (Unix seconds) and transition history in DynamoDB.
A messaging adapter must deliver the offer and authenticate replies separately.
No callback tokens are exposed. No real notifications are sent.

Invoke the private Commands Lambda for each authorized reply. Derive actor from
verified registration and never accept an actor string from a public message.
Restrict invocation to trusted operators. The coordinator role is asserted by the
caller, not authenticated inside this demo.

```json
{"operation":"delivery","job_id":"trip","action":"accept","actor":"v1"}
```

| Stage | Deadline | On expiry |
| --- | --- | --- |
| Offered | 5 minutes | Try next candidate |
| Accepted, awaiting pickup | 30 minutes | Try next candidate |
| In transit | 2 hours | Coordinator review, retain custody |
| Awaiting shelter receipt | 1 hour | Coordinator review, retain custody |

The current volunteer can accept, decline before pickup, confirm pickup and
deliver. Only the destination shelter can verify. A decline advances immediately.
Responses at or after an offer or pickup deadline are rejected even before the next tick.
The coordinator can cancel before pickup with action `cancel` and actor
`coordinator`. This releases the slot and restores supply and demand exactly once.
The underlying donation and request remain eligible for matching.

An exhausted roster or overdue custody check ends the execution with
`CoordinatorReviewRequired`. Inspect the job history. For exhausted rosters,
cancel and reserve a new job after approval. After pickup, reconcile with the
actual volunteer and shelter. Record delivery and verification on the same job.
Restart monitoring with the same job ID after late delivery if needed.
For a failed task or the 24-hour execution limit, inspect the job and resume
with a new execution name. Configure operational alerts before real use.
The workflow does not provision a scheduler, automatic job starter or public endpoint.
