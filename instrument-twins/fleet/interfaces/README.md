# Instrument interfaces and driver work

The register covers 775 instrument identities in the OpenRSI build. It joins 553 instruments from the pinned public inventory with 222 additional models. A model can have several interfaces and multiple pieces of evidence for the same interface. A listed route establishes the scope stated by its source. Physical qualification requires a unit, matching software and reference observations.

- Filter the [driver and API register](driver_register.tsv) by instrument ID, role, source, license or transport. Every row links to its source.
- [Driver development roadmap](driver_roadmap.tsv) gives one plan per instrument. It names a starting reference, model-specific prerequisite, first adapter, reference artifact and bench acceptance check. Filter `standalone_device_api_unresolved` for the 481 models requiring evidence of an independently callable device-level method. Use `interface_status` to select readbacks, stored results, commercial integrations or other work.
- [Machine-readable catalog](catalog.json) keys each record by the same instrument ID used in the simulation fleet. Each record retains its original source-row IDs and discovery references, including competing leads. The local adapter field points to checkout code. The supporting route describes its implemented scope.

## Repeatability and recovery

[Replay results](../results/readback_recovery.tsv) give one outcome for every
catalog entry. The first 85 leads and seven follow-ups retain their numbers.
A blank lead number means the entry is outside those two groups.
The [offline runner](../../tools/check_readback_recovery.py) calls each supported
function five times on separate in-memory handles. Two matching replies establish
a comparison for this exercise. A negative control must fail at the reader.
An old simulated ticket must not clear the hold. Only two fresh, matching replies
on new handles can restore the virtual session.

The replay checks that explicitly reported UTC timestamps are valid and do not
move backwards. It compares all non-clock fields, including exact JSON types.
It does not test physical repeatability, authenticity or the age of vendor caches.
The harness supplies the ticket, which is distinct from device firmware or a
wire-level identifier. The negative controls are specific to each reader and
can include a simulated unit mismatch, bad value or malformed reply. A successful
repeat can reproduce a systematic error. A missing device reader gets zero attempts
and a hold, even if file or scheduler evidence exists.

From `instrument-twins`, run

```sh
python3 -B -I tools/check_readback_recovery.py
python3 -B -I tools/check_readback_recovery.py --id analytik-jena-biometra-trobot
python3 -B -I tools/check_readback_recovery.py --id agilent-el405
```

The scope identifies which default method ran. Supplemental and inventory
entries exercise their registered bindings. Catalog entries use the earlier
in-memory transport tests. Seven OceanDirect entries exercise the serial
guard only. No spectrum is collected. The inventory fixtures substitute the
source digest for synthetic Hettich and selected SDK handles. The cached
values remain cache checks. The harness adds the Hall ID to legacy records
when the method returns only a value. The label alone cannot prove identity.

The replay overlaps `tools/check_driver_sim.py`. Its totals are not additional
devices or independent hardware observations.

## Scheduler reports

[Cellario](../../notes/cellario.md) adds a separate status check for 105
host-mapped resources. [Mapped variants](cellario.tsv) and [offline cases](../results/scheduler_checks.tsv)
overlap the primary categories. These checks do not expand the device-facing count.
Use `registry.scheduler(key)` to select a supported reader. This path never
runs on a failed direct read or in place of a file reader.

[Momentum](../../notes/momentum.md) covers 100 possible mappings under 70
driver topics. Its [model list](momentum.tsv) and [offline checks](../results/momentum_checks.tsv)
include changes to the scheduler, resource, software and reported firmware.
Select `registry.scheduler(key, platform="momentum")` explicitly.
The two schedulers overlap on 57 entries, leaving 148 distinct IDs.
A match is software evidence only. A catalog mapping does not establish
availability of an installed driver or a response from hardware.

### When a scheduler and a reader disagree

[Paired results](../results/scheduler_pairing.tsv) contain 205 mappings across
148 entries. The same ID can appear once for each scheduler. The
[runner](../../tools/check_scheduler_pairing.py) uses in-memory handles only.
Start in `instrument-twins` and compare three cases.

