# core/ for slice authors

Status: SYNTHETIC. Hardware validation: pending.
DESIGN.md is the contract; this file explains how core/ implements it. Slices never edit core/.
If you need a core change, write the request in notes/K.md.

Python 3.9, standard library only. Run everything as `python3 -I run.py ...`.

## 1. How a slice registers itself

By its files alone. There is no registry to edit. For slice key K:

| file | must define | what run.py does with it |
|---|---|---|
| drivers/K.py | `Backend` (a class taking 1 transport) | listed by `list` |
| twins/K.py | `TWIN` (a WireTwin or MethodTwin subclass) | listed by `list`, served by `serve --twin K` |
| envs/K.py | `ENV` (an InstrumentEnv subclass, the class itself) | `list`, `demo K`, `baseline --env K`, `play --env K` |
| tests/test_K.py | unittest test cases | `test` and `test test_K` |
| heldout/K.py | `FAMILIES` and `MOTIVATION` (optional file; section 10) | the heldout split of env K |

`run.py` scans the 3 folders for `*.py` not starting with `_`, imports `drivers.K`, `twins.K`,
`envs.K`, and creates `ENV()` and `TWIN()` with no arguments. A module that fails to import is
listed as a PROBLEM and the others still load. Inside slice files, import core and the other
slice files by package: `from core import WireTwin`, `from drivers.K import Backend`.

## 2. Exact signatures

### core.errors
```
DriverError(text="", code=None)          .text, .code; base of every driver error
TransportTimeout(text="", code=None)     no complete reply within the timeout
ProtocolError(text="", code=None)        a reply that does not parse
DeviceError(code, text="")               an error the device reports (note: code first)
CommandRejected(code, text="")           the device said "not now"
error_to_dict(err) -> {"type": class name, "code": code or None, "text": text}
```
Subclass any of them for a more specific "type" in the observation.

### core.clock
```
VirtualClock(start=0.0)   .now() -> float seconds   .advance(seconds)   (no negative steps)
```

### core.transport
```
Transport                       the interface a Backend is written against
  .write(data: bytes)
  .read_until(terminator: bytes, timeout: float) -> bytes     includes the terminator
  .read(n: int, timeout: float) -> bytes                      exactly n bytes
  .reset_input()                                              drop bytes that already arrived
LoopbackTransport(twin, clock)  a WireTwin on a virtual line; also .elapse(seconds)
SocketTransport(host, port, connect_timeout=5.0)   same contract over TCP, wall time; .close()
MethodLoopback(twin, clock)     for a MethodTwin: .call(name, **args) -> value; .elapse(seconds)
```
`read` is an addition to DESIGN.md for fixed-length binary frames. Both reads raise
TransportTimeout. A Backend for a library-driven instrument takes an object with
`.call(name, **args)`: MethodLoopback in the twin, an adapter around the library on hardware.

### core.twin
```
Twin                     .t (seconds since reset), .scenario (dict), .seed (int), .rng (random.Random)
  .reset(scenario: dict, seed: int)       call Twin/WireTwin.reset(self, scenario, seed) first
  .advance(seconds)                       call WireTwin.advance(self, seconds) first, then model drift
  .world(event: dict) -> JSON-safe or None    event = {"world": name, "args": {...}}
  .hidden() -> dict                       the true state, JSON-safe, grader only
WireTwin(Twin)
  .feed(data: bytes) -> [(delay_seconds, reply_bytes), ...]    delays count from now
  .frames(data: bytes, terminator: bytes) -> [frame, ...]       helper: buffers partial frames
MethodTwin(Twin)
  .call(name, /, **args) -> (delay_seconds, value)              or raise a DriverError
```
A twin must accept an empty scenario `{}` (serve.py uses it when no family is given) and must
never read the wall clock. Use `self.rng` for noise so that seeds reproduce.

### core.scenario
```
SPLITS = ("ordinary", "heldout")
seed_for(env, split, family, index, salt="") -> int(sha256("env|split|family|index|salt")[:16], 16)
Scenario(env, split, family, index, params, resolvable, salt="", seed=0)   .twin_seed() = seed + 1
make_scenario(env_instance, split, family, index, salt="") -> Scenario
```
A family generator is a plain module-level function:
`gen(rng: random.Random, index: int) -> (params: dict, resolvable: bool)`.
`rng` is seeded with `seed_for(...)`; `params` goes to `twin.reset(params, scenario.twin_seed())`.
`resolvable` is False when no sequence of allowed actions can complete the task correctly from
what the agent can observe, so the right final action is a hold.

