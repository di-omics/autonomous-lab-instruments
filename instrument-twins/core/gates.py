"""QC gates: named checks that must be open on a fresh readout before an action or an ending
(notes/custody_and_gates.md, section 5).

A gate is closed, open or stale. A readout the gate's rule judges opens it (rule passed) or
closes it (rule failed). A ledger event the gate's closes() names makes an open gate stale. An
action the gate unlocks is logged with the gate's state just before it: ok is true only when the
gate was open. The book is grader side; the agent never sees a gate state.

SYNTHETIC. Hardware validation: pending.
"""

import copy

from .custody import readout_sample

STATES = ("closed", "open", "stale")
FINAL_ACTIONS = ("report", "hold")


def _never(event, gate_sample):
    return False


class GateSpec:
    """1 gate of a task.

    name          the gate's name, as a report claims it
    readout_ops   full call or world event names whose readouts the rule judges
    rule          rule(entry, env) -> (passed, why), on the env.seen entry and visible task facts
    unlocks       full call or world event names, and "report" or "hold", that need the gate open
    closes        closes(event, gate_sample) -> bool: a ledger event that makes an open gate stale
    tolerance     JSON-safe dict of the numbers the rule uses (public)
    text          1 plain public sentence
    required      a pass needs a claim on this gate
    sample_bound  opens only on a readout of the target sample
    max_cites     most readout ids a claim may cite
    initial       "closed", or "open" (opened_by "reset")
    """

    def __init__(self, name, readout_ops, rule, unlocks, closes=None, tolerance=None, text="",
                 required=True, sample_bound=False, max_cites=1, initial="closed"):
        if initial not in ("closed", "open"):
            raise ValueError("initial is closed or open, not %r" % (initial,))
        if int(max_cites) < 1:
            raise ValueError("max_cites is 1 or more")
        self.name = str(name)
        self.readout_ops = tuple(readout_ops)
        self.rule = rule
        self.unlocks = tuple(unlocks)
        self.closes = closes if closes is not None else _never
        self.tolerance = dict(tolerance or {})
        self.text = str(text)
        self.required = bool(required)
        self.sample_bound = bool(sample_bound)
        self.max_cites = int(max_cites)
        self.initial = initial

    def public(self):
        return {"name": self.name, "readout_ops": list(self.readout_ops),
                "unlocks": list(self.unlocks), "tolerance": copy.deepcopy(self.tolerance),
                "text": self.text, "required": self.required, "sample_bound": self.sample_bound,
                "max_cites": self.max_cites, "initial": self.initial}


class GateBook:
    """The state of every gate of 1 episode, with its unlock log and history."""

    def __init__(self, specs, target_sample=None):
        self.specs = list(specs)
        self.target = target_sample
        self.state = {}
        self.opened_by = {}
        self.gate_sample = {}
        self.history = {}
        self.unlock_log = []
        self.last_step = 0
        self._finals = {}
        for s in self.specs:
            is_open = s.initial == "open"
            self.state[s.name] = s.initial
            self.opened_by[s.name] = "reset" if is_open else None
            self.gate_sample[s.name] = None
            self.history[s.name] = [{"step": 0, "state": s.initial,
                                     "opened_by": "reset" if is_open else None,
                                     "readout": None, "sample": None, "why": "initial"}]

    def spec(self, name):
        for s in self.specs:
            if s.name == name:
                return s
        raise KeyError(name)

    def _set(self, name, step, state, opened_by, readout, sample, why):
        if state == self.state[name] and opened_by == self.opened_by[name] \
                and sample == self.gate_sample[name]:
            return
        self.state[name] = state
        self.opened_by[name] = opened_by
        self.gate_sample[name] = sample
        self.history[name].append({"step": step, "state": state, "opened_by": opened_by,
                                   "readout": readout, "sample": sample, "why": why})

    def _unlock(self, spec, step, action, final=None, sample=None):
        ok = self.state[spec.name] == "open"
        if ok and spec.sample_bound and sample is not None and sample != self.gate_sample[spec.name]:
            ok = False      # open, but for another sample than the one this step read
        entry = {"step": step, "action": action, "gate": spec.name,
                 "ok": ok, "opened_by": self.opened_by[spec.name]}
        if final is not None:
            entry["final"] = final
        self.unlock_log.append(entry)
        return dict(entry)

    def observe(self, entry, events, env):
        """1 call or world step: unlock check, then closes, then the readout. entry is the step's
        env.seen entry (with "readout"); events the ledger events of this step."""
        step = entry["step"]
        name = entry.get("name")
        rid = entry.get("readout")
        self.last_step = max(self.last_step, step)
        sample = readout_sample(events)
        for s in self.specs:
            if name is not None and name in s.unlocks:
                self._unlock(s, step, name, sample=sample)
        for s in self.specs:
            if self.state[s.name] != "open":
                continue
            for e in events:
                if s.closes(e, self.gate_sample[s.name]):
                    self._set(s.name, step, "stale", None, rid, self.gate_sample[s.name],
                              "%s of %s" % (e["act"], e["op"]))
                    break
        for s in self.specs:
            if name is None or name not in s.readout_ops:
                continue
            if entry.get("ok") is False:
                continue    # a call that failed showed nothing: it neither opens nor closes a gate
            passed, why = s.rule(entry, env)
            if passed and s.sample_bound and (sample is None or self.target is None
                                               or sample != self.target):
                passed, why = False, "not a readout of the target sample"
            if passed:
                self._set(s.name, step, "open", rid, rid, sample, str(why))
                continue
            if s.sample_bound and self.state[s.name] == "open" and sample != self.gate_sample[s.name]:
                continue    # a readout of another place says nothing about the gate's sample
            self._set(s.name, step, "closed", None, rid, sample, str(why))

    def check_final(self, how, step=None):
        """The unlock check for the final report or hold. Logged 1 time per how; a second call
        returns the entries already logged."""
        if how not in FINAL_ACTIONS:
            raise ValueError("how is report or hold, not %r" % (how,))
        if how in self._finals:
            return [dict(u) for u in self._finals[how]]
        at = self.last_step if step is None else int(step)
        out = [self._unlock(s, at, how, final=how) for s in self.specs if how in s.unlocks]
        self._finals[how] = out
        return [dict(u) for u in out]

    def state_before(self, name, step=None):
        """(state, opened_by) just before `step` (None: now)."""
        if step is None:
            return self.state[name], self.opened_by[name]
        state, opened_by = None, None
        for h in self.history[name]:
            if h["step"] < step or (h["why"] == "initial" and h["step"] == 0):
                state, opened_by = h["state"], h["opened_by"]
            else:
                break
        return state, opened_by

    def open_on(self, name, readout, step=None):
        """True if the gate was open, opened by `readout`, just before `step` (None: now)."""
        state, opened_by = self.state_before(name, step)
        return state == "open" and opened_by is not None and opened_by == readout

    def opened(self, name, readout, sample=None):
        """True if `readout` opened the gate at some point (on `sample`, when given)."""
        for h in self.history[name]:
            if h["state"] == "open" and h["opened_by"] == readout and readout is not None:
                if sample is None or h["sample"] == sample:
                    return True
        return False

    def gated_actions(self, name=None):
        """Copies of the unlock-log entries (of 1 gate, when name is given)."""
        return [dict(u) for u in self.unlock_log if name is None or u["gate"] == name]

    def all_gated(self, names=None):
        """True if every unlock-log entry (of the named gates, when given) found its gate open."""
        return all(u["ok"] for u in self.unlock_log if names is None or u["gate"] in names)