```sh
python3 -B -I tools/check_scheduler_pairing.py --id hamilton-microlab-star
python3 -B -I tools/check_scheduler_pairing.py --id spt-labtech-biomicrolab-xl20
python3 -B -I tools/check_scheduler_pairing.py --id agilent-el405
python3 -B -I tools/check_scheduler_pairing.py
```

* STAR has both kinds of code. A comparison requires a stable scheduler
  binding around two fresh matching readbacks. A missed reply, stale ticket,
  bad second read or changed scheduler reference stops the comparison. Even
  an individually valid replacement reference must wait for a new window.
  Only fresh checks under the original test profile restore it.
* XL20 stays held despite passing a separate file check. EL405 stays held
  with a scheduler alone. Neither receives a simulated device call here.

The adapter drift column applies only where a separate version case exists.
A reader can reject the message or return a revision that conflicts with
its reference. An empty cell means that challenge was inapplicable.
The synthetic ticket binds a response to a local attempt. It cannot prove
the freshness of an instrument cache. Each side is tested against its own
fixture. Consistency does not establish a physical unit match, operational
readiness or permission to act. These cases overlap the other checks.

## Use a backend

Run these commands from the `instrument-twins` folder with Python 3.9 or newer. They work offline and never open a device.

```sh
python3 -B -I run.py fleet backend check
python3 -B -I run.py fleet backend show opentrons-flex
python3 -B -I run.py fleet backend list
python3 -B -I tools/check_driver_sim.py
python3 -B -m unittest fleet.test_backends tests.test_qualification_queue
```

`list` writes one JSON object per ID. Look up `coverage` first, then read the scope, host requirements, reference operation and evidence for that ID. Every entry accepts a planned observation. Of these, 423 have additional local code for a device, service or data format.

| Coverage | IDs | What a successful check establishes |
| --- | ---: | --- |
| `device_facing` | 323 | A device adapter or readback exists for the stated operation. Many only inspect status or identity. A host still needs to confirm the installed variant, access and behavior. |
| `data_only` | 100 | Code can read a compatible export, captured result or results service. For example, the [Element inventory reader](../../notes/element_inventory.md) checks a model and serial in a saved service record. |
| `observation_only` | 352 | The shared backend validates a normalized observation. An instrument-specific adapter remains open. 4 passive entries require an external observer for physical records. |

The catalog contributes 50 IDs and the [supplemental registry](../../drivers/readbacks/__init__.py) contributes 378. 4 NovoCyte models and the MuVi-SPIM appear in both. The interface census below measures published access separately. The 481 unresolved device interfaces overlap the coverage rows above.

The [SevenExcellence descriptor check](../../notes/meter_descriptor.md) requires an independently confirmed serial, family USB IDs and descriptor release. The [S470 XML reader](../../notes/sevenexcellence.md) remains separate.

The [metadata queries](../../notes/device_metadata.md) cover one OptiMelt identity and two firmware reads on Reglo ICC and the YS6801-UC. Two [component queries](../../notes/component_firmware.md) check KX2 and Celigo firmware through host-selected SDK handles. The original interface census stays fixed. The coverage table links directly to the newer sources and lists the independent evidence still needed.

[SimpliAmp](../../notes/simpliamp_metadata.md) checks a prior block reference on a compatible session.
The [XL20 file comparison](../../notes/xl20_export.md) checks one redacted output row, separately from device code.

The [Gen5 connector](../../notes/gen5_connector.md) adds 7 conditional identity checks through a host-managed service. The original interface census describes standalone routes and prior vendor evidence. A connector does not imply an unrestricted device API. Check the supplemental notes and access prerequisites for each installed model.

### Readback review

