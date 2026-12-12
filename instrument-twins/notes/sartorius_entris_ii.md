# Sartorius Entris II

The hall ID is `sartorius-entris-ii`. The local backend requests one weight
from the balance over its documented SBI serial route and preserves the reading
in grams. It recognizes the 16-byte displayed-weight frame and the 22-byte
identified net-weight frame. The vendor's 123.56 g example tests framing.
The twin exercises signed net weights, overload, absent or wrong units, a late
response and a silent device. [Vendor SBI technical note](https://www.sartorius.hr/media/dypfvdsn/entris-ii-technical-note-en-sartorius.pdf#page=2)

```sh
python3 -I -B run.py test test_sartorius_entris_ii
python3 -I -B run.py demo sartorius_entris_ii --family identified_net
python3 -I -B run.py demo sartorius_entris_ii --family overload
python3 -I -B run.py baseline --env sartorius_entris_ii --n 32
```

The scripted reference reported 64 valid readings and correctly held on 160
faults across 224 ordinary synthetic episodes. The two controls resolved none.
Physical and held-out results remain pending.

## Host check

Use an Entris II in weighing mode with an authorized operator. Confirm the exact
model, firmware, serial cable pinout and port settings against the balance menus.
Set SBI to on-demand output after stability (`IND.AFTR` on the Essential Line),
with grams and either plain weight or identified net weight. A gram frame has no
separate stability flag. The configured output mode is therefore part of the
benchmark setup. The pinned PyLabRobot driver lists serial settings that differ
from the factory configuration. Match the instrument's configured settings.
[Essential Line operating instructions](https://assets.fishersci.com/TFS-Assets/ANZ/manuals/sartorius-entris-II-essential-line-operating-instructions.pdf#page=23) · [Pinned PyLabRobot implementation](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/sartorius/entris.py#L39)

Use a dedicated, synchronized port. The existing
`expansion.circulators.driver.VirtualComTransport` wraps an open pySerial port
with a finite write timeout and rejects data already waiting before the request.
Reestablish synchronization after any failed exchange and verify no late reply
remains before a fresh query. The host handles set-up and tare separately.

For the first physical evidence, record comparable serial readings, the
displayed weight, and the known mass of a check weight suitable for the specific
balance. Retain the exact raw reply, timestamp, firmware, output settings, and
the reference weight's uncertainty. Compare against a tolerance agreed for the
exact installed model and reference before the run. A serial read matching the
display verifies the interface. A separate result against the check weight
addresses the measurement.
