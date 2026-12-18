# Compare one prediction with an independent record

[Default field by model](../fleet/interfaces/comparison_fields.tsv) · [Offline CLI](../tools/compare_readbacks.py) · [Full comparison tests](../tests/test_comparison_fields.py)

Ask one narrow question about the same unit before and after a visit. For example,
did the reported application and API revisions agree with the prediction? Select
the exact model and the field first. An export-only entry, a shared class and a
scheduler status cannot stand in for a missing device readback.

From `instrument-twins`, inspect the public field definition without opening a device.

~~~sh
python3 -B -I tools/compare_readbacks.py field hamilton-microlab-star
python3 -B -I tools/compare_readbacks.py field sartorius-octet-rh96
python3 -B -I tools/check_comparison_fields.py
~~~

Use the [observation templates](../fleet/interfaces/README.md#import-a-single-observation)
with `value_type=text` and the exact `unit` and `operation` from the selected row.
Prepare identical plans except for `source`, first `synthetic`, then `external_observer`.
Keep configuration, actual unit, run, step and time window fixed. Select the
appropriate configuration even when different units share a software service.
Do not use the same source as both predictor and observer.

| Encoding | Text in the capture's `value` field |
|---|---|
| `revision` or `revision_integer` | Exact token or canonical integer. Text versions preserve leading zeros. |
| `revisions` | A JSON object encoded as text. Include every named component. Key order has no effect. |
| `match` | Predict `true`. Record `true` or `false` from an independent comparison. Never record a serial number here. |
| `flag` | `true` or `false`, including offline or fault states. |
| `label` or `integer` | Exact text or an integer code. Agreement does not interpret a code as success. |
| `number` | Finite decimal in the stated unit. No rounding, unit conversion or tolerance. |
| `six_numbers`, `codes` or `wavelengths` | One ordered JSON array encoded as text, preserving all entries. |

For example, a synthetic STAR build uses
`{"version":"7.6S","reported_date":"2021-11-05"}`.
A three-part `versions` report requires `unit`, `touchscreen` and `light_curtain`.
For a field with a plus sign use the two exact field names on either side,
as in `{"software_version":"13.0.0.1","api_version":"1.0"}`.
These illustrative values do not describe supported installations.
The `projection` column locates the selected value within a normalized test receipt.
For `serial_match` it may identify a private field that must be compared locally first.
Only the boolean leaves that comparison.

An exact match answers only the named question. It does not validate an entire
report, identity, timing, freshness, measurement quality or a physical outcome.
A fault may itself match a prediction. Preserve mismatches and inconclusive cases.
Store **no confidential records** in this repository.

## Original single-field plans

These eight comparisons retain their pin format. The Tempo additionally supports
a combined version and API comparison using the default field in the index.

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
