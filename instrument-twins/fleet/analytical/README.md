# Analytical instrument fixtures

The [model map](models.tsv) assigns a reference operation to each of 352 public hall IDs across 10 categories. The [family catalog](catalog.py) describes the operation and the assumption each entry inherits. A source link identifies the instrument or its documented function. The virtual reference values, time scales and fault amplitudes are invented for testing. Some hall IDs represent a grouped family, a software package, or the same instrument under a second brand.

| Scope | Entries | Observable evidence |
| --- | ---: | --- |
| Reference measurement or transport fixture | 298 | Synthetic spectral bins, reference steps, images, bead events, scanner results or empty-carrier arrival |
| External holder alignment | 27 | 3 independent gauge feet on an empty keyed fixture |
| External idle surface check | 14 | An external near-ambient thermal witness |
| External zero-reference check | 2 | De-energized voltage witness or differential-pressure zero |
| Artifact replay | 10 | Completeness and digest of a synthetic 4-chunk export |
| Documented wire readback | 1 | The Metrohm 899 status driver queries the repository's byte-level virtual device |

The 43 families share dynamics where the scoped operations match. Spectral models can lose axis registration, for example, while transfer models produce different arrival and occupancy evidence when a fixture jams. Holder checks and surface checks cover only the named physical interface. Resolving a transient fixture fault after one abstract tick is a benchmark convention. Physical recovery time remains to be measured.

The hall record supplies model names and device types. Some legacy entries have only community or bibliographic pointers. The source-basis column describes the retained reference. The Mettler Toledo T7 and 3 references from 10x Genomics supplement the hall record. [T7 manufacturer specification](https://www.mt.com/sg/en/home/products/Laboratory_Analytics_Browse/Product_Family_Browse_titrators_main/titrators/titrator-excellence-t7.html) | [10x instrument support](https://www.10xgenomics.com/support)

A fresh world binds one instrument to one seeded fixture. `observe` reads the current state, `advance` evolves it by one virtual tick and reads it, and `inspect` reads the separate external or synthetic reference. The decision uses a readback and reference from the same run and tick. A held observation can be replayed by retaining the ID, seed, scenario and action order.

Run `python3 -m unittest fleet.analytical.test_analytical` from the `instrument-twins` folder.
