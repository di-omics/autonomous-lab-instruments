# Chromatography software checks

[Code](../drivers/readbacks/cds_session.py) · [Tests](../tests/test_cds_session.py)

All eight checks require the host to identify the model, verify the installed
vendor driver and assign a dedicated read-only session. The host pins the
actual assembly version independently, enforces a total deadline, and retires
a session on timeout. Assembly name, version and public key token are shape
checks. They cannot authenticate an installation.

## OpenLab

One state comparison covers six system entries. The controller must represent
the whole selected system. A status from the acquisition system cannot verify
the health or identity of individual modules.

* [OpenLab CDS supported instruments](https://www.agilent.com/en/support/software-informatics/openlab-software-suite/chromatography-data-systems/faq-what-instruments-are-supported-in-openlab-cds)
  lists 1260 Infinity II, LC/MSD iQ, 8890 and 5977 series, Compact IC Flex
  (Metrohm support required) and Clarus 690.
* The [1260 Infinity II preparative LC/MSD](https://www.agilent.com/en/product/liquid-chromatography/hplc-systems/preparative-hplc-systems/1260-infinity-ii-preparative-lc-msd-system)
  and [InfinityLab purification family](https://www.agilent.com/en/product/liquid-chromatography/hplc-systems/preparative-hplc-systems/1260-analytical-scale-lc-purification-system)
  entries can overlap. The latter is restricted to an independently confirmed
  1260 Infinity II configuration with the matching Acquisition interface.
  A ChemStation-only installation is outside this binding.
* The other four are LC/MSD iQ, 8890 with 5977C, 930 Compact IC Flex and
  Clarus 690. The accessory-only PAL RTC and HS-20 NX entries are excluded.

The host supplies an existing .NET InstrumentController and an independent
display state. The binding requests [one instrument state task](https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/OpenLabShim/Program.cs#L164)
and [waits](https://learn.microsoft.com/en-us/dotnet/api/system.threading.tasks.task.wait)
up to 1,500 milliseconds. A timeout does not cancel a pending task.
The [example assemblies](https://github.com/ombayley/ChromTroller/blob/1247d08af6f0204a08de552fd65cd26377c34004/docs/openlab_integration/shim/OpenLabShim/OpenLabShim.csproj#L37-L42)
are from an earlier release. Vendor software support does not establish that
a particular release exposes the same API. Check the installed controller,
enum types and both assembly versions before use. Even a matching state
may describe an error. The adapter reports only agreement.

## Chromeleon

The [Inuvion](https://docs.thermofisher.com/api/khub/documents/Lpjc_5yTmnYwBJNyZGTffg/content#page=7)
and [TRACE 1610](https://docs.thermofisher.com/api/khub/documents/Lpjc_5yTmnYwBJNyZGTffg/content#page=21)
checks compare a preselected application URI with a separate host record.
They use the [instrument access interface](https://github.com/ifpen/PocSdkChromeleon/blob/9a77ec1a61628f4bb6164812443b3cb83e7dab63/AppPocChromeleon/Run.cs#L8),
[ApplicationUri](https://github.com/ifpen/PocSdkChromeleon/blob/9a77ec1a61628f4bb6164812443b3cb83e7dab63/AppPocChromeleon/Run.cs#L100)
and [TryFindInstrument](https://github.com/ifpen/PocSdkChromeleon/blob/9a77ec1a61628f4bb6164812443b3cb83e7dab63/AppPocChromeleon/Run.cs#L163).
Only an exact URI match from the expected .NET interface qualifies.
Other SDK projections or URI formats can fail conservatively. A directory
entry can be stale or offline. This does not observe instrument state.

Both SDK projections are conditional implementations. The references establish
software families and call shapes separately. The tests use invented
assemblies, statuses and URIs in memory. No licensed runtime, physical
instrument, data collection or measurements were used.
