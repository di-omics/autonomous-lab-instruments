"""Select an exact hall entry, resolve its software and read an offline observation."""

import csv
import hashlib
import importlib
import json
from collections import Counter
from pathlib import Path

from drivers.readbacks import DEVICE_KINDS, binding_for, export_for, inventory_for, supported_ids

from .env import FleetEnv, REGISTRY, ROOT
from .observations import ObservationBackend, template
from .specs import SpecUnavailable, spec_index


def local_callable(entry):
    """Resolve the registered driver class or parser without constructing a device."""
    name = entry["local_adapter"]
    if not name:
        return None
    if name.isidentifier() and not name.startswith("_"):
        return importlib.import_module("drivers." + name).Backend
    if name.startswith("expansion."):
        module, _, member = name.rpartition(".")
        if module.endswith(".Backend"):
            cls = importlib.import_module(module[:-8]).Backend
            if not callable(getattr(cls, member, None)):
                raise ValueError(f"missing readback method {name}")
            return cls
        return getattr(importlib.import_module(module), member)
    raise ValueError(f"unsupported local adapter name {name!r}")


class BackendRegistry:
    """Resolve by hall ID. Only an explicit request opens an observation backend."""

    def __init__(self, *, include_specs=False, catalog=None):
        from .run import interface_catalog

        self.entries = interface_catalog() if catalog is None else catalog
        extra = set(supported_ids()) - self.entries.keys()
        if extra:
            raise ValueError(f"unrecognized readback IDs: {sorted(extra)}")
        self.specs = spec_index(self.entries) if include_specs else {}

    def entry(self, key):
        if key not in self.entries:
            raise ValueError(f"unknown instrument ID {key!r}")
        entry = self.entries[key]
        inventory = REGISTRY[key][0]
        if any(entry[name] != inventory[name] for name in ("id", "manufacturer", "model")):
            raise ValueError(f"fleet identity mismatch for {key}")
        return entry

    def observation(self, key, plan_bytes, *, pin):
        return ObservationBackend(self.entry(key), plan_bytes, pin=pin)

    def adapter(self, key):
        """Look up a callable. This lookup alone cannot authenticate a physical unit."""
        operation = local_callable(self.entry(key))
        if operation is not None:
            return operation
        return self.readback(key).operation

    def readback(self, key, *, inventory=False):
        """Select an explicit readback contract. Never fall back after an error."""
        if type(inventory) is not bool:
            raise ValueError("inventory must be a boolean")
        select = inventory_for if inventory else binding_for
        binding = select(self.entry(key)["id"])
        if binding is None:
            raise LookupError(f"no additional readback for {key}")
        return binding

    def export(self, key):
        """A separate registered file or result reader. No device call and no automatic fallback."""
        binding = export_for(self.entry(key)["id"])
        if binding is None:
            raise LookupError(f"no registered data binding for {key}")
        return binding

    def scheduler(self, key, *, platform="cellario"):
        """Select one scheduler explicitly. Never fall back to another report or a device."""
        if platform == "cellario":
            from drivers.readbacks.cellario import MODELS
        elif platform == "momentum":
            from drivers.readbacks.momentum import MODELS
        else:
            raise ValueError("unknown scheduler")
        mapping = MODELS.get(self.entry(key)["id"])
        if mapping is None:
            raise LookupError(f"no scheduler mapping for {key}")
        return mapping

    def session(self, key, *, seed=0, case="nominal"):
        """Create a held, simulation-only backend. Call refresh() before use."""
        from .session import TwinSession
        return TwinSession(self.entry(key), seed=seed, case=case)

    def reference(self, key):
        """Return a separate offline reference environment with its own modeled task."""
        return FleetEnv(self.entry(key)["id"])

    def describe(self, key):
        entry = self.entry(key)
        local = [r for r in entry["routes"] if r["origin"] in ("local_adapter", "local_driver")]
        adapter = entry["local_adapter"]
        if len(local) != int(bool(adapter)):
            raise ValueError(f"missing or ambiguous local evidence for {key}")
        if adapter:
            expected = f"drivers/{adapter}.py" if adapter.isidentifier() else adapter
            if local[0]["name"] != expected or not callable(local_callable(entry)):
                raise ValueError(f"unresolved local adapter for {key}")
        binding = binding_for(key)
        supplemental = binding.describe() if binding else None
        inventory = inventory_for(key)
        if inventory and (inventory.kind != "sdk_readback" or not callable(inventory.operation)
                          or not (ROOT / inventory.describe()["notes"]).is_file()):
            raise ValueError(f"incomplete inventory check for {key}")
        if binding and (not callable(binding.operation) or not (ROOT / supplemental["notes"]).is_file()):
            raise ValueError(f"incomplete additional readback for {key}")
        role = local[0]["role"] if local else None
        if (role in ("local_readback", "local_device_adapter")
                or (binding and binding.kind in DEVICE_KINDS)):
            coverage = "device_facing"
        elif local or binding:
            coverage = "data_only"
        else:
            coverage = "observation_only"
        profile = REGISTRY[key][1]
        result = {
            "hall_id": key, "manufacturer": entry["manufacturer"], "model": entry["model"],
            "interface_status": entry["interface_status"],
            "device_interface_unresolved": entry["exact_external_contract_unresolved"],
            "local_adapter": adapter or None,
            "local_scope": local[0]["scope"] if local else None,
            "local_role": role, "additional_readback": supplemental,
            "inventory_readback": inventory.describe() if inventory else None,
            "coverage": coverage,
            "local_source": local[0]["url"] if local else None,
            "observation_backend": "fleet.observations.ObservationBackend.read",
            "observation_sources": ["external_observer", "synthetic"],
            "reference_operation": profile["operation"],
            "reference_assumption": profile["assumption"],
            "interface_source": entry["plan"]["starting_url"],
            "next_evidence": entry["plan"]["prerequisite"],
            "proposed_reference_artifact": entry["plan"]["reference_artifact"],
        }
        # Preserve the historical interface census while linking the implemented query.
        if binding and binding.source:
            result.update(interface_source=binding.source, next_evidence=binding.next_evidence)
        if adapter.isidentifier() and (ROOT / "notes" / (adapter + ".md")).is_file():
            result["adapter_notes"] = f"notes/{adapter}.md"
        if entry["interface_status"] != "no_native_interface":
            result["observation_sources"].append("host_export")
        if key in self.specs:
            result["synthetic_spec"] = self.specs[key]
        return result

    def check(self):
        roles = Counter()
        coverage = Counter()
        supplemental = Counter()
        unresolved = fixture = overlap = 0
        for key in self.entries:
            item = self.describe(key)
            coverage[item["coverage"]] += 1
            if item["additional_readback"]:
                supplemental[item["additional_readback"]["kind"]] += 1
            if item["coverage"] != "observation_only":
                overlap += int(key in self.specs)
            if item["local_adapter"]:
                roles[item["local_role"]] += 1
            unresolved += int(item["device_interface_unresolved"])
            fixture += int(item["interface_status"] == "no_native_interface")
            if self.reference(key).instrument_id != key:
                raise ValueError(f"missing reference for {key}")
            plan = template(self.entry(key))
            plan.update(unit_id="test-unit", configuration="contract check", run_id="test-run",
                        step_id="check", source="synthetic", operation="check_identity",
                        start="2026-01-01T00:00:00Z", end="2026-01-01T00:01:00Z",
                        value_type="text", unit="identifier")
            data = json.dumps(plan).encode()
            backend = self.observation(key, data, pin=hashlib.sha256(data).hexdigest())
            if backend.capture_template()["hall_id"] != key:
                raise ValueError(f"misbound observation backend for {key}")
        stats = {
            "entries": len(self.entries), "observation_backends": len(self.entries),
            "specific_adapter_entries": len(self.entries) - coverage["observation_only"],
            "coverage": dict(coverage), "local_roles": dict(roles),
            "additional_readbacks": dict(supplemental),
            "inventory_readbacks": sum(inventory_for(k) is not None for k in self.entries),
            "alternate_inventory_routes": sum(inventory_for(k) is not None and inventory_for(k) is not binding_for(k)
                                               for k in self.entries),
            "overlapping_adapter_ids": sum(roles.values()) + sum(supplemental.values())
                                       - len(self.entries) + coverage["observation_only"],
            "standalone_interface_unresolved": unresolved, "external_fixture_only": fixture,
            "hardware_runs": 0, "benchmark_episodes": 0,
        }
        if self.specs:
            stats.update(synthetic_specs=len(self.specs), specs_with_local_adapter=overlap,
                         spec_revision=next(iter(self.specs.values()))["revision"],
                         synthetic_commands=sum(len(s["commands"]) for s in self.specs.values()))
        return stats


