"""Shared core of instrument-twins. See core/README.md and DESIGN.md.

SYNTHETIC. Hardware validation: pending.
"""

from .clock import VirtualClock
from .custody import (
    ACTS,
    DETAIL_LABELS,
    GENESIS_TAG,
    READ_ACTS,
    TOL_SLACK,
    CustodyPlan,
    Ledger,
    ValueRule,
    canonical,
    check_report,
    label_of,
    readout_id,
    readout_sample,
    shown_digest,
    verify_chain,
)
from .env import (
    CUSTODY_OBS_KEYS,
    FINAL_HOW,
    OBS_KEYS,
    OUTCOMES,
    REWARD,
    SEEN_KINDS,
    STEP_COST,
    InstrumentEnv,
    to_jsonable,
)
from .errors import (
    CommandRejected,
    DeviceError,
    DriverError,
    ProtocolError,
    TransportTimeout,
    error_to_dict,
)
from .gates import STATES as GATE_STATES
from .gates import GateBook, GateSpec
from .heldout import JUDGE_HOOKS, Heldout, HeldoutError
from .heldout import load as load_heldout
from .pipe import AgentGone, play
from .policy import AlwaysHold, FixedSequence, Policy
from .scenario import SPLITS, Scenario, make_scenario, seed_for
from .score import (
    baseline,
    format_table,
    hidden_leaks,
    play_episode,
    run,
    summarize,
    wilson,
    write_json,
    write_markdown,
)
from .serve import TwinServer, serve_twin
from .transport import LoopbackTransport, MethodLoopback, SocketTransport, Transport
from .twin import MethodTwin, Twin, WireTwin

__all__ = [
    "AgentGone", "AlwaysHold", "CommandRejected", "DeviceError", "DriverError", "FINAL_HOW", "FixedSequence",
    "ACTS", "CUSTODY_OBS_KEYS", "CustodyPlan", "READ_ACTS", "TOL_SLACK", "DETAIL_LABELS", "GATE_STATES", "GENESIS_TAG", "GateBook",
    "GateSpec", "Ledger", "ValueRule", "canonical", "check_report", "label_of", "readout_id",
    "readout_sample", "shown_digest", "verify_chain",
    "Heldout", "HeldoutError", "InstrumentEnv", "JUDGE_HOOKS", "LoopbackTransport", "MethodLoopback",
    "MethodTwin", "OBS_KEYS", "OUTCOMES", "Policy", "ProtocolError", "REWARD", "SEEN_KINDS", "SPLITS", "STEP_COST",
    "Scenario", "SocketTransport", "Transport", "TransportTimeout", "Twin", "TwinServer",
    "VirtualClock", "WireTwin", "baseline", "error_to_dict", "format_table", "hidden_leaks",
    "load_heldout", "make_scenario", "play", "play_episode", "run", "seed_for", "serve_twin",
    "summarize", "to_jsonable", "wilson", "write_json", "write_markdown",
]
