"""Read a recent ambient temperature and humidity report from a paired YS8003-UC."""

from datetime import datetime, timezone
import json
import math
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from core import DeviceError, ProtocolError, TransportTimeout


METHOD = "THSensor.getState"
URL = "https://api.yosmart.com/open/yolink/v2/api"
_REPLY_LIMIT = 65536


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Cloud:
    """Send the read-only request with host-supplied YoSmart credentials."""

    def __init__(self, access_token, device_token, timeout=5.0):
        if not access_token or not device_token:
            raise ValueError("YoSmart access and device tokens are required")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout must be finite and positive")
        self._access_token = access_token
        self._device_token = device_token
        self.timeout = timeout
        self._opener = build_opener(_NoRedirect())

    def call(self, method, *, targetDevice):
        if method != METHOD or not targetDevice:
            raise ProtocolError("expected the read-only temperature and humidity query")
        request = Request(URL, method="POST", headers={
            "Authorization": "Bearer " + self._access_token,
            "Content-Type": "application/json",
        }, data=json.dumps({
            "method": METHOD,
            "targetDevice": targetDevice,
            "token": self._device_token,
        }).encode("utf-8"))
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                body = response.read(_REPLY_LIMIT + 1)
        except HTTPError as exc:
            if exc.fp is not None:
                exc.close()
            raise DeviceError(exc.code, "YoSmart rejected the read request") from None
        except (TimeoutError, URLError):
            raise TransportTimeout("YoSmart response unavailable") from None
        if len(body) > _REPLY_LIMIT:
            raise ProtocolError("oversized YoSmart response")
        try:
            return json.loads(body)
        except (UnicodeDecodeError, ValueError):
            raise ProtocolError("YoSmart response is not JSON") from None


def _number(value, label):
    if type(value) not in (int, float):
        raise ProtocolError(f"invalid {label} reading")
    try:
        value = float(value)
    except OverflowError:
        raise ProtocolError(f"invalid {label} reading") from None
    if not math.isfinite(value):
        raise ProtocolError(f"invalid {label} reading")
    return value


def _reported_time(value):
    if not isinstance(value, str):
        raise ProtocolError("missing YoSmart report time")
    try:
        value = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError:
        raise ProtocolError("invalid YoSmart report time") from None
    if value.tzinfo is None:
        raise ProtocolError("YoSmart report time needs a timezone")
    return value.astimezone(timezone.utc)


class Backend:
    """Validate the device identity, data and age of a single cloud report."""

    def __init__(self, transport, *, device_id, max_age_s=3900, now=time.time):
        if not isinstance(device_id, str) or not device_id:
            raise ValueError("the exact sensor device ID is required")
        if not math.isfinite(max_age_s) or max_age_s <= 0:
            raise ValueError("max_age_s must be finite and positive")
        self.transport = transport
        self.device_id = device_id
        self.max_age_s = max_age_s
        self.now = now

    def read(self):
        """Return the last report, with time, if it satisfies the age limit."""
        reply = self.transport.call(METHOD, targetDevice=self.device_id)
        if not isinstance(reply, dict) or reply.get("method") != METHOD:
            raise ProtocolError("unexpected YoSmart reply method")
        if reply.get("code") != "000000":
            raise DeviceError("api_error", "YoSmart did not return sensor state")
        data = reply.get("data")
        if not isinstance(data, dict) or data.get("deviceId") != self.device_id:
            raise ProtocolError("YoSmart reply is missing the expected device identity")
        if data.get("online") is not True:
            raise DeviceError("offline", "YoSmart has no online state for this sensor")
        reported = _reported_time(data.get("reportAt"))
        age = self.now() - reported.timestamp()
        if not 0 <= age <= self.max_age_s:
            raise DeviceError("report_age", "YoSmart sensor report is stale or future-dated")
        state = data.get("state")
        if not isinstance(state, dict):
            raise ProtocolError("missing YoSmart sensor values")
        temperature = _number(state.get("temperature"), "temperature")
        humidity = _number(state.get("humidity"), "humidity")
        if not 0 <= humidity <= 100:
            raise ProtocolError("relative humidity is outside 0 to 100 percent")
        return {"temperature_c": temperature, "relative_humidity_pct": humidity,
                "reported_at": reported.isoformat()}
