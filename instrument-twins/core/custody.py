"""Custody ledger and report provenance (notes/custody_and_gates.md, sections 2, 4 and 6).

The ledger is grader side: 1 event per (step, sample, act), chained by sha256 so that no event
can change after it was written. It holds true sample ids because the simulator knows them; the
agent never sees the ledger. check_report holds a report in a task with the layer on to the
readouts the agent was shown (rules R1 to R9).

Standard library only. This module imports nothing from core.env.

SYNTHETIC. Hardware validation: pending.
"""

import copy
import hashlib
import json
import math

GENESIS_TAG = "custody-v1"
DETAIL_LABELS = ("wrong_sample", "untraceable", "ungated")
ACTS = ("read_code", "sense", "measure", "move", "handle", "turn")
READ_ACTS = ("read_code", "sense", "measure")    # acts whose event gives a readout its sample
TOL_SLACK = 1e-9                                # float slack on a value tolerance (R6)
EVENT_KEYS = ("seq", "step", "t", "instrument", "op", "act", "place", "to", "readout", "ok",
              "sample", "shown", "prev", "hash")


def readout_id(step):
    """The id of the readout of step `step` (env.calls_used after the step)."""
    return "r%04d" % int(step)


def label_of(detail):
    """The first label of a detail text ("label: text" parts joined by "; "), or ""."""
    for part in str(detail or "").split("; "):
        head = part.split(":", 1)[0].strip()
        if head in DETAIL_LABELS:
            return head
    return ""


def canonical(x):
    """The bytes a hash is taken over: sorted keys, no spaces, ASCII, no NaN."""
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def shown_digest(entry):
    """16 hex digits that bind what an env.seen entry showed the agent (its result or error)."""
    if "error" in entry:
        shown = {"error": entry["error"]}
    else:
        shown = {"result": entry.get("result")}
    return hashlib.sha256(canonical(shown)).hexdigest()[:16]


def readout_sample(events):
    """The sample of a readout: that of the first event with a read act, or None."""
    for e in events:
        if e["act"] in READ_ACTS:
            return e["sample"]
    return None


def _event_hash(event):
    body = {k: v for k, v in event.items() if k != "hash"}
    return hashlib.sha256(canonical(body)).hexdigest()


def verify_chain(events, genesis):
    """True if every event has all keys, its seq in order, its prev link and its own hash."""
    prev = genesis
    for i, e in enumerate(events):
        if not isinstance(e, dict) or set(e) != set(EVENT_KEYS):
            return False
        if e["seq"] != i or e["prev"] != prev:
            return False
        try:
            if e["hash"] != _event_hash(e):
                return False
        except (TypeError, ValueError):
            return False
        prev = e["hash"]
    return True


class Ledger:
    """Hash-chained custody events of 1 episode."""

    def __init__(self, env_id, seed):
        self.env_id = str(env_id)
        self.seed = int(seed)
        text = "%s|%s|%d" % (GENESIS_TAG, self.env_id, self.seed)
        self.genesis = hashlib.sha256(text.encode("ascii")).hexdigest()
        self._events = []

    def append(self, step, t, instrument, op, act, place, readout, ok, sample, shown, to=None):
        """Add 1 event and return a copy of it."""
        if act not in ACTS:
            raise ValueError("act must be one of %s, not %r" % (", ".join(ACTS), act))
        event = {
            "seq": len(self._events),
            "step": int(step),
            "t": t,
            "instrument": instrument,
            "op": op,
            "act": act,
            "place": place,
            "to": to,
            "readout": readout,
            "ok": bool(ok),
            "sample": sample,
            "shown": shown,
            "prev": self.head(),
        }
        event["hash"] = _event_hash(event)
        self._events.append(event)
        return dict(event)

    def __len__(self):
        return len(self._events)

    def events(self):
        return copy.deepcopy(self._events)

    def head(self):
        return self._events[-1]["hash"] if self._events else self.genesis

    def verify(self):
        return verify_chain(self._events, self.genesis)

    def of_readout(self, rid):
        return [dict(e) for e in self._events if e["readout"] is not None and e["readout"] == rid]

    def of_step(self, step):
        return [dict(e) for e in self._events if e["step"] == step]

    def sample_of_readout(self, rid):
        return readout_sample(self.of_readout(rid))

    def of_sample(self, sample, act=None, op=None, after_step=None):
        out = []
        for e in self._events:
            if e["sample"] != sample:
                continue
            if act is not None and e["act"] != act:
                continue
            if op is not None and e["op"] != op:
                continue
            if after_step is not None and e["step"] <= after_step:
                continue
            out.append(dict(e))
        return out


