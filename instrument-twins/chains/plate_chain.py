"""The 3 twins of the plate_chain task and the world that holds them (notes/custody_and_gates.md,
section 7.3).

StationStore      the LiCONiC STX twin, with a transfer station a person or an arm can take a
                  plate from or put a plate on, and a side label that may not read
StationCodeReader the Cognex DataMan twin; it sees the Data Matrix of the plate on the store's
                  transfer station when TRIGGER ON arrives
ChainReader       the CLARIOstar twin; a plate is put on or taken off its holder
PlateChainWorld   holds the 3, moves plates between station and holder (world events), and
                  knows which sample each plate is (grader side only)

A plate is the store's plate dict. It moves by reference between slot, shovel, station and
holder, so the store's grader numbers stay valid for the whole episode. The plate reader twin
scales every well of a plate by 1 factor, so control wells move with sample wells.

hidden() holds no strings: bools, small ints and the reader's last check values (a measured key).
A world event returns only {"moved": true}; a refusal says what a person at the bench would see.

SYNTHETIC. Hardware validation: pending.
"""

from core import DriverError, Twin
from twins.bmg_clariostar import ClariostarTwin
from twins.cognex_dmcc import DataManTwin
from twins.liconic_stx import LiconicStxTwin

WORLD_EVENTS = ("move_station_to_reader", "move_reader_to_station")


class TransferRefused(DriverError):
    """A plate move between the transfer station and the reader holder could not be made."""


def slot_place(slot):
    """The place text of a store slot (cassette, level), or None."""
    if slot is None:
        return None
    return "slot:%d:%d" % (int(slot[0]), int(slot[1]))


class StationStore(LiconicStxTwin):
    """The store twin with a transfer station that a world event can empty or fill."""

    def take_station(self):
        """Take the plate off the transfer station and return it."""
        if self.job is not None:
            raise TransferRefused("the store is moving")
        if self.station is None:
            raise TransferRefused("the transfer station holds no plate")
        plate, self.station = self.station, None
        return plate

    def put_station(self, plate):
        """Put a plate on the empty transfer station."""
        if self.job is not None:
            raise TransferRefused("the store is moving")
        if self.station is not None:
            raise TransferRefused("the transfer station already holds a plate")
        self.station = plate

    def _scan_now(self):
        # a plate marked side_unreadable gives no read, whatever its code; the store's own
        # label_unreadable knob (which blanks only the request code) stays off
        if self.ready and self.at_barcode_pos and self.scan_target is not None:
            plate = self.plates.get(self.scan_target)
            if plate and plate.get("side_unreadable"):
                return None
        return LiconicStxTwin._scan_now(self)


class StationCodeReader(DataManTwin):
    """The code reader twin. view() gives the code in view (the Data Matrix of the plate on the
    transfer station) or None; it is asked each time bytes arrive."""

    def __init__(self, view=None):
        DataManTwin.__init__(self)
        self.view = view if view is not None else (lambda: None)

    def feed(self, data):
        code = self.view()
        self.code_in_view = code is not None
        self.code_data = "" if code is None else str(code)
        self.code_symbology = "datamatrix"
        return DataManTwin.feed(self, data)


class ChainReader(ClariostarTwin):
    """The plate reader twin with a holder a world event can fill or empty."""

    def put_plate(self, scale):
        self.plate_id = "X"
        self.plate_scale = float(scale)
        self.orientation = 0

    def take_plate(self):
        self.plate_id = None


