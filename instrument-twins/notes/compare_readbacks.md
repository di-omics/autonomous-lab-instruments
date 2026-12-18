# Compare one prediction with an independent record

[Offline CLI](../tools/compare_readbacks.py) · [Tests](../tests/test_compare_readbacks.py)

Use the [observation templates](../fleet/interfaces/README.md#import-a-single-observation). Set `value_type=text`, `unit=category` and one `operation` from the table. Make two identical plans except for `source`, first `synthetic`, then `external_observer`. Include the exact variant in `configuration` and keep unit, run, step and timing fixed.

| Entry | Operation | Expected text |
|---|---|---|
| Bravo Agile | `master_firmware` | Dotted version |
| Multidrop Combi | `firmware` | Cached dotted version |
| MultiFlo, MultiFlo FX, CERTUS FLEX | `serial_match` | `true` for an independently checked match. Record `false` for disagreement. Omit serials. |
| Infinite M1000 Pro | `status` | `standby` or `busy` |
| PowerWave X | `model` | `PowerWaveX` |
| PTC Tempo 384 | `device_version` | Three numeric parts, e.g. `1.2.0` |

Save the pin separately **before** collecting the independent record. It detects changes to either plan or the predicted capture. It cannot prove when the files were created. The observer capture requires an original artifact and its SHA-256, with an observation timestamp later than the prediction inside the same window.

```sh
python3 -B -I tools/compare_readbacks.py pin "$ID" sim.json before.json observer.json
python3 -B -I tools/compare_readbacks.py compare "$ID" sim.json before.json observer.json after.json --pin "$PIN" --raw original.bin
```

Exit 0 indicates exact text agreement, 1 a mismatch, 2 an inconclusive comparison or invalid input. The tool prints no observation values, unit IDs or raw evidence. A matching hash alone cannot establish content, independence or hardware performance. Keep records and summaries private.

## Try it offline

From `instrument-twins`, run this disposable example. Both sides are fictional, including the mock observer. No driver or device runs. Changing the second `standby` to `busy` produces a mismatch.

```sh
python3 -B -I - <<'PY'
from pathlib import Path
import hashlib, json, subprocess, sys, tempfile
sys.path.insert(0, str(Path.cwd()))
from fleet.backends import BackendRegistry
from fleet.observations import template

key = "tecan-infinite-m1000-pro"
registry = BackendRegistry()
plan = template(registry.entry(key))
plan.update(unit_id="mock-unit", run_id="mock-run", step_id="mock-step",
            configuration="mock-reader", operation="status", unit="category", value_type="text",
            start="2026-01-05T09:00:00Z", end="2026-01-05T09:05:00Z")

def draft(path, source):
    data = json.dumps(dict(plan, source=source)).encode()
    path.write_bytes(data)
    return registry.observation(key, data, pin=hashlib.sha256(data).hexdigest()).capture_template()

with tempfile.TemporaryDirectory() as temp:
    folder = Path(temp)
    sim, before, observer, after, raw = (folder / n for n in
        ("sim.json", "before.json", "observer.json", "after.json", "mock.txt"))
    a, b = draft(sim, "synthetic"), draft(observer, "external_observer")
    a.update(status="observed", value="standby", observed_at="2026-01-05T09:01:00Z")
    before.write_text(json.dumps(a))
    cli = [sys.executable, "-B", "-I", "tools/compare_readbacks.py"]
    inputs = [key, sim, before, observer]
    pin = subprocess.check_output(cli + ["pin", *inputs], text=True).strip()
    b.update(status="observed", value="standby", observed_at="2026-01-05T09:02:00Z")
    raw.write_text("Mock observer recorded " + b["value"])
    b["raw_sha256"] = hashlib.sha256(raw.read_bytes()).hexdigest()
    after.write_text(json.dumps(b))
    result = subprocess.run(cli + ["compare", *inputs, after, "--raw", raw, "--pin", pin])
    sys.exit(result.returncode)
PY
```
