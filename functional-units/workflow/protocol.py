# /// script
# requires-python = ">=3.10"
# dependencies = ["pylabrobot==0.2.2"]
# ///
"""OpenRSI v3 simulation. Run with uv run openrsi.py [run.json] [--signals | --maps].

PyLabRobot tracks custody using empty plate objects with placeholder dimensions.
The maps and mock volumes are separate in-memory records. All stations process
fictional data on a virtual clock. There are no device connections, liquid
handling commands or physical motion.
"""

import argparse
import json
from collections import Counter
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
    device: str
    action: str
    after: list[str]
    locks: list[str]
    reply: str
    target: str | None = None
    take: float | None = None
    place: float | None = None
    verify: float | None = None

    @property
    def ref(self):
        return self.plate + "." + self.key


@dataclass(frozen=True)
class Reply:
    message: str
    data: dict
    declined: bool = False


def require(condition, message):
    if not condition:
        raise ValueError(message)


def holder(name):
    # Unit dimensions are placeholders, never physical geometry.
    return ResourceHolder(name, 1, 1, 1)


def owns(slot, plate):
    return slot.resource is plate and plate.parent is slot


def transfer(plate, origin, destination):
    require(owns(origin, plate), "Wrong virtual plate")
    require(destination.resource is None, "Slot occupied")
    destination.assign_child_resource(plate)
    require(origin.resource is None, "Origin still full")
    require(owns(destination, plate), "Lost custody")


def reconcile_maps(plan):
    """Check the browser's display grids independently by decoding each row-major index."""
    layouts = plan.get("layouts")
    require(isinstance(layouts, dict) and layouts.keys() == plan["samples"].keys(),
            "Missing or unexpected plate map")
    fmt = plan["format"]
    rows, columns = (8, 12) if fmt == "96" else (16, 24)
    capacity = rows * columns
    copies = 4 if fmt == "quad" else 1
    lanes = capacity // (12 * copies)
    mock = 10  # Fixed display fixture from layouts.js.
    reconciliation = {}
    for plate, layout in layouts.items():
        codes = [s["code"] for s in plan["samples"][plate]]
        expected = (plan["proposal"]["replay"] if plate == "R01" else
                    [f"{plate}-{i+1:02d}" for i in range(lanes)])
        require(codes == expected and 0 < len(codes) <= lanes and len(set(codes)) == len(codes),
                f"{plate} unexpected sample IDs")
        require([t["code"] for t in plan["traces"][plate]] == codes, f"{plate} trace ID mismatch")
        wells = layout.get("wells")
        require(isinstance(wells, list) and len(wells) == len(codes) * 12 * copies,
                f"{plate} wrong map size")
        previous = -1
        occupied = total = 0
        for entry in wells:
            index = entry.get("index")
            require(type(index) is int and previous < index < capacity,
                    f"{plate} duplicate, unordered or invalid destination")
            previous = index
            row, column = divmod(index, columns)
            well = chr(65 + row) + str(column + 1)
            lane, point, copy = row, column, 1
            if fmt != "96":
                lane, row_bit = divmod(row, 2)
                point, column_bit = divmod(column, 2)
                quadrant = row_bit * 2 + column_bit
                if fmt == "quad":
                    copy += quadrant
                else:
                    lane += 8 * quadrant
            require(lane < len(codes), f"{plate} {well} belongs to an unused lane")
            reserved = point == 11
            source = None
            if plan["workflow"] == "ipone" and not reserved:
                source = f"S{lane // 8 + 1} · {chr(65 + lane % 8)}{point + 1}"
            expected = dict(well=well, index=index, code=codes[lane], copy=copy, source=source,
                            point=None if reserved else point + 1, volume_uL=0 if reserved else mock)
            # JSON booleans must not substitute for integer copy numbers or zero volumes.
            require(entry == expected and all(type(entry[k]) is type(v) for k, v in expected.items()),
                    f"{plate} {well} inconsistent destination record")
            occupied += int(not reserved)
            total += entry["volume_uL"]
        counts = dict(occupied=occupied, reserved=len(wells) - occupied,
                      volume_uL=mock, total_uL=total)
        require(all(type(layout.get(k)) is int and layout[k] == v for k, v in counts.items()),
                f"{plate} inconsistent map counts or mock totals")
        reconciliation[plate] = dict(rows=rows, columns=columns, capacity=capacity, copies=copies,
                                     unused=capacity - len(wells), **counts)
    return reconciliation


