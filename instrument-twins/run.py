"""instrument-twins command line. SYNTHETIC. Hardware validation: pending.

  python3 -I run.py list
  python3 -I run.py fleet {list,backend,demo,bench} [options]
  python3 -I run.py profiles {list,demo,bench,coverage} [options]
  python3 -I run.py test [module]                 e.g. test_core
  python3 -I run.py demo <env> [--family F] [--index I] [--policy scripted] [--split S] [--salt S]
                             [--ledger]           (--split defaults to the split that has F;
                                                  --ledger prints the custody ledger and gates)
  python3 -I run.py baseline [--env K] [--n N] [--salt S]
                                                  (writes to the env's scorecard_dir, default
                                                  scorecard/; plate_chain writes scorecard_custody/)
  python3 -I run.py serve --twin K --port P [--speed X] [--family F --split S --index I] [--seed N]
  python3 -I run.py play --env K --split S --agent "<command>" [--n N] [--family F] [--salt S]

A slice registers itself by its files alone: envs/K.py defines ENV (an InstrumentEnv subclass),
twins/K.py defines TWIN (a WireTwin or MethodTwin subclass), drivers/K.py defines Backend.
Held-out families live in heldout/K.py, outside the frozen envs/ (see core/README.md, section 10).
A task that joins several twins (plate_chain) keeps its env in envs/ and its joining code in
chains/; it has ordinary families only, and every command says so instead of failing.
"""

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import argparse  # noqa: E402
import importlib  # noqa: E402
import json  # noqa: E402
import shlex  # noqa: E402
import unittest  # noqa: E402

import core  # noqa: E402
from core.score import to_markdown  # noqa: E402

FOLDERS = (("envs", "ENV"), ("twins", "TWIN"), ("drivers", "Backend"))


def no_heldout_text(env):
    """A plain sentence for an env with no held-out families, or "" when it has some."""
    if env.families.get("heldout"):
        return ""
    return ("%s has ordinary families only; held-out families for this task do not exist yet."
            % env.id)


# ---- discovery ----

def slice_keys(folder):
    path = os.path.join(ROOT, folder)
    if not os.path.isdir(path):
        return []
    return sorted(f[:-3] for f in os.listdir(path) if f.endswith(".py") and not f.startswith("_"))


def load(folder, key, attr):
    module = importlib.import_module("%s.%s" % (folder, key))
    if not hasattr(module, attr):
        raise AttributeError("%s/%s.py defines no %s" % (folder, key, attr))
    return getattr(module, attr)


def load_env(key):
    return load("envs", key, "ENV")()


def discover():
    """{folder: [(key, object or None, problem text)]} for every module in the 3 folders."""
    found = {}
    for folder, attr in FOLDERS:
        rows = []
        for key in slice_keys(folder):
            try:
                rows.append((key, load(folder, key, attr), ""))
            except Exception as err:  # a broken slice must not hide the others
                rows.append((key, None, "%s: %s" % (type(err).__name__, err)))
        found[folder] = rows
    return found


# ---- commands ----

def cmd_list(args):
    found = discover()
    problems = 0
    print("SYNTHETIC. Hardware validation: pending.")
    for folder, attr in FOLDERS:
        rows = found[folder]
        print("%s (%d):" % (folder, len(rows)))
        for key, obj, problem in rows:
            if not problem and folder == "envs":
                try:
                    env = obj()
                except Exception as err:  # for example a heldout/K.py that breaks the rules
                    problem = "%s: %s" % (type(err).__name__, err)
            if problem:
                problems += 1
                print("  %-16s PROBLEM %s" % (key, problem))
            elif folder == "envs":
                fams = "; ".join("%s: %s" % (s, ", ".join(env.families.get(s, {})) or "none")
                                 for s in core.SPLITS)
                if env.families.get("heldout"):
                    held = "held-out families: %d%s" % (
                        len(env.families.get("heldout", {})),
                        " (%s)" % env.heldout.path if getattr(env, "heldout", None) is not None else "")
                else:
                    held = "held-out families: none yet (ordinary families only)"
                if getattr(env, "custody", None) is not None:
                    held += " | custody and gate layer on"
                print("  %-16s hall %s | %s | %s | policies: %s" % (
                    key, ", ".join(env.hall_ids) or "none", fams, held, ", ".join(env.make_policies())))
            elif folder == "twins":
                kind = "WireTwin" if issubclass(obj, core.WireTwin) else (
                    "MethodTwin" if issubclass(obj, core.MethodTwin) else "not a twin")
                print("  %-16s %s" % (key, kind))
            else:
                print("  %-16s Backend" % key)
    env_keys = set(key for key, _, _ in found["envs"])
    orphans = [key for key in slice_keys("heldout") if key not in env_keys]
    for key in orphans:
        problems += 1
        print("heldout/%s.py PROBLEM no env with id %s in envs/" % (key, key))
    print("found: %d envs, %d twins, %d drivers, %d problems" % (
        len(found["envs"]), len(found["twins"]), len(found["drivers"]), problems))
    from expansion.bench import registry
    print("%d additional operation profiles: run.py profiles list" % len(registry()))
    return 1 if problems else 0


