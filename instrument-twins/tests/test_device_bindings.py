"""Two synthetic cases per supplemental device binding, through the public selector."""

from concurrent.futures import ThreadPoolExecutor
import inspect
import unittest
from unittest.mock import Mock

from core import ProtocolError
from drivers.readbacks import DEVICE_KINDS, gen5_identity, inventory_for, supported_ids
from fleet.backends import BackendRegistry

from tests import test_controller_identity, test_empower_status, test_host_monitor, test_sdk_inventory, test_station_identity
from tests import test_component_firmware, test_device_metadata
from tests import test_masterflex_status
from tests import test_biometra_identity
from tests import test_biostack_status
from tests import test_opc_status
from tests import test_masterflex_contacts
from tests import test_knauer_status
from tests import test_sila_service
from tests import test_cds_session
from tests import test_bmg_remote
from tests import test_sila_identity
from tests import test_cfx_status
from tests import test_trobot_monitor
from tests import test_selekt_monitor
from tests import test_lpx_monitor
from tests import test_centrifuge_version
from tests import test_vicell_identity
from tests import test_qiacuity_status
from tests import test_zen_focus
from tests import test_octet_version
from tests import test_cytomat_diagnostics
from tests import test_serial_panels
from tests import test_quantos_panel
from tests import test_rd235_monitor
from tests import test_meter_descriptor
from tests import test_bravo_monitor
from tests import test_simpliamp_metadata
from tests import test_freezone_monitor
from tests import test_reader_session, test_session_identity, test_tempo_identity
from tests import test_buchi_status, test_harvard_identity, test_luxendo_status, test_session_status
from tests import test_robot_status as robots, test_optics_status as optics
from tests import test_hig_link as hig, test_rail_identity as rail
from tests import test_bmg_status as bmg, test_camera_identity as camera
from tests import test_gen5_connector as connector, test_gen5_identity as gen5, test_highres_identity as stores
from tests import test_inheco_status as inheco, test_palmsens_identity as palm
from tests import test_plr_status as plr, test_preciseflex_identity as brooks
from tests import test_serial_identity as line, test_softmax_status as softmax
from tests import test_ufactory_identity as arm, test_vantastar_status as vanta
from tests import test_ot2_modules as modules, test_ziath_identity as ziath
from tests import test_bench_sessions as bench, test_sbi_weight as balances, test_shaker_serial as shakers


