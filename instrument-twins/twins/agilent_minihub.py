"""Synthetic MiniHub position replies at the method boundary."""

from core import DriverError, MethodTwin, TransportTimeout


class MiniHub(MethodTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.position_degrees = scenario.get("position_degrees", 0.0)
        self.fault = scenario.get("fault")

    def call(self, name, /, **args):
        if name != "GetCurrentPosition" or args:
            raise DriverError("unsupported MiniHub simulated method")
        if self.fault == "timeout":
            raise TransportTimeout("MiniHub bridge did not return a current position")
        if self.fault == "missing":
            return 0.0, (0, None)
        if self.fault == "device_error":
            # A synthetic nonzero status, not a vendor-specific error mapping.
            return 0.0, (1, self.position_degrees)
        if self.fault == "bad_position":
            return 0.0, (0, 361.0)
        return 0.0, (0, self.position_degrees)

    def hidden(self):
        return {"position_degrees": self.position_degrees}


TWIN = MiniHub
