# Autonomous Lab Instruments

Can an agent drive every instrument in a drug discovery lab? Short answer: not yet.

**Open the report: https://di-omics.github.io/autonomous-lab-instruments/**

[![The instrument hall: drawn 3D models of the mapped instruments, 1 aisle per category](hall.png)](https://di-omics.github.io/autonomous-lab-instruments/)

This report maps 553 lab instruments in 706 rows. For each one it says which driver or maker interface an agent
can call, if any, whether a software twin takes the same calls (a simulator that runs with no instrument attached),
and what is still missing. A benchmark draft proposes how to test agents on these drivers.

Everything here was read from public code and documents. Nothing was run.

## The result

The counts below come from the inventory: the first read of all 553 instruments. 112 of them then got a closer,
stricter read (the closer read), 91 of them operation by operation. Each step also needs every step before it.

| Step | Instruments | What the closer read adds |
| --- | ---: | --- |
| Mapped | 553 | |
| An agent can call it: an open driver, the maker's SDK or the maker's remote API | 279 | it could not confirm a public driver call for 2 of them |
| A software twin also takes the same calls, for at least 1 operation | 112 | it agrees for 72 of the 107 it read; 31 of those twins only echo the call; the other 5 of the 112 listed with that twin have no closer read, because they were added on 10 Dec 2026 |
| A physical outcome was also measured independently on hardware | 9 | it graded 5 operation by operation and confirmed none |
| The twin was also compared against the instrument | 1 | on a different operation from the measured outcome, and it found no numbers to compare |
| The sim-to-real gap is within a stated tolerance | 0 | |

A twin that only echoes a call logs it and returns a canned reply, with little or no device state behind it, so it
checks nothing about the instrument. A second reader went back to the sources to check both reads: see "How it was
made".

Of the 279 an agent can call, 192 go through an open driver, 36 through the maker's SDK and 51
through the maker's remote API. The other 274 have no driver an agent can call: 203 run only through their maker's software, for 68 nothing public was found, 2 have no computer interface and 1 is passive, with nothing to drive.

1 more passive item, the Opentrons Magnetic Block GEN1, is counted as callable, because the maker's API represents it as a place on the deck,
though nothing on it can be driven.

## What is in it

- **The hall.** A 3D room of drawn models at relative size, 1 aisle per category. Click an instrument for its driver,
  its operations and its proposed test.
- **What an agent can drive today.** The counts above, by category, with their caveats.
- **The benchmark.** A draft in the proposal format of the
  [OpenRSI Index](https://github.com/OpenRSI-Foundation/OpenRSI-Index). Not submitted. Nothing has been run.
- **Lab worlds.** 3 workflows laid out from what arrives to what leaves, with the driver call of each step.
- **Gap to real.** The closer read of 112 instruments: backend, twin, run records, what is missing, the
  sim-to-real gap and how to bridge it. A second reader re-opened the sources for 762 claims: 663
  confirmed, 52 corrected and 47 not confirmed. 1 of the confirmed items was corrected afterwards, when the report was compiled.
- **The table.** All 706 rows with their sources. An instrument has more than 1 row when its evidence differs
  between operations.

## How it was made

- The readers were AI agents working under the author's rules. Each instrument was read from public code and
  documents. A second, separate reader then went back to the sources: all 706 rows of the inventory
  (360 confirmed, 320 corrected, 26 not confirmed), then 762 claims of the closer read.
- The closer read used the prompt shown on the page under Gap to real.
- PyLabRobot was read at commit [7570815](https://github.com/PyLabRobot/pylabrobot/tree/757081535b9897dc0de94cd946c90e6ee9ab6d18) of 5 Dec 2026.

## Files

| Path | What it is |
| --- | --- |
| `index.html`, `js/page.js` | the page |
| `js/twins.js`, `data/twins.json` | the drawn 3D models and their sizes. In these file names "twins" means the drawings, not the software twins the report counts |
| `js/worlds.js`, `data/worlds/` | the 3 lab worlds |
| `js/three.min.js` | three.js r128, the only library. See `THIRD_PARTY.md` |
| `data/inventory.json` | the data, minified |

`data/inventory.json` has 4 top-level keys: `meta`, `instruments` (553), `rows` (706, each with its sources
and the second reader's verdict) and `real` (the closer reads under `dossiers`, the reading prompt and the benchmark
draft). To read it:

    python3 -m json.tool data/inventory.json | less

## Open it locally

    python3 -m http.server 8000

Then open http://localhost:8000/ in a browser. Opening `index.html` straight from disk does not work, because
browsers do not let a page on disk load its data files.

## Limits

- Nobody installed or ran any third-party code, a twin or an instrument, so every level is a reading and not a test
  result.
- The 3D models and the motion in the lab worlds are drawings. None of it is a simulation. 183 models are sized
  from published dimensions, 4 from published dimensions with the axes reordered, and 366 from estimates.
- "None found" means no public evidence was found. It does not mean that none exists.
- Most entries are 1 maker and model. A few are a product family or control software. 3 of them are a product
  family listed next to 2 of its own models, so the counts 553 and 279 each include 3 extra entries, and 112 includes 1.
- 7 operations were split into 2 rows by a second reader's correction, and each row carries the operation's checks.
  Counting check tags in the data therefore gives 772 (665 confirmed, 59 corrected, 47 not confirmed and 1 corrected afterwards), 10 more than
  the 762 claims the page counts (663, 52 and 47).
- The benchmark is a draft. It has not been submitted, and no task in it has been run.

## License

MIT for the code and the compiled data: see `LICENSE`. `js/three.min.js` is three.js r128 by the three.js authors,
also MIT: see `THIRD_PARTY.md`. Quoted lines and linked sources stay with their authors.

Found a mistake? Please open an issue.

Di Hu, 10 Dec 2026.
