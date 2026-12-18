"""Synthetic, software-only inputs. None of these versions or statuses is a vendor default."""

from types import SimpleNamespace as NS
import unittest
from unittest.mock import Mock

from core import ProtocolError, TransportTimeout
from drivers.readbacks import cds_session as cds


MODELS = tuple(cds.ROUTES)
_LC = "agilent-infinitylab-lc-msd-iq"
_GC = "thermo-fisher-scientific-trace-1610"
_VERSION = "3.0.201.1"
_URI = "example://host.invalid/system-001"
_OPEN = "Agilent.OpenLAB.Acquisition.AutomationInstrument"
_CORE = "Agilent.OpenLAB.Acquisition.AutomationCore"
_CHR = "Thermo.Chromeleon.Sdk"
_IFACE = _CHR + ".Interfaces.Instruments."


def _clr_type(a, name, version):
    token = "f1413f165c7768f2" if a == _CHR else "968ccb09b2a5fe74"
    ident = NS(Name=a, Version=NS(ToString=Mock(return_value=version)),
               GetPublicKeyToken=Mock(return_value=bytes.fromhex(token)))
    return NS(FullName=name, Assembly=NS(GetName=lambda: ident))


def _uri(value):
    return NS(GetType=lambda: NS(FullName="System.Uri"), IsAbsoluteUri=True, AbsoluteUri=value,
              OriginalString=value, UserInfo="", Fragment="", Query="", IsFile=False)


def fixture(key, fault=False, *, version=_VERSION):
    args = dict(host_confirmed_hall_id=key, exclusive_mapping=True, assembly_version=version)
    if key in cds.OPENLAB:
        args.update(expected_state="ExampleState")
        c = _clr_type(_OPEN, _OPEN + ".InstrumentController", version)
        t = _clr_type(_CORE, _CORE + ".InstrumentState", version)
        t.IsEnum = True
        state = NS(GetType=lambda: t, ToString=Mock(return_value="Changed" if fault else "ExampleState"))
        task = NS(Wait=Mock(return_value=True), IsCanceled=False, IsFaulted=False, Result=NS(InstrumentState=state))
        return NS(GetType=lambda: c, GetInstrumentStateInfoAsync=Mock(return_value=task)), args

    def implements(name):
        t = _clr_type(_CHR, _IFACE + name, version)
        return lambda: NS(GetInterface=lambda expected: t if expected == t.FullName else None)

    args.update(instrument_uri=_uri(_URI), expected_uri=_URI)
    device = NS(GetType=implements("IInstrument"), ApplicationUri=_uri(_URI + ("-other" if fault else "")))
    return NS(GetType=implements("IInstrumentAccess"), TryFindInstrument=Mock(return_value=(True, device))), args


def _read(key, handle, args):
    return cds.ROUTES[key].operation(handle, hall_id=key, **args)


class SystemReadbacks(unittest.TestCase):
    def test_bound_once_and_no_control_actions(self):
        for k in MODELS:
            h, args = fixture(k)
            result = _read(k, h, args)
            if k in cds.OPENLAB:
                h.GetInstrumentStateInfoAsync.assert_called_once_with()
                h.GetInstrumentStateInfoAsync.return_value.Wait.assert_called_once_with(1500)
                self.assertTrue(result["state_match"])
            else:
                h.TryFindInstrument.assert_called_once_with(args["instrument_uri"])
                self.assertTrue(result["directory_match"])
            self.assertFalse(result["hardware_verified"])
            self.assertNotIn("ExampleState", str(result))
            self.assertNotIn(_URI, str(result))
            self.assertNotIn("ready", result)
            self.assertEqual(result["sdk_version"], _VERSION)

    def test_scope_and_revision_gate(self):
        for key in MODELS:
            h, args = fixture(key)
            for change in (dict(exclusive_mapping=1), dict(host_confirmed_hall_id="missing"),
                           dict(assembly_version="0.0.0.0"), dict(assembly_version="3.0.201.2"),
                           dict(assembly_version="3.0.201.01"), dict(assembly_version="3.1.2.70000")):
                with self.assertRaises(ValueError):
                    _read(key, h, dict(args, **change))
            if key in cds.OPENLAB:
                h.GetInstrumentStateInfoAsync.assert_not_called()
            else:
                h.TryFindInstrument.assert_not_called()

    def test_state_presence_type_and_assembly(self):
        for name, value in (("FullName", "Other"), ("IsEnum", 1), ("Assembly", None)):
            h, args = fixture(_LC)
            state = h.GetInstrumentStateInfoAsync.return_value.Result.InstrumentState
            setattr(state.GetType(), name, value)
            with self.assertRaises(ProtocolError):
                _read(_LC, h, args)
        for name in ("IsCanceled", "IsFaulted"):
            h, args = fixture(_LC)
            task = h.GetInstrumentStateInfoAsync.return_value
            setattr(task, name, True)
            with self.assertRaises(ProtocolError):
                _read(_LC, h, args)
        h, args = fixture(_LC)
        h.GetType().Assembly.GetName().GetPublicKeyToken.return_value = bytes(8)
        with self.assertRaises(ValueError):
            _read(_LC, h, args)
        h.GetInstrumentStateInfoAsync.assert_not_called()

    def test_unknown_state_or_no_result(self):
        h, args = fixture(_LC)
        for value in ("1", "", "Unknown", "n/a", 1):
            with self.assertRaises(ValueError):
                _read(_LC, h, dict(args, expected_state=value))
        task = h.GetInstrumentStateInfoAsync.return_value
        task.Wait.return_value = False
        with self.assertRaises(TransportTimeout):
            _read(_LC, h, args)
        h.GetInstrumentStateInfoAsync.assert_called_once_with()
        task.Result.InstrumentState.ToString.assert_not_called()

    def test_mistaken_accessories_are_excluded(self):
        for key in ("ctc-analytics-pal-rtc", "shimadzu-hs-20-nx"):
            h, args = fixture(_LC)
            with self.assertRaises(ValueError):
                cds.compare_openlab(h, hall_id=key, **dict(args, host_confirmed_hall_id=key))
            h.GetInstrumentStateInfoAsync.assert_not_called()

    def test_untrusted_or_mismatched_uri(self):
        h, args = fixture(_GC)
        for value in ("other", "example://h/", "example://u:p@h/x", "example://h/x?q",
                      "example://h/x#data", "example://h/%2e/a", "example://h/%zz", "file://h/a"):
            with self.assertRaises(ValueError):
                _read(_GC, h, dict(args, expected_uri=value, instrument_uri=_uri(value)))
        with self.assertRaises(ValueError):
            _read(_GC, h, dict(args, expected_uri=_URI + "-other"))
        h.TryFindInstrument.assert_not_called()
        for result in (False, (False, None), (1, None), (True, object()), (True, None, None)):
            h.TryFindInstrument.return_value = result
            with self.assertRaises(ProtocolError):
                _read(_GC, h, args)

    def test_error_message_redacted_and_no_retries(self):
        for key in (_LC, _GC):
            h, args = fixture(key)
            operation = h.GetInstrumentStateInfoAsync if key == _LC else h.TryFindInstrument
            operation.side_effect = RuntimeError("private host information")
            with self.assertRaises(ProtocolError) as raised:
                _read(key, h, args)
            self.assertNotIn("private", str(raised.exception))
            self.assertEqual(operation.call_count, 1)