def cmd_test(args):
    loader = unittest.TestLoader()
    if args.name:
        name = args.name[:-3] if args.name.endswith(".py") else args.name
        suite = loader.loadTestsFromName("tests.%s" % name)
    else:
        suite = loader.discover(os.path.join(ROOT, "tests"), top_level_dir=ROOT)
        suite.addTests(loader.discover(os.path.join(ROOT, "expansion"), top_level_dir=ROOT))
        suite.addTests(loader.discover(os.path.join(ROOT, "fleet"), top_level_dir=ROOT))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


def _readout(obs):
    if "error" in obs:
        shown = "error=%s" % json.dumps(obs["error"], sort_keys=True)
    else:
        shown = "result=%s" % json.dumps(obs.get("result"), sort_keys=True)
    return "t=%.3f s  %s  calls_left=%d  seconds_left=%g" % (
        obs["t"], shown, obs["calls_left"], obs["seconds_left"])


def resolve_split(env, family, split):
    """The split to use: split if given; else the split that lists family; else ordinary."""
    if split is not None:
        return split
    if family is not None:
        for name in core.SPLITS:
            if family in env.families.get(name, {}):
                return name
        raise SystemExit("env %s has no family %r; it has: %s" % (env.id, family, "; ".join(
            "%s: %s" % (s, ", ".join(env.families.get(s, {})) or "none") for s in core.SPLITS)))
    return "ordinary"


def _short(value):
    return "-" if value is None else str(value)


def print_custody(ledger, book, out=print, derived=False):
    """Print a custody ledger and a gate book: every event, the gate states at the end, every
    gate transition and every gated action. Grader side: the policy never sees any of it."""
    if derived:
        out("custody ledger, derived from the episode (this task keeps the custody layer off; "
            "the derived ledger changes no score); grader side, never shown to the policy:")
    else:
        out("custody ledger (grader side, never shown to the policy):")
    events = ledger.events()
    out("  %d events, chain verifies: %s, head %s" % (len(events), ledger.verify(), ledger.head()[:16]))
    out("  %4s %4s %9s %-7s %-40s %-9s %-12s %-12s %-8s %s" % (
        "seq", "step", "t (s)", "readout", "op", "act", "place", "to", "sample", "ok"))
    for e in events:
        out("  %4d %4d %9.3f %-7s %-40s %-9s %-12s %-12s %-8s %s" % (
            e["seq"], e["step"], e["t"], _short(e["readout"]), e["op"], e["act"], _short(e["place"]),
            _short(e["to"]), _short(e["sample"]), "yes" if e["ok"] else "no"))
    out("gate changes (step, gate, new state, opened by, why):")
    for name in book.history:
        for h in book.history[name]:
            out("  step %3d  %-14s %-6s %-7s %s" % (h["step"], name, h["state"], _short(h["opened_by"]),
                                                     _short(h.get("why"))))
    out("gated actions (step, action, gate, gate open at that moment):")
    if not book.unlock_log:
        out("  none")
    for u in book.unlock_log:
        out("  step %3d  %-40s %-14s %s" % (u["step"], u["action"], u["gate"],
                                           "open (%s)" % u["opened_by"] if u["ok"] else "NOT open"))
    out("gate states at the end: %s" % ", ".join(
        "%s %s%s" % (name, state, " (%s)" % book.opened_by[name] if state == "open" else "")
        for name, state in book.state.items()))


def _gate_table(env):
    """The derived gate table of 1 of the 5 tasks without the layer, or None."""
    from core import gate_tables

    if env.id not in gate_tables.TASKS:
        return None, None
    return gate_tables, gate_tables.table(env.id)


