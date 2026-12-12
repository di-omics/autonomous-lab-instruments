"""A synthetic on-demand Entris II weighing readback."""

from core import WireTwin


class EntrisII(WireTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.centigrams = scenario.get("centigrams", 12356)
        self.identified = scenario.get("identified", False)
        self.fault = scenario.get("fault")
        if type(self.centigrams) is not int or abs(self.centigrams) >= 10_000_000:
            raise ValueError("the fixture mass must fit the eight-character weight field")
        if self.fault not in (None, "overload", "wrong_unit", "unit_missing", "late", "missing"):
            raise ValueError("unknown Entris II fixture fault")

    def feed(self, data):
        replies = []
        for command in self.frames(data, b"\r\n"):
            if command != b"\x1bP" or self.fault == "missing":
                continue
            sign = "-" if self.centigrams < 0 else "+"
            unit = {"wrong_unit": "mg", "unit_missing": ""}.get(self.fault, "g")
            weight = f"{sign} {abs(self.centigrams) / 100:8.2f} {unit:3}\r\n".encode("ascii")
            prefix = b"N     " if self.identified else b""
            if self.fault == "overload":
                weight = b"     High     \r\n"
                prefix = b"Stat  " if self.identified else b""
            replies.append((2.5 if self.fault == "late" else 0.0, prefix + weight))
        return replies


TWIN = EntrisII