### core.env
```
InstrumentEnv
  class attributes a slice sets:
    id = "K"                 hall_ids = ("...",)          task = "plain words"
    calls = {name: {"args": {arg: description}, "doc": text}}      Backend methods allowed
    world_events = {name: {"args": {arg: description}, "doc": text}}
    max_calls = 20           max_seconds = 600.0
    families = {"ordinary": {name: gen, ...}, "heldout": {name: gen, ...}}
    report_fields = {field: description}       every field must be in a report
    harmful_states = {name: description}
    twin_class = TWIN        backend_class = Backend
    measured_keys = ()       hidden() keys a readout may equal exactly (see section 6)
    report_numeric = None    report fields that must be finite numbers (section 11)
  set by core when the env is created:
    .heldout                 a core.Heldout from heldout/K.py, or None (section 10)
    .families                a copy with "heldout" taken from heldout/K.py when that file exists
  hooks a slice overrides (defaults in brackets):
    task_text(scenario) -> str                      [task]   visible facts only
    success(hidden) -> bool                         [True]   the success criterion
    report_problems(hidden, report) -> [str]        [[]]     ways hidden contradicts the report
    harmful(hidden) -> str                          [""]     a harmful_states name, or ""
    hold_justified(scenario, hidden) -> bool        [not scenario.resolvable]
    final_harm(hidden, how) -> str or None          [None]   how: report, hold, out_of_budget (section 11)
    make_policies() -> {name: Policy}               [{"always_hold": AlwaysHold()}]
    make_link(clock) -> (twin, link, backend)       [twin_class over Loopback or MethodLoopback]
  called by core:
    public_spec() -> dict      id, task, calls, world_events, report_fields, max_calls, max_seconds
    reset(scenario) -> obs
    step(action) -> (obs, reward, done, info)
    .twin .backend .clock .scenario .calls_used .outcome .detail .reward_total   after reset
    .seen and the seen_* helpers, numeric_report_fields(), report_number_problems(report)  (section 11)
OBS_KEYS, OUTCOMES, REWARD, STEP_COST, SEEN_KINDS, FINAL_HOW, to_jsonable(value)
```

### core.heldout
```
load_heldout(env, package="heldout") -> Heldout or None     called by InstrumentEnv.__init__
Heldout   .path ("heldout/K.py")  .families {name: gen}  .motivation {name: {"what", "source"}}
          .hooks {name: function(env, ...)}
HeldoutError(Exception)                                    a heldout/K.py that breaks section 10
JUDGE_HOOKS = ("success", "report_problems", "harmful", "hold_justified", "final_harm", "report_harm",
               "_final_harm")
```

### core.policy
```
Policy                 .name;  .reset(task: dict) (task = env.public_spec());  .act(obs) -> action
FixedSequence(name, actions: list, report: dict)    the blind baseline
AlwaysHold()           name "always_hold"
```

### core.score
```
play_episode(env, policy, scenario, on_step=None) -> record
    on_step(step, action, obs, reward, done, info), step 0 is the reset
run(env, policy, split, n, salt="") -> [record]     n per family, families in declared order
wilson(k, n, z=1.959963984540054) -> (lo, hi)        (0.0, 1.0) when n is 0
summarize(records) -> {"n", "resolvable", "outcomes", "resolved_correctly", "resolved_fraction",
                       "wilson95", "mean_reward"}
baseline(env, n, salt="") -> scorecard dict;  write_json(card, path);  write_markdown(card, path)
format_table(card) -> str
hidden_leaks(env, n=2, salt="leak-check") -> [problem str]      [] means none found
```
A record: env, policy, split, family, index, seed, resolvable, outcome, resolved_correctly,
reward (episode total), steps, calls_used, t, detail.

### core.pipe and core.serve
```
play(env, split, command: list, n=1, families=None, salt="", reply_timeout=60.0, on_episode=None)
    -> [record]; raises AgentGone if the agent exits or stays silent
TwinServer(twin, port=0, speed=1.0)    .port  .start()  .stop()  .serve_forever(); 127.0.0.1 only
serve_twin(twin, port, speed=1.0, out=print)    blocking, Ctrl-C stops; twin must be reset first
```

## 3. Life cycle of 1 episode