def read_trace(trace, sample, copies, ipone):
    """Recreate the plotted values from each frame's fictional channel pairs."""
    frames = trace["frames"]
    require(trace["code"] == sample["code"], "Trace ID mismatch")
    require(len(frames) == 11, "Incomplete trace")
    values = []
    reference_total = signal_total = 0
    for frame in frames:
        require(len(frame) == copies, "Unexpected copy count")
        value = 0
        for pair in frame:
            require(isinstance(pair, list) and len(pair) == 2 and
                    all(type(n) is int and n > 0 for n in pair), "Invalid channel pair")
            reference, signal = pair
            reference_total += reference
            signal_total += signal
            ratio = signal / reference
            # Match the browser's synthetic IP-One display scale in curves.js.
            value += (ratio - 0.25) / 0.45 if ipone else ratio
        values.append(value / copies)
    require((reference_total, signal_total) == (sample["donor"], sample["acceptor"]),
            "Channel totals disagree with frames")
    return {"code": sample["code"], "frames": frames, "values": values, "qc": sample["qc"]}


class Cell:
    def __init__(self, plan):
        self.workflow = plan["workflow"]
        self.reconciliation = reconcile_maps(plan)
        self.copies = 4 if plan["format"] == "quad" else 1
        self.samples = plan["samples"]
        self.traces = plan["traces"]
        self.signals = {}
        self.slots = {}
        self.plates = {}
        self.results = {}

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

    def capture(self, step, labels):
        rows = self.samples[step.plate]
        require([r["code"] for r in rows] == labels, "Label mismatch")
        ipone = self.workflow == "ipone"
        pairs = zip(self.traces[step.plate], rows, strict=True)
        traces = [read_trace(trace, row, self.copies, ipone) for trace, row in pairs]
        channels = ["donor", "acceptor"] if ipone else ["reference", "signal"]
        data = {"channels": channels, "traces": traces}
        self.signals[step.plate] = dict(data, device=step.device, step=step.key, at=step.end)
        return data


class Station:
    def __init__(self, cell):
        self.cell = cell

    def result(self, step, key):
        return self.cell.results[step.plate + "." + key].data


class SimEL406(Station):
    device = "el406"

    def register_plate(self, step):
        slot = self.cell.slot(step.source, step.plate)
        require(slot.resource is None, "Start occupied")
        plate = Plate(step.plate, 1, 1, 1, ordered_items={})
        slot.resource = plate
        self.cell.plates[step.plate] = plate
        return Reply("Plate ready", {"id": plate.name})


class SimLiCONiC(Station):
    device = "stx220"

    def overnight_hold(self, step):
        plate = self.cell.current(step)
        return Reply("Hold complete", {
            "slot": plate.parent.name, "until": step.end
        })

    def stimulation_hold(self, step):
        labels = self.result(step, "dose")["labels"]
        return Reply("Hold complete", {
            "labels": labels, "until": step.end
        })


    def reporter_window(self, step):
        labels = self.result(step, "attach")["labels"]
        return Reply("Window complete", {
            "labels": labels, "until": step.end
        })


