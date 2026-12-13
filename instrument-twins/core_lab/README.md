# Can an average hide a bad channel?

[127 profiles](models.tsv) · [Replay receipt](receipt.json) · [Implementation](__init__.py) · [Tests](../tests/test_core_lab.py)

Two readings can be wrong in opposite directions while their average is right. The reference suite tests whether a reader can detect those errors and reject a stale, incomplete or misidentified report.

**14,224 synthetic decisions** ran across 127 profiles, 14 cases and eight seeds. The per-channel rule matched all expected decisions. Checking the average alone incorrectly accepted 2,032 of 10,160 cases that should have been held. All results come from deterministic software fixtures. There were no hardware runs, model calls or live connections.

## Replay the synthetic checks

Run from the repository root with Python 3.9 or newer. No installs or credentials are needed.

```sh
cd instrument-twins
python3 -B -I tools/check_core_lab.py
python3 -B -I tools/check_core_lab.py --profile spt-labtech-firefly --case opposite_errors --seed 0
```

The first command recomputes all simulated decisions, the SHA-256 digest of every trial in order, the source digests and the recorded recovery totals. It fails if the receipt differs. The second prints one report and both verdicts. Other example IDs include `opentrons-flex`, `tecan-infinite-200-pro`, `tecan-duo` and `tecan-fluent-780-dreamprep-ngs`.

| Input condition | Cases | Per-channel rule | Mean rule |
| --- | ---: | --- | --- |
| Reference, reordered, exactly at the limit or delayed | 4,064 | Accept | Accept |
| One channel just outside the limit | 1,016 | Hold | Incorrectly accept |
| Two offsetting channel errors | 1,016 | Hold | Incorrectly accept |
| Signal shift, duplicate, missing, wrong units, wrong model, stale trial, changed reference or timeout | 8,128 | Hold | Hold |

Both rules first require a complete and correctly identified report. Both allow one extra poll for late feedback. The tests use deliberately chosen faults. The frequency of false accepts here cannot estimate error rates on real instruments.

## Scope

The simulator uses 19 shared signal patterns in arbitrary integer ticks. Each profile and seed sets a distinct reproducible test input. The profile names provide context for testing software that consumes measurements. The patterns do not predict instrument dynamics, implement vendor commands, or specify physical tolerances. These cases have their own denominator, separate from the [775-entry fleet](../fleet/README.md).

The model table includes related configurations and families. Its links are product or family references, not evidence of an installed interface. Of 127 profiles, 19 have a matching Hall label, 12 have candidate matches with a variant, family or unspecified model, and 96 lack a matched Hall ID. These matches were made against the earlier 669-entry Hall. [Later entries](../expansion/core_lab/README.md) cover most of the rest. A match does not establish hardware compatibility. The [driver register](../fleet/results/adapter_coverage.tsv) remains the source for device access.

## One passive file reader

The [Secura reader](secura.py) accepts a single pre-captured 22-byte SBI record with the N identifier, explicit sign, fixed-width decimal grams and CRLF. It requires external confirmation of the Secura family. Its tests cover malformed, status, truncated, wrong-unit and incorrect-family inputs. This is a narrow subset of the [Sartorius manual, sections 10.3.2 and 10.3.3](https://www.sartorius.com/download/1216254/manual-secura-quintix-practum-wse6004-e181008-pdf-21625--data.pdf#page=88). The record cannot establish serial number, time, stability or accuracy. Cubis II is outside scope. No device connection is implemented.

## Separate recovery review

[Recorded results for 19 additional specification environments](recovery.tsv) cover 58 families with five seeds each. The original 118-environment audit remains frozen. The 19 environments and the 19 signal patterns above are different sets.

| Software control | Original decisions correct | Reviewed decisions correct |
| --- | ---: | ---: |
| Scripted reference | 290/290 | 290/290 |
| Blind replay | 125/290 | 85/290 |
| Always hold | 0/290 | 0/290 |

Blind replay previously earned credit on 40 of 50 delayed fault cases. The reviewed judge gave it zero on those cases. The scripted total includes 105 correct holds. These holds represent correct stops. They do not count as completed operations.

Scoring has known limitations for actions outside these scripts, including faults cleared before a refusal and alternative action orderings. Do not use these totals to rank agents.

The public check aggregates the recorded case counts and verifies the table digest. Re-executing that separate recovery simulation requires the original development snapshots. The public package includes the full runnable channel benchmark and the recovery results table. It excludes private facility records and development history.