def run_backend(args):
    try:
        registry = BackendRegistry(include_specs=getattr(args, "specs", False))
        command = args.backend_command
        if command == "check":
            result = registry.check()
        elif command == "list":
            for key in registry.entries:
                print(json.dumps(registry.describe(key), allow_nan=False))
            return 0
        elif command == "show":
            result = registry.describe(args.id)
        elif command == "template":
            result = template(registry.entry(args.id))
        else:
            data = args.plan.read_bytes()
            if command == "prepare":
                digest = hashlib.sha256(data).hexdigest()
                backend = registry.observation(args.id, data, pin=digest)
                result = {"plan_sha256": digest, "capture_template": backend.capture_template()}
            else:
                backend = registry.observation(args.id, data, pin=args.pin)
                result = backend.read(args.capture, raw=args.raw)
        print(json.dumps(result, indent=2, allow_nan=False))
        return 0
    except (ValueError, OSError, csv.Error, SpecUnavailable, AttributeError, ImportError) as exc:
        raise SystemExit(f"backend error: {exc}") from None


def add_cli(commands):
    parser = commands.add_parser("backend", help="look up adapters and read offline observations")
    actions = parser.add_subparsers(dest="backend_command", required=True)
    for name, help_text in (
        ("list", "write one JSON description per instrument"),
        ("check", "validate bindings without running a benchmark"),
        ("show", "show one instrument's backends and evidence"),
        ("template", "draft the observation plan for an exact ID"),
        ("prepare", "validate a filled plan and print its digest and capture template"),
        ("read", "read one capture using a previously recorded plan digest"),
    ):
        action = actions.add_parser(name, help=help_text)
        action.set_defaults(func=run_backend)
        if name in ("list", "check", "show"):
            action.add_argument("--specs", action="store_true", help="cross-check the pinned local synthetic specs")
        if name not in ("list", "check"):
            action.add_argument("id")
        if name in ("prepare", "read"):
            action.add_argument("plan", type=Path)
        if name == "read":
            action.add_argument("capture", type=Path)
            action.add_argument("--pin", required=True, help="SHA-256 returned by prepare")
            action.add_argument("--raw", type=Path, help="original artifact for host observations")