class SimSTAR(Station):
    device = "star"

    def prepare_series(self, step):
        # Only labels change. The plate stays parked.
        rows = self.cell.samples[step.plate]
        codes = [row["code"] for row in rows]
        return Reply("Source ready", {"labels": codes})

    def decline_nest(self, step):
        wait = {"retry_at": step.end}
        return Reply("Reserve declined", wait, declined=True)

    def exchange_media(self, step):
        record = self.result(step, "seed")
        return Reply("Wash recorded", {
            "id": record["id"], "layer": "exchange"
        })

    def record_buffer(self, step):
        record = self.result(step, "wash")
        return Reply("Buffer recorded", {
            **record, "layer": "buffer"
        })

    def map_series(self, step):
        record = self.result(step, "buffer")
        labels = self.result(step, "series")["labels"]
        return Reply("Transfer recorded", {
            "id": record["id"], "labels": labels
        })

    def mark_detection(self, step):
        labels = self.result(step, "stim")["labels"]
        return Reply("Detection recorded", {
            "labels": labels, "channels": ["donor", "acceptor"]
        })


    def join_labels(self, step):
        labels = self.result(step, "series")["labels"]
        return Reply("Labels matched", {"labels": labels})

    def bind_reporter(self, step):
        labels = self.result(step, "window")["labels"]
        return Reply("Reporter linked", {
            "labels": labels, "signal": "light"
        })

    def pair_channels(self, step):
        labels = self.result(step, "attach")["labels"]
        return Reply("Channels paired", {
            "labels": labels, "signal": "ratio"
        })

    def register_trace_plate(self, step):
        plate = Plate(step.plate, 1, 1, 1, ordered_items={})
        slot = self.cell.slot(step.source, step.plate)
        require(slot.resource is None, "Start occupied")
        slot.resource = plate
        self.cell.plates[step.plate] = plate
        return Reply("Plate ready", {"id": plate.name})

    def index_frames(self, step):
        rows = self.cell.samples[step.plate]
        labels = [r["code"] for r in rows]
        return Reply("Frames indexed", {"labels": labels})


class SimHotel(Station):
    device = "hotel"

    def protected_hold(self, step):
        record = self.result(step, "detect")
        return Reply("Hold complete", {
            **record, "available_at": step.end
        })


    def queue_reader(self, step):
        previous = "reporter" if step.plate + ".reporter" in self.cell.results else "pair"
        record = self.result(step, previous)
        return Reply("Reader queue ready", record)


class SimPHERAstar(Station):
    device = "pherastar"

    def reader_busy(self, step):
        wait = {"retry_at": step.end}
        return Reply("Reader unavailable", wait, declined=True)

    def read_signals(self, step):
        # Keep the original IP-One dispatch summary. --signals includes all frames.
        record = self.result(step, "dark")
        self.cell.capture(step, record["labels"])
        rows = self.cell.samples[step.plate]
        totals = {k: sum(r[k] for r in rows)
                  for k in record["channels"]}
        return Reply("Read complete", totals)

    def read_light(self, step):
        record = self.result(step, "park")
        require(record["signal"] == "light", "Expected light")
        data = self.cell.capture(step, record["labels"])
        return Reply("Signal complete", data)

    def read_ratio(self, step):
        record = self.result(step, "park")
        require(record["signal"] == "ratio", "Expected pair")
        data = self.cell.capture(step, record["labels"])
        return Reply("Signal complete", data)


class SimLCMS(Station):
    device = "lcms"

    def decline_queue(self, step):
        wait = {"retry_at": step.end, "reason": "busy"}
        return Reply("LC-MS unavailable", wait, declined=True)

    def decline_slot(self, step):
        wait = {"retry_at": step.end, "reason": "occupied"}
        return Reply("LC-MS unavailable", wait, declined=True)

    def read_traces(self, step):
        labels = self.result(step, "frames")["labels"]
        data = self.cell.capture(step, labels)
        return Reply("Trace complete", data)


class SimReview(Station):
    device = "qc"

    def review(self, step):
        # Tally the browser's synthetic QC labels.
        plate = self.cell.current(step)
        done = self.cell.slot("complete", step.plate)
        transfer(plate, plate.parent, done)
        rows = self.cell.samples[step.plate]
        counts = Counter(r["qc"] for r in rows)
        keys = ("Pass", "Repeat", "Review")
        return Reply("Decisions ready", {k: counts[k] for k in keys})


class VirtualPF400(Station):
    device = "arm"

    def __init__(self, cell):
        super().__init__(cell)
        self.arm = holder("PF400")
        self.pending = None

    def dispatch(self, step):
        target = self.cell.slot(step.target, step.plate)
        require(self.pending is None, "Arm reserved")
        require(target.resource is None, "Nest busy")
        self.pending = step
        return Reply("Transfer confirmed", {"to": target.name})

    def take(self, step):
        require(self.pending == step, "No reservation")
        plate = self.cell.current(step)
        transfer(plate, plate.parent, self.arm)

    def place(self, step):
        require(self.pending == step, "No reservation")
        plate = self.cell.plates[step.plate]
        target = self.cell.slot(step.target, step.plate)
        transfer(plate, self.arm, target)

    def verify(self, step):
        require(self.pending == step, "No reservation")
        target = self.cell.slot(step.target, step.plate)
        plate = self.cell.plates[step.plate]
        require(owns(target, plate), "Missing delivery")
        require(self.arm.resource is None, "Arm full")
        self.pending = None