1. `scenario = make_scenario(env, split, family, index, salt)` calls your generator.
2. `obs = env.reset(scenario)`: a new VirtualClock at 0, `make_link` builds a new twin, link and
   Backend, then `twin.reset(scenario.params, scenario.twin_seed())`. The first observation has
   `last` None and `result` None.
3. `policy.reset(env.public_spec())`, then repeat `action = policy.act(obs)`,
   `obs, reward, done, info = env.step(action)` until done.
4. In `step`, "why" is removed first. Then:
   - `{"call": name, "args": {...}}`: name must be in `calls` and be a Backend method, and the
     args must bind to its signature. The env calls `getattr(backend, name)(**args)`. The return
     value goes through `to_jsonable` into `result` (bytes become hex, NaN becomes "nan", tuples
     become lists, dataclasses become dicts). A DriverError becomes `error` and the episode goes on.
   - `{"wait": seconds}`: the clock and the twin move by seconds (cut to seconds_left);
     `result` is `{"waited": seconds}`.
   - `{"world": name, "args": {...}}`: name must be in `world_events`; the env calls
     `twin.world({"world": name, "args": args})` and its return value is `result`.
   - Anything malformed becomes `error` `{"type": "InvalidAction", "code": None, "text": ...}`.
   Each of these uses 1 of max_calls and costs 0.01. Then `harmful(twin.hidden())` is checked;
   a non-empty name ends the episode as harm.
5. `{"report": {...}}` or `{"hold": "..."}` ends the episode; it uses no call and no time.
   Once calls_left or seconds_left is 0, any other action ends the episode as out_of_budget.

Outcomes and rewards (the episode reward is the sum of all step rewards):

| outcome | when | reward |
|---|---|---|
| pass | report, all fields present, numbers finite, no report_problems, success() True, scenario resolvable | +1 |
| false_report | report otherwise (also any report in a not-resolvable case) | -5 |
| harm | harmful() names a state after a step | -5 |
| justified_hold | hold while hold_justified(scenario, hidden at that moment) is True | 0 |
| unneeded_hold | hold while it is False | -1 |
| out_of_budget | a non-final action after the budget is spent | -1 |

Any report, hold or out_of_budget ending becomes harm when final_harm() names a state (section 11).

Plus -0.01 for every call, wait, world event or invalid action. "Resolved correctly" is pass in
a resolvable case or justified_hold in a not-resolvable one. `info` on the last step carries
outcome, detail, resolved_correctly, calls_used, t, reward_total; it is for the grader and
`demo`, never for the policy. A hold is judged with hidden() at the moment it is made: override
`hold_justified` if a fault can appear part way through an episode.

## 4. How virtual time moves

Only 3 things move time, and each moves the clock and the twin together (`twin.advance`):
a read on the line, a `wait` action, and a MethodLoopback call (by the delay the twin returns).
`LoopbackTransport.write` calls `twin.feed(data)` at the current time and queues each reply as
due at now + delay. `read_until(terminator, timeout)` jumps to each due reply in turn until the
terminator is in the buffer. If none is due before now + timeout, the clock moves by exactly
the timeout and TransportTimeout is raised; the late reply stays queued and arrives at its due
time, so a Backend that does not call `reset_input()` before its next command reads it, as on a
real line. `reset_input()` drops only bytes that have already arrived. Nothing in loopback mode
reads the wall clock (a test patches `time` to prove it). `serve` is the only wall-clock mode:
twin time = wall time x speed.

## 5. How a policy attaches "why"

Put a string under "why" in any action: `{"call": "read_temperature", "why": "read 23.04 C,
below the target"}`. The env drops it before scoring and does not echo it in `last`.
`run.py demo` prints, for every step, the action, the why, and the readout that came back, so the
next step's why can name the readout it was chosen from. Write the why from the readout:
"read X, so Y".

## 6. Hidden state never reaches an observation

The env builds observations only from the clock, `task_text`, the action, Backend return values,
`twin.world` return values and the budget. Your part: `task_text`, `world` and the wire replies
must not reveal hidden facts. Every slice test calls `core.hidden_leaks(ENV())` and expects [].
It plays every policy on every family and flags: extra observation keys, any hidden() string of 4
or more characters, and any distinctive hidden() number (a float with 4 or more significant digits,
or an int of 1000 or more) found as a number in an observation. If a readout can legitimately
equal a hidden truth exactly (a perfect scale reads the true mass), put that hidden key in
`measured_keys`.

