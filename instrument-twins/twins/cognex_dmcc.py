"""Wire-level twin of a Cognex DataMan reader speaking DMCC. SYNTHETIC. Hardware validation: pending.

Formats follow the DMCC reference (see drivers/cognex_dmcc.py). Every number is in
params/cognex_dmcc.json with its source; timings and placeholder texts are assumed.

State: response mode (silent by default), device name, Data Matrix on or off, whether a code
is in view and what it says, and a read cycle in progress after TRIGGER ON.
World events: show_code {"data": str, "symbology": "datamatrix" | "other"} and remove_code {}.

From the reference: in silent mode "Command responses are sent in space delimited ASCII text
without a header or footer" (DMCC overview and Programming Guide, Command Syntax), so silent data
is sent bare, with no CR LF; a client cannot frame it by terminator.

Assumed behaviour (not in the reference):
  - a reply uses the mode in force when its command arrived (so SET COM.DMCC-RESPONSE 1 sent in
    silent mode gets no reply);
  - a frame with no "||...>" header is ignored in both modes;
  - a checksum-on header ("||1>") always gets status 103: the twin does not compute checksums.
    Known deviation: the reference says "The response uses the same checksum format as the
    command sent to the reader", but the twin answers "||[103]" (or "||0:<id>[103]") with no
    checksum, because the checksum byte rule is not settled;
  - GET TRIGGER answers 1 during a read cycle (the page defines only "0: Off");
  - GET or SET of a parameter it does not model, a SET of a read-only parameter, or a bad
    argument gets 102; an unknown action gets 101;
  - TRIGGER ON while a read cycle is in progress gets 104;
  - the outcome of a read cycle is fixed when TRIGGER ON arrives (a code shown later is missed);
  - with Data Matrix off, a Data Matrix code in view gives the no-read response;
  - TRIGGER OFF is acknowledged and changes nothing else.
"""

import base64
import json
import os
import re

from core import WireTwin

FOOTER = b"\r\n"
_PARAMS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "params", "cognex_dmcc.json")


def load_params():
    with open(_PARAMS_PATH) as f:
        raw = json.load(f)
    return {k: v["value"] for k, v in raw.items() if not k.startswith("_")}


P = load_params()

_HEADER = re.compile(rb"^\|\|(?:(\d+)(?::(\d+))?)?>(.*)$", re.DOTALL)
_UNESCAPE = {"\\": "\\", '"': '"', "|": "|", "t": "\t", "r": "\r", "n": "\n"}


def tokenize(body):
    """Split a command body on spaces outside quotes. Returns [(text, quoted)] or None if bad."""
    tokens = []
    i = 0
    n = len(body)
    while i < n:
        if body[i] == " ":
            i += 1
            continue
        if body[i] == '"':
            i += 1
            out = []
            closed = False
            while i < n:
                ch = body[i]
                if ch == "\\" and i + 1 < n and body[i + 1] in _UNESCAPE:
                    out.append(_UNESCAPE[body[i + 1]])
                    i += 2
                elif ch == '"':
                    closed = True
                    i += 1
                    break
                else:
                    out.append(ch)
                    i += 1
            if not closed:
                return None
            tokens.append(("".join(out), True))
        else:
            j = i
            while j < n and body[j] != " ":
                j += 1
            tokens.append((body[i:j], False))
            i = j
    return tokens


