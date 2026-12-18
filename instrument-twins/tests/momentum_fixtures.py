"""Synthetic metadata only. No vendor sessions, lab equipment or actual identifiers."""

from drivers.readbacks.momentum import PROFILE, Pins
from tests.scheduler_fixtures import MockSession, ROOT


PATHS = tuple(ROOT + "momentum/" + key for key in
              ("version", "automationsystem", "devices", "devices", "automationsystem", "version"))
VERSION = "90.0.1"
CHANGED = "90.0.2"
RESOURCE = "52110000-1000-4011-8000-000000000003"


def fixture(mapping, scenario):
    approved = CHANGED if scenario in ("updated", "rollback") else VERSION
    active = CHANGED if scenario in ("updated", "drift") else VERSION
    ref = Pins(mapping.hall_id, ROOT, RESOURCE, "Station 7", "Reference driver", "Fixture model",
               "Fixture-900", approved, "91.3", PROFILE)
    system = dict(State="Online", Attended=True, Simulated=False)
    record = dict(Id=RESOURCE, Name="Station 7", Type="Reference driver", ModelDescription="Fixture model",
                  SerialNumber="Fixture-900", FirmwareVersion=active, SoftwareVersion="91.3",
                  State="Online", OnlineState="Idle", Active=False, Present=True, Available=True,
                  Mode="Normal", IsInstrument=True, IsSimulated=False, DockState="Docked",
                  IsWasteInstrument=False, Priority=2, ConnectionMode="Fixture")
    rows = [dict(Version="7.3.0"), system, [record], [record.copy()], system.copy(), dict(Version="7.3.0")]
    if scenario == "suite_change":
        rows[0]["Version"] = "7.4.0"
    elif scenario == "global_sim":
        system["Simulated"] = True
    elif scenario == "unit_sim":
        record["IsSimulated"] = True
    elif scenario == "missing":
        record["SerialNumber"] = "Not available."
    elif scenario == "different_model":
        record["ModelDescription"] = "Fixture II"
    elif scenario == "duplicate":
        rows[2].append(record.copy())
    elif scenario == "reassigned":
        rows[3][0]["Id"] = RESOURCE[:-1] + "4"
    elif scenario == "changed_software":
        rows[3][0]["SoftwareVersion"] = "91.4"
    elif scenario == "swapped":
        rows[3][0]["SerialNumber"] = "Fixture-901"
    elif scenario == "status_change":
        rows[4]["State"] = "Offline"
    elif scenario == "suite_end":
        rows[5]["Version"] = "7.4.0"
    elif scenario == "timeout":
        rows[3] = TimeoutError("simulated error")
    elif scenario not in ("original", "drift", "updated", "rollback"):
        raise ValueError("unknown simulation")
    return (MockSession(rows, PATHS),
            dict(pins=ref, host_confirmed_hall_id=mapping.hall_id, exclusive_metadata_session=True))
