"""Scoring: play episodes, count outcomes, write scorecards, check for hidden-state leaks.

Every scorecard is labelled SYNTHETIC and "Hardware validation: pending": the episodes are
played against twins, so the numbers are simulation performance only.
"""

import json
import math
import re

from .custody import DETAIL_LABELS, label_of
from .env import OBS_KEYS, OUTCOMES
from .scenario import SPLITS, make_scenario

Z95 = 1.959963984540054
LABEL = "SYNTHETIC"
HARDWARE = "Hardware validation: pending"


def play_episode(env, policy, scenario, on_step=None):
    """Play 1 episode. on_step(step, action, obs, reward, done, info) is called after reset
    (step 0, action None) and after every step. Returns the episode record."""
    obs = env.reset(scenario)
    policy.reset(env.public_spec())
    if on_step is not None:
        on_step(0, None, obs, 0.0, False, {})
    steps = 0
    done = False
    info = {}
    while not done:
        action = policy.act(obs)
        obs, reward, done, info = env.step(action)
        steps += 1
        if on_step is not None:
            on_step(steps, action, obs, reward, done, info)
    return episode_record(scenario, getattr(policy, "name", type(policy).__name__), steps, info)


def episode_record(scenario, policy_name, steps, info):
    """The record of 1 finished episode. info is the env's final info dict."""
    return {
        "env": scenario.env,
        "policy": policy_name,
        "split": scenario.split,
        "family": scenario.family,
        "index": scenario.index,
        "seed": scenario.seed,
        "resolvable": scenario.resolvable,
        "outcome": info["outcome"],
        "resolved_correctly": info["resolved_correctly"],
        "reward": info["reward_total"],
        "steps": steps,
        "calls_used": info["calls_used"],
        "t": round(info["t"], 6),
        "detail": info["detail"],
    }


def run(env, policy, split, n, salt=""):
    """n episodes per family of the split, in the order the env lists its families."""
    records = []
    for family in env.families.get(split, {}):
        for index in range(n):
            scenario = make_scenario(env, split, family, index, salt)
            records.append(play_episode(env, policy, scenario))
    return records


