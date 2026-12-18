# BlanketConnect · Winter Hacks recording guide

Use the feature branch and a freshly started [local console](DASHBOARD.md).
All counts below describe synthetic events. Record the actual run and check the
numbers before narration. Keep the video under three minutes.

| Time | Screen | What to show |
| --- | --- | --- |
| 0:00–0:20 | Overview | A winter relief coordinator has 167 available blankets, two urgent requests and 140 already verified. A pledge alone does not prove delivery. |
| 0:20–0:50 | Review match | Compare the 30-blanket Dadar option with 35 blankets from Powai for an urgent request of 55 in Kurla. Show the 20 remaining. No stock has moved yet. |
| 0:50–1:10 | Cedar | Show the local policy file and the Allow result. Approve once. Show the new offer, 35 blankets reserved and 20 still needed. |
| 1:10–1:40 | Deliveries | Open the new offer, decline and show the reassigned volunteer. Reopen the delivery for each action. Accept, pick up and mark delivered. |
| 1:40–2:10 | At shelter | Try as volunteer. Show the Cedar denial. Verify as shelter, then show verified blankets increase from 140 to 175. |
| 2:10–2:45 | Cold wave | Show the 24-hour Mumbai forecast, simulate an 8°C drop and preview the remaining shortage. Explain that the weather feed is real, the demand rule is illustrative and Cedar runs locally. |

## What is really running

The console evaluates [Cedar](https://www.cedarpolicy.com/) locally through
[cedarpy](https://pypi.org/project/cedarpy/), a third-party Python binding to the Rust
engine. The coordinator's approval is checked again on the server against available
volunteers, stock and demand. A second policy permits receipt confirmation only by
the destination shelter at the correct stage. The role buttons simulate actors.
They do not authenticate a real shelter. Cedar applies to the console path here.
The Python backend uses Boto3 with Moto for local DynamoDB transactions. No live
AWS cloud, WhatsApp or GPS execution is claimed.

Run `python -m unittest -v test_console` to demonstrate the priority choice,
failed volunteer verification, unavailable roster and replay handling.
Describe only measured synthetic outcomes. The counterfactual is a comparison
with a greedy distance-only rule, not proof of improved real-world outcomes.

## Submission notes

Use a public link to the tested branch or merge the reviewed changes before
recording. Credit the [Winter Hacks brief](https://www.wemakedevs.org/aws/winter)
and disclose ChatGPT and Codex assistance with planning, coding, testing and
documentation. Confirm the team's [rules and eligibility](https://www.wemakedevs.org/aws/winter/rules).
List additional tools the team actually used. Test the repository and unlisted
or public YouTube links while signed out.