class ReviewAgent:
    """A bounded rule for synthetic records, with one optional follow-up plate."""

    def __init__(self, plan):
        self.plan = plan
        self.decision = None
        self.originals = {}

    def propose(self, records):
        ipone = self.plan["workflow"] == "ipone"
        if ipone:
            records = self.initial_summary(records)
        replay = [r["code"] for r in records if r["qc"] == "Repeat"]
        hold = [r["code"] for r in records if r["qc"] == "Review"]
        proposal = {"replay": replay, "hold": hold, "shortlist": []}
        if ipone:
            fitted = [dict(code=r["code"], midpoint=r["midpoint"])
                      for r in records if r["qc"] == "Pass"]
            fitted.sort(key=lambda r: (r["midpoint"], r["code"]))
            proposal["shortlist"] = fitted[:3]
        return proposal

    def initial_summary(self, records):
        """Use the browser's unitless fits on the initial scale. R01 has a different scale."""
        summary = self.plan.get("summary")
        require(isinstance(summary, list) and len(summary) == len(records), "Incomplete initial summary")
        for row, trace in zip(summary, records):
            require(isinstance(row, dict) and set(row) == {"code", "midpoint", "qc", "reason"},
                    "Invalid summary entry")
            require(row["code"] == trace["code"] and row["qc"] == trace["qc"],
                    "Initial summary disagrees with the primary records")
            mid, reason = row["midpoint"], row["reason"]
            if row["qc"] == "Pass":
                require(type(mid) in (int, float) and isfinite(mid) and reason is None,
                        "Expected a fitted midpoint")
            else:
                require(mid is None and isinstance(reason, str) and reason.strip(),
                        "Expected a reason for a repeat or held record")
        return summary

    def assess(self, cell):
        names = [f"P0{i+1}" for i in range(self.plan["count"])]
        if not all(p + ".qc" in cell.results for p in names):
            return
        records = [r for p in names for r in cell.signals[p]["traces"]]
        proposal = self.propose(records)
        packet = self.plan["proposal"]
        for key, expected in proposal.items():
            require(expected == packet.get(key), f"Unexpected {key} in the review packet")
        changes = packet["changes"]
        require([c["code"] for c in changes] == proposal["replay"], "Unexpected revision")
        if self.plan["workflow"] == "ipone":
            passed = [r["code"] for r in records if r["qc"] == "Pass"]
            require(packet.get("pass") == passed, "Unexpected fitted records")
            require(all(c["change"] == "alternate-window" for c in changes), "Wrong review rule")
        else:
            require(self.plan.get("summary", []) == [], "Unexpected fitted records")
            self.check_frames(records, changes)
        self.decision = {**proposal, "changes": changes, "status": self.plan["revision"]}

    def check_frames(self, records, changes):
        expected = []
        for row in records:
            code = row["code"]
            frames = row["frames"]
            ids = [frames.index(frame) + 1 for frame in frames]
            require(ids == self.plan["frame_ids"].get(code), "Frame IDs disagree with signals")
            repeats = [i for i, k in enumerate(ids, 1) if k != i]
            label = "Review" if len(set(ids)) == 1 else "Repeat" if repeats else "Pass"
            require(row["qc"] == label, "Frame evidence contradicts QC")
            if label == "Repeat":
                self.originals[code] = frames
                expected.append(dict(code=code, change="rebuild-frame", frames=repeats))
        require(expected == changes, "Unexpected repair plan")

    def check_replay(self, traces):
        if self.plan["workflow"] == "ipone":
            return
        for row, change in zip(traces, self.decision["changes"], strict=True):
            original = self.originals[row["code"]]
            frames = row["frames"]
            changed = [i + 1 for i, frame in enumerate(frames) if frame != original[i]]
            require(changed == change["frames"], "Unexpected replay changes")
            require(row["qc"] == "Pass" and all(frames.index(f) == i for i, f in enumerate(frames)),
                    "Unresolved replay")

    def authorize(self, rows):
        require(self.decision is not None, "Reviews pending")
        status = self.decision["status"]
        require(status in ("approved", "projected"), "Replay deferred")
        actual = [row["code"] for row in rows]
        require(actual == self.decision["replay"], "Unexpected replay IDs")


