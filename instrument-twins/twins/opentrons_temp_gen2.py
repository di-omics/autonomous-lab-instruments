"""Synthetic readback fixtures for the Temperature Module GEN2 wire protocol."""

from core import WireTwin


class TempDeck(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.current_mc = scenario.get("current_mc", 22_000)
        self.target_c = scenario.get("target_c")
        self.fault = scenario.get("fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b"\r\n\r\n"):
            if command.rstrip(b" ") != b"M105" or self.fault == "silent":
                continue
            target = "none" if self.target_c is None else f"{self.target_c:.3f}"
            reply = f"T:{target} C:{self.current_mc / 1000:.3f}\r\nok\r\nok\r\n".encode("ascii")
            if self.fault == "invalid_sensor":
                reply = b"T:none C:nan\r\nok\r\nok\r\n"
            elif self.fault == "incomplete_ack":
                reply = reply[:-len(b"ok\r\n")]
            elif self.fault == "missing_target":
                reply = b"C:21.500\r\nok\r\nok\r\n"
            replies.append((1.5 if self.fault == "late" else 0.0, reply))
        return replies


TWIN = TempDeck
