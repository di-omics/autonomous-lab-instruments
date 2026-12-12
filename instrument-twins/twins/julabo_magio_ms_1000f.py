"""Synthetic serial replies for the MAGIO MS-1000F temperature queries."""

from core import WireTwin


class Magio(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.unit = scenario.get("unit", "C")
        self.temperature_centi = scenario.get("temperature_centi", 2200)
        self.fault = scenario.get("fault")
        if self.unit not in ("C", "F") or type(self.temperature_centi) is not int:
            raise ValueError("the MAGIO fixture needs a known unit and integer hundredths")
        if self.fault not in (None, "invalid_unit", "malformed_temp", "late_unit", "late_temp", "missing_temp"):
            raise ValueError("unknown MAGIO fixture fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b"\r"):
            if command == b"IN_SP_11":
                code = {"C": b"0", "F": b"1"}[self.unit]
                if self.fault == "invalid_unit":
                    code = b"2"
                replies.append((1.5 if self.fault == "late_unit" else 0.0, code + b"\r\n"))
            elif command == b"IN_PV_00" and self.fault != "missing_temp":
                frame = ("%.2f\r\n" % (self.temperature_centi / 100)).encode("ascii")
                if self.fault == "malformed_temp":
                    frame = b"NaN\r\n"
                replies.append((1.5 if self.fault == "late_temp" else 0.0, frame))
        return replies


TWIN = Magio
