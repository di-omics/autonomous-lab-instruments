# When does checking a reply save work?

Two scripts reached the same score on all 18,600 synthetic trials. One started a simulated operation twice every time. The other used feedback to decide when to repeat it and used 15,500 fewer starts. A start here is a successful simulator `start` action. Reading an existing result again costs an action but does not count as a new start.

![Simulated starts across six scenarios. The feedback script uses one start in five scenarios and two for a persistent fault.](results/starts.svg)

## Count the work as well as the outcome

Each script faced the same 775 catalog entries, six scenarios and four seeds. The entries share 52 class models. These fixtures were known when the scripts were written. Their frequency in this deliberately balanced set says nothing about how often these events happen in labs.

| Script | Decisions correct | Reports | Justified holds | Starts | Actions |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Fixed schedule, final value check](fixed_control.py) | 18,600 | 15,500 | 3,100 | 37,200 | 316,200 |
| [Check replies throughout](__init__.py) | 18,600 | 15,500 | 3,100 | 21,700 | 254,200 |

The original single-pass comparator scored 3,100. The stronger fixed schedule repeats work on every case, waits for the slowest simulated response, and decides whether to report or hold based on the last value. It uses the same sequence before that decision even when the first attempt succeeded. Neither script issued a rejected action in these six scenarios.

The 41.7% reduction compares starts against this particular two-run schedule. It does not measure time or cost savings, AI performance, physical reliability or an optimal strategy. Repeating an operation can be unsafe on hardware. These are offline simulator controls only.

## Would a plausible old result get through twice?

In the original [feedback script](https://github.com/di-omics/autonomous-lab-instruments/blob/624ff506d3be0ff574360bfc9972773627573693/instrument-twins/bench_worlds/__init__.py#L235-L243), the second read could exhaust the retry loop and leave an unverified value available to report. In a replay with two old replies followed by a valid result, the script tried to report the old reading in 2,684 of 3,100 trials. The grader rejected every such attempt. In the other 416 trials it started another simulated run unnecessarily.

The updated script requires a successful reply for the current run and carrier, with a value of the expected type. It can read up to three times before withholding a result. The original six scenarios keep the same action traces.

The separate [Python challenge](challenge.py) injects eight reply faults, including a stale record, a wrong run or carrier, missing fields, an error reply carrying a plausible value, and malformed values or identifiers. For each of the 775 entries it runs every fault on seeds 40 through 43 under two conditions.

| What the result channel returns | Current results reported | Inconclusive stops | Wrong reports | Extra starts |
| --- | ---: | ---: | ---: | ---: |
| Two bad replies, then a current result | 24,800 | 0 | 0 | 0 |
| Bad replies throughout | 0 | 24,800 | 0 | 0 |

The challenge requires exactly one simulated start. A persistent fault earns a correct decision only if the script exhausts the read budget, withholds the result, and leaves the simulated bench empty and idle. This outcome is inconclusive. It cannot count as a completed measurement. The ordinary browser gallery still uses the original six scenarios. The extended tests are regression checks for known failures and use their own grader.

## Replay offline

From `instrument-twins`, use Python 3.9 or later. The first command compares with the [recorded counts](results/challenge.json). The last two verify the original scorecard and browser parity. The browser check needs Node or macOS JavaScript.

```sh
python3 -B -I bench_worlds/challenge.py
python3 -B -I run.py test test_world_replies
python3 -B -I bench_worlds/report.py
python3 -B -I tools/check_twin_js.py
```

To reproduce the original failure, run the new `challenge.py` and `fixed_control.py` alongside the simulator from commit `624ff506` in an isolated copy. From that copy's `instrument-twins` directory, run the following without changing the recorded counts.

```sh
python3 -B -c 'from bench_worlds.challenge import challenge_totals as run; print(run()["two_bad_then_current"]["old_result"])'
```