def fixtures(executor, fault):
    """Supply a fresh handle per ID. Only the simulated reply changes in the fault case."""
    yield hig.HALL_ID, *hig.fixture(hig.HALL_ID, fault=fault)
    for module in (test_controller_identity, test_empower_status, test_host_monitor, test_sdk_inventory, test_station_identity,
                   test_masterflex_status,
                   test_biometra_identity,
                   test_biostack_status,
                   test_opc_status,
                   test_masterflex_contacts,
                   test_knauer_status,
                   test_sila_service,
                   test_cds_session,
                   test_bmg_remote,
                   test_sila_identity,
                   test_cfx_status,
                   test_trobot_monitor,
                   test_selekt_monitor,
                   test_lpx_monitor,
                   test_centrifuge_version,
                   test_vicell_identity,
                   test_qiacuity_status,
                   test_zen_focus,
                   test_octet_version,
                   test_cytomat_diagnostics,
                   test_serial_panels,
                   test_quantos_panel,
                   test_rd235_monitor,
                   test_meter_descriptor,
                   test_bravo_monitor,
                   test_simpliamp_metadata,
                   test_freezone_monitor,
                   test_reader_session, test_session_identity, test_tempo_identity,
                   test_component_firmware, test_device_metadata, robots, optics, rail, modules,
                   ziath, bench, balances, shakers,
                   test_buchi_status, test_luxendo_status, test_harvard_identity, test_session_status):
        for key in module.MODELS:
            yield key, *module.fixture(key, fault=fault)
    for key in plr.MODELS:
        handle, method, args = plr.fixture(key)
        if fault:
            method.return_value = None
        yield key, handle, args
    for key in inheco.MODELS:
        handle, method, args = inheco.fixture(executor, key)
        if fault:
            method.return_value = None
        yield key, handle, args
    for key in stores.STORES:
        handle, args = stores.fixture(key)
        if fault:
            handle.request_version.return_value.serial_number = "other-unit"
        yield key, handle, args
    for key in arm.FIXTURES:
        handle, args = arm.simulated(key)
        if fault:
            handle.get_robot_sn.return_value = (1, args["expected_serial"])
        yield key, handle, args
    for key in palm.MODELS:
        handle, args = palm.fixture(key)
        if fault:
            handle.get_instrument_serial.return_value = "other-unit"
        yield key, handle, args
    for key in brooks.MODELS:
        handle, _, args = brooks.fixture(key, b"1 failure\r\n" if fault else brooks.D5)
        yield key, handle, args
    for key, token in softmax.MODELS.items():
        handle = softmax.SimClient()
        if fault:
            handle.reply = lambda h=handle: h.CommandCompleted.emit(h, QueueID=7, StringResult="INVALID")
        yield key, handle, dict(host_confirmed_hall_id=key, reader_token=token, timeout_s=1)
    handle = bmg.simulated_handle()
    if fault:
        handle.GetInfoV.return_value = "INVALID"
    yield bmg.ID, handle, dict(host_confirmed_hall_id=bmg.ID, control_name="SPECTROstar Nano",
                               expected_interface_id=bmg.GUID)
    handle = vanta.fixture(simulation=True)
    if fault:
        handle.request_status.return_value.busy = "False"
    yield vanta.HALL_ID, handle, dict(host_confirmed_hall_id=vanta.HALL_ID, simulation=True)
    for key, (article, minimum) in line.Q_MODELS.items():
        _, handle = line.channel(key, b"12345\r\n" if fault else b"0000012345\r\n")
        yield key, handle, dict(article_number=article, firmware="%d.%d" % minimum, expected_serial="0000012345")
    yield line.KEYENCE, line.channel(line.KEYENCE, b"ERR\r" if fault else b"MOTOROFF\r")[1], {}
    port = Mock(spec_set=["read_until"])
    port.read_until.return_value = b"WRONG\r" if fault else b"TEST123\r"
    yield line.LINE_SCANNER, line.Session(port, host_confirmed_hall_id=line.LINE_SCANNER), dict(
        expected_label="TEST123", terminator=b"\r")
    for key, path in gen5_identity._READER_TYPES.items():
        handle = gen5.fake_reader(*path.rsplit(".", 1))
        if fault:
            handle.request_serial_number.return_value = "1234"
        yield key, handle, dict(expected_serial=gen5.SERIAL)
    for key in connector.gen5_connector.MODELS:
        yield key, connector.fake(key, fault=fault), dict(host_confirmed_hall_id=key,
                                                          expected_serial=connector.LABEL)
    app = Mock(spec_set=["GetReaderStatus"])
    app.GetReaderStatus.return_value = None if fault else 0
    yield gen5.EPOCH2, app, dict(host_confirmed_hall_id=gen5.EPOCH2)
    handle = camera.basler()
    if fault:
        handle.DeviceSerialNumber.Value = "123456"
    yield "basler-ace-2", handle, dict(expected_model=camera.SKU, expected_serial=camera.SERIAL)
    handle = camera.intel()
    if fault:
        handle.supports.return_value = False
    yield "intel-realsense-d435i", handle, dict(camera_info=camera.INFO, expected_serial=camera.SERIAL)


async def invoke(binding, key, handle, args):
    if args.pop("hall_id", key) != key:
        raise AssertionError("fixture and selector disagree")
    result = binding.operation(handle, **args)
    if inspect.isawaitable(result):
        result = await result
    return result


def paired_ids(registry):
    """Inventory-only IDs are exercised in verify_inventory. Other defaults use these fixtures."""
    return {key for key in supported_ids() if registry.readback(key).kind in DEVICE_KINDS
            and registry.readback(key) is not inventory_for(key)}


class DeviceBindings(unittest.IsolatedAsyncioTestCase):
    async def test_every_supplemental_device_binding(self):
        registry = BackendRegistry()
        expected = paired_ids(registry)
        self.assertEqual(len(expected), 265)
        with ThreadPoolExecutor(max_workers=1) as executor:
            for fault in (False, True):
                seen = set()
                for key, handle, args in fixtures(executor, fault):
                    with self.subTest(hall_id=key, fault=fault):
                        self.assertNotIn(key, seen)
                        self.assertEqual(registry.describe(key)["coverage"], "device_facing")
                        binding = registry.readback(key)
                        if fault:
                            with self.assertRaises(ProtocolError):
                                await invoke(binding, key, handle, args)
                        else:
                            receipt = await invoke(binding, key, handle, args)
                            self.assertEqual(receipt["hall_id"], key)
                            self.assertIs(receipt.get("hardware_verified", False), False)
                        seen.add(key)
                self.assertEqual(seen, expected)
