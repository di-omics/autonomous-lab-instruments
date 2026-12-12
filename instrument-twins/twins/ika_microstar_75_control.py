"""Synthetic RPM replies for the MICROSTAR 7.5 control speed query."""

from core import WireTwin


class Microstar(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.rpm = scenario.get("rpm", 0)
        self.format = scenario.get("format", "manual")
        self.fault = scenario.get("fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b" \r \n"):
            if command != b"IN_PV_4" or self.fault == "missing":
                continue
            reply = f"{self.rpm} \r \n".encode("ascii")
            if self.format == "channel":
                reply = f"{self.rpm} 4\r\n".encode("ascii")
            if self.fault == "wrong_channel":
                reply = b"300 3\r\n"
            elif self.fault == "range":
                reply = b"2500 4\r\n"
            elif self.fault == "error":
                reply = b"Err. 08\r\n"
            elif self.fault == "partial":
                reply = b"300 4\r"
            replies.append((1.5 if self.fault == "late" else 0.0, reply))
        return replies


TWIN = Microstar