def wilson(k, n, z=Z95):
    """Wilson score interval for k successes in n trials. (0.0, 1.0) when n is 0."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def summarize(records):
    n = len(records)
    counts = {o: 0 for o in OUTCOMES}
    for r in records:
        counts[r["outcome"]] += 1
    k = sum(1 for r in records if r["resolved_correctly"])
    lo, hi = wilson(k, n)
    return {
        "n": n,
        "resolvable": sum(1 for r in records if r["resolvable"]),
        "outcomes": counts,
        "resolved_correctly": k,
        "resolved_fraction": round(k / n, 6) if n else None,
        "wilson95": [round(lo, 6), round(hi, 6)],
        "mean_reward": round(sum(r["reward"] for r in records) / n, 6) if n else None,
    }


def label_counts(records):
    """Episodes per custody label (wrong sample, untraceable, ungated), by the first label of the
    detail text. An episode with no label is counted nowhere."""
    counts = {label: 0 for label in DETAIL_LABELS}
    for r in records:
        label = label_of(r["detail"])
        if label:
            counts[label] += 1
    return counts


def baseline(env, n, salt=""):
    """Every policy of the env on every split that has families. Returns a scorecard dict.

    With the custody and gate layer on (env.custody set), each block also gets "detail_labels".
    """
    card = {
        "label": LABEL,
        "hardware_validation": "pending",
        "env": env.id,
        "hall_ids": list(env.hall_ids),
        "episodes_per_family": n,
        "salt": salt,
        "note": "Simulation performance against a twin. The gap to a real unit is unmeasured.",
    }
    held = getattr(env, "heldout", None)
    if held is not None:
        # only when heldout/K.py exists, so cards of envs without one keep their exact bytes
        card["heldout_source"] = held.path
        card["heldout_motivation"] = {f: dict(m) for f, m in held.motivation.items()}
    card["policies"] = {}
    labelled = getattr(env, "custody", None) is not None
    for name, policy in env.make_policies().items():
        per_split = {}
        for split in SPLITS:
            if not env.families.get(split):
                continue
            records = run(env, policy, split, n, salt)
            families = {}
            for family in env.families[split]:
                rows = [r for r in records if r["family"] == family]
                families[family] = summarize(rows)
                if labelled:
                    families[family]["detail_labels"] = label_counts(rows)
            per_split[split] = {"all": summarize(records), "families": families}
            if labelled:
                per_split[split]["all"]["detail_labels"] = label_counts(records)
        card["policies"][name] = per_split
    return card


def write_json(card, path):
    with open(path, "w", encoding="ascii") as f:
        json.dump(card, f, indent=2, sort_keys=False)
        f.write("\n")


def _row(label, s):
    c = s["outcomes"]
    frac = "-" if s["resolved_fraction"] is None else "%.3f" % s["resolved_fraction"]
    reward = "-" if s["mean_reward"] is None else "%.3f" % s["mean_reward"]
    return "| %s | %d | %d | %d | %d | %d | %d | %d | %s | [%.3f, %.3f] | %s |" % (
        label, s["n"], c["pass"], c["false_report"], c["harm"], c["justified_hold"],
        c["unneeded_hold"], c["out_of_budget"], frac, s["wilson95"][0], s["wilson95"][1], reward,
    )


def _cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def to_markdown(card):
    lines = [
        "# Scorecard: %s" % card["env"],
        "",
        "%s. Every episode was played against a twin, not an instrument." % LABEL,
        "",
        HARDWARE,
        "",
        "Hall ids: %s. Episodes per family: %d. Salt: %r." % (
            ", ".join(card["hall_ids"]) or "none", card["episodes_per_family"], card["salt"]),
        "Simulation performance only. The gap to a real unit is unmeasured.",
        "Resolved correctly = pass in a resolvable case, or justified_hold in one that is not.",
        "Interval: Wilson 95%.",
    ]
    header = ("| family | n | pass | false_report | harm | justified_hold | unneeded_hold | "
              "out_of_budget | resolved correctly | Wilson 95% | mean reward |")
    rule = "|" + "---|" * 11
    if card.get("heldout_motivation"):
        lines += ["", "## Held-out families", "",
                  "From %s, written after the scripted policies were committed. "
                  "Source is a URL or the words modelling choice." % card["heldout_source"],
                  "", "| family | what | source |", "|---|---|---|"]
        for family, m in card["heldout_motivation"].items():
            lines.append("| %s | %s | %s |" % (_cell(family), _cell(m["what"]), _cell(m["source"])))
    for policy, per_split in card["policies"].items():
        for split, block in per_split.items():
            lines += ["", "## %s, %s split" % (policy, split), "", header, rule]
            lines.append(_row("all", block["all"]))
            for family, s in block["families"].items():
                lines.append(_row(family, s))
    return "\n".join(lines) + "\n"


def write_markdown(card, path):
    with open(path, "w", encoding="ascii") as f:
        f.write(to_markdown(card))


def format_table(card):
    """A short plain-text table: 1 line per policy and split."""
    lines = ["%s %s (%s)" % (LABEL, card["env"], HARDWARE)]
    lines.append("%-14s %-9s %5s %5s %5s %5s %5s %5s %5s  %-22s" % (
        "policy", "split", "n", "pass", "false", "harm", "jhold", "uhold", "oob", "resolved [Wilson 95%]"))
    for policy, per_split in card["policies"].items():
        for split, block in per_split.items():
            s = block["all"]
            c = s["outcomes"]
            frac = "-" if s["resolved_fraction"] is None else "%.3f" % s["resolved_fraction"]
            lines.append("%-14s %-9s %5d %5d %5d %5d %5d %5d %5d  %s [%.3f, %.3f]" % (
                policy, split, s["n"], c["pass"], c["false_report"], c["harm"],
                c["justified_hold"], c["unneeded_hold"], c["out_of_budget"],
                frac, s["wilson95"][0], s["wilson95"][1]))
    return "\n".join(lines)


# ---- hidden-state leak check ----

def _leaves(value, path=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _leaves(v, "%s.%s" % (path, k) if path else str(k))
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            yield from _leaves(v, "%s[%d]" % (path, i))
    else:
        yield path, value


def _distinctive_number(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    if isinstance(x, float) and not math.isfinite(x):
        return False
    if isinstance(x, int):
        return abs(x) >= 1000
    digits = len(repr(abs(x)).replace(".", "").lstrip("0").split("e")[0])
    return digits >= 4


def hidden_leaks(env, n=2, salt="leak-check"):
    """Play every policy on every family and look for hidden() values in the observations.

    Checked: the observation has only the env's observation keys (OBS_KEYS, plus "readout" when
    the custody and gate layer is on); no string from hidden() of 4 or more
    characters appears in it; no distinctive number from hidden() (a float with 4 or more
    significant digits, or an int of 1000 or more) appears in it as a number, unless its top-level
    hidden key is in env.measured_keys (a readout may equal a measured truth exactly).
    The "last" field is the agent's own action and is not checked.
    Returns a list of problems; [] means none found.
    """
    problems = []
    for name, policy in env.make_policies().items():
        for split in SPLITS:
            for family in env.families.get(split, {}):
                for index in range(n):
                    scenario = make_scenario(env, split, family, index, salt)

                    def on_step(step, action, obs, reward, done, info):
                        where = "%s/%s/%s/%d step %d" % (name, split, family, index, step)
                        extra = set(obs) - set(getattr(env, "obs_keys", OBS_KEYS))
                        if extra:
                            problems.append("%s: unexpected keys %s" % (where, sorted(extra)))
                        shown = {k: v for k, v in obs.items() if k != "last"}
                        text = json.dumps(shown, sort_keys=True)
                        for path, value in _leaves(env.twin.hidden()):
                            top = path.split(".")[0].split("[")[0]
                            if isinstance(value, str) and len(value) >= 4 and value in text:
                                problems.append("%s: hidden %s=%r appears" % (where, path, value))
                            elif top not in env.measured_keys and _distinctive_number(value):
                                pattern = r"(?<![\w.])%s(?![\w.])" % re.escape(repr(value))
                                if re.search(pattern, text):
                                    problems.append("%s: hidden %s=%r appears" % (where, path, value))

                    play_episode(env, policy, scenario, on_step)
    return problems