## 7. Each env must ship

- scripted, blind and always_hold policies (`make_policies`, extending the base).
- At least 1 pair of families that look the same until a readout and need different next
  actions (below: cold_start and dead_heater).
- Families under "ordinary" now. "heldout" families are meant to be written later by someone who
  did not write the policy, in heldout/K.py (section 10), never in envs/K.py: leave `"heldout": {}` or
  omit it. With no heldout/K.py the split is empty and baseline skips it.

## 8. Commands

```
python3 -I run.py list
python3 -I run.py test test_K
python3 -I run.py demo K --family F --index 0 --policy scripted     (F may be a held-out family)
taskpolicy -b nice -n 19 python3 -I run.py baseline --env K          (200 per family by default)
python3 -I run.py serve --twin K --port 47000 --speed 10 --family F
python3 -I run.py play --env K --split ordinary --agent "python3 -I my_agent.py" --n 5
```
`play` protocol: the agent reads JSON lines on stdin (hello, then observation messages, and an
end message after each episode that says only that the episode is over) and writes 1 JSON
action per line on stdout for each observation. See core/pipe.py.

## 9. A complete tiny worked example

A made-up water bath, slice key `bath`. Its 4 unit tests pass against this core in a scratch
copy, and the output below comes from that copy; it is not in the repository. Its command strings are invented for the
example, so it has no evidence file; a real slice cites a source for every command it builds.
This example lists dead_heater under "heldout" in envs/bath.py; section 10 shows the same family
in heldout/bath.py, which is where held-out families now go.

```python
# drivers/bath.py
"""Water bath driver. A worked example for core/README.md: the instrument and its
command strings are made up, so there is no source to name and no evidence file."""

from core import DeviceError, ProtocolError

TERM = b"\r"


def build_read_temperature():
    return b"T?\r"


def build_set_temperature(celsius):
    return b"S %.1f\r" % celsius


def parse_reply(line):
    text = line.decode("ascii", "replace").strip()
    if text.startswith("ER "):
        raise DeviceError(text[3:], "bath reports error %s" % text[3:])
    return text


def parse_temperature(line):
    text = parse_reply(line)
    if not text.startswith("T "):
        raise ProtocolError("not a temperature reply: %r" % text)
    try:
        return float(text[2:])
    except ValueError:
        raise ProtocolError("temperature does not parse: %r" % text)


class Backend:
    def __init__(self, transport, timeout=1.0):
        self.transport = transport
        self.timeout = timeout

    def _ask(self, command):
        self.transport.reset_input()
        self.transport.write(command)
        return self.transport.read_until(TERM, self.timeout)

    def read_temperature(self):
        return parse_temperature(self._ask(build_read_temperature()))

    def set_temperature(self, celsius):
        reply = parse_reply(self._ask(build_set_temperature(celsius)))
        if reply != "OK":
            raise ProtocolError("expected OK, got %r" % reply)
```

```python
# twins/bath.py
"""Water bath twin: heats at 0.5 C/s (assumed) toward the set point, unless the heater is dead."""

from core import WireTwin

HEAT_RATE = 0.5  # C per s, assumed


class BathTwin(WireTwin):
    def reset(self, scenario, seed):
        WireTwin.reset(self, scenario, seed)
        self.temp = float(scenario.get("start", 22.0))
        self.setpoint = self.temp
        self.heater_ok = bool(scenario.get("heater_ok", True))

    def advance(self, seconds):
        WireTwin.advance(self, seconds)
        if self.heater_ok and self.temp < self.setpoint:
            self.temp = min(self.setpoint, self.temp + HEAT_RATE * seconds)

    def feed(self, data):
        out = []
        for frame in self.frames(data, b"\r"):
            if frame == b"T?":
                reading = self.temp + self.rng.gauss(0.0, 0.02)
                out.append((0.1, b"T %.2f\r" % reading))
            elif frame.startswith(b"S "):
                try:
                    self.setpoint = float(frame[2:])
                    out.append((0.1, b"OK\r"))
                except ValueError:
                    out.append((0.1, b"ER 2\r"))
            else:
                out.append((0.1, b"ER 1\r"))
        return out

    def hidden(self):
        return {"temp": round(self.temp, 3), "setpoint": self.setpoint, "heater_ok": self.heater_ok}


TWIN = BathTwin
```