class Dispatcher:
    """Run the booked calls, then publish their results at completion."""

    def __init__(self, plan):
        self.cell = Cell(plan)
        self.agent = ReviewAgent(plan)
        self.arm = VirtualPF400(self.cell)
        self.routes = self.bind_routes()
        self.pending = {}
        self.locks = {}
        self.history = []

    def bind_routes(self):
        star = SimSTAR(self.cell)
        qc = SimReview(self.cell)
        if self.cell.workflow == "plasma":
            lcms = SimLCMS(self.cell)
            return {
                "accession": star.register_trace_plate,
                "frames": star.index_frames,
                "msblocked": lcms.decline_slot,
                "msbusy": lcms.decline_queue,
                "move6": self.arm.dispatch,
                "mass": lcms.read_traces,
                "qc": qc.review,
            }
        el406 = SimEL406(self.cell)
        incubator = SimLiCONiC(self.cell)
        hotel = SimHotel(self.cell)
        reader = SimPHERAstar(self.cell)
        routes = {
            "seed": el406.register_plate,
            "overnight": incubator.overnight_hold,
            "series": star.prepare_series,
            "blocked": star.decline_nest,
            "wash": star.exchange_media,
            "buffer": star.record_buffer,
            "dose": star.map_series,
            "stim": incubator.stimulation_hold,
            "detect": star.mark_detection,
            "dark": hotel.protected_hold,
            "busy": reader.reader_busy,
            "read": reader.read_signals,
            "window": incubator.reporter_window,
            "attach": star.join_labels,
            "reporter": star.bind_reporter,
            "pair": star.pair_channels,
            "park": hotel.queue_reader,
            "light": reader.read_light,
            "ratio": reader.read_ratio,
            "qc": qc.review,
            **{f"move{i}": self.arm.dispatch for i in range(6)}
        }
        keys, _ = PROFILES[self.cell.workflow]
        return {k: routes[k] for k in keys + ["blocked", "busy"]}

    def start(self, step):
        self.check_ready(step)
        handler = self.routes[step.key]
        for key in step.locks:
            self.locks[key] = step.ref
        reply = handler(step)
        require(reply.message == step.reply, "Unexpected reply")
        self.pending[step.ref] = reply
        return reply

    def check_ready(self, step):
        handler = self.routes[step.key]
        require(handler.__self__.device == step.device, "Wrong station")
        require(handler.__name__ == step.action, "Wrong callback")
        for ref in step.after:
            require(ref in self.cell.results, "Waiting for " + ref)
        for key in step.locks:
            require(key not in self.locks, "Busy resource " + key)
        if step.key not in ("seed", "accession"):
            self.cell.current(step)
        elif step.plate == "R01":
            self.agent.authorize(self.cell.samples["R01"])

    def finish(self, step):
        reply = self.pending.pop(step.ref)
        if step.target:
            require(self.arm.pending is None, "Unverified transfer")
        for key in step.locks:
            del self.locks[key]
        self.cell.results[step.ref] = reply
        if step.key == "qc":
            if step.plate == "R01":
                self.agent.check_replay(self.cell.signals[step.plate]["traces"])
            else:
                self.agent.assess(self.cell)
        return reply

    def run(self, events):
        for at, phase, step in events:
            if phase == "start":
                reply = self.start(step)
            elif phase == "finish":
                reply = self.finish(step)
            else:
                phase(self.arm, step)
                reply = None
            self.record(at, phase, step, reply)
        require(not self.pending and not self.locks, "Unfinished bookings")
        return self.history

    def record(self, at, phase, step, reply):
        motion = callable(phase)
        visible = reply and (reply.declined == (phase == "start"))
        owner = self.cell.plates[step.plate].parent.name
        row = dict(at=at, plate=step.plate, step=step.key, device=step.device,
                   phase="motion" if motion else phase, holder=owner,
                   action=phase.__name__ if motion else step.action,
                   reply=reply.message if visible else None)
        if phase == "finish":
            row["output"] = reply.data
        self.history.append(row)


