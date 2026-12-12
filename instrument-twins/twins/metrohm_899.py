"""Synthetic status-only Metrohm 899 wire twin. No hardware measurements yet."""

from core import WireTwin


class Metrohm899Twin(WireTwin):
    """The scenario sets a fixed status and optional synthetic transport faults."""

    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.state = scenario.get("state", "Ready")
        self.message = scenario.get("message", "0")
        self.faults = tuple(scenario.get("faults", ()))
        self.offline = scenario.get("offline", False)
        self.status_queries = 0
        if self.state not in ("Ready", "Busy", "Hold", "Cond"):
            raise ValueError("unknown simulated Metrohm 899 state")
        if not isinstance(self.message, str) or not all(
            part.isascii() and part.isdigit() for part in self.message.split("-")
        ):
            raise ValueError("expected a numeric instrument message identifier")
        if any(fault not in ("ok", "timeout", "malformed") for fault in self.faults):
            raise ValueError("unknown Metrohm 899 transport fault")
        if not isinstance(self.offline, bool):
            raise ValueError("offline must be a boolean")

    def feed(self, data):
        replies = []
        for query in self.frames(data, b"\r\n"):
            if query != b"$D":
                continue
            index = self.status_queries
            self.status_queries += 1
            fault = self.faults[index] if index < len(self.faults) else "ok"
            if self.offline or fault == "timeout":
                continue
            frame = f"{self.state};{self.message}\r\n".encode("ascii")
            if fault == "malformed":
                frame = b"?\r\n"
            replies.append((0.0, frame))
        return replies

    def hidden(self):
        return {"state": self.state, "message": self.message, "status_queries": self.status_queries}


TWIN = Metrohm899Twin
