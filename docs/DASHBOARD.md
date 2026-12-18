# Coordinator sandbox

Install the development dependencies in a virtual environment with
`python -m pip install -r requirements-dev.txt`. Run `python dashboard.py` and open
[localhost:8876](http://localhost:8876/). No JavaScript build or AWS keys are needed.
The process listens on loopback. Stop it with Ctrl+C. Restart to reset all records.
Set BC_PORT to a different port to run an independent second sandbox.

## Try a delivery

1. Review unallocated stock, unmet demand and urgent shelters on Overview.
2. Use New record to enter a donation or a shelter request. Each record receives a synthetic ID.
3. Use Review match to compare urgency-first and nearest-only choices. Check the
   quantities and local Cedar decision. Approve & offer reserves a single allocation.
   Open the new delivery ID to simulate an acceptance
   or decline. Before pickup, cancelling returns stock and demand to the queue.
4. Simulate pickup and delivery. Try as volunteer demonstrates a denied self-verification.
   Verify as shelter records receipt. Only verified blankets count toward impact.
5. Review availability in Volunteers. Offline volunteers are skipped on future offers.
   Alerts lists urgent unmet demand and delivery exceptions.

The browser polls every ten seconds while visible. Deadlines are evaluated on API
reads and writes. The server uses the Python matcher, delivery worker and an
in-memory Moto table. Browser tabs share a revision. A stale form must be reopened.
The map uses Leaflet and OpenStreetMap tiles. Click any area for its figures.
Numbers on pins are remaining blanket needs. Zoom, pan, expand or reset the map.
Dashed links connect area centers. Choose a trip to request a driving preview
from the [FOSSGIS OSRM service](https://routing.openstreetmap.de/about.html).
Only public area coordinates are sent for routing. Blue lines follow roads.
Times are planning estimates without traffic. Same-area trips have no invented
street route. The matcher uses straight-line kilometers between area centers.
No private addresses or phone numbers are displayed. Volunteer location is opt-in.
The tile and routing services require internet and are intended for this small demo.
For public deployment review [tile usage](https://operations.osmfoundation.org/policies/tiles/)
and arrange sufficient routing capacity. Leaflet 1.9.4 is bundled with its license.
History shows local job events only. No messages are sent.

## Volunteer GPS

In Overview choose Volunteer GPS, select an assigned or in-transit trip and
create a private sharing link. Open the volunteer view or privately copy the
link for a connected test device. Do not include the URL in recordings.
Only the volunteer should press Start sharing and grant browser permission.
Keep the page open. Location may come from Wi-Fi or GPS. Mobile browsers may
pause updates in the background. The coordinator map checks every five seconds.
Click the volunteer label to center the map and see its accuracy circle.
Focusing may disclose the approximate map viewport to OpenStreetMap.

The invitation expires after five minutes without a first fix. Sharing rounds
coordinates to three decimal places before sending. The server keeps the latest
point in memory only. Positions are marked stale after 30 seconds and expire
after 90 seconds without updates. Stop sharing or revoke access to clear the
point. A closed tab attempts to stop immediately. If offline, expiry applies.
Delivery, cancellation, reassignment and expired deadlines invalidate tracking.
The cold-wave simulation never reads these positions.

The default loopback server is for a trusted local demonstration. The dashboard
uses a tab-scoped identifier for its location feed. Sharing links grant write
access to a single trip and do not establish a volunteer's real identity.
The same localhost URL on a separate phone cannot reach this computer by itself.
Use a trusted Android test phone with Chrome USB port forwarding for the same
localhost port or deploy an authenticated HTTPS service before remote use.
Do not expose the sandbox publicly. No background tracking service is provided.

Run `node --test test_sharing.mjs` and `python -m unittest -v test_tracking`
for simulated geolocation, HTTP transport, isolation and expiry checks.

## Optional Cognito gate

The default sandbox is unauthenticated. Keep it local and use synthetic data only.
To test sign-in, configure an existing public Cognito app client with no secret,
authorization code grant, openid scope, and callback and logout URL
`http://localhost:8876/`. Assign test users to the coordinators group.
Set BC_ISSUER to the full HTTPS user pool issuer, BC_DOMAIN to the HTTPS managed
login origin, and BC_CLIENT to the app client ID before starting the server.
The browser uses PKCE. The API checks signed access tokens, issuer, expiry,
client, token type and group. Reload to sign in again after expiry.
Never put tokens or client secrets in project files.

The gate still opens synthetic data. Signed local test tokens exercise authorization.
A real Cognito tenant, hosted frontend, AppSync subscriptions, Amazon Location
and CloudWatch traces have not been connected. Production requires distinct
actor identities and permissions instead of the demo reply simulator.
