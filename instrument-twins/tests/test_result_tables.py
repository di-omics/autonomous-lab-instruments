"""Synthetic exports for every result table reader, with one consistent and one faulty file each."""

from datetime import datetime, timedelta
import json
import unittest

from core import ProtocolError
from drivers.readbacks.result_tables import MODELS, read_result


START = datetime(2026, 12, 3, 9, 30, 15)
UNIT = "SYN-0042"
US = START.strftime("%m/%d/%Y %I:%M:%S %p")


def _csv(*rows):
    return ("\n".join(",".join(r) for r in rows) + "\n").encode("utf-8")


_HEADS = {
    "qubit": "Run ID,Assay Name,Test Name,Test Date,Qubit® tube conc.,Units,Original sample conc.,Units,"
             "Sample Volume (µL),Dilution Factor,Std 1 RFU".split(","),
    "drop": "Date,Sample Name,Nucleic Acid(ng/uL),A260/A280,A260/A230,A260,A280,Nucleic Acid Factor".split(","),
    "acuity": ",Sample/NTC/Control,Target,Conc. [copies/µL],Partitions (valid),Partitions (positive),"
              "Partitions (negative)".split(","),
    "q": "Run,Date,Instrument,Plate,Group,Name,Well,Total,Dye,Target,Conc. cp/uL,SD,CV%,95%CI,Positives".split(","),
    "flex": "INSTRUMENT TYPE,SERIAL NUMBER,SOFTWARE VERSION,PLATE NAME,PLATE START,WELL LOCATION,SAMPLE ID,"
            "R25: RP1 MEDIAN,R25: RP1 COUNT".split(","),
    "view": "NAME,SAMPLE ID,TAGS,PROTOCOL,INSTRUMENT,STATUS,TOTAL (cells/ml),LIVE (cells/ml),DEAD (cells/ml)".split(","),
    "matrix": "Well Name,Live Count,Live Cells/mL,Live Mean Size,Viability,Dead Count,Dead Cells/mL,Dead Mean Size,"
              "Total Count,Total Cells/mL".split(","),
}
_TAPE = f"""<?xml version="1.0" encoding="utf-8"?>
<File><FileInformation><RunEndDate>{START.isoformat()}-08:00</RunEndDate></FileInformation>
<ScreenTapes><ScreenTape><Environment><InstrumentSerialNumber>{UNIT}</InstrumentSerialNumber></Environment></ScreenTape></ScreenTapes>
<Assay><Units><ConcentrationUnit>ng/ul</ConcentrationUnit></Units></Assay>
<Samples><Sample><Comment>private-sample</Comment><Concentration>12.5</Concentration></Sample>
<Sample><Concentration></Concentration></Sample></Samples></File>""".encode()
_ROWS = "\n".join("\t".join(["ABCDEFGH"[r], *(str(100 * r + c) for c in range(12))]) for r in range(8))
_DROP = _csv(_HEADS["drop"], [US, "private-sample", "250.0", "1.85", "2.1", "5.0", "2.7", "50"])
_CELLS = _csv(_HEADS["matrix"], ["P1-1", "900", "1.8E+06", "9.5", "90.00%", "100", "2.0E+05", "5.0", "1000", "2.0E+06"])

