"""Synthetic SR-1000 version replies on the ASCII wire protocol."""

from core import WireTwin
from drivers.keyence_sr_1000 import FRAMING


class SR1000(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self._prefix, self._request_end, self._reply_end = FRAMING[scenario.get("framing", "cr")]
        self.version = scenario.get("version", "1.23.00").encode("ascii")
        self.fault = scenario.get("fault")
        if self.fault not in (None, "rejected", "malformed", "silent", "late"):
            raise ValueError("unknown SR-1000 fixture fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, self._request_end):
            if command != self._prefix + b"KEYENCE" or self.fault == "silent":
                continue
            payload = b"OK,KEYENCE,SR-1000," + self.version
            if self.fault == "rejected":
                payload = b"ER,KEYENCE,20"
            elif self.fault == "malformed":
                payload = b"OK,KEYENCE,SR-1000,"
            delay = 2.0 if self.fault == "late" else 0.0
            replies.append((delay, self._prefix + payload + self._reply_end))
        return replies


TWIN = SR1000