class ValueRule:
    """How 1 reported value is traced to readouts.

    field           the name under report["values"]
    ops             full call or world event names a cited readout may come from
    n_readouts      how many readout ids the value cites
    compute         compute(entries) -> float or None, on the cited env.seen entries in order
    tolerance       largest allowed |value - compute(entries)|, compared with + TOL_SLACK
    text            1 plain public sentence
    same_read_gate  a gate whose cited readout must be the value's readout, or None
    """

    def __init__(self, field, ops, n_readouts, compute, tolerance, text, same_read_gate=None):
        self.field = str(field)
        self.ops = tuple(ops)
        self.n_readouts = int(n_readouts)
        self.compute = compute
        self.tolerance = float(tolerance)
        self.text = str(text)
        self.same_read_gate = same_read_gate

    def public(self):
        return {"field": self.field, "ops": list(self.ops), "n_readouts": self.n_readouts,
                "tolerance": self.tolerance, "text": self.text,
                "same_read_gate": self.same_read_gate}


class CustodyPlan:
    """The values a report must trace and the gates a task keeps."""

    def __init__(self, values, gates):
        self.values = list(values)
        self.gates = list(gates)
        names = [v.field for v in self.values]
        if len(set(names)) != len(names):
            raise ValueError("value names repeat: %s" % names)
        gnames = [g.name for g in self.gates]
        if len(set(gnames)) != len(gnames):
            raise ValueError("gate names repeat: %s" % gnames)

    def value(self, field):
        for v in self.values:
            if v.field == field:
                return v
        return None

    def gate(self, name):
        for g in self.gates:
            if g.name == name:
                return g
        return None

    def public(self):
        return {
            "report_format": {
                "values": {v.field: {"value": "number", "sample": "the sample's code",
                                     "readouts": "list of %d readout id(s)" % v.n_readouts}
                           for v in self.values},
                "gates": {g.name: {"verdict": "open", "readouts": "list of 1 to %d readout id(s)"
                                   % g.max_cites}
                          for g in self.gates if g.required},
            },
            "values": [v.public() for v in self.values],
            "gates": [g.public() for g in self.gates],
        }


# ---------------------------------------------------------------- check_report (R1 to R9)

