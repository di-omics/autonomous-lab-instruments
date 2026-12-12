"""Read a captured Luxendo MQTT capabilities response using the published example."""

import json
import re


def decode_capabilities(topic, payload, *, expected_serial):
    """Return the advertised configuration of one unit, or raise ValueError.

    A saved MQTT topic and JSON payload are the inputs. No broker is contacted.
    A successful parse describes the captured message, independent of its age.
    """
    if not isinstance(expected_serial, str) or not re.fullmatch("[0-9A-Fa-f]+", expected_serial):
        raise ValueError("expected serial must be hexadecimal")
    if topic != f"{expected_serial}/embedded/system":
        raise ValueError("capture is from a different unit or MQTT topic")
    if not isinstance(payload, (str, bytes)):
        raise ValueError("expected a JSON message")
    try:
        message = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid JSON payload") from exc
    if not isinstance(message, dict) or message.get("type") != "operation":
        raise ValueError("expected a system operation response")
    data = message.get("data")
    if not isinstance(data, dict) or (data.get("device"), data.get("command")) != ("system", "devicestatus"):
        raise ValueError("expected a system capabilities response")
    name = data.get("scopetype")
    capabilities = data.get("capabilities")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("missing microscope type")
    if not isinstance(capabilities, list) or not all(isinstance(v, str) and v.strip() for v in capabilities):
        raise ValueError("invalid capabilities list")
    return {"serial": expected_serial, "scopetype": name, "capabilities": capabilities}