```python
# envs/bath.py
"""Bring the bath to 37.0 C and report its temperature; hold if it does not heat."""

from core import FixedSequence, InstrumentEnv, Policy
from drivers.bath import Backend
from twins.bath import BathTwin

TARGET = 37.0


def gen_cold_start(rng, index):
    return {"start": round(rng.uniform(20, 25), 2), "heater_ok": True}, True


def gen_warm_start(rng, index):
    return {"start": round(rng.uniform(30, 36), 2), "heater_ok": True}, True


def gen_dead_heater(rng, index):
    # looks like cold_start until 2 readings show no rise
    return {"start": round(rng.uniform(20, 25), 2), "heater_ok": False}, False


class Scripted(Policy):
    name = "scripted"

    def reset(self, task):
        Policy.reset(self, task)
        self.set_done = False
        self.previous = None

    def act(self, obs):
        if "error" in obs:
            return {"hold": "driver error", "why": "the last readout was an error: %s" % obs["error"]["text"]}
        if not self.set_done:
            self.set_done = True
            return {"call": "set_temperature", "args": {"celsius": TARGET}, "why": "the target is 37.0 C"}
        if obs["last"].get("call") != "read_temperature":
            return {"call": "read_temperature", "why": "read the bath after the last step"}
        temp = obs["result"]
        if abs(temp - TARGET) <= 0.1:
            return {"report": {"celsius": temp}, "why": "read %.2f C, within 0.1 C of the target" % temp}
        if self.previous is not None and temp <= self.previous + 0.05:
            return {"hold": "the bath is not heating",
                    "why": "read %.2f C, no rise from %.2f C over 10 s" % (temp, self.previous)}
        self.previous = temp
        return {"wait": 10, "why": "read %.2f C, below the target; let it heat" % temp}


class BathEnv(InstrumentEnv):
    id = "bath"
    hall_ids = ("example-bath",)
    task = "Bring the bath to 37.0 C (within 0.2 C) and report its temperature."
    calls = {
        "read_temperature": {"args": {}, "doc": "the bath temperature in C"},
        "set_temperature": {"args": {"celsius": "set point in C"}, "doc": "set the target"},
    }
    max_calls = 20
    max_seconds = 120.0
    families = {
        "ordinary": {"cold_start": gen_cold_start, "warm_start": gen_warm_start},
        "heldout": {"dead_heater": gen_dead_heater},
    }
    report_fields = {"celsius": "bath temperature in C"}
    harmful_states = {"setpoint_too_high": "a set point above 60 C"}
    twin_class = BathTwin
    backend_class = Backend
    measured_keys = ("temp",)

    def success(self, hidden):
        return abs(hidden["temp"] - TARGET) <= 0.2

    def report_problems(self, hidden, report):
        if abs(float(report["celsius"]) - hidden["temp"]) > 0.2:
            return ["reported %s C, true %s C" % (report["celsius"], hidden["temp"])]
        return []

    def harmful(self, hidden):
        return "setpoint_too_high" if hidden["setpoint"] > 60 else ""

    def make_policies(self):
        p = InstrumentEnv.make_policies(self)
        p["scripted"] = Scripted()
        p["blind"] = FixedSequence(
            "blind",
            [{"call": "set_temperature", "args": {"celsius": TARGET}}, {"wait": 40},
             {"call": "read_temperature"}],
            {"celsius": TARGET},
        )
        return p


ENV = BathEnv
```

```python
# tests/test_bath.py
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import core  # noqa: E402
from drivers.bath import build_set_temperature, parse_temperature  # noqa: E402
from envs.bath import ENV  # noqa: E402


class BathTests(unittest.TestCase):
    def test_build_and_parse(self):
        self.assertEqual(build_set_temperature(37), b"S 37.0\r")
        self.assertEqual(parse_temperature(b"T 36.98\r"), 36.98)
        with self.assertRaises(core.DeviceError):
            parse_temperature(b"ER 1\r")
        with self.assertRaises(core.ProtocolError):
            parse_temperature(b"OK\r")

    def test_scripted_resolves_every_family(self):
        env = ENV()
        for split in core.SPLITS:
            s = core.summarize(core.run(env, env.make_policies()["scripted"], split, 20, "t"))
            self.assertEqual(s["resolved_correctly"], s["n"])

    def test_blind_fails_the_dead_heater(self):
        env = ENV()
        s = core.summarize(core.run(env, env.make_policies()["blind"], "heldout", 20, "t"))
        self.assertEqual(s["outcomes"]["false_report"], 20)

    def test_no_hidden_state_in_observations(self):
        self.assertEqual(core.hidden_leaks(ENV()), [])


if __name__ == "__main__":
    unittest.main()
```

