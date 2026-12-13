# Shared core-lab instruments

This package adds 106 instruments found in shared core labs: cell counters, cytometers, imagers, thermal cyclers, centrifuges, balances, cold storage and sample preparation. Each has a catalog entry and a synthetic reference check. [Models](models.json)

The 19 fixture families compare reported channels with independent reference values. For example, a thermal cycler is checked at three block temperatures and a dispenser at eight channel weights. Two cases should be accepted, the plain reference and a reordered report. Five should be held: a shifted response, one bad channel, a duplicated channel, a missing value and a missing unit.

**Synthetic only.** Levels, tolerances and faults are fixtures. They are not maker specifications, and several models share each family. The checks do not exercise an instrument's software or protocol.

| Interface evidence for the 106 models | Entries |
| --- | ---: |
| Documented device route | 4 |
| Open parser for an exported result | 11 |
| Related model documented, exact match to confirm | 2 |
| Interface not yet researched to a conclusion | 89 |

The last row means no conclusion was recorded. It does not mean the maker offers nothing. Source links go to the maker's page or manual where one loaded during the December 12 check. Seventeen makers' pages refuse automated requests, so those links were not opened by script.

```sh
python3 -B -I run.py fleet demo thermo-fisher-scientific-qubit-4-fluorometer --scenario persistent
python3 -B -I run.py profiles demo sartorius-cubis-ii-mca225s --scenario single_channel_fault
```
