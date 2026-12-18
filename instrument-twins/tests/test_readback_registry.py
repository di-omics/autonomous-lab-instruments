import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from drivers.readbacks import binding_for, supported_ids, gen5_connector, empower_status, cds_session

ROOT = Path(__file__).resolve().parents[1]


class Bindings(unittest.IsolatedAsyncioTestCase):
    def test_registry_and_catalog(self):
        data = json.loads((ROOT / "fleet/interfaces/catalog.json").read_text())["instruments"]
        self.assertIsNone(binding_for("missing"))
        self.assertIsNone(binding_for("opentrons-magnetic-block-gen1"))
        self.assertEqual(Counter(binding_for(k).kind for k in supported_ids()),
                         {"sdk_readback": 230, "serial_readback": 43, "tcp_readback": 11,
                          "export_identity": 90, "captured_result": 4})
        # Preserve the original access census. A hosted Gen5 connector is
        # separate from a published standalone device interface.
        gen5_access = {
            "agilent-cytation-c10": "licensed_integration",
            "agilent-biotek-cytation-7": "licensed_integration",
            "agilent-biotek-epoch": "device_route_listed",
            "agilent-biotek-synergy-htx": "licensed_integration",
            "agilent-biotek-synergy-lx": "interface_unverified",
            "agilent-biotek-synergy-neo2": "licensed_integration",
            "agilent-lionheart-fx": "vendor_software_only",
        }
        self.assertEqual(set(gen5_access), set(gen5_connector.MODELS))
        for key in gen5_access:
            self.assertIs(binding_for(key).source_function, gen5_connector.read_identity)
            self.assertEqual(binding_for(key).kind, "sdk_readback")
        for key in supported_ids():
            with self.subTest(key=key):
                binding = binding_for(key)
                self.assertIn(key, data)
                if binding.kind in ("sdk_readback", "serial_readback", "tcp_readback"):
                    # The host must confirm the scanner variant and the balance model separately.
                    expected = ("model_match_required" if key in ("inheco-teleshake-95", "micronic-rd235",
                                                                  "agilent-biostack-4",
                                                                  "ziath-datapaq-express-dp5-express",
                                                                  "sartorius-cubis-ii-mca6202s")
                                else "device_route_listed")
                    if key in ("mettler-toledo-quantos", "promega-glomax-discover", "liconic-licotel-lpx", "zeiss-lattice-lightsheet-7",
                                "bio-rad-s1000"):
                        expected = "interface_unverified"
                    if key in ("agilent-bravo-vacuum-filtration-station", "analytik-jena-cybio-felix", "hamilton-clean-air-protection-cap-fan-hood",
                               "bio-rad-cfx-opus-384", "bio-rad-cfx384-touch"):
                        expected = "vendor_software_only"
                    if key in cds_session.ROUTES:
                        expected = ("interface_unverified" if key in (
                            "agilent-1260-infinity-ii-preparative-lc-msd-system",
                            "agilent-8890-gc-with-5977c-msd") else "vendor_software_only")
                    if key in empower_status.MODELS:
                        if key in ("agilent-7100-ce", "shimadzu-lc-2070", "shimadzu-lc-2070c-3d"):
                            expected = "interface_unverified"
                        elif key not in ("agilent-1260-infinity-ii-lc", "thermo-fisher-scientific-vanquish-horizon-uhplc"):
                            expected = "vendor_software_only"
                    if key in ("thermo-fisher-scientific-cytomat-10-c-series", "knauer-azura-as-6-1l"):
                        expected = "interface_unverified"
                    if key in ("thermo-fisher-scientific-cytomat-24-c-series", "agilent-microplate-centrifuge", "biotage-selekt", "hamilton-microlab-vantage-2-0", "cytiva-akta-avant", "cytiva-akta-go",
                               "cytiva-akta-pure", "sartorius-ambr-15-cell-culture"):
                        expected = "vendor_software_only"
                    # The MPA100 manual was found after the frozen interface census.
                    if key in ("stanford-research-systems-mpa100-optimelt", "sigma-laborzentrifugen-4-5krl",
                               "kuhner-mps-z-automated"):
                        expected = "contract_unpublished"
                    if key == "beckman-coulter-vi-cell-blu":
                        expected = "licensed_integration"
                    if key in ("heidolph-hei-vap-ultimate-control", "labconco-freezone-benchtop-freeze-dryer"):
                        expected = "vendor_software_only"
                    if key == "mettler-toledo-sevenexcellence-s470":
                        expected = "device_readback"
                    if key == "qiagen-qiacuity":
                        expected = "result_file_only"
                    self.assertEqual(data[key]["interface_status"], gen5_access.get(key, expected))
                self.assertTrue(callable(binding.operation))
                description = binding.describe()
                self.assertTrue((ROOT / description["notes"]).is_file())
                self.assertTrue(json.dumps(description))

    def test_metadata_routes_keep_their_own_evidence(self):
        from drivers.readbacks import component_firmware, device_metadata, reader_session, session_identity, tempo_identity
        from drivers.readbacks import controller_identity, empower_status, host_monitor, sdk_inventory, station_identity
        from drivers.readbacks import masterflex_status
        from drivers.readbacks import biometra_identity
        from drivers.readbacks import biostack_status
        from drivers.readbacks import opc_status
        from drivers.readbacks import masterflex_contacts
        from drivers.readbacks import knauer_status
        from drivers.readbacks import sila_service
        from drivers.readbacks import cds_session
        from drivers.readbacks import bmg_remote
        from drivers.readbacks import sila_identity
        from drivers.readbacks import cfx_status
        from drivers.readbacks import trobot_monitor
        from drivers.readbacks import selekt_monitor
        from drivers.readbacks import lpx_monitor, archive_identity, autosuite_files, metadata_records, xl20_export
        from drivers.readbacks import centrifuge_version
        from drivers.readbacks import vicell_identity
        from drivers.readbacks import qiacuity_status
        from drivers.readbacks import zen_focus
        from drivers.readbacks import octet_version
        from drivers.readbacks import cytomat_diagnostics
        from drivers.readbacks import serial_panels
        from drivers.readbacks import quantos_panel
        from drivers.readbacks import rd235_monitor
        from drivers.readbacks import meter_descriptor
        from drivers.readbacks import bravo_monitor
        from drivers.readbacks import simpliamp_metadata
        from drivers.readbacks import freezone_monitor
        from fleet.backends import BackendRegistry
        registry = BackendRegistry()
        for module in (controller_identity, empower_status, host_monitor, sdk_inventory, station_identity,
                       masterflex_status,
                       biometra_identity,
                       biostack_status,
                       opc_status,
                       masterflex_contacts,
                       knauer_status,
                       sila_service,
                       cds_session,
                       bmg_remote,
                       sila_identity,
                       cfx_status,
                       trobot_monitor,
                       selekt_monitor,
                       lpx_monitor, archive_identity, autosuite_files, metadata_records, xl20_export,
                       centrifuge_version,
                       vicell_identity,
                       qiacuity_status,
                       zen_focus,
                       octet_version,
                       cytomat_diagnostics,
                       serial_panels,
                       quantos_panel,
                       rd235_monitor,
                       meter_descriptor,
                       bravo_monitor,
                       simpliamp_metadata,
                       freezone_monitor,
                       component_firmware, device_metadata, reader_session, session_identity, tempo_identity):
            for key, route in module.ROUTES.items():
                with self.subTest(key=key):
                    binding = registry.readback(key)
                    desc = registry.describe(key)
                    archive = module in (archive_identity, autosuite_files, metadata_records, xl20_export)
                    self.assertEqual(desc["coverage"], "data_only" if archive else "device_facing")
                    if archive:
                        self.assertEqual(binding.kind, "captured_result" if module in (autosuite_files, xl20_export)
                                         else "export_identity")
                    self.assertIs(binding.source_function, route.operation)
                    self.assertEqual(desc["interface_source"], route.source)
                    self.assertEqual(desc["next_evidence"], route.next_evidence)
                    self.assertTrue(route.source.startswith("https://"))
                    self.assertIn(route.source, (ROOT / binding.describe()["notes"]).read_text())

    def test_inventory_selection_is_explicit(self):
        from fleet.backends import BackendRegistry
        registry = BackendRegistry()
        stats = registry.check()
        self.assertEqual((stats["inventory_readbacks"], stats["alternate_inventory_routes"]), (68, 49))
        cube = "qinstruments-bioshake-3000"
        self.assertEqual(registry.readback(cube).kind, "serial_readback")
        self.assertEqual(registry.readback(cube, inventory=True).kind, "sdk_readback")
        self.assertIs(registry.adapter(cube), registry.readback(cube).operation)
        self.assertIs(registry.readback("highres-biosolutions-microspin"),
                      registry.readback("highres-biosolutions-microspin", inventory=True))
        with self.assertRaises(LookupError):
            registry.readback("opentrons-flex", inventory=True)
        with self.assertRaises(ValueError):
            registry.readback(cube, inventory="no")

    async def test_selector_does_not_allow_rebinding(self):
        robot = type("Flex", (), {"__module__": "pylabrobot.opentrons.flex.flex"})()
        robot.get_health = AsyncMock(return_value=SimpleNamespace(
            model="OT-3 Standard", serial_number="A001", software_version="10.1.0"))
        b = binding_for("opentrons-flex")
        args = dict(expected_serial="A001", host_confirmed_hall_id="opentrons-flex")
        with self.assertRaises(TypeError):
            await b.operation(robot, hall_id="opentrons-ot-2", **args)
        robot.get_health.assert_not_awaited()
        resp = await b.operation(robot, **args)
        self.assertEqual(resp["hall_id"], "opentrons-flex")
        self.assertTrue(b.describe()["async"])
        with self.assertRaises(TypeError):
            binding_for("zeiss-lightsheet-7").operation(b"x", hall_id="zeiss-lattice-lightsheet-7")