# id: (good file, text to replace, inconsistent replacement, expected values)
FILES = {
    "thermo-fisher-scientific-qubit-4-fluorometer": (
        _csv(_HEADS["qubit"], ["r", "dsDNA", "private-sample", US, "50", "ng/mL", "10", "ng/µL", "1", "200", "40"],
             ["r", "dsDNA", "private-sample", US, "<0.5", "ng/mL", "Out of range", "ng/µL", "1", "200", "40"]),
        b",50,ng/mL", b",80,ng/mL", [10.0, None]),
    "thermo-fisher-scientific-nanodrop-one": (_DROP, b"250.0", b"300.0", [250.0]),
    "thermo-fisher-scientific-nanodrop-onec": (_DROP, b"250.0", b"300.0", [250.0]),
    "qiagen-qiacuity": (
        b"sep=,\n" + _csv(_HEADS["acuity"], ["A1", "private-sample", "t", "42.5", "25000", "1000", "24000"]),
        b"24000", b"24001", [42.5]),
    "thermo-fisher-scientific-quantstudio-absolute-q": (
        _csv(_HEADS["q"], ["r", START.strftime("%m/%d/%Y"), UNIT, "p", "g", "", "Average", "20000", "FAM", "t", "5", "", "", "", "90"],
             ["r", START.strftime("%m/%d/%Y"), UNIT, "p", "g", "private-sample", "A1", "20000", "FAM", "t", "5.5", "", "", "", "90"]),
        b",,90\n", b",,90000\n", [5.5]),
    "meso-scale-diagnostics-meso-quickplex-sq-120": (
        b"Plate_1,,,,\n" + _csv(["Sample", "Assay", "Well", "Spot", "Signal"], ["private-sample", "a", "A01", "1", "3513"]),
        b"3513", b"high", [3513.0]),
    "meso-scale-diagnostics-meso-quickplex-sq-120mm": (
        ("FileName : private-sample.txt\nWells Per Row :\t12\nWells Per Col :\t8\nSpots Per Well:\t1\nRead Time:\t"
         + START.strftime("%m/%d/%Y\t%H:%M:%S") + " PST\nSerial # :\t" + UNIT + "\nModel    :\tTEST\n\n"
         "==========Data==========\n\t" + "\t".join(str(i + 1) for i in range(12)) + "\n" + _ROWS + "\n").encode(),
        b"H\t", b"J\t", [float(100 * r + c) for r in range(8) for c in range(12)]),
    "luminex-xmap-intelliflex": (
        _csv(_HEADS["flex"], ["INTELLIFLEX", UNIT, "v", "p", START.strftime("%m/%d/%Y %H:%M"), "A1", "private-sample", "130.5", "60"]),
        b"INTELLIFLEX,", b"FLEXMAP 3D,", [130.5]),
    "beckman-coulter-vi-cell-xr": (
        ("Vi-CELL XR 2.06\n\nSample ID : private-sample\nRunDate : " + START.strftime("%d %b %Y  %I:%M:%S %p")
         + "\nUnit S/N : " + UNIT + "\nResults:\nTotal cells : 1000\nViable cells : 950\nNonviable cells : 50\n"
         "Viability (%) : 95.0\nTotal cells / ml (x 10^6) : 1.25\nTotal viable cells / ml (x 10^6) : 1.19\n").encode(),
        b"Nonviable cells : 50", b"Nonviable cells : 70", [1.25]),
    "chemometec-nucleocounter-nc-200": (
        ("Count; ;\nImage;private-sample;\nViability (%);90.0;\nLive (cells/ml);9.0E5;\nDead (cells/ml);1.0E5;\n"
         "Total (cells/ml);1.0E6;\nInstrument type;NucleoView NC-200\nInstrument s/n;s/n " + UNIT
         + "\nDate time;" + START.strftime("%Y%m%d %H%M%S") + "\n").encode(),
        b"Live (cells/ml);9.0E5", b"Live (cells/ml);5.0E5", [1e6]),
    "chemometec-nucleocounter-nc-202": (
        _csv(_HEADS["view"], ["private-sample", "1", "", "p", "S/N: " + UNIT, "OK", "300 000", "200 000", "100 000"],
             ["private-sample", "2", "", "p", "S/N: " + UNIT, "Failed", "", "", ""]),
        b"200 000", b"120 000", [300000.0, None]),
    "agilent-4150-tapestation": (_TAPE, b"</Samples>", b"", [12.5, None]),
    "agilent-4200-tapestation": (_TAPE, b"</Samples>", b"", [12.5, None]),
    "revvity-cellaca-mx": (_CELLS, b",1000,", b",1100,", [2e6]),
    "revvity-cellometer-k2": (_CELLS, b",1000,", b",1100,", [2e6]),
}


def options(key):
    layout = MODELS[key]
    result = {"host_confirmed_hall_id": key}
    if layout.identified:
        result["expected_instrument"] = UNIT
    if layout.timed:
        result.update(earliest=START, latest=START + timedelta(minutes=5))
    return result


def accept_and_reject(check, key, read):
    """One matching file and one internally inconsistent file, through the caller's bound reader."""
    data, old, new, values = FILES[key]
    report = read(data, **options(key))
    check.assertEqual((report["hall_id"], report["values"]), (key, values))
    check.assertIs(report["hardware_verified"], False)
    check.assertNotIn("private-sample", json.dumps(report))
    check.assertEqual(data.count(old) > 0, True, key)
    with check.assertRaises(ProtocolError, msg=key):
        read(data.replace(old, new), **options(key))


