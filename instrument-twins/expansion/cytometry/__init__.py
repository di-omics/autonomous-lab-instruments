"""Offline QC of synthetic bead events in a NovoExpress-style event table.

The simulation uses one synthetic fluorescence channel with an operator-selected
header. The non-biological bead intensities and tolerances are unitless fixtures.
"""

import csv
import io
import math
from random import Random
from statistics import median

GUIDE = "https://www.agilent.com/cs/library/usermanuals/public/150013-novoexpress-software-guide.pdf#page=157"
FAMILY = "cytometer_bead_reference"
PROFILES = []
for name in ("Advanteon", "Penteon", "Quanteon", "Opteon"):
    key = "agilent-novocyte-" + name.lower()
    profile = dict(id=key, manufacturer="Agilent", model="NovoCyte " + name, family=FAMILY,
                   operation="Read an event CSV and check two reference bead peaks",
                   source_url=GUIDE, api_status="unverified", api_kind="unverified", api_url="",
                   api_scope="NovoExpress documents event-file export. Callable commands for the installed configuration still need verification.",
                   local_adapter="expansion.cytometry.read_event_csv")
    if name != "Opteon":
        profile["hall_id"] = key
    if name == "Quanteon":
        profile["api_lead"] = "Agilent advertises built-in automation APIs. Obtain the command contract and confirm installed package."
        profile["api_lead_url"] = "https://www.agilent.com/en/product/clinical-flow-cytometry/clinical-flow-cytometers/clinical-flow-cytometer-systems/novocyte-quanteon-flow-cytometer-systems-4-lasers-984679"
    PROFILES.append(profile)

SCENARIOS = {FAMILY: {"reference": "accept", "unequal_counts": "accept", "gain_shift": "hold",
                      "peak_collapse": "hold", "peak_broadening": "hold", "short_export": "hold",
                      "missing_channel": "hold"}}


def read_event_csv(stream, channel):
    """Read the selected raw, linear column of a comma-delimited event export.

    Pass a text stream opened with newline='' and encoding='utf-8-sig'. Confirm
    that there is one header row and each subsequent row is an individual event.
    """
    reader = csv.reader(stream, strict=True)
    header = next(reader, [])
    if header.count(channel) != 1:
        raise ValueError("expected one exact match for the selected channel")
    column = header.index(channel)
    values = []
    for row in reader:
        if len(row) != len(header):
            raise ValueError("incomplete event record")
        value = float(row[column])
        if not math.isfinite(value):
            raise ValueError("non-finite channel value")
        values.append(value)
    return values


def simulate(profile, scenario, seed):
    if scenario not in SCENARIOS[profile["family"]]:
        raise ValueError("unknown cytometer scenario")
    rng = Random(seed)
    low = round(rng.uniform(1.6, 2.2), 3)
    high = round(low * rng.uniform(2.9, 3.3), 3)
    centers = (low, low if scenario == "peak_collapse" else high)
    counts = (19, 77) if scenario == "unequal_counts" else (48, 48)
    gain = 1.28 if scenario == "gain_shift" else 1.0
    spread = 0.21 if scenario == "peak_broadening" else 0.018
    events = [rng.gauss(center * gain, center * spread) for center, count in zip(centers, counts)
              for _ in range(count)]
    rng.shuffle(events)
    if scenario == "short_export":
        events = events[:11]
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["REF-A" if scenario != "missing_channel" else "other"])
    writer.writerows([("%.5f" % value, ) for value in events])
    buf.seek(0)
    try:
        parsed = read_event_csv(buf, "REF-A")
    except ValueError:
        parsed = []
    return {"reference_peaks": [low, high], "intensities": parsed}


def decide(profile, observation):
    low, high = observation["reference_peaks"]
    values = observation["intensities"]
    boundary = (low + high) / 2
    bands = [([v for v in values if v < boundary], low),
             ([v for v in values if v >= boundary], high)]
    for band, target in bands:
        if len(band) < 12:
            return "hold"
        center = median(band)
        mean_abs_deviation = sum(abs(v - center) for v in band) / len(band)
        if abs(center - target) > 0.08 * target or mean_abs_deviation > 0.08 * target:
            return "hold"
    return "accept"