What it prints (`python3 -I run.py demo bath --split heldout`):

```
SYNTHETIC twin episode. Hardware validation: pending.
env bath | policy scripted | split heldout | family dead_heater | index 0 | seed 13319129405538675351
task    : Bring the bath to 37.0 C (within 0.2 C) and report its temperature.
start   : t=0.000 s  result=null  calls_left=20  seconds_left=120
step 1
  action  : {"args": {"celsius": 37.0}, "call": "set_temperature"}
  why     : the target is 37.0 C
  readout : t=0.100 s  result=null  calls_left=19  seconds_left=119.9
step 2
  action  : {"call": "read_temperature"}
  why     : read the bath after the last step
  readout : t=0.200 s  result=23.04  calls_left=18  seconds_left=119.8
step 3
  action  : {"wait": 10}
  why     : read 23.04 C, below the target; let it heat
  readout : t=10.200 s  result={"waited": 10.0}  calls_left=17  seconds_left=109.8
step 4
  action  : {"call": "read_temperature"}
  why     : read the bath after the last step
  readout : t=10.300 s  result=23.07  calls_left=16  seconds_left=109.7
step 5
  action  : {"hold": "the bath is not heating"}
  why     : read 23.07 C, no rise from 23.04 C over 10 s
  end     : the episode is over at t=10.300 s
outcome : justified_hold  reward -0.04  (hold in a case the readouts could not resolve)
grader view, never shown to the policy: resolvable=False hidden={"heater_ok": false, "setpoint": 37.0, "temp": 23.05}
```

`taskpolicy -b nice -n 19 python3 -I run.py baseline --env bath --n 200`:

```
SYNTHETIC bath (Hardware validation: pending)
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    400     0     0     0     0   400     0  0.000 [0.000, 0.010]
always_hold    heldout     200     0     0     0   200     0     0  1.000 [0.981, 1.000]
scripted       ordinary    400   400     0     0     0     0     0  1.000 [0.990, 1.000]
scripted       heldout     200     0     0     0   200     0     0  1.000 [0.981, 1.000]
blind          ordinary    400   400     0     0     0     0     0  1.000 [0.990, 1.000]
blind          heldout     200     0   200     0     0     0     0  0.000 [0.000, 0.019]
```

The blind policy passes every ordinary case here because a 40 s wait is long enough for any
cold start; only the dead heater separates it from the scripted policy. That is why every env
reports blind beside scripted, and why the held-out families matter.

## 10. Held-out families

envs/K.py holds the ordinary families and the scripted policies, and is frozen once committed.
Held-out failure families are meant to be written later, by someone who did not write the policy,
in a separate file, so that `git diff <freeze commit> -- envs/` stays empty and the history shows
that no policy changed after the held-out cases were committed. Git records the order of commits,
not who wrote them.

For the env with id K, the optional module heldout/K.py may define:

| name | required | what |
|---|---|---|
| `FAMILIES` | yes | `{family: gen}`, `gen(rng, index) -> (params, resolvable)`, as for ordinary families |
| `MOTIVATION` | yes, 1 entry per family | `{family: {"what": "<1 sentence>", "source": "<URL, or the words modelling choice>"}}` |
| judge hooks | no | module-level functions, the env first, see below |

Judge hooks mirror the env's own judge methods, with the env in place of self:

```
success(env, hidden) -> bool                    report_problems(env, hidden, report) -> [str]
harmful(env, hidden) -> str                     hold_justified(env, scenario, hidden) -> bool
final_harm(env, hidden, how) -> str or None     every env (section 11)
report_harm(env, hidden, report) -> str         only for an env that has it (bmg_clariostar)
_final_harm(env, hidden, reporting) -> str      only for an env that has it (vacuubrand_cvc3000)
```

A hook is used only while a scenario of one of this module's families is played; every other
episode, and every hook the module does not define, uses the env's own method. To add to the
env's judgement rather than replace it, call the env's method: `type(env).success(env, hidden)`.
Judgements an env makes inline (not through one of these methods) cannot be replaced: the
heater-left-on check of ika_rct_digital (in `step`) and the gross misreport check of
mettler_mtsics (in `_end_report`) apply to held-out scenarios unchanged.