class DataManTwin(WireTwin):
    READ_ONLY = ("DEVICE.TYPE", "DEVICE.FIRMWARE-VER", "TRIGGER")

    def reset(self, scenario, seed):
        WireTwin.reset(self, scenario, seed)
        s = self.scenario
        self.mode = int(s.get("response_mode", P["default_response_mode"]))
        self.device_type = str(s.get("device_type", P["device_type"]))
        self.firmware = str(s.get("firmware_version", P["firmware_version"]))
        self.name = str(s.get("device_name", P["device_name"]))
        self.datamatrix = bool(s.get("datamatrix_enabled", P["datamatrix_enabled"]))
        self.code_in_view = bool(s.get("code_in_view", False))
        self.code_data = str(s.get("code_data", ""))
        self.code_symbology = str(s.get("code_symbology", "datamatrix"))
        self.busy_until = -1.0
        self.triggers = 0
        self.good_reads = 0
        self.no_reads = 0
        self.rejected = 0
        self.last_result = None

    # ---- world
    def world(self, event):
        name = event.get("world")
        args = event.get("args") or {}
        if name == "show_code":
            data = str(args.get("data", ""))
            sym = str(args.get("symbology", "datamatrix"))
            if sym not in ("datamatrix", "other"):
                raise ValueError("symbology is datamatrix or other")
            self.code_in_view = True
            self.code_data = data
            self.code_symbology = sym
            return {"code_in_view": True}
        if name == "remove_code":
            self.code_in_view = False
            self.code_data = ""
            return {"code_in_view": False}
        return WireTwin.world(self, event)

    # ---- wire
    def _reply(self, mode, command_id, status, data=b""):
        if mode == 0:
            # silent: "without a header or footer" (reference); nothing for SET or invalid commands
            if status == 0 and data:
                return data
            return None
        head = b"||"
        if command_id is not None:
            head += b"0:%d" % command_id
        return head + b"[%d]" % status + data + FOOTER

    def feed(self, data):
        out = []
        d = P["reply_delay_s"]
        for frame in self.frames(data, FOOTER):
            m = _HEADER.match(frame)
            if not m:
                continue  # assumed: no header, no reply
            mode = self.mode
            checksum = int(m.group(1)) if m.group(1) is not None else 0
            cid = int(m.group(2)) if m.group(2) is not None else None
            if checksum != 0:
                r = self._reply(mode, cid, 103)
                if r:
                    out.append((d, r))
                continue
            for delay, status, payload in self._handle(m.group(3)):
                if status == 1:
                    # reader-initiated read-string: base64 in extended mode; in silent mode the
                    # bare data with no header or footer (reference, silent response format)
                    line = (b"||[1]" + base64.b64encode(payload) + FOOTER) if mode == 1 else payload
                    if line:
                        out.append((delay, line))
                else:
                    r = self._reply(mode, cid, status, payload)
                    if r:
                        out.append((delay, r))
        return out

    def _get_value(self, param):
        if param == "DEVICE.TYPE":
            return self.device_type
        if param == "DEVICE.NAME":
            return self.name
        if param == "DEVICE.FIRMWARE-VER":
            return self.firmware
        if param == "COM.DMCC-RESPONSE":
            return "%d" % self.mode
        if param == "SYMBOL.DATAMATRIX":
            return "ON" if self.datamatrix else "OFF"
        if param == "TRIGGER":
            return "1" if self.t < self.busy_until else "0"
        return None

    def _handle(self, body_bytes):
        d = P["reply_delay_s"]
        try:
            body = body_bytes.decode("ascii")
        except UnicodeDecodeError:
            return [(d, 101, b"")]
        tokens = tokenize(body)
        if not tokens:
            return [(d, 101, b"")]
        action = tokens[0][0].upper()
        rest = tokens[1:]
        if action == "GET":
            if len(rest) != 1 or rest[0][1]:
                return [(d, 102, b"")]
            value = self._get_value(rest[0][0].upper())
            if value is None:
                return [(d, 102, b"")]
            return [(d, 0, value.encode("latin-1"))]
        if action == "SET":
            if len(rest) != 2 or rest[0][1]:
                return [(d, 102, b"")]
            return [(d, self._set(rest[0][0].upper(), rest[1]), b"")]
        if action == "TRIGGER":
            if len(rest) != 1 or rest[0][1] or rest[0][0].upper() not in ("ON", "OFF"):
                return [(d, 102, b"")]
            if rest[0][0].upper() == "OFF":
                return [(d, 0, b"")]
            return self._trigger_on()
        return [(d, 101, b"")]

    def _set(self, param, arg):
        text, quoted = arg
        if param in self.READ_ONLY:
            return 102
        if param == "COM.DMCC-RESPONSE":
            if quoted or text not in ("0", "1"):
                return 102
            self.mode = int(text)
            return 0
        if param == "SYMBOL.DATAMATRIX":
            if quoted or text.upper() not in ("ON", "OFF"):
                return 102
            self.datamatrix = text.upper() == "ON"
            return 0
        if param == "DEVICE.NAME":
            if not quoted or len(text) > int(P["device_name_max_chars"]):
                return 102
            self.name = text
            return 0
        return 102

    def _trigger_on(self):
        d = P["reply_delay_s"]
        if self.t < self.busy_until:
            self.rejected += 1
            return [(d, 104, b"")]
        self.triggers += 1
        readable = self.code_in_view and (self.datamatrix or self.code_symbology != "datamatrix")
        if readable:
            wait = float(P["decode_s"])
            result = self.code_data
            self.good_reads += 1
        else:
            wait = float(P["noread_timeout_s"])
            result = str(P["noread_string"])
            self.no_reads += 1
        self.busy_until = self.t + wait
        self.last_result = result
        return [(d, 0, b""), (wait, 1, result.encode("latin-1"))]

    def hidden(self):
        return {
            "response_mode": self.mode,
            "device_name": self.name,
            "datamatrix_enabled": self.datamatrix,
            "code_in_view": self.code_in_view,
            "code_data": self.code_data,
            "code_symbology": self.code_symbology,
            "reading": self.t < self.busy_until,
            "triggers": self.triggers,
            "good_reads": self.good_reads,
            "no_reads": self.no_reads,
            "rejected_triggers": self.rejected,
            "last_result": self.last_result,
        }


TWIN = DataManTwin
