"""Offline checks for the interface evidence, TSV projections and gap plans."""

import csv
import json
import unittest
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def read_tsv(path):
    with path.open(encoding="utf-8", newline="") as data:
        return list(csv.DictReader(data, delimiter="\t"))


class InterfaceRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
        cls.entries = cls.catalog["instruments"]
        cls.routes = read_tsv(HERE / "driver_register.tsv")
        cls.plans = read_tsv(HERE / "driver_roadmap.tsv")

    def test_census_matches_coverage_and_roadmap(self):
        coverage = read_tsv(ROOT / "expansion/results/coverage.tsv")
        self.assertEqual(set(self.entries), {row["id"] for row in coverage})
        self.assertEqual(Counter(row["id"] for row in self.plans), Counter(self.entries.keys()))
        self.assertEqual(self.catalog["instrument_count"], len(self.entries))
        rollup = Counter(e["interface_status"] for e in self.entries.values())
        self.assertEqual(rollup, self.catalog["interface_status_counts"])
        for row in self.plans:
            entry = self.entries[row["id"]]
            for field, value in entry["plan"].items():
                self.assertEqual(row[field], value)
            self.assertIn(entry["model"], row["prerequisite"])
            self.assertTrue(row["starting_url"])
            self.assertTrue(row["first_adapter"])
            self.assertTrue(row["reference_artifact"])
            self.assertTrue(row["bench_acceptance"])
            self.assertTrue(row["gaps"])
            self.assertEqual(row["standalone_device_api_unresolved"], str(entry["exact_external_contract_unresolved"]))

    def test_source_indexes_and_all_driver_occurrences(self):
        expected_tsv = []
        n_sources = n_hall_refs = n_plr = 0
        source_ids = []
        for key, entry in self.entries.items():
            self.assertEqual(set(entry["source_rows"]), set(entry["source_records"]))
            source_ids.extend(entry["source_rows"])
            n_sources += sum(len(d["sources"]) for d in entry["source_records"].values())
            indices = {}
            for route in entry["routes"]:
                self.assertTrue(route["name"])
                self.assertTrue(route["access"])
                self.assertTrue(route["license"])
                self.assertIn(urlsplit(route["url"]).scheme, {"http", "https"})
                expected_tsv.append((key, route["role"], route["name"], route["url"],
                                     route.get("source_row", ""), str(route.get("source_index", ""))))
                if route["role"] == "hall_reference":
                    indices.setdefault(route["source_row"], []).append(route["source_index"])
                    n_hall_refs += 1
                if route["role"] == "plr_api":
                    self.assertTrue(route["code_paths"])
                    n_plr += 1
            for values in indices.values():
                self.assertEqual(values, list(range(len(values))))
        self.assertEqual([(r["id"], r["role"], r["name"], r["url"], r["source_row"], r["source_index"])
                          for r in self.routes], expected_tsv)
        self.assertEqual(len(set(source_ids)), len(source_ids))
        self.assertEqual(len(source_ids), self.catalog["indexed_hall_rows"])
        self.assertEqual(n_hall_refs, self.catalog["hall_driver_occurrences"])
        self.assertEqual((len(self.entries), len(source_ids), n_hall_refs, n_plr, n_sources),
                         (669, 706, 1217, 212, 3504))

    def test_narrow_interfaces_keep_their_scope(self):
        scopes = {
            "metrohm-899-coulometer": "device_readback",
            "mettler-toledo-sevenexcellence-s470": "device_readback",
            "element-biosciences-aviti": "monitoring_api",
            "beckman-coulter-au480": "host_exchange",
            "cytiva-biacore-8s-plus": "results_api",
            "thermo-fisher-scientific-applied-biosystems-quantstudio-7-pro": "result_file_only",
            "agilent-novocyte-quanteon": "result_file_only",
            "opentrons-magnetic-block-gen1": "no_native_interface",
            "mimetas-organoteer": "vendor_software_only",
            "revvity-envision-nexus": "model_match_required",
            "ta-instruments-discovery-dsc-25": "model_match_required",
            "nanotemper-technologies-prometheus-panta": "contract_unpublished",
        }
        for key, expected in scopes.items():
            with self.subTest(key=key):
                self.assertEqual(self.entries[key]["interface_status"], expected)

    def test_contradictions_and_versions_are_preserved(self):
        lux = self.entries["thermo-fisher-scientific-varioskan-lux"]
        self.assertEqual(lux["hall_backend"], "vendor_software_only")
        self.assertEqual(lux["interface_status"], "licensed_integration")
        links = [r["url"] for r in lux["routes"]
                 if r["role"] == "scheduler_driver" and r["origin"] == "supplemental_review"]
        self.assertEqual(len(set(links)), 2)
        echo = self.entries["beckman-coulter-life-sciences-echo-655"]
        self.assertEqual(echo["hall_backend"], "open_driver")
        self.assertTrue(echo["hall_open_driver_rows"])
        self.assertEqual(echo["dossier_model_match"], "sibling_only")
        self.assertEqual(echo["interface_status"], "licensed_integration")
        cytation = self.entries["agilent-cytation-5"]
        self.assertEqual(cytation["interface_status"], "device_route_listed")
        self.assertIn("scheduler_driver", {r["role"] for r in cytation["routes"]})


if __name__ == "__main__":
    unittest.main()