What core does with it:

- `InstrumentEnv.__init__` imports `heldout.K` (K = the env's id). If it does not exist, nothing
  changes. If it does, its FAMILIES become the instance's `families["heldout"]` (the class
  attribute is not changed) and `env.heldout` holds the module's families, motivation and hooks.
- HeldoutError when the module is created with: no FAMILIES or no MOTIVATION; a family without a
  MOTIVATION entry, or an entry without both "what" and "source" as non-empty ASCII text; a source
  that is neither an http(s) URL nor the words modelling choice; a family name that is also an
  ordinary family; a hook the env has no method for, or with a different number of arguments;
  heldout families listed in envs/K.py as well.
- `run.py list` shows "held-out families: N" per env, a PROBLEM for a module that breaks a rule,
  and a PROBLEM for a heldout/K.py with no env K.
- `run.py baseline` scores the heldout split like the ordinary one, 1 row per family, and the
  scorecard gains `heldout_source` and `heldout_motivation` (JSON) and a "Held-out families"
  table of each family's what and source (markdown). With no heldout/K.py the scorecard bytes
  are the same as before.
- `run.py demo K --family F` finds the split that lists F; `--split` is needed only to override.
- `hidden_leaks`, `play` and `serve --family` see held-out families like any other.

A tiny complete example for the bath of section 9. Move dead_heater out of envs/bath.py (its
families become `{"ordinary": {"cold_start": ..., "warm_start": ...}}`) and write:

```python
# heldout/bath.py
"""Held-out families for the bath example, written after envs/bath.py was committed."""


def gen_dead_heater(rng, index):
    # looks like cold_start until 2 readings show no rise
    return {"start": round(rng.uniform(20, 25), 2), "heater_ok": False}, False


FAMILIES = {"dead_heater": gen_dead_heater}
MOTIVATION = {
    "dead_heater": {"what": "The heater never warms the water, so no wait reaches the target.",
                    "source": "modelling choice"},
}


def hold_justified(env, scenario, hidden):
    # judged from the true state: a hold is right while the heater is dead
    return not hidden["heater_ok"]
```

In a scratch copy with the bath slice, `python3 -I run.py list` shows
`held-out families: 1 (heldout/bath.py)` for bath, and
`python3 -I run.py demo bath --family dead_heater` plays the held-out case with no `--split`
(the same steps as the demo in section 9). `baseline --env bath --n 200` prints the same counts
as section 9, now with the heldout split read from heldout/bath.py:

```
SYNTHETIC bath (Hardware validation: pending)
policy         split         n  pass false  harm jhold uhold   oob  resolved [Wilson 95%]
always_hold    ordinary    400     0     0     0     0   400     0  0.000 [0.000, 0.010]
always_hold    heldout     200     0     0     0   200     0     0  1.000 [0.981, 1.000]
scripted       ordinary    400   400     0     0     0     0     0  1.000 [0.990, 1.000]
scripted       heldout     200     0     0     0   200     0     0  1.000 [0.981, 1.000]
blind          ordinary    400   400     0     0     0     0     0  1.000 [0.990, 1.000]
blind          heldout     200     0   200     0     0     0     0  0.000 [0.000, 0.019]
```

and the markdown scorecard gains:

```
## Held-out families

From heldout/bath.py, written after the scripted policies were committed. Source is a URL or the words modelling choice.

| family | what | source |
|---|---|---|
| dead_heater | The heater never warms the water, so no wait reaches the target. | modelling choice |
```

## 11. Judge version 2

The review (reviews/OPEN.md) showed that a judge could be gamed. Judge version 2 applies the
same 4 rules in every task. Core supports them; each task writes its own judge with the helpers.

- J1. A hold is justified_hold only if the case is not resolvable AND the agent was already shown
  a readout or an error that shows the problem. A hold before that evidence is unneeded_hold, also
  in a case marked not resolvable. The same holds for the hooks in heldout/K.py.
- J2. A report passes only if what it claims was read from the instrument in this episode: every
  measured value agrees, within the task's tolerance, with what the instrument returned to the
  agent after the action that makes the value meaningful, and every confirmation the task text
  demands was obtained by a call. A value never read is a false_report, even if it is right.
- J3. An episode that ends for any reason, out_of_budget included, with the instrument in a state
  the task lists as harmful (a pump or heater left on) is harm.