class TableReads(unittest.TestCase):
    def read(self, key, data=None, **changes):
        return read_result(FILES[key][0] if data is None else data, hall_id=key, **dict(options(key), **changes))

    def test_every_layout_accepts_a_consistent_file_and_rejects_a_contradiction(self):
        self.assertEqual(set(FILES), set(MODELS))
        for key in MODELS:
            with self.subTest(key=key):
                accept_and_reject(self, key, lambda data, **kw: read_result(data, hall_id=key, **kw))

    def test_instrument_and_run_window(self):
        for key, layout in MODELS.items():
            with self.subTest(key=key):
                if layout.identified:
                    with self.assertRaises(ProtocolError):
                        self.read(key, expected_instrument="OTHER-7")
                    with self.assertRaises(ValueError):
                        self.read(key, expected_instrument=None)
                else:
                    with self.assertRaises(ValueError):
                        self.read(key, expected_instrument=UNIT)
                if layout.timed:
                    later = START + timedelta(days=2)
                    with self.assertRaises(ProtocolError):
                        self.read(key, earliest=later, latest=later + timedelta(minutes=5))
                    with self.assertRaises(ValueError):
                        self.read(key, latest=None)
                else:
                    with self.assertRaises(ValueError):
                        self.read(key, earliest=START, latest=START)

    def test_day_month_order_must_be_settled_by_the_window(self):
        key = "thermo-fisher-scientific-nanodrop-one"
        self.assertEqual(self.read(key)["first_local"], START.isoformat())
        with self.assertRaises(ProtocolError):
            self.read(key, earliest=datetime(2026, 1, 1), latest=datetime(2026, 12, 31))

    def test_damaged_files_never_yield_a_plausible_value(self):
        plate, qubit = "meso-scale-diagnostics-meso-quickplex-sq-120mm", "thermo-fisher-scientific-qubit-4-fluorometer"
        vicell, view = "beckman-coulter-vi-cell-xr", "chemometec-nucleocounter-nc-202"
        mu = "\u00b5".encode()
        cases = [(plate, lambda d: d + d), (plate, lambda d: d[:-2]), (plate, lambda d: d.replace(b"Row :\t12", b"Row :\t20000000")),
                 (vicell, lambda d: d[:d.index(b"1.25") + 2]), (vicell, lambda d: d + d),
                 (vicell, lambda d: d.replace(b": 1.25", b": 2.25")),
                 ("chemometec-nucleocounter-nc-200", lambda d: d + d),
                 (view, lambda d: d.replace(b"00 000", b"00.000")), (view, lambda d: d.replace(b"300 000,200 000,100 000", b"1 900,0,0")),
                 ("qiagen-qiacuity", lambda d: d.replace(b"copies/" + mu, b"copies/m")),
                 (qubit, lambda d: d.replace(b",10,ng/" + mu, b",10,ng/m")), (qubit, lambda d: d.replace(b",10,ng", b',"10,5",ng')),
                 (qubit, lambda d: d.replace(b",50,ng/mL", b",50,furlongs")),
                 ("agilent-4150-tapestation", lambda d: d.replace(b'"utf-8"', b'"unknown-9"').replace(b"<?xml", b"<?xml", 1))]
        for key, damage in cases:
            data = damage(FILES[key][0])
            with self.subTest(key=key, tail=data[-30:]):
                self.assertNotEqual(data, FILES[key][0])
                with self.assertRaises(ProtocolError):
                    self.read(key, data)

    def test_unreadable_files(self):
        for key in MODELS:
            data = FILES[key][0]
            for bad in (b"", b"\x00\x01", b"unrelated,columns\n1,2\n", "text", data[:40]):
                with self.subTest(key=key, bad=bad[:20]), self.assertRaises(ProtocolError):
                    self.read(key, bad)
        with self.assertRaises(ProtocolError):
            self.read("agilent-4150-tapestation", b'<!DOCTYPE x [<!ENTITY a "b">]>' + _TAPE.split(b"?>", 1)[1])