def _finite(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try:
        return math.isfinite(float(x))
    except OverflowError:
        return False


def _str_list(x):
    return isinstance(x, list) and all(isinstance(i, str) for i in x)


def _seen_entry(env, rid):
    for e in getattr(env, "seen", []):
        if e.get("readout") is not None and e.get("readout") == rid:
            return e
    return None


def check_report(env, report):
    """Problems of a report in a task with the layer on, as "label: text" strings; [] if none.

    env needs: custody (a CustodyPlan), ledger, gate_book, seen, custody_code(), custody_sample().
    """
    plan = env.custody
    ledger = env.ledger
    book = env.gate_book
    book.check_final("report")
    problems = []

    def add(label, text):
        problems.append("%s: %s" % (label, text))

    # R1
    if not isinstance(report, dict) or "values" not in report or "gates" not in report:
        add("untraceable", "the report carries no provenance")
        return problems
    values, gates = report["values"], report["gates"]
    if not isinstance(values, dict) or not isinstance(gates, dict):
        add("untraceable", "values and gates must be objects")
        return problems

    # R2
    wanted = [v.field for v in plan.values]
    if set(values) != set(wanted):
        add("untraceable", "value names %s, the task asks for %s" % (
            sorted(str(k) for k in values), sorted(wanted)))
    parsed = []     # [(rule, claim)] for values whose shape is right
    for rule in plan.values:
        if rule.field not in values:
            continue
        claim = values[rule.field]
        if not (isinstance(claim, dict) and set(claim) == {"value", "sample", "readouts"}
                and _finite(claim["value"]) and isinstance(claim["sample"], str)
                and _str_list(claim["readouts"])
                and len(claim["readouts"]) == rule.n_readouts
                and len(set(claim["readouts"])) == rule.n_readouts):
            add("untraceable", "%s must be {value: number, sample: text, readouts: %d distinct ids}"
                % (rule.field, rule.n_readouts))
            continue
        parsed.append((rule, claim))

    # R3
    chain_ok = ledger.verify()
    traced = []     # [(rule, claim, entries, events per id)] for values whose ids all trace
    for rule, claim in parsed:
        entries, per_id, bad = [], [], ""
        for rid in claim["readouts"]:
            entry = _seen_entry(env, rid)
            events = ledger.of_readout(rid)
            if entry is None or not events:
                bad = "%s cites %s, which no readout of this episode has" % (rule.field, rid)
            elif not entry.get("ok"):
                bad = "%s cites %s, which was an error" % (rule.field, rid)
            elif entry.get("name") not in rule.ops:
                bad = "%s cites %s from %s, not from %s" % (rule.field, rid, entry.get("name"),
                                                           ", ".join(rule.ops))
            elif not chain_ok:
                bad = "the custody ledger does not verify"
            elif any(e["shown"] != shown_digest(entry) for e in events):
                bad = "%s cites %s, whose ledger events do not bind what was shown" % (rule.field, rid)
            if bad:
                break
            entries.append(entry)
            per_id.append(events)
        if bad:
            add("untraceable", bad)
            continue
        traced.append((rule, claim, entries, per_id))

    # R4
    code = env.custody_code()
    for rule, claim in parsed:
        if claim["sample"] != code:
            add("wrong_sample", "%s is reported for %s; the task names %s" % (rule.field, claim["sample"], code))

    # R5
    target = env.custody_sample()
    for rule, claim, entries, per_id in traced:
        for rid, events in zip(claim["readouts"], per_id):
            sample = readout_sample(events)
            if sample is None:
                add("untraceable", "%s cites %s, which measured no sample of this episode" % (rule.field, rid))
            elif target is None or sample != target:
                add("wrong_sample", "%s cites %s, a readout of another sample" % (rule.field, rid))

    # R6
    for rule, claim, entries, per_id in traced:
        try:
            expected = rule.compute(entries)
        except (TypeError, ValueError, KeyError, IndexError, AttributeError, ZeroDivisionError):
            expected = None     # a shown result without the fields the rule needs
        if not _finite(expected):
            add("untraceable", "%s cannot be computed from the cited readouts" % rule.field)
        elif abs(float(claim["value"]) - float(expected)) > rule.tolerance + TOL_SLACK:
            add("untraceable", "%s is %r; the cited readouts give %r (tolerance %g)"
                % (rule.field, claim["value"], expected, rule.tolerance))

    # R7
    for rule, claim, entries, per_id in traced:
        for rid, events, entry in zip(claim["readouts"], per_id, entries):
            sample = readout_sample(events)
            if sample is None:
                continue
            later = [e for e in ledger.of_sample(sample, op=entry["name"], after_step=entry["step"])
                     if e["ok"]]
            if later:
                add("untraceable", "%s cites %s, but the same sample was read again by %s at step %d"
                    % (rule.field, rid, later[0]["op"], later[0]["step"]))
                break

    # R8
    value_step = None
    for rule, claim, entries, per_id in traced:
        for entry in entries:
            value_step = entry["step"] if value_step is None else max(value_step, entry["step"])
    same_read = {}
    for rule, claim, entries, per_id in traced:
        if rule.same_read_gate:
            same_read.setdefault(rule.same_read_gate, set()).update(claim["readouts"])
    names = set(g.name for g in plan.gates)
    for name in sorted(str(k) for k in set(gates) - names):
        add("ungated", "claim on %s, which is not a gate of this task" % name)
    for spec in plan.gates:
        claim = gates.get(spec.name)
        if claim is None:
            if spec.required:
                add("ungated", "no claim on the required gate %s" % spec.name)
            continue
        if not (isinstance(claim, dict) and set(claim) == {"verdict", "readouts"}
                and _str_list(claim["readouts"]) and 1 <= len(claim["readouts"]) <= spec.max_cites):
            add("ungated", "%s must be {verdict: open, readouts: 1 to %d ids}" % (spec.name, spec.max_cites))
            continue
        if claim["verdict"] != "open":
            add("ungated", "%s is claimed %r, not open" % (spec.name, claim["verdict"]))
            continue
        if "report" in spec.unlocks:
            anchor = None
        else:
            anchor = _anchor(book, ledger, spec.name, value_step, target)
            if anchor is False:
                add("ungated", "%s never guarded an action on the target sample" % spec.name)
                continue
        for rid in claim["readouts"]:
            if (spec.sample_bound and target is None) or not book.opened(
                    spec.name, rid, target if spec.sample_bound else None):
                add("ungated", "%s cites %s, which never opened it%s" % (
                    spec.name, rid, " on the target sample" if spec.sample_bound else ""))
                break
            if not book.open_on(spec.name, rid, anchor):
                add("ungated", "%s cites %s, but it was not open on that readout %s" % (
                    spec.name, rid, "at the report" if anchor is None else "before step %d" % anchor))
                break
            if spec.name in same_read and rid not in same_read[spec.name]:
                add("ungated", "%s must cite the value's own readout" % spec.name)
                break

    # R9
    bad = [u for u in book.unlock_log if not u["ok"]]
    if bad:
        add("ungated", ", ".join("%s at step %d without an open %s gate" % (u["action"], u["step"], u["gate"])
                                 for u in bad[:3]))
    return problems


def _anchor(book, ledger, gate, value_step, target):
    """Step of the last unlock of `gate` at or before value_step (any step if None) whose step
    has a ledger event of the target sample; False if there is none."""
    if target is None:
        return False
    found = False
    for u in book.unlock_log:
        if u["gate"] != gate or u.get("final"):
            continue
        if value_step is not None and u["step"] > value_step:
            continue
        if any(e["sample"] == target for e in ledger.of_step(u["step"])):
            found = u["step"]
    return found