# These are names in the animation. No PF400 coordinates are available.
ROUTE = ("el406.plate", "stx220.plate", "star.E4", "stx220.plate",
         "star.E4", "hotel.slot5", "pherastar.plate")
KEYS = ("seed move0 overnight series move1 wash buffer dose move2 stim "
        "move3 detect move4 dark move5 read qc").split()


PROFILES = {
    "ipone": (KEYS, ROUTE),
    "arrestin": ("seed move0 overnight series move1 attach move2 window "
                 "move3 reporter move4 park move5 light qc".split(), ROUTE),
    "camp": ("seed move0 overnight series move1 attach pair move4 park move5 ratio qc".split(),
             ROUTE[:3] + ROUTE[-2:]),
    "plasma": ("accession frames move6 mass qc".split(), ("star.F4", "lcms.plate")),
}


def resources(step):
    if step.target:
        return ["arm", step.source.split(".")[0], step.target.split(".")[0]]
    incubator = "incubator-" + step.plate
    hotel = "hotel-" + step.plate
    if step.key in ("msbusy", "msblocked"):
        return ["star", "lcms"]
    return {"window": [incubator], "park": [hotel], "overnight": [incubator], "stim": [incubator], "dark": [hotel],
            "blocked": [incubator, "star"], "busy": [hotel, "pherastar"],
            "qc": []}.get(step.key, [step.device])


def bookings(plan):
    require(plan["schema"] == "openrsi.sim.v3" and plan["simulation"] is True,
            "Download a current synthetic Run JSON from the workflow page")
    require(plan["workflow"] in PROFILES, "Unknown workflow")
    instruments = (["star", "lcms"] if plan["workflow"] == "plasma" else
                   ["el406", "stx220", "star", "hotel", "pherastar"])
    require(plan.get("instruments") == instruments, "Unexpected station list")
    require(plan.get("transport") == "arm", "Expected virtual transport")
    allowed = ("pending", "approved", "declined")
    if plan["workflow"] == "ipone":
        allowed += ("projected",)
    require(plan["revision"] in allowed, "Invalid review state")
    require(plan["teach_points"] == dict.fromkeys(PROFILES[plan["workflow"]][1]),
            "Expected only the virtual locations with null teach points")
    require(plan["scenario"] in ("normal", "retry", "delay"), "Unknown scenario")
    require(plan["format"] in ("96", "384", "quad"), "Invalid plate format")
    require(type(plan["count"]) is int and plan["count"] in range(1, 5), "Invalid plate count")
    plates = {f"P0{i+1}": [] for i in range(plan["count"])}
    if plan["revision"] in ("approved", "projected"):
        plates["R01"] = []
    require(plan["samples"].keys() == plates.keys(), "Unexpected sample set")
    require(plan["traces"].keys() == plates.keys(), "Unexpected trace set")
    for rows in plan["samples"].values():
        require(0 < len(rows) <= 32, "Invalid sample count")
        for row in rows:
            require(row["qc"] in ("Pass", "Repeat", "Review"), "Unknown QC label")
            require(all(type(row[k]) is int and row[k] > 0 for k in ("donor", "acceptor")),
                    "Invalid synthetic signal")
    for row in plan["steps"]:
        step = Step(**row)
        clocks = [step.start, step.end]
        if step.key.startswith("move"):
            clocks.extend((step.take, step.place, step.verify))
        require(all(type(t) in (int, float) and isfinite(t) for t in clocks),
                "Expected numeric times")
        require(step.plate in plates, "Unexpected plate or missing review")
        plates[step.plate].append(step)
    return plates


