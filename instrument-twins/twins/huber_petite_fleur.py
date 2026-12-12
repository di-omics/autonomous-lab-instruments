"""Synthetic Pilot ONE replies for a single read-only variable."""

from core import WireTwin


class PetiteFleur(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.temperature_centi = scenario.get("temperature_centi", 2200)
        self.fault = scenario.get("fault")
        if self.fault not in (None, "unavailable", "unsupported", "malformed", "offline", "late"):
            raise ValueError("unknown Pilot ONE fixture fault")
        if (type(self.temperature_centi) is not int
                or not -15111 <= self.temperature_centi <= 32766
                or self.temperature_centi == -15100):
            raise ValueError("temperature must be representable in the signed PB format")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b"\r\n"):
            if command != b"{M01****" or self.fault == "offline":
                continue
            if self.fault == "malformed":
                replies.append((0.0, b"{S0100GG\r\n"))
                continue
            # This is a simulator fixture, not a measurement from a unit.
            value = {"unavailable": 0xC504, "unsupported": 0x7FFF}.get(
                self.fault, self.temperature_centi & 0xFFFF)
            frame = ("{S01%04X\r\n" % value).encode("ascii")
            replies.append((1.5 if self.fault == "late" else 0.0, frame))
        return replies


TWIN = PetiteFleur
