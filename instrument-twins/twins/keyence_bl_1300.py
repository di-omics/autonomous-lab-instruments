"""Synthetic history counter replies on the BL-1300 command channel."""

from core import WireTwin
from drivers.keyence_bl_1300 import COUNTERS, FRAMING, MAX_COUNT


class BL1300(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self._prefix, self._request_end, self._reply_end = FRAMING[scenario.get("framing", "cr")]
        counts = tuple(scenario.get("counts", (12, 3, 1, 16)))
        if len(counts) != len(COUNTERS) or any(
                type(count) is not int or not 0 <= count <= MAX_COUNT for count in counts):
            raise ValueError("BL-1300 fixtures require four uint16 counters")
        self.counts = dict(zip(COUNTERS, counts))
        self.fault = scenario.get("fault")
        if self.fault not in (None, "malformed", "out_of_range", "silent", "late"):
            raise ValueError("unknown BL-1300 fixture fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, self._request_end):
            if command != self._prefix + b"NUM" or self.fault == "silent":
                continue
            counts = list(self.counts.values())
            if self.fault == "out_of_range":
                counts[-1] = 65_536
            elif self.fault == "malformed":
                counts.pop()
            payload = "OK/NG/ERR/TIMING = " + "/".join(map(str, counts))
            delay = 2.0 if self.fault == "late" else 0.0
            replies.append((delay, self._prefix + payload.encode("ascii") + self._reply_end))
        return replies

    def hidden(self):
        return dict(self.counts)


TWIN = BL1300