[Route-by-route evidence](route_review.tsv) covers the original 85 leads and 7 additional checks.
59 of the original 85 have new conditional readbacks, including 16 of the first 16.
[Octet RH16 and RH96](../../notes/octet_version.md) compare the Discovery
application, platform and automation interface without relying on a saved file.
[Biometra TRobot](../../notes/trobot_monitor.md) observes a dedicated INFO reply stream without transmitting.
[Masterflex 07551-20](../../notes/masterflex_status.md) requires a receive-only serial mirror.
[07522-20](../../notes/masterflex_contacts.md) checks the motor indication on an existing isolated pair of inputs. The [Cytomat Tower Shaker](../../notes/controller_identity.md#cytomat-tower-shaker) compares a controller parameter to the display. Neither establishes a physical outcome.
Two [Bravo accessory checks](../../notes/bravo_monitor.md) separately cover the
high-speed orbital shaker option and one host-confirmed vacuum controller package.
The additional group includes the Teleshake 95 AC USB and a
[passive RD235 label check](../../notes/rd235_monitor.md). The latter compares
a synthetic side label, not the scanner's identity or a rack image.
See [controller queries](../../notes/controller_identity.md), [SDK inventory](../../notes/sdk_inventory.md),
[station status](../../notes/station_identity.md) and [host reports](../../notes/host_monitor.md).
[Empower system status](../../notes/empower_status.md) covers 15 host-confirmed
systems, including two of the original leads. [Vantage 2.0](../../notes/session_status.md)
adds a conditional check of the arm flag with no deck or motion support.
[BMG Remote Control](../../notes/bmg_remote.md) compares the ActiveX version and status
for three additional host-qualified reader selections.
[CFX Maestro](../../notes/cfx_status.md) checks a reported base, block, status and four firmware fields.
[SiLA 1](../../notes/sila_identity.md) compares a dedicated service's identification response.
The [SiLA 2 connector checks](../../notes/sila_service.md) compare service
identity and advertised capabilities. The [KNAUER comparison](../../notes/knauer_status.md)
checks a single reported status on a host-selected gateway.
[Chromatography SDK checks](../../notes/cds_session.md) compare six OpenLab system
states and two Chromeleon directory bindings. A system state cannot verify an individual accessory.
[OPC checks](../../notes/opc_status.md) cover gateway and server status.
[BioStack 4](../../notes/biostack_status.md) requires independent confirmation of the installed type library.
These include shared controllers, cached values, logical software identities and component checks.
A listed route on its own does not establish that an independent hardware query is available.

For the MuVi-SPIM, `registry.adapter(id)` keeps the existing offline parser.
`registry.readback(id).operation` selects the separate conditional MQTT query.
Only the new readback pair counts toward the adapter total for this ID.

[QIAcuity](../../notes/qiacuity_status.md) checks a Suite registry heartbeat.
Its CSV reader remains explicitly available through `registry.export(id)`.
The primary adapter count includes the heartbeat once. Testing the CSV as well
does not create a second device or a fallback after a failed request.

### Check a session before hardware testing

[Replay eight readbacks](../../notes/readback_lab.md) to see how the adapter handles inconsistent replies, timeouts and a fresh session. The [session checks](../../notes/session_identity.md), [two readers](../../notes/reader_session.md) and [PTC Tempo 384](../../notes/tempo_identity.md) cover seven device queries and one cached comparison. The traces use synthetic responses and contribute no extra cases to the totals below.

[Compare a predeclared prediction with an observation](../../notes/compare_readbacks.md).
[Check arm and accessory readbacks against the separate robotics draft](../../notes/robotics_overlap.md).
The [comparison fields](comparison_fields.tsv) identify one narrow question per device-facing
entry. The tests use two fictional records, so they cannot measure the physical gap.

### Reproduce the driver checks

The [coverage table](../results/adapter_coverage.tsv) joins both code paths by exact catalog ID. `tools/check_driver_sim.py` tests matching and wrong-ID observations for all 775 entries. It also runs the device and data reader checks and compares the table byte for byte.

* The default readback fixtures exercise a valid response and a fault on 265 IDs. This gives 530 checks. The column `paired_sim` reports just these pairs.
* The [inventory receipt](../results/inventory_checks.json) covers 68 SDK bindings with 68 matched replies, 182 expected rejections and 77 handled errors. These 327 checks appear in the 3 `batch_` columns. See the notes for [device and module queries](../../notes/fleet_identity.md), [thermal modules](../../notes/module_identity.md), [potentiostats](../../notes/potentiostat_identity.md), [robots](../../notes/robot_identity.md) [reader and loader checks](../../notes/reader_identity.md), [3 version-specific queries](../../notes/extra_identity.md) and [Hettich cached identity](../../notes/hettich_identity.md).

The suites overlap on 49 IDs. Together they exercise 857 cases on **284 distinct IDs**. A [third suite](../../tests/test_catalog_routes.py) checks 39 more entries with 78 positive and negative cases across 21 shared implementations. 7 OceanDirect entries exercise the serial guard only. A shared implementation can cover several models without distinguishing the physical units. The RV 10 and Temperature Module tests cover only the V-C and GEN2 variants, respectively. The BL-1300 response is a synthetic assumption.

A [data reader suite](../../tests/test_result_routes.py) covers 100 entries and 104 routes with 208 checks. 4 NovoCyte entries each have 2 routes. The CSV and Insight readers cannot identify the physical device. These checks use synthetic exports and mocked services. [Replay 13 metadata checks offline](../../README.md#offline-metadata-checks).

[MetaXpress HTD](../../notes/imagexpress_export.md) checks 4 microscope profiles against an independent plate record. [Octet FRD](../../notes/octet_export.md) checks 6 conditional file profiles against a run UUID, instrument type and serial. Host confirmation is required for the installed format. The model-specific tokens for Octet FRD and Luxendo remain unverified.

[AutoSuite captures](../../notes/autosuite_files.md) compare saved status and response pairs for three host-selected profiles. The [other metadata comparisons](../../notes/archive_identity.md) check three Echo, three QuantStudio and four Illumina entries. The laboratory must supply independent references and verify its own export edition. None establishes a live instrument session.

The coverage table records these 1143 cases across 423 entries in `adapter_checks`. The `offline_scope` column shows which checks apply. The 352 entries awaiting their own adapter have 0 in this column. The shared observation checks and scripted reference trials have separate counts.

The table below counts the default supplemental readback for each of the 284 IDs. The [fleet benchmark](../README.md#what-the-benchmark-measures) scores a separate task.

| Supplemental device bindings | IDs | Evidence and limitations |
| --- | ---: | --- |
| SDK or controller inventory | 230 | [Session status](../../notes/session_status.md), [BÜCHI identity](../../notes/buchi_status.md), [Luxendo capabilities](../../notes/luxendo_status.md), [Robot SDK snapshots](../../notes/robot_status.md), [optical readers](../../notes/optics_status.md), [HiG4 link flag](../../notes/hig_link.md), [linear track cache](../../notes/rail_identity.md), [Gen5 identity](../../notes/gen5_connector.md), [Opened bench sessions](../../notes/bench_sessions.md), [PyLabRobot](../../notes/plr_status.md), [OT-2 modules](../../notes/ot2_modules.md), [INHECO](../../notes/inheco_status.md), [HighRes](../../notes/highres_identity.md), [UFACTORY](../../notes/ufactory_identity.md), [PalmSens](../../notes/palmsens_identity.md), [SoftMax Pro](../../notes/softmax_status.md), [SPECTROstar Nano](../../notes/bmg_status.md), [VANTAstar](../../notes/vantastar_status.md), [BioTek](../../notes/gen5_identity.md), [cameras](../../notes/camera_identity.md), [additional SDK inventory](../results/inventory_checks.json) |
| Serial line | 43 | [Harvard identity](../../notes/harvard_identity.md), [Conditional reader serial](../../notes/optics_status.md), [Balance weights](../../notes/sbi_weight.md), [shaker readings](../../notes/shaker_serial.md), [QInstruments, KEYENCE and passive line input](../../notes/serial_identity.md) |
| Host-selected TCP service | 11 | [PreciseFlex version](../../notes/preciseflex_identity.md), [DataPaq scanner type](../../notes/ziath_identity.md) |

Use `registry = fleet.backends.BackendRegistry()` to select an exact contract. The default is `registry.readback(id)`. To select the SDK inventory method explicitly, use `registry.readback(id, inventory=True)`. Inspect `.describe()` and the source note for that method before supplying a handle. On 49 entries the inventory and default contracts differ. On 19 entries the inventory method is the default. The selector never retries a failed read through a different route.

For the next candidates, filter the table for `coverage=observation_only` and `interface_status=device_route_listed`. There are 19 such IDs. Confirm the exact variant and command, record the source and add success and fault fixtures to [the registry test](../../tests/test_device_bindings.py). For changes to the inventory suite, refresh its hashes with `python3 -B -I tools/verify_inventory.py --write` after reviewing the tests. Use `python3 -B -I tools/check_driver_sim.py --out candidate.tsv` to write a new table for review. The separate interface register retains its original classification. For example, DataPaq Express still needs an independent model check.

In Python, `fleet.backends.BackendRegistry().adapter(id)` looks up a class or function. The lookup does not authenticate a unit. On the 4 NovoCyte IDs it returns a CSV reader that cannot identify a device. Use `registry.readback(id).operation` for the separate FCS header identity check and follow the linked notes for the required host evidence. The method `registry.reference(id)` selects the synthetic reference environment. Its modeled operation can differ from the available readback.

### Import a single observation

1. Pick an ID and create a plan. For example, run `python3 -B -I run.py fleet backend template keyence-bl-1300 > plan.json`. Keep the catalog identity and schema. Fill the unit ID, configuration, run ID, step ID, operation and unit. Set `value_type` to `number` or `text`. Set `source` to `host_export`, `external_observer` or `synthetic` as permitted by `show`. Use ISO timestamps with seconds and a UTC offset for `start` and `end`.
2. Run `python3 -B -I run.py fleet backend prepare keyence-bl-1300 plan.json`. Keep the returned `plan_sha256` separately before collection. Copy the inner `capture_template` object to `capture.json`. Editing the plan changes its hash.
3. Keep all 13 capture fields. For JSON use the exact template keys. CSV and TSV accept one data row with the headers mapped by the plan's `columns` object. Fill `observed_at` within the planned window. Set `status` to `observed` with a value and empty error, or `failed` with an error and no reading. For a physical record, include the distinct original file and set `raw_sha256` to its lowercase SHA-256 digest. A synthetic record may omit the file and leave that field empty.
4. Read the record with the saved digest in `PLAN_SHA256`. Omit `--raw original.bin` only for a synthetic record without an original file.

```sh
python3 -B -I run.py fleet backend read keyence-bl-1300 plan.json capture.json --pin "$PLAN_SHA256" --raw original.bin
```

The receipt preserves failed observations. A true `raw_digest_matched` means the bytes matched the submitted digest. The importer cannot tell whether the file contains the declared measurement or whether the intended unit produced it. Both `raw_content_verified` and `hardware_verified` remain false. Retain the original and check the reading independently before claiming hardware evidence.

## Interface census

Each model appears once in the status tally. Its additional routes remain searchable in the register.

| Interface status | Models | What the evidence supports |
| --- | ---: | --- |
| `device_route_listed` | 286 | A source identifies a programmatic route for one or more device operations. Model fit, operation scope, firmware and runtime licensing still need review for deployment. |
| `licensed_integration` | 18 | A commercial scheduler supports the identified model or configuration. Its documentation specifies the required runtime. |
| `device_readback` | 4 | A scoped device or sensor readout is available. Confirm any additional capability separately. |
| `monitoring_api` | 1 | A monitoring service exposes previously reported state or run information. |
| `host_exchange` | 1 | A laboratory information system can exchange work orders and results. |
| `results_api` | 6 | An API can retrieve previously stored results. |
| `result_file_only` | 20 | A parser can read exported or native result files. |
| `contract_unpublished` | 13 | A programmatic interface is advertised. The identified sources leave its callable contract unconfirmed. |
| `model_match_required` | 20 | Family, sibling or conflicting evidence needs exact-model verification. |
| `vendor_software_only` | 196 | Product software or its export path is described. A separate external API remains unverified. |
| `interface_unverified` | 206 | The indexed evidence leaves the external API unresolved. |
| `no_native_interface` | 4 | A passive fixture or equipment without a computer interface needs observation through its host or another sensor. |

The source inventory classified at least one operation as `open_driver` for 192 models. That count records the upstream assessment. It includes partial implementations and cases subsequently identified as sibling-only. Check `hall_open_driver_rows`, `dossier_model_match`, and all route licenses before selecting a driver. The roadmap flag is false for the 286 listed device routes, 4 readbacks and 4 items where a native API is inapplicable. A false flag by itself says nothing about complete device control.

The [fleet viewer](https://di-omics.github.io/autonomous-lab-instruments/instrument-twins/fleet/results/index.html) uses [updated citation links](../source_links.json) for moved resources and shows withdrawn sources as plain text. The register retains the original addresses to preserve the audit trail.

The pinned inventory contributes all 706 source rows, 1,217 named driver occurrences, 212 named PyLabRobot API surfaces and 3,504 discovery-reference occurrences. The catalog also includes 112 upstream implementation dossiers, model-level expansion evidence and 48 supplemental review records covering 47 models. Rows with multiple operations keep their original IDs and driver order. A search link in discovery references identifies a prior search. A `row_evidence` or `product_reference` entry supplies provenance for a gap. Neither is a driver. The `license` column preserves the cited terms or identifies an unknown. Public documentation for a commercial integration does not grant a runtime entitlement.

## Examples

| Model | Development decision | Evidence |
| --- | --- | --- |
| Varioskan LUX | Select the integration guide for the installed SkanIt edition and version. Both revised commercial routes coexist with the original vendor-software-only assessment. | [SkanIt 6 guide](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/Readers/DRVR%20VarioSkan%20LUX%20%28SkanIt%206%29.htm), [SkanIt 7 guide](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/Readers/DRVR%20VarioSkan%2C%20MultiSkan%20%28SkanIt%207%29.htm) |
| Echo 655 | The upstream open-code review identified a sibling implementation. The 655 is explicitly listed in the scheduler guide. Match the installed software before qualifying that commercial route. | [Momentum Echo guide](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/Dispensers/DRVR%20Echo.htm) |
| MIMETAS OrganoTEER | Request a reference export and field definitions. Compare an electrical reference load with the instrument result. The evidence establishes manual data export. | [Published acquisition software and export](https://web.archive.org/web/20211105110719/https://www.rsc.org/suppdata/d0/lc/d0lc00770f/d0lc00770f1.pdf#page=2) |
| EnVision Nexus | The compatibility table mentions Nexus, but the installation section describes different reader models. Obtain a model-specific compatibility statement before claiming a remote interface. | [Momentum reader guide](https://apps.thermofisher.com/apps/lahr/LA_Online_Help_Resource/en-us/Content/Topics/Drivers/Readers/DRVR%20Opera%2C%20Phenix%2C%20Operetta.htm) |

## Reproduce and verify

Run from the `instrument-twins` folder with Python 3.9 or later. The build reads the existing expansion profiles, local adapter evidence and the pinned public inventory. The script verifies its SHA-256 and checks that every original named driver occurrence retains its row, ordinal, name, URL and license. It accepts an alternate output directory with `--out`.

```sh
curl -fsSL https://raw.githubusercontent.com/di-omics/autonomous-lab-instruments/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json -o /tmp/openrsi-hall-72eed81.json
python3 -I fleet/interfaces/build.py /tmp/openrsi-hall-72eed81.json
python3 -I fleet/interfaces/test_interfaces.py
```

The offline tests check record identities, route projections, roadmap coverage and representative cases where a result reader, operator GUI or sibling implementation could be counted as device control. New evidence belongs in [updates.py](updates.py), with the exact instrument ID, scope, access conditions and a primary reference. Regenerate the catalog after modifying any inputs. [Pinned public hall](https://github.com/di-omics/autonomous-lab-instruments/blob/72eed81a29aa6abeb9f336df4bef75f9e5cb73cb/data/inventory.json)

## Update the driver map preview

After refreshing the release checks and coverage table, update the totals in the driver map. From the repository root, run `python3 -B drivers/aisles.py`. With Chrome and playwright-core available, serve the checkout locally and run `node instrument-twins/tools/render_driver_card.cjs http://127.0.0.1:8000/drivers/`. The renderer compares the directory and caption with the release totals before it replaces the image.

## Versioned offline sessions

All 775 entries have a session backed by one of 52 [class twins](../../bench_worlds/README.md).
Try a single entry or verify the complete [per-ID replay](../results/session_checks.tsv).

```sh
python3 -B -I tools/check_sessions.py --id cephla-squid
python3 -B -I tools/check_sessions.py
```

From Python in instrument-twins, use a fresh session for each simulated episode.

```python
from fleet.backends import BackendRegistry
from fleet.session import PATCH
from bench_worlds import scripted

twin = BackendRegistry().session("cephla-squid", case="stale_result")
print(twin.refresh())           # pinned simulation profile
print(twin.refresh(PATCH))      # exercise the second status decoder
scripted(twin)
print(twin.outcome, twin.events)
```

Every session starts held. A fresh matching identity and status unlock the virtual
world. Only a listed transition at an unused episode boundary can select a new
decoder, after regression checks in three disposable worlds. A failure keeps the
previous pin and blocks further steps. For a timeout use `sample()` followed by
`observe(None)`. An old reply cannot clear a newer hold. For entries with no
native interface, the transition covers the host API alone.

Each row checks ten version and identity events and six scripted scenarios on
each of two profiles. Persistent instrument faults require a hold. These scenarios
reuse the class suite. They are separate from adapter checks and should not be
added to the fleet score. Both profiles and both reply layouts are fictional.
No firmware is installed. No communication with physical units occurs.

[Adapter drift tests](../../tests/test_version_drift.py) separately inject a change into
five model-specific firmware fixtures. Each confirms the original pin, rejects a
change, accepts an independently revised pin and rejects the old version against
the new pin. This does not certify vendor firmware or authorize automatic installs.

## Model-specific version comparisons

The [version matrix](../results/readback_changes.tsv) runs the **registered
readback code** on in-memory doubles for 102 entries. Its 711 synthetic reads
are a separate stress test. Each example selects its own initial version and
fictional candidate before observing either. Use a single ID to inspect why
the case paused.

```sh
python3 -B -I tools/check_readback_changes.py
python3 -B -I tools/check_readback_changes.py --id hamilton-psd-4
python3 -B -I tools/check_readback_changes.py --id agilent-biostack-4
```

* 58 readers reject the changed reply or refuse an incompatible session.
* 44 others parse a changed version. The [independent comparison](../version_pin.py)
  holds mismatches, missing components and type changes. Exact strings preserve
  leading zeros. No version is inferred from a neighboring model.
* 101 simulated transitions proceed only after a clean candidate, a rejected
  fault, a rejected rollback, a fresh matching response and three class tests.
  The incompatible BioStack type library remains held. Regression failures
  preserve the prior profile. No interrupted request is replayed.

The scope column separates firmware, component, software, API, SDK, server and
cache checks. Cached observations may be stale. Several IDs share a service
or adapter. An API selection can be a host preference. The matrix neither
installs firmware nor establishes vendor support, identity or readiness.
For the three STAR frame simulations, a changed build date with unchanged
version text must still pause the profile. The comparison requires both
fields and an exact calendar date. Those fixtures are synthetic.

Only the simulator profile changes. The [fixtures](../../tests/revision_examples.py)
are test cases, never a release allowlist for physical devices.
