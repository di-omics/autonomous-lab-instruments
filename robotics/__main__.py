"""Offline only. Inspect one transfer, optionally after a first arm stages the item."""

import argparse
import json
from dataclasses import replace

from .actuator import OPENINGS
from .bench import CASES, Cell
from .core import DOF, Hold, Step
from .ports import YAM_TOOLS
from .twins import Monitor, Twin


def trial(model, task, case, *, tool=None, preceding=None):
    phase, mutation, expected = CASES[case]
    cell = None
    result = dict(model=model, task=task, case=case, writes=0)
    try:
        cell = Cell(model, task, tool=tool, preceding=preceding)
        while cell.transfer.phase != "complete":
            cell.advance(mutation if cell.transfer.phase == phase else None)
        held = None
    except Hold as exc:
        held = str(exc)
    if cell is not None:
        result.update(
            tool=cell.arm.profile.identity.tool,
            writes=cell.port.writes,
            phase=cell.transfer.phase,
            custody=cell.transfer.custody,
            events=[
                dict(phase=e.phase, custody=e.custody_after, ms=e.elapsed_us / 1000)
                for e in cell.transfer.events
            ],
        )
    result.update(
        hold=held,
        as_expected=held == expected
        and cell is not None
        and (phase is None or phase == cell.transfer.phase),
    )
    return cell, result


def joint_trial(model):
    twin = Twin(model)
    host = Monitor(twin.profile)
    drive = host.drive(twin)
    drive.poll()
    start = drive.poll()
    target = replace(start, q=(*start.q[:-1], start.q[-1] + 0.02))
    host.ticket = Step("sim/joint", start, target, host.clock.now() + 5)
    reached = drive.execute(host.ticket)
    return dict(
        model=model,
        task="joint",
        writes=twin.writes,
        positions=reached.q,
        as_expected=twin.writes == 1 and reached == target,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=DOF, default="yam")
    choices = (*OPENINGS, *YAM_TOOLS)
    parser.add_argument("--tool", choices=choices)
    parser.add_argument("--task", choices=("inlet", "weigh", "handoff", "joint"), default="inlet")
    parser.add_argument("--case", choices=CASES, default="normal")
    parser.add_argument("--sender", choices=DOF)
    parser.add_argument("--sender-tool", choices=choices)
    args = parser.parse_args()
    if args.task == "joint":
        if args.sender or args.sender_tool or args.tool or args.case != "normal":
            parser.error("the isolated joint check takes only an arm profile")
        leg = joint_trial(args.arm)
        print(json.dumps(dict(simulation=True, legs=[leg]), indent=2))
        return 0 if leg["as_expected"] else 2
    if args.sender and args.task != "inlet":
        parser.error("the second leg of this demonstration goes from the nest to the inlet")
    if args.sender_tool and not args.sender:
        parser.error("--sender-tool requires --sender")
    previous = None
    legs = []
    if args.sender:
        previous, first = trial(args.sender, "handoff", "normal", tool=args.sender_tool)
        legs.append(first)
    if not legs or legs[-1]["as_expected"]:
        _, result = trial(args.arm, args.task, args.case, tool=args.tool, preceding=previous)
        legs.append(result)
    print(json.dumps(dict(simulation=True, legs=legs), indent=2))
    return 0 if all(leg["as_expected"] for leg in legs) else 2


if __name__ == "__main__":
    raise SystemExit(main())
