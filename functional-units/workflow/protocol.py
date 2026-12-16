# /// script
# requires-python = ">=3.10"
# dependencies = ["pylabrobot==0.2.2"]
# ///
"""OpenRSI IP-One replay. Run with uv run openrsi.py [run.json] [--json].

PyLabRobot tracks virtual ownership only. Unit sizes are placeholders.
No backend, instrument commands, motion coordinates or liquid handling.
"""

import argparse
import json
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from pylabrobot.resources import Plate
from pylabrobot.resources.resource_holder import ResourceHolder


@dataclass(frozen=True)
class Step:
    plate: str
    key: str
    start: float
    end: float
    source: str
    action: str
    target: str | None = None
    take: float | None = None
    place: float | None = None
    verify: float | None = None


def require(condition, message):
    if not condition:
        raise ValueError(message)


def holder(name):
    return ResourceHolder(name, 1, 1, 1)


def owns(slot, plate):
    return slot.resource is plate and plate.parent is slot


def transfer(plate, origin, destination):
    require(owns(origin, plate), "Wrong virtual plate")
    require(destination.resource is None, "Slot occupied")
    destination.assign_child_resource(plate)
    require(origin.resource is None, "Origin still full")
    require(owns(destination, plate), "Lost custody")


class VirtualPF400:
    """One simulated arm, shared ports and a private waiting slot per plate."""

    def __init__(self):
        self.slots = {}
        self.plates = {}
        self.arm = holder("PF400")
        self.pending = None
        self.free_at = 0

    def slot(self, name, plate_id):
        if name in ("stx220.plate", "hotel.slot5", "complete"):
            name += "/" + plate_id
        if name not in self.slots:
            self.slots[name] = holder(name)
        return self.slots[name]

    def current(self, step):
        plate = self.plates[step.plate]
        source = self.slot(step.source, step.plate)
        require(owns(source, plate), "Unexpected custody")
        return plate

    def start_plate(self, step):
        slot = self.slot(step.source, step.plate)
        require(slot.resource is None, "Start occupied")
        plate = Plate(step.plate, 1, 1, 1, ordered_items={})
        slot.resource = plate
        self.plates[step.plate] = plate
        self.current(step)

    def dispatch(self, step):
        self.current(step)
        target = self.slot(step.target, step.plate)
        require(self.pending is None, "Arm reserved")
        require(step.start >= self.free_at, "Arm busy")
        require(target.resource is None, "Nest busy")
        self.pending = step
        self.free_at = step.end

    def take(self, step):
        require(self.pending == step, "No reservation")
        plate = self.current(step)
        transfer(plate, plate.parent, self.arm)

    def place(self, step):
        require(self.pending == step, "No reservation")
        plate = self.plates[step.plate]
        target = self.slot(step.target, step.plate)
        transfer(plate, self.arm, target)

    def verify(self, step):
        require(self.pending == step, "No reservation")
        target = self.slot(step.target, step.plate)
        plate = self.plates[step.plate]
        require(owns(target, plate), "Missing delivery")
        require(self.arm.resource is None, "Arm full")
        self.pending = None

    def checkpoint(self, step):
        # A station label in the synthetic record.
        # No instrument operation is issued.
        self.current(step)

    def hold(self, step):
        # The plate stays parked while the arm is free.
        self.current(step)

    def parallel_work(self, step):
        # Another station is active during the hold.
        # The assay plate stays in its waiting slot.
        self.current(step)

    def wait(self, step):
        # A declined reservation leaves custody intact.
        # The schedule supplies the later retry time.
        self.current(step)

    def review(self, step):
        # Release the virtual reader for the next plate.
        plate = self.current(step)
        done = self.slot("complete", step.plate)
        transfer(plate, plate.parent, done)


# Scene identifiers only. No PF400 teach data is available for this hall.
ROUTE = ("el406.plate", "stx220.plate", "star.E4", "stx220.plate",
         "star.E4", "hotel.slot5", "pherastar.plate")
ACTIONS = {
    "seed": "start_plate", "overnight": "hold", "series": "parallel_work",
    "wash": "checkpoint", "buffer": "checkpoint", "dose": "checkpoint",
    "stim": "hold", "detect": "checkpoint", "dark": "hold",
    "read": "checkpoint", "qc": "review", "busy": "wait", "blocked": "wait",
}
KEYS = ("seed move0 overnight series move1 wash buffer dose move2 stim "
        "move3 detect move4 dark move5 read qc").split()


