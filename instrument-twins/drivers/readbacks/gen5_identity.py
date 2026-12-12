"""Read-only BioTek host adapters. See notes/gen5_identity.md for the two distinct SDKs."""

from datetime import datetime, timezone
import re

from core import ProtocolError, TransportTimeout


# Keep the class check independent of an installed SDK or a privileged import.
_READER_TYPES = {
    "agilent-cytation-5": "cytation.cytation5.Cytation5",
    "agilent-biotek-cytation-1-cell-imaging-multi-mode-reader": "cytation.cytation1.Cytation1",
    "agilent-synergy-h1": "synergy.synergy_h1.SynergyH1",
    "agilent-synergy-ht": "synergy_ht.SynergyHT",
}
_EPOCH2_STATUS = {0: "ready", -1: "busy", -2: "not_communicating", -3: "not_configured"}


async def read_biotek_serial(reader, *, hall_id, expected_serial):
    """Query the selected PyLabRobot reader's own serial, independent of the USB adapter."""
    if not isinstance(hall_id, str) or hall_id not in _READER_TYPES:
        raise ValueError("unreviewed BioTek reader model")
    cls = type(reader)
    if f"{cls.__module__}.{cls.__qualname__}" != "pylabrobot.agilent.biotek." + _READER_TYPES[hall_id]:
        raise ValueError("PyLabRobot model does not match the selected reader")
    if not isinstance(expected_serial, str) or not re.fullmatch("[0-9]{1,32}", expected_serial):
        raise ValueError("provide the reader label serial as ASCII digits")
    try:
        serial = await reader.request_serial_number()
    except TimeoutError as exc:
        raise TransportTimeout("BioTek serial read timed out") from exc
    except Exception as exc:
        raise ProtocolError("BioTek serial read failed") from exc
    if not isinstance(serial, str) or serial != expected_serial:
        raise ProtocolError("BioTek serial does not match the selected unit")
    return {"hall_id": hall_id, "serial": serial, "host_read_utc": datetime.now(timezone.utc).isoformat()}


def read_epoch2_status(application, *, host_confirmed_hall_id):
    """Read the status of Gen5's currently selected reader. Identity is host-attested."""
    if host_confirmed_hall_id != "agilent-biotek-epoch-2":
        raise ValueError("host must verify Gen5 is bound to the Epoch 2")
    try:
        code = application.GetReaderStatus()
    except TimeoutError as exc:
        raise TransportTimeout("Gen5 status query timed out") from exc
    except Exception as exc:
        raise ProtocolError("Gen5 status query failed") from exc
    if type(code) is not int or not -3 <= code <= 0xFFFF:
        raise ProtocolError("invalid Gen5 Epoch 2 status code")
    return {"hall_id": host_confirmed_hall_id, "identity_source": "host",
            "status": _EPOCH2_STATUS.get(code, "reader_error"), "code": code,
            "host_read_utc": datetime.now(timezone.utc).isoformat()}