def demo_episode(env, policy_name="scripted", split=None, family=None, index=0, salt="",
                 out=print, ledger=False):
    """Play 1 episode and print every step: action, why, readout. Returns the record.
    split None means the split that lists family (ordinary when family is None too).
    ledger True also prints the custody ledger and the gate states of the episode: the env's own
    when its custody layer is on, else the ledger core.gate_tables derives (the 5 tasks)."""
    policies = env.make_policies()
    if policy_name not in policies:
        raise SystemExit("env %s has no policy %r; it has: %s" % (env.id, policy_name, ", ".join(policies)))
    split = resolve_split(env, family, split)
    families = env.families.get(split, {})
    if not families:
        if split == "heldout" and no_heldout_text(env):
            out(no_heldout_text(env))
            out("Nothing was played. Use --split ordinary, or leave --split out.")
            return None
        raise SystemExit("env %s has no families in split %r" % (env.id, split))
    if family is None:
        family = list(families)[0]
    scenario = core.make_scenario(env, split, family, index, salt)
    out("SYNTHETIC twin episode. Hardware validation: pending.")
    out("env %s | policy %s | split %s | family %s | index %d | seed %d" % (
        env.id, policy_name, split, family, index, scenario.seed))

    def on_step(step, action, obs, reward, done, info):
        if step == 0:
            out("task    : %s" % obs["task"])
            out("start   : %s" % _readout(obs))
            return
        shown = dict(action) if isinstance(action, dict) else {"invalid": action}
        why = shown.pop("why", None)
        out("step %d" % step)
        out("  action  : %s" % json.dumps(shown, sort_keys=True))
        out("  why     : %s" % (why if why else "(none given)"))
        if done:
            out("  end     : the episode is over at t=%.3f s" % obs["t"])
        else:
            out("  readout : %s" % _readout(obs))

    deriver = None
    if ledger and getattr(env, "custody", None) is None:
        tables, table = _gate_table(env)
        if table is not None:
            deriver = tables.Deriver(env, table)

    def both(*a):
        on_step(*a)
        if deriver is not None:
            deriver(*a)

    record = core.play_episode(env, policies[policy_name], scenario, both)
    out("outcome : %s  reward %.2f  (%s)" % (record["outcome"], record["reward"], record["detail"]))
    out("grader view, never shown to the policy: resolvable=%s hidden=%s" % (
        scenario.resolvable, json.dumps(core.to_jsonable(env.twin.hidden()), sort_keys=True)))
    if ledger:
        if getattr(env, "custody", None) is not None:
            print_custody(env.ledger, env.gate_book, out)
        elif deriver is not None:
            print_custody(deriver.ledger, deriver.book, out, derived=True)
        else:
            out("custody ledger: none (this env has no custody layer and no derived gate table)")
    return record


def cmd_demo(args):
    env = load_env(args.env)
    demo_episode(env, args.policy, args.split, args.family, args.index, args.salt, ledger=args.ledger)
    return 0


SCORECARD_NOTE = "Interval: Wilson 95%."


def baseline_env(env, n, salt, outdir, out=print):
    """Score every policy of 1 env; write outdir/K.json and outdir/K.md. Returns the card.
    An env with no held-out families gets a plain note saying so in both files; an env with the
    custody layer on also gets its public custody plan and budget in the JSON file."""
    card = core.baseline(env, n, salt)
    note = no_heldout_text(env)
    if note:
        card["heldout_note"] = note
    if getattr(env, "custody", None) is not None:
        spec = env.public_spec()
        card["custody_plan"] = spec["custody"]
        card["budget"] = {"max_calls": spec["max_calls"], "max_seconds": spec["max_seconds"]}
    os.makedirs(outdir, exist_ok=True)
    json_path = os.path.join(outdir, "%s.json" % env.id)
    md_path = os.path.join(outdir, "%s.md" % env.id)
    core.write_json(card, json_path)
    if note:
        text = to_markdown(card).replace(SCORECARD_NOTE + "\n", "%s\n%s\n" % (SCORECARD_NOTE, note), 1)
        with open(md_path, "w", encoding="ascii") as f:
            f.write(text)
    else:
        core.write_markdown(card, md_path)
    out(core.format_table(card))
    if note:
        out(note)
    out("wrote %s and %s" % (os.path.relpath(json_path, ROOT), os.path.relpath(md_path, ROOT)))
    return card