def timeline(plan):
    require(plan["schema"] == "openrsi.replay.v1" and plan["simulation"] is True,
            "Expected a synthetic OpenRSI replay")
    require(plan["teach_points"] == dict.fromkeys(ROUTE),
            "Expected the five virtual locations with null teach points")
    require(plan["scenario"] in ("normal", "retry", "delay"), "Unknown scenario")
    require(plan["format"] in ("96", "384", "quad"), "Invalid plate format")
    require(type(plan["count"]) is int and plan["count"] in range(1, 5), "Invalid plate count")
    plates = {f"P0{i+1}": [] for i in range(plan["count"])}
    plates["R01"] = []
    for row in plan["steps"]:
        step = Step(**row)
        clocks = [step.start, step.end]
        if step.action == "dispatch":
            clocks.extend((step.take, step.place, step.verify))
        require(all(type(t) in (int, float) and isfinite(t) for t in clocks),
                "Expected numeric times")
        plates[step.plate].append(step)

    queue = []
    primary_end = 0
    for plate_id, steps in plates.items():
        keys = KEYS.copy()
        if plate_id == "P01":
            if plan["scenario"] == "retry":
                keys.insert(keys.index("move1"), "blocked")
            if plan["scenario"] == "delay":
                keys.insert(keys.index("move5"), "busy")
        require([s.key for s in steps] == keys, "Unexpected protocol order")
        if plate_id == "R01":
            require(steps[0].start >= primary_end, "Premature repeat")
        primary_end = max(primary_end, steps[-1].end)
        index = 0
        previous = None
        for step in steps:
            require(0 <= step.start < step.end, "Invalid clock")
            if step.key == "series":
                require(previous.start <= step.start and step.end == previous.end,
                        "Parallel work must finish with the hold")
            elif previous:
                require(step.start == previous.end, "Discontinuous schedule")
            previous = step
            require(step.source == ROUTE[index], "Unexpected virtual source")
            require(step.action == ACTIONS.get(step.key, "dispatch"), "Unknown callback")
            queue.append((step.start, step, step.action))
            if step.action == "dispatch":
                index += 1
                require(step.target == ROUTE[index], "Unexpected destination")
                require(step.start < step.take < step.place < step.verify < step.end,
                        "Invalid transfer clock")
                for method in ("take", "place", "verify"):
                    queue.append((getattr(step, method), step, method))
            else:
                require(step.target is step.take is step.place is step.verify is None,
                        "Unexpected transfer")
    # Free the reader before any simultaneous reservation.
    return sorted(queue, key=lambda row: (row[0], row[2] != "review"))


def replay(plan):
    arm = VirtualPF400()
    history = []
    for at, step, method in timeline(plan):
        # Only callbacks validated by timeline() are dispatched.
        getattr(arm, method)(step)
        owner = arm.plates[step.plate].parent.name
        history.append(dict(at=at, plate=step.plate, step=step.key,
                            action=method, holder=owner))
    require(arm.pending is None and arm.arm.resource is None, "Unfinished move")
    return history


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", type=Path, help="Optional Run JSON export")
    parser.add_argument("--json", action="store_true", help="Emit the virtual custody log")
    args = parser.parse_args()
    if not args.run and not EMBEDDED:
        parser.error("Supply Run JSON or download the bundled Python file from Code.")
    try:
        data = json.loads(args.run.read_text(encoding="utf-8") if args.run else EMBEDDED)
        require(data["simulation"] is True, "Only synthetic runs are supported")
        plan = data.get("protocol", data)
        history = replay(plan)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(history))
        return
    print("SIMULATION ONLY    seconds    plate    step    action    holder")
    for row in history:
        print("{at:11.3f}  {plate}  {step:10}  {action:14}  {holder}".format(**row))
    moves = sum(row["action"] == "verify" for row in history)
    print(f"{moves} virtual deliveries verified. No device connections.")


# The website fills this field with the complete selected schedule.
EMBEDDED = ""

if __name__ == "__main__":
    main()
