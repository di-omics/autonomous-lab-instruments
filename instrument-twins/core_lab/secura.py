"""Passive Secura file adapter, no I/O. See README for the accepted format."""
from decimal import Decimal
import re

PROFILE = "sartorius-secura-analytical-balances"
# WSE6004-e181008, sections 10.3.2 and 10.3.3, pp. 86 to 88.
_GRAMS = re.compile(rb"N     ([+-])( {0,6}(?:0|[1-9][0-9]*)\.[0-9]+) g  \r\n")


def read_secura(data, *, host_confirmed_profile):
    """Parse one identified 22-byte N line in grams, preserving decimal precision."""
    if type(host_confirmed_profile) is not str or host_confirmed_profile != PROFILE:
        raise ValueError("External Secura family confirmation required")
    if type(data) is not bytes or len(data) != 22:
        raise ValueError("Expected exactly one 22-byte record")
    fields = _GRAMS.fullmatch(data)
    if not fields or len(fields[2]) != 9:
        raise ValueError("Unsupported status, units or value encoding")
    grams = Decimal((fields[1] + fields[2].lstrip()).decode("ascii"))
    return {"profile": PROFILE, "record": "N", "grams": str(grams),
            "identity_source": "host_declaration", "hardware_verified": False}