def validate_plate(steps, keys, reviews, route):
    require([s.key for s in steps] == keys, "Unexpected protocol order")
    index = 0
    for i, step in enumerate(steps):
        require(0 <= step.start < step.end, "Invalid clock")
        require(step.source == route[index], "Unexpected virtual source")
        if not i:
            require(step.start >= max((s.end for s in reviews), default=0), "Early repeat")
            before = reviews
        elif step.key == "series":
            hold = steps[i-1]
            require(hold.start <= step.start and step.end == hold.end,
                    "Parallel work must finish with the hold")
            before = [steps[i-2]]
        else:
            require(step.start == steps[i-1].end, "Discontinuous schedule")
            before = [s for s in steps[:i] if s.end == step.start]
        require(step.after == [s.ref for s in before], "Missing or unexpected dependency")
        if step.key.startswith("move"):
            index += 1
            require(step.target == route[index], "Unexpected destination")
            require(step.start < step.take < step.place < step.verify < step.end,
                    "Invalid transfer clock")
        else:
            require(step.target is step.take is step.place is step.verify is None,
                    "Unexpected transfer")
        require(step.locks == resources(step), "Wrong resource booking")


def timeline(plan):
    plates = bookings(plan)
    events = []
    for plate_id, steps in plates.items():
        profile, route = PROFILES[plan["workflow"]]
        keys = profile.copy()
        if plate_id == "P01" and plan["workflow"] == "plasma":
            if plan["scenario"] != "normal":
                keys.insert(keys.index("move6"), "msbusy" if plan["scenario"] == "delay" else "msblocked")
        elif plate_id == "P01":
            if plan["scenario"] == "retry":
                keys.insert(keys.index("move1"), "blocked")
            if plan["scenario"] == "delay":
                keys.insert(keys.index("move5"), "busy")
        reviews = [p[-1] for name, p in plates.items() if name != "R01"] if plate_id == "R01" else []
        validate_plate(steps, keys, reviews, route)
        for step in steps:
            events.append((step.start, "start", step))
            if step.target:
                events.extend([(step.take, VirtualPF400.take, step),
                               (step.place, VirtualPF400.place, step),
                               (step.verify, VirtualPF400.verify, step)])
            events.append((step.end, "finish", step))
    # Publish simultaneous replies first, then retire the reader plate before
    # another plate can reserve the same reader at that instant.
    def priority(event):
        at, phase, step = event
        return at, 0 if phase == "finish" else 1 if step.key == "qc" else 2
    return sorted(events, key=priority)


def simulate(plan, *, signals=False, maps=False):
    events = timeline(plan)
    dispatcher = Dispatcher(plan)
    history = dispatcher.run(events)
    if maps:
        return dict(simulation=True, workflow=plan["workflow"], format=plan["format"],
                    reconciliation=dispatcher.cell.reconciliation,
                    layouts=plan["layouts"]), dispatcher.agent.decision
    return (dispatcher.cell.signals if signals else history), dispatcher.agent.decision


def replay(plan):
    return simulate(plan)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", nargs="?", type=Path, help="Optional Run JSON export")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--decision", action="store_true", help="Emit the review packet")
    output.add_argument("--json", action="store_true", help="Emit the dispatch log with outputs")
    output.add_argument("--signals", action="store_true", help="Emit raw pairs and plotted values by plate")
    output.add_argument("--maps", action="store_true", help="Emit checked display maps and mock totals by plate")
    args = parser.parse_args()
    if not args.run and not EMBEDDED:
        parser.error("Supply Run JSON or download the bundled Python file from Code.")
    try:
        data = json.loads(args.run.read_text(encoding="utf-8") if args.run else EMBEDDED)
        require(data["simulation"] is True, "Only synthetic runs are supported")
        history, decision = simulate(data.get("protocol", data), signals=args.signals, maps=args.maps)
    except (OSError, ZeroDivisionError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))
    if args.json or args.decision or args.signals or args.maps:
        print(json.dumps(decision if args.decision else history, indent=2 if args.maps else None))
        return
    print("SIMULATION ONLY    elapsed seconds, station calls and virtual ownership")
    for row in history:
        print("{at:11.3f}  {plate}  {phase:6}  {device:9} {action:18} {holder:20}".format(**row),
              row["reply"] or "")
    moves = sum(row["action"] == "verify" for row in history)
    print(f"{moves} virtual deliveries verified. No device connections.")
    print("Review", decision["status"], "· replay", len(decision["replay"]), "· hold", len(decision["hold"]))


# The website fills this field with the selected schedule and synthetic inputs.
EMBEDDED = ""

if __name__ == "__main__":
    main()
