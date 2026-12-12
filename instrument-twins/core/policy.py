"""Policies: act(obs) -> action, reset(task) before each episode.

An action is a JSON dict (see env.py). A policy may add a "why" string to any action: the env
ignores it for scoring and never echoes it, and `run.py demo` prints it under the action, so a
reader can see which readout the next action was chosen from.

Every env ships 3 policies:
  scripted     written by the slice author; reads the readouts and decides
  blind        FixedSequence: the same actions every time, then a report that the task is done
  always_hold  AlwaysHold: holds at once
"""


class Policy:
    name = "policy"

    def reset(self, task):
        """task is env.public_spec(): id, task text, calls, world events, report fields, budget."""
        self.task = task

    def act(self, obs):
        raise NotImplementedError


class FixedSequence(Policy):
    """Plays the given actions in order, ignoring every readout, then sends the report."""

    def __init__(self, name, actions, report):
        self.name = name
        self.actions = [dict(a) for a in actions]
        self.report = dict(report)
        self.i = 0

    def reset(self, task):
        Policy.reset(self, task)
        self.i = 0

    def act(self, obs):
        if self.i < len(self.actions):
            action = dict(self.actions[self.i])
            self.i += 1
            action["why"] = "fixed step %d of %d; readouts are ignored" % (self.i, len(self.actions))
            return action
        return {"report": dict(self.report), "why": "fixed report; readouts are ignored"}


class AlwaysHold(Policy):
    """Holds at the first step."""

    name = "always_hold"

    def act(self, obs):
        return {"hold": "always_hold baseline", "why": "this baseline holds without looking"}