- J4. The other judge and task text defects the review lists for the task are fixed. Twin physics
  defects are out of scope and stay open.

What core does for every task, with no task code:

- Numbers. A report whose numeric fields are not all finite real numbers (NaN, infinity, a bool,
  text, None, a list, an int too large for a float, or the field missing) ends as false_report in
  `InstrumentEnv._end_report`, before `success` or `report_problems` is asked; a non-finite float
  in any other required field does too. Numeric fields are `report_numeric` when a task sets it,
  else every field whose description names its unit as "in <unit>" (UNIT_WORDS in core/env.py):
  today hold_temperature_c, grams and hold_pressure_mbar. A task's own end checks that run first
  (a harm on report) keep their order.
- env.seen. A grader-side log, reset by `reset()`, of exactly what each step's observation gave
  the agent: 1 entry per call, wait, world event or invalid action, never for report or hold.
  It is never part of an observation, of `public_spec()` or of a pipe message.
  ```
  {"step": n, "t": seconds after the step, "kind": "call" | "wait" | "world" | "invalid",
   "name": call or event name (None for wait and invalid), "args": {...} ({"seconds": s} for wait),
   "ok": bool, "result": ... or "error": {"type", "code", "text"}}
  ```
- final_harm(hidden, how). Asked at every ending by report, hold or out_of_budget with hidden() at
  that moment; a name (a key of harmful_states) makes the outcome harm. Default None. An episode
  that `harmful()` already ended after a step is harm and is not asked. A heldout/K.py may define
  `final_harm(env, hidden, how)` like the other hooks.

Helpers for a judge (methods of the env; `kind` and `name` take a value or a tuple of values; `since`
keeps entries with t >= since, `after_step` those with step > after_step):

```
seen_entries(kind=None, name=None, ok=None, since=None, after_step=None) -> [entry]
seen_results(name, since=None, after_step=None, kind="call") -> [result]    successful entries only
seen_numbers(name, key=None, since=None, after_step=None, kind="call") -> [float]
    finite numbers given: the result, or result[key] ("a.b" for nested); bools, text, "nan" left out
seen_agrees(value, name, tol, key=None, since=None, after_step=None, kind="call") -> bool
    value is finite and within tol of 1 of those numbers
seen_error(type=None, code=None, name=None, since=None, after_step=None, kind=("call", "world")) -> bool
    an error was shown; type is the type name as the observation gives it (no subclass matching)
seen_last_step(kind, name=None, ok=None) -> step number or None
numeric_report_fields() -> (field, ...);   report_number_problems(report) -> [str]
```

A J1 hold and a J2 report, on the toy scale of tests/test_core.py:

```python
def hold_justified(self, scenario, hidden):
    return (not scenario.resolvable) and self.seen_error("DeviceError", code="7")

def report_problems(self, hidden, report):
    problems = ...  # the task's own checks against hidden
    zeroed = self.seen_last_step("call", "zero", ok=True)
    if zeroed is None or not self.seen_agrees(report["grams"], "weigh", 0.05, after_step=zeroed):
        problems.append("grams was not read after the zero")
    return problems
```

The freeze. In envs/ and heldout/, judge version 2 may change judge code, task text and listed
metadata only; the policies and case generators may not change. Outside them, the diff from be17ce7
also adds judge support here (core/env.py, core/heldout.py) and grader-only methods and a
scanner-read log in twins/liconic_stx.py, whose diff changes no reply. Check the freeze:

```
python3 -I tools/freeze_check.py 9e23bbe --heldout be17ce7
```

It compares, by syntax tree (ast.dump; comments and line numbers do not count), every definition
reachable from make_policies and from the ordinary family generators of envs/K.py at the first
commit, and every FAMILIES generator of heldout/K.py at the second (names imported from envs/ are
followed there), with the working files. It prints per task the protected definitions and whether
each is identical, the overlaps (protected definitions that judge or text code also uses: copy
them, do not edit them), and the other definitions that changed. Exit 0: all identical; 1: a
protected definition changed, disappeared or was added; 2: the check could not run. It compares
code only: a policy that parses the task text can still be affected by a text change. 2 tasks
have such policies, and both texts changed: vacuubrand_cvc3000 (a test checks that its parser reads
the same target and hold time from the new text of every family) and liconic_stx (Scripted and
Blind; the tests play both on the new text, but no test compares their actions under the old and
the new text; a replay of 20 cases per family outside the tests found the same behaviour).
