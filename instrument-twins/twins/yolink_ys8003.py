"""Response fixtures for documented YoSmart sensor telemetry."""

from datetime import datetime, timezone

from core import MethodTwin, ProtocolError, TransportTimeout


SENSOR_ID = "simulated-ys8003-uc"
CLOCK_EPOCH = 1797091200


class Sensor(MethodTwin):
    def reset(self, scenario, seed):
        super().reset(scenario, seed)
        self.temperature_c = scenario.get("temperature_c", 21.5)
        self.relative_humidity_pct = scenario.get("relative_humidity_pct", 43.0)
        self.fault = scenario.get("fault")

    def call(self, name, /, **args):
        if name != "THSensor.getState" or args != {"targetDevice": SENSOR_ID}:
            raise ProtocolError("unexpected YoLink simulator method or device")
        if self.fault == "timeout":
            raise TransportTimeout("YoLink simulator did not return a report")
        age_s = {"stale": 4000, "future": -30}.get(self.fault, 30)
        reported = datetime.fromtimestamp(CLOCK_EPOCH - age_s, timezone.utc)
        packet = {
            "method": name,
            "code": "000000" if self.fault != "refused" else "000201",
            "data": {
                "deviceId": SENSOR_ID if self.fault != "wrong_device" else "other-device",
                "online": self.fault != "offline",
                "reportAt": reported.isoformat(),
                "state": {
                    "temperature": self.temperature_c,
                    "humidity": self.relative_humidity_pct if self.fault != "bad_humidity" else 101,
                },
            },
        }
        if self.fault == "missing_time":
            del packet["data"]["reportAt"]
        return 0.0, packet

    def hidden(self):
        return {"temperature_c": self.temperature_c,
                "relative_humidity_pct": self.relative_humidity_pct}


TWIN = Sensor