def cmd_baseline(args):
    keys = [args.env] if args.env else slice_keys("envs")
    if not keys:
        print("no envs found in envs/")
        return 0
    for key in keys:
        env = load_env(key)
        outdir = os.path.join(ROOT, getattr(env, "scorecard_dir", "scorecard"))
        baseline_env(env, args.n, args.salt, outdir)
        print("")
    return 0


def cmd_serve(args):
    twin_class = load("twins", args.twin, "TWIN")
    twin = twin_class()
    if not isinstance(twin, core.WireTwin):
        raise SystemExit("twin %s is not a WireTwin; only wire twins can be served" % args.twin)
    if args.family:
        env = load_env(args.twin)
        split = resolve_split(env, args.family, args.split)
        scenario = core.make_scenario(env, split, args.family, args.index, args.salt)
        twin.reset(scenario.params, scenario.twin_seed())
        what = "scenario %s/%s/%d" % (split, args.family, args.index)
    else:
        twin.reset({}, args.seed)
        what = "default device, seed %d" % args.seed
    print("SYNTHETIC twin %s (%s). Hardware validation: pending." % (args.twin, what), flush=True)
    core.serve_twin(twin, args.port, args.speed, out=lambda line: print(line, flush=True))
    return 0


def cmd_play(args):
    env = load_env(args.env)
    if not env.families.get(args.split):
        if args.split == "heldout" and no_heldout_text(env):
            print(no_heldout_text(env))
            print("Nothing was played. Use --split ordinary.")
            return 0
        raise SystemExit("env %s has no families in split %r" % (env.id, args.split))
    command = shlex.split(args.agent)
    families = [args.family] if args.family else None
    print("SYNTHETIC twin episodes. Hardware validation: pending.")

    def on_episode(r):
        print("episode %s/%s/%d: %s, reward %.2f, %d steps" % (
            r["split"], r["family"], r["index"], r["outcome"], r["reward"], r["steps"]))

    records = core.play(env, args.split, command, args.n, families, args.salt,
                        args.reply_timeout, on_episode)
    s = core.summarize(records)
    print("outcomes: %s" % json.dumps(s["outcomes"], sort_keys=True))
    if s["n"]:
        print("resolved correctly: %d of %d (%.3f), Wilson 95%% [%.3f, %.3f], mean reward %.3f" % (
            s["resolved_correctly"], s["n"], s["resolved_fraction"], s["wilson95"][0],
            s["wilson95"][1], s["mean_reward"]))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="run.py", description="instrument-twins (SYNTHETIC)")
    sub = parser.add_subparsers(dest="command")
    sub.required = True

    p = sub.add_parser("list", help="every env, twin and driver found")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("test", help="run unittest on tests/")
    p.add_argument("name", nargs="?", default=None)
    p.set_defaults(func=cmd_test)

    p = sub.add_parser("demo", help="play 1 episode and print each step")
    p.add_argument("env")
    p.add_argument("--family", default=None)
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--policy", default="scripted")
    p.add_argument("--split", default=None, choices=core.SPLITS,
                   help="default: the split that lists --family, else ordinary")
    p.add_argument("--salt", default="")
    p.add_argument("--ledger", action="store_true",
                   help="also print the custody ledger and the gate states of the episode")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("baseline", help="every policy on every split with families; writes "
                                        "scorecard/ (plate_chain: scorecard_custody/)")
    p.add_argument("--env", default=None)
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--salt", default="")
    p.set_defaults(func=cmd_baseline)

    p = sub.add_parser("serve", help="a wire twin on 127.0.0.1")
    p.add_argument("--twin", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--family", default=None)
    p.add_argument("--split", default=None, choices=core.SPLITS,
                   help="default: the split that lists --family")
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--salt", default="")
    p.add_argument("--seed", type=int, default=0)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("play", help="an outside agent over JSON lines")
    p.add_argument("--env", required=True)
    p.add_argument("--split", required=True, choices=core.SPLITS)
    p.add_argument("--agent", required=True)
    p.add_argument("--n", type=int, default=1)
    p.add_argument("--family", default=None)
    p.add_argument("--salt", default="")
    p.add_argument("--reply-timeout", dest="reply_timeout", type=float, default=60.0)
    p.set_defaults(func=cmd_play)

    from expansion.bench import add_cli
    add_cli(sub)
    from fleet.run import add_cli as add_fleet_cli
    add_fleet_cli(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
