"""Synthetic replies for one RV 10 digital V-C speed query."""

from core import WireTwin


class Rv10Digital(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.rpm = scenario.get("rpm", 0)
        self.reply_style = scenario.get("reply_style", "manual")
        self.fault = scenario.get("fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b" \r \n"):
            if command != b"IN_PV_4" or self.fault == "missing":
                continue
            if self.fault == "wrong_channel":
                reply = b"120 2\r\n"
            elif self.fault == "truncated":
                reply = b"120 4\r"
            elif self.reply_style == "channel":
                reply = f"{self.rpm} 4\r\n".encode("ascii")
            else:
                reply = f"{self.rpm} \r \n".encode("ascii")
            replies.append((1.5 if self.fault == "late" else 0.0, reply))
        return replies


TWIN = Rv10Digital