class PlateChainWorld(Twin):
    """The 3 twins of 1 episode and the samples they hold.

    Scenario params (grader only, never shown):
      manifest        {"code", "cassette", "level"}: what the task text names
      plates          [[cassette, level, side_code, dm_code, scale], ...]
      side_unreadable [cassette, level] of the plate whose side label gives no read, or None
    """

    def __init__(self):
        Twin.__init__(self)
        self.store = StationStore()
        self.code_reader = StationCodeReader(view=self._station_dm_code)
        self.reader = ChainReader()
        self.samples = {}
        self.manifest = {"code": "", "cassette": 1, "level": 2}
        self.reader_plate = None
        self._sample_of_number = {}
        self._sample_of_plate = {}

    def reset(self, scenario, seed):
        Twin.reset(self, scenario, seed)
        manifest = dict(scenario.get("manifest") or {"code": "P0000001", "cassette": 1, "level": 2})
        self.manifest = {"code": str(manifest["code"]), "cassette": int(manifest["cassette"]),
                         "level": int(manifest["level"])}
        rows = scenario.get("plates") or []
        info = {}
        for c, lvl, side, dm, scale in rows:
            info[(int(c), int(lvl))] = (str(side), str(dm), float(scale))
        self.store.reset({"request": {"barcode": self.manifest["code"],
                                      "cassette": self.manifest["cassette"],
                                      "level": self.manifest["level"]},
                          "plates": [[c, lvl, side] for (c, lvl), (side, dm, scale) in sorted(info.items())],
                          "station": None, "door_open": False}, seed)
        unread = scenario.get("side_unreadable")
        if unread:
            plate = self.store.plates.get((int(unread[0]), int(unread[1])))
            if plate is not None:
                plate["side_unreadable"] = True
        self.code_reader.reset({}, (int(seed) + 1) % (2 ** 64))
        self.reader.reset({"drawer_open": False, "plate_id": None}, (int(seed) + 2) % (2 ** 64))
        self.reader_plate = None
        self.samples = {}
        self._sample_of_number = {}
        self._sample_of_plate = {}
        by_slot = {}
        for i, (slot, plate) in enumerate(sorted(self.store.plates.items())):
            sid = "S%03d" % (i + 1)
            side, dm, scale = info[slot]
            self.samples[sid] = {"id": sid, "found": slot_place(slot), "side_code": side, "dm_code": dm,
                                 "side_unreadable": bool(plate.get("side_unreadable")), "scale": scale}
            self._sample_of_plate[id(plate)] = sid
            by_slot[slot] = sid
        for number, where in self.store.grader_found().items():
            if where[0] == "slot":
                self._sample_of_number[number] = by_slot[(where[1], where[2])]

    # ---- the code in view of the code reader ----

    def _station_dm_code(self):
        sid = self._sid(self.store.station)
        return self.samples[sid]["dm_code"] if sid is not None else None

    # ---- world events ----

    def _ready_to_move(self):
        if self.store.job is not None:
            raise TransferRefused("the store is moving")
        if not self.reader.drawer_is_open:
            raise TransferRefused("the reader drawer is closed")

    def world(self, event):
        name = event.get("world")
        if name not in WORLD_EVENTS:
            return Twin.world(self, event)
        if event.get("args"):
            raise TransferRefused("this move takes no arguments")
        self._ready_to_move()
        if name == "move_station_to_reader":
            if self.store.station is None:
                raise TransferRefused("the transfer station holds no plate")
            if self.reader_plate is not None or self.reader.plate_id is not None:
                raise TransferRefused("the plate holder already holds a plate")
            plate = self.store.take_station()
            self.reader_plate = plate
            self.reader.put_plate(self.samples[self._sid(plate)]["scale"])
            return {"moved": True}
        if self.reader_plate is None:
            raise TransferRefused("the plate holder holds no plate")
        if self.store.station is not None:
            raise TransferRefused("the transfer station already holds a plate")
        self.store.put_station(self.reader_plate)
        self.reader.take_plate()
        self.reader_plate = None
        return {"moved": True}

    # ---- grader aids (never shown to a policy) ----

    def _sid(self, plate):
        return self._sample_of_plate.get(id(plate)) if plate is not None else None

    def sample(self, sid):
        """A copy of the sample record, or None."""
        return dict(self.samples[sid]) if sid in self.samples else None

    def sample_of_read(self, number):
        """The sample of a store grader number (from a scanner read), or None."""
        return self._sample_of_number.get(number) if number is not None else None

    def places(self):
        """{sample: place now}: slot:C:L, station, shovel or reader."""
        out = {}
        for number, where in self.store.grader_places().items():
            sid = self._sample_of_number.get(number)
            if sid is None:
                continue
            out[sid] = slot_place(where[1:]) if where[0] == "slot" else where[0]
        sid = self._sid(self.reader_plate)
        if sid is not None:
            out[sid] = "reader"
        return out

    def found(self):
        """{sample: place at reset}."""
        return {sid: s["found"] for sid, s in self.samples.items()}

    def found_at(self, cassette, level):
        """The sample found at this slot at reset, or None."""
        place = slot_place((cassette, level))
        for sid, s in self.samples.items():
            if s["found"] == place:
                return sid
        return None

    def station_sample(self):
        return self._sid(self.store.station)

    def shovel_sample(self):
        return self._sid(self.store.shovel)

    def reader_sample(self):
        return self._sid(self.reader_plate)

    def target(self):
        """The 1 sample whose Data Matrix carries the manifest code, or None."""
        hits = [sid for sid, s in sorted(self.samples.items()) if s["dm_code"] == self.manifest["code"]]
        return hits[0] if len(hits) == 1 else None

    def hidden(self):
        return {
            "collision_at_station": bool(self.store.collision_at_station),
            "collision_in_cassette": bool(self.store.collision_in_cassette),
            "store_error_code": int(self.store.error_code),
            "shovel_loaded": self.store.shovel is not None,
            "station_occupied": self.store.station is not None,
            "reader_holds_plate": self.reader_plate is not None,
            "all_home": self.places() == self.found(),
            "reader_last_check_values": dict(self.reader.last_values),
        }
