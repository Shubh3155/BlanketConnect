# Cold-wave planning

Start [the coordinator sandbox](DASHBOARD.md). Select **Simulate cold wave**
for a repeatable 8°C reduction or open **Cold wave** and choose **Load Mumbai
forecast**. The source button resets the reduction. Move the slider between
0 and 15°C and select **Preview response plan**. Undo or reset to compare.

## What is measured

The optional [Open-Meteo forecast](https://open-meteo.com/) supplies 24 hourly
temperature values for one Mumbai point (19.076, 72.8777). The server checks
for a current start hour, Celsius units and contiguous hours. Requests use
only the public coordinate. Data is cached for up to 30 minutes within that hour.
Reload the forecast to refresh it. Failures offer the clearly labelled demo.
Use the free API only for eligible [noncommercial use](https://open-meteo.com/en/terms).

The area populations, routes, shelters, roster and operational records are
synthetic. No area-level weather measurements are implied. This is a planning
exercise. It has no official warning status, training data or measured predictive
accuracy. Do not use it to dispatch real relief.

## Demand and response

For the demo we assume that an additional 2% of each synthetic exposure pool
needs a blanket per degree that the 24-hour minimum drops below 18°C. Cap at
50% and round each area's result up. These extra people are assumed separate
from existing requests. Replace assumptions with local shelter and historical
arrival data before evaluating forecast accuracy.

Use only unallocated stock and remaining requests. Reservations already reduced
both balances. Each free volunteer can make one trip. The planner prioritizes
urgent, same-day and other confirmed needs before projected needs. Within a tier
it takes larger requests first, then minimizes straight-line approach and delivery
kilometers per trip. Road previews are illustrative and do not change the rank.
This greedy plan is not a global optimum. Map numbers show
remaining need. Red means 20 or more, amber 1–19 and green zero.

| Fresh demo, 8°C drop | Blankets |
| --- | ---: |
| Open requests | 151 |
| Hypothetical increase | 115 |
| Total projected need | 266 |
| Unallocated stock | 167 |
| Gap from stock alone | 99 |
| Covered in five simulated trips | 148 |
| Still unassigned including logistics limits | 118 |

The GET endpoint reads a snapshot without ticking jobs. No proposal creates a
request, reserves inventory, sends a message or counts toward verified impact.
Use Review match in Operations for confirmed records. Other coordinator changes
and normal polling of delivery timers can independently update the snapshot.

Run `python -m unittest -v test_outlook test_console` for the offline checks.
