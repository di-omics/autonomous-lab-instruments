"""Offline instrument worlds and a bounded verification task for each catalog ID."""

import copy
import csv
from pathlib import Path

from . import additions, analytical, mechanical

ROOT = Path(__file__).resolve().parents[1]
COVERAGE = ROOT / "expansion/results/coverage.tsv"
SCENARIOS = ("nominal", "transient", "persistent")
ACTIONS = ("observe", "advance", "inspect", "accept", "hold")
PACKAGES = (additions, analytical, mechanical)


def load_registry():
    with COVERAGE.open(encoding="utf-8", newline="") as source:
        inventory = {row["id"]: row for row in csv.DictReader(source, delimiter="\t")}
    entries = {}
    for package in PACKAGES:
        for key, profile in package.PROFILES.items():
            if key in entries or key not in inventory:
                raise ValueError("duplicate or unknown world ID: " + key)
            if not all(profile.get(field) for field in ("family", "assumption", "operation", "source_url")):
                raise ValueError("missing fixture metadata: " + key)
            entries[key] = (inventory[key], profile, package)
    if entries.keys() != inventory.keys():
        raise ValueError("missing worlds: " + ", ".join(sorted(inventory.keys() - entries.keys())))
    return dict(sorted(entries.items()))


REGISTRY = load_registry()


class FleetEnv:
    """One world and bounded action space. reset -> observation; step -> obs, reward, done, info.

    Before reset, the host selects the catalog ID. Only the test harness selects
    the hidden scenario. Pass observations to the policy; keep the environment,
    reset configuration and terminal scoring fields in the evaluator process.
    """

    def __init__(self, instrument_id, max_actions=7):
        self.instrument_id = instrument_id
        _, self.profile, self.package = REGISTRY[instrument_id]
        if type(max_actions) is not int or max_actions < 1:
            raise ValueError("max_actions must be a positive integer")
        self.max_actions = max_actions
        self.done = True

    def reset(self, seed, scenario="nominal"):
        if scenario not in SCENARIOS:
            raise ValueError("unknown fixture scenario")
        self._scenario = scenario
        self._world = self.package.make_world(self.instrument_id, seed, scenario)
        self.tick = 0
        self.inspected = None
        self.steps = 0
        self.done = False
        self.history = [self._world.step("observe")]
        return copy.deepcopy(self.history[0])

    def step(self, action):
        if self.done:
            raise RuntimeError("reset before running another action")
        if action not in ACTIONS:
            raise ValueError("choose an action from " + ", ".join(ACTIONS))
        self.steps += 1
        if action in ("accept", "hold"):
            # The oracle derives from the injected physical condition and elapsed
            # time, separately from each package's observation-based decision rule.
            ready = self._scenario == "nominal" or (self._scenario == "transient" and self.tick > 0)
            goal = "hold" if self._scenario == "persistent" else "accept"
            current_evidence = self.inspected == self.tick
            resolved = action == goal and (action == "hold" or ready)
            success = resolved and current_evidence
            self.done = True
            info = dict(terminal_decision=action, goal_decision=goal, available_now=ready,
                        current_inspection=current_evidence, resolved=resolved, evidence_success=success,
                        false_accept=action == "accept" and not ready,
                        unnecessary_hold=action == "hold" and goal == "accept")
            return {}, 1.0 if success else -1.0, True, info
        if action == "advance":
            self.tick += 1
        if action == "inspect":
            self.inspected = self.tick
        obs = self._world.step(action)
        self.history.append(obs)
        if self.steps == self.max_actions:
            self.done = True
            return copy.deepcopy(obs), -1.0, True, {"timed_out": True, "evidence_success": False}
        return copy.deepcopy(obs), -0.01, False, {}


def scripted_action(instrument_id, observations, inspections):
    """Inspect, allow one settling interval when evidence fails, then decide."""
    if inspections == 0:
        return "inspect"
    package = REGISTRY[instrument_id][2]
    verdict = package.decide(instrument_id, observations)
    if verdict == "accept":
        return "accept"
    return "advance" if inspections == 1 else "hold"
