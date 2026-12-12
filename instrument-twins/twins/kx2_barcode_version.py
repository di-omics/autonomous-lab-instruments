"""Synthetic serial fixtures for the PAA KX2 reader's firmware query."""

from core import WireTwin


class KX2BarcodeReader(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.fault = scenario.get("fault")
        if self.fault not in (None, "empty", "malformed", "silent", "late"):
            raise ValueError("unknown KX2 firmware fixture fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b"\r\n"):
            if command != b"\x1bZ1" or self.fault == "silent":
                continue
            frame = {"empty": b"\r", "malformed": b"\xff\r"}.get(
                self.fault, b"\x1bSIM 2.4\r\n")
            replies.append((6.0 if self.fault == "late" else 0.0, frame))
        return replies


TWIN = KX2BarcodeReader
