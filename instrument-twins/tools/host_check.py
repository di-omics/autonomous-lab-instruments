"""Make one read-only check on an instrument you are authorized to use, and keep the receipt.

    python tools/host_check.py flex --host ROBOT_ADDRESS --serial LABEL_SERIAL
    python tools/host_check.py washer --port USB_SERIAL --serial LABEL_SERIAL
    python tools/host_check.py balance --model sartorius-cubis-ii-mca225s --port /dev/cu.usbmodem1
    python tools/host_check.py shaker --model thermo-fisher-scientific-maxq-8000 --port /dev/cu.usbserial1
    python tools/host_check.py qpcr --host INSTRUMENT_ADDRESS
    python tools/host_check.py export --model qiagen-qiacuity --file result.csv

The client packages are optional and are imported only for the check that needs them. No
command here starts a run, moves hardware or changes a setpoint. Opening a connection is
still an action on the instrument, so the tool asks for confirmation first.
"""

import argparse
import asyncio
from datetime import datetime, timezone
from getpass import getpass
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import DriverError
from drivers.readbacks import binding_for, export_for
from drivers.readbacks.result_tables import MODELS as EXPORTS
from drivers.readbacks.sbi_weight import MODELS as BALANCES, Session as BalanceSession
from drivers.readbacks.shaker_serial import INNOVA, MODELS as SHAKERS, Session as ShakerSession

FLEX, WASHER = "opentrons-flex", "agilent-405-ts"
QPCR = "thermo-fisher-scientific-quantstudio-5-real-time-pcr-system"


async def flex(args):
    from pylabrobot.opentrons.flex.flex import Flex

    robot = Flex(host=args.host)
    await robot.connect()  # The client documents this step as starting no run and moving nothing.
    try:
        return await binding_for(FLEX).operation(robot, host_confirmed_hall_id=FLEX, expected_serial=args.serial)
    finally:
        await robot.disconnect()


async def washer(args):
    from pylabrobot.agilent.biotek.lhc.devices.washer_405ts import Washer405TS

    unit = Washer405TS(port=args.port)
    await unit.setup()  # Ping, firmware record and fitted options.
    try:
        return await binding_for(WASHER).operation(unit, host_confirmed_hall_id=WASHER, expected_serial=args.serial)
    finally:
        await unit.stop()


def _serial(port, baud, **options):
    import serial

    return serial.Serial(port, baud, timeout=5, write_timeout=3, xonxoff=False, **options)


async def balance(args):
    # Factory RS-232 settings of the MCA models. A USB virtual COM port ignores them.
    with _serial(args.port, args.baud or 9600, parity="O", rtscts=args.hardware_handshake) as port:
        session = BalanceSession(port, host_confirmed_hall_id=args.model, with_header=not args.no_header,
                                 stable_output=True, automatic_output_off=True,
                                 tare_after_print_off=True)
        return binding_for(args.model).operation(session)


async def shaker(args):
    with _serial(args.port, args.baud or (19200 if args.model == INNOVA else 1200)) as port:
        return binding_for(args.model).operation(ShakerSession(port, host_confirmed_hall_id=args.model))


async def qpcr(args):
    from qslib.machine import Machine

    password = getpass("Observer password from the instrument's owner (not stored): ") or None
    with Machine(args.host, password, max_access_level="Observer") as machine:
        return await binding_for(QPCR).operation(machine, host_confirmed_hall_id=QPCR)


async def export(args):
    window = {"earliest": args.start, "latest": args.end} if args.start or args.end else {}
    return export_for(args.model).operation(Path(args.file).read_bytes(), host_confirmed_hall_id=args.model,
                                             expected_instrument=args.instrument, **window)


CHECKS = {f.__name__: f for f in (flex, washer, balance, shaker, qpcr, export)}
CONFIRM = {
    "flex": "the robot is idle", "washer": "the washer is idle and its usual software is closed",
    "balance": "SBI is selected, output is set to stable values, automatic output is off "
               "and tare after print is off",
    "shaker": "the owner agreed to this connection and the port settings match",
    "qpcr": "the owner gave you an Observer password and the instrument is idle",
}


def parser():
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    top.add_argument("--log", type=Path, default=Path("host_checks.jsonl"), help="append one JSON receipt per attempt")
    kinds = top.add_subparsers(dest="check", required=True)
    for name in ("flex", "qpcr"):
        kinds.add_parser(name).add_argument("--host", required=True)
    for name in ("washer", "balance", "shaker"):
        kinds.add_parser(name).add_argument("--port", required=True)
    for name in ("flex", "washer"):
        kinds.choices[name].add_argument("--serial", required=True, help="serial number on the label")
    for name, models in (("balance", BALANCES), ("shaker", SHAKERS), ("export", EXPORTS)):
        sub = kinds.choices.get(name) or kinds.add_parser(name)
        sub.add_argument("--model", required=True, choices=sorted(models))
    for name in ("balance", "shaker"):
        kinds.choices[name].add_argument("--baud", type=int)
    kinds.choices["balance"].add_argument("--no-header", action="store_true", help="the balance prints 16 characters")
    kinds.choices["balance"].add_argument("--hardware-handshake", action="store_true")
    sub = kinds.choices["export"]
    sub.add_argument("--file", required=True)
    sub.add_argument("--instrument", help="serial or label the export should carry")
    for name in ("--start", "--end"):
        sub.add_argument(name, type=datetime.fromisoformat, help="local run window, such as 2026-12-01T09:00")
    return top


def main(argv=None, ask=input):
    args = parser().parse_args(argv)
    target = getattr(args, "model", None) or {"flex": FLEX, "washer": WASHER, "qpcr": QPCR}[args.check]
    if args.check in CONFIRM:
        print(f"{target}: confirm that you have permission, you are at the unit and {CONFIRM[args.check]}.")
        if ask("Type yes to connect: ").strip().lower() != "yes":
            print("Nothing was opened.")
            return 1
    record = {"check": args.check, "hall_id": target, "started_utc": datetime.now(timezone.utc).isoformat()}
    try:
        record["receipt"] = asyncio.run(CHECKS[args.check](args))
    except (DriverError, ValueError, OSError, ImportError) as exc:
        record["error"] = {"type": type(exc).__name__, "text": str(exc)}
    except Exception as exc:  # A client library error. Keep the type and leave its text out of the log.
        record["error"] = {"type": type(exc).__name__, "text": "client library error"}
    with args.log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True) + "\n")
    print(json.dumps(record.get("receipt") or record["error"], indent=2))
    return 0 if "receipt" in record else 2


if __name__ == "__main__":
    sys.exit(main())
