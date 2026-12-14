# Can one bad record block a batch?

[Interactive page](index.html) · [Machine-readable scores](scores.json) · [Source](review.js)

The task is to reconcile a run log and a quality record with an expected ticket. Can several lookups share a request without changing which records pass? The experiment covers a fixed set of **775 catalog entries**. Everything here runs on synthetic records. There are no hardware calls, AI agent scores, or claims about device performance.

## Try it

Download or clone the repository at this revision, then open `workflow-review/index.html` directly in a browser. The review works offline. Choose a batch size of 16 and select **Split and recheck**. Then go to **Results** and inspect a false accept. Toggle the comparison to see which review was separated from its ticket. The simulated failures are deliberately assigned across the entire catalog. They are unrelated to the reliability of any instrument or vendor.

The interactive page and the command-line runner use the same code. With Node.js 20 or newer, run the following commands from the repository root. No packages or network access are needed.

```sh
node workflow-review/test.cjs
node workflow-review/verify.cjs
```

The first command checks independent expected decisions on a small catalog, malformed replies, duplicates across boundaries and single-ticket isolation. The second joins the [catalog](../twins/twins.json) to the [synthetic trace table](../instrument-twins/bench_worlds/results/world_records.tsv) by ID and checks the class, inventory size and distinct trace fingerprints. It recomputes every comparison and checks both generated files byte for byte. To reproduce the underlying trace table, run `python3 -B -I instrument-twins/tools/check_world_records.py`. The benchmark itself compares recorded fingerprints, without independently hashing raw files.

## Grouped review

Each entry receives 16 test cases, for 12,400 decisions per method. Four fixtures should pass and twelve should be held. The 16 scenarios are mixed across consecutive requests. The data generator keeps the expected answer outside the tickets given to the reviewer. Scoring checks the verdict and its reason separately.

| Strict method | Requests to both sources | Individual records requested | Changed verdicts or reasons |
| --- | ---: | ---: | ---: |
| One at a time | 27,125 | 27,125 | 0 |
| Groups of 4 | 6,782 | 27,125 | 0 |
| Groups of 16 | 1,696 | 27,125 | 0 |
| Groups of 64 | 426 | 27,125 | 0 |

The four strict runs each accept 3,100 and hold 9,300. The checker compares the complete evidence arrays as well as the outcomes. The [verifier](verify.cjs) records a SHA-256 signature over verdicts, reasons and follow-up sources. The initial 24,800 lookups include one request for each source per ticket before grouping. Follow-ups ask again for 775 missing logs and 1,550 missing reviews. The grouped request count follows directly from packing each of those four lists separately. **The measured benefit is fewer simulated calls.** This says nothing about latency, lab throughput or cost.

**Two weaker methods expose the risk.** In the out-of-order test with batches of 16, returning logs in reverse order and rotating reviews produces a reproducible failure. Positional matching lets through one unsupported ticket and incorrectly holds 3,005 valid ones. Ticket T07751 has two conflicting reviews. The positional method puts the failing one in its neighbor’s slot. The keyed method sees both and holds the ticket. A weaker rule that checks only the first completion and quality flags accepts 6,975 unsupported records. Neither comparator is a general lower bound.

### Rules

- A ticket routes each response to one request. A match also requires the entry, unit, run, item, time window and declared fingerprint to agree. The run alone is ambiguous. Source aliases must be distinct. Their names alone cannot establish real independence.
- The log has to be complete and the quality record must pass. Duplicate rows, contradictory evidence, previously credited runs and unknown routing keys block acceptance. A missing source gets one follow-up only in the absence of a known conflict.
- Snapshots are immutable. Record grouping never combines permission to operate equipment, physical actions or quality decisions.

## One bad reply

A separate experiment starts with one valid pair per catalog entry. One review has an unknown routing key. The default policy holds that source response in full. The isolation policy splits an eligible malformed group in half and repeats only lookups against the affected source. It never discards known conflicts or retries a physical operation. This relies on a frozen source snapshot and does not model data changing mid-review.

With batches of 16 the initial pass takes 98 requests. Eight additional requests isolate the faulty ticket, leaving one hold instead of 16. The result applies to a single misrouted reply in the first full group. Partial groups are covered in the tests. These counts are separate from the 12,400-case experiment.

## Assets

The [OpenRSI mark](https://openrsi.foundation/brand-mark.svg) and [favicon](https://openrsi.foundation/favicon.svg) retain their source proportions. The [bench illustration](bench.png) is a generated visual, with no experimental evidence attributed to it.

<details><summary>Illustration prompt · built-in image generation</summary>

Photorealistic editorial photograph for the OpenRSI lab automation benchmark website, a very bright minimalist precision metrology bench. Landscape 3:2. A single compact white laboratory analytical balance with a frameless rectangular glass draft shield, circular brushed steel pan and one small stainless calibration mass, paired with a matte black and white upright desktop optical barcode scanner tilted toward a little opaque rectangular white reference case with just a narrow black linear barcode on it. Realistic soft shadows on the smooth white benchtop, neat subtle reflections in thin glass panels, fine screw heads, believable scale. The screen faces away slightly, out of focus with no readable text. Natural three-quarter perspective, medium-close eye level. Make both devices fully visible with clean margins on either side, filling most of the frame. Calm sunlit contemporary white laboratory receding softly out of focus, large frosted window, very subtle pale blue highlights on glass. High-end medium-format scientific editorial photography, daylight, physically convincing materials, quiet and understated. White, graphite, silver. No people, liquids, bottles, biological specimens, logos, legible lettering, typography, HUD or overlaid graphics. One photographic scene, no panels.

</details>
