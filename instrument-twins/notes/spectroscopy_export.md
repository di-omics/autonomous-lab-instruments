# Archived diffraction and calorimetry metadata

[Reader](../drivers/readbacks/spectroscopy_export.py) · [Synthetic controls](../tests/test_spectroscopy_export.py) · [OpenReadout diffraction evidence](https://github.com/openreadout/openreadout/blob/f529b57666f8dc3f4d7c31942245f30e3b55ec51/docs/provenance/xrd.md) · [MicroCal header evidence](https://github.com/openreadout/openreadout/blob/f529b57666f8dc3f4d7c31942245f30e3b55ec51/docs/provenance/microcal-itc.md)

Three data-only entries compare selected archived metadata with an independently supplied instrument identifier. The host must confirm the exact catalog model and original identifier separately. Neither file authenticity nor the physical unit, date, or measurement is verified. A report omits the identifier, comments, and all readings. It always records `hardware_verified=False`.

The reader accepts a byte string of at most 64 KiB, with `hall_id`, the same `host_confirmed_hall_id`, and `expected_serial` as keyword arguments. No instrument session, archive extraction, file locator, or network access is involved. These are narrow profiles based on public examples. Unsupported layouts are inconclusive.

## Bruker D8 ADVANCE

`bruker-d8-advance` accepts only a single UTF-8 BRML `Experiment0/DataContainer.xml` metadata member. It checks the six-digit serial and instrument description under `ExperimentInfo/InstrumentDescription`. Both device codes must be A25, the description must match the observed D8 DAVINCI family, and the name must be D8 Advance or XRD Platform D8 Advance, ignoring case. The name can be site-defined. The device codes alone cannot establish the Advance variant. DTDs, duplicate identity tags, and noncanonical field locations fail closed.

The two [Zenodo 6362954](https://zenodo.org/records/6362954) examples by Pankhurst, Castilla i Amorós and Stoian (CC BY 4.0) share a platform label. They show one metadata layout, with no evidence of cross-unit generalization.

## MicroCal iTC200 and VP-ITC

The two MicroCal profiles accept an ASCII `.itc` header from the initial `$ITC` marker through the first `@0` marker. Only the identifier and writer labels are compared. Intervening fields stay opaque. The full instrument identifier, including its prefix, is the expected unit string.

| Catalog ID | Identifier shape | Writer | Percent-prefixed lines |
| --- | --- | --- | ---: |
| `malvern-panalytical-microcal-itc200` | `ITC200_DD.DD.DDD` | ITC200 1.x.x | 17 |
| `malvern-panalytical-microcal-vp-itc` | `VPITCDD.DD.DDD` | VPViewer2000 1.x.x | 16 |

Each D denotes a decimal digit. The host confirms the variant independently. The iTC200 check gives no coverage credit to Auto-iTC200 or PEAQ.

## Public file checks

The metadata reader accepted the six headers below using the labels from the public headers as expected values. This checks compatibility only, with no independent unit verification. Replacing the unit field with an invalid identifier led to six rejections. Files were checked in memory. The repository contains only invented unit-test data. These manual file checks are separate from the synthetic scorecard.

| Public file | SHA-256 of the complete source file |
| --- | --- |
| [Fig2A_XRD_OPA.brml](https://zenodo.org/api/records/6362954/files/Fig2A_XRD_OPA.brml/content) | `b511ec6154ed1699efa6d57530c44af5c4f83e8cd152aeefcaf61382550466c1` |
| [Fig6D_XRD.brml](https://zenodo.org/api/records/6362954/files/Fig6D_XRD.brml/content) | `2ad5109f11c0a6163355fb218656cfe3d497f853cd986ff2c5a180dcd41a5b53` |
| [sample.itc](https://github.com/choderalab/bayesian-itc/blob/c9927351153b57a2ffc3d172e8181db702e4ba89/bayesitc/testdata/sample.itc) | `9680a3a4d0d5aa16fd1f58435d6326e1eb2c1d08253e8f01b6b5181cd646b8b1` |
| [P5D091.itc](https://github.com/choderalab/bayesian-itc/blob/c9927351153b57a2ffc3d172e8181db702e4ba89/data/SAMPL3/P5D091.itc) | `5993fb356091129b4b6c8bde9feb849507a95f43a9d3b2d6bc5718d6341d9461` |
| [050611a.itc](https://github.com/choderalab/bayesian-itc/blob/c9927351153b57a2ffc3d172e8181db702e4ba89/data/CAII-CBS/CAII-10uM/original-data/050611a.itc) | `43477173b894de3928bdcb0d4aedaa4c9a3660dee7f809440137f135fb39fd11` |
| [ADh10.itc](https://github.com/choderalab/bayesian-itc/blob/c9927351153b57a2ffc3d172e8181db702e4ba89/data/NAD2ADh/ADh10.itc) | `212a7f22477fcbc84be35f2086f3541933c8ab1e8b8ea6344251add123a4a16f` |
