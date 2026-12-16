# Biophysics reference-trace simulations

Each profile maps an exact instrument model to a measurement its manufacturer documents. Each run returns one synthetic positive-control trace, an instrument ID and a read position. Where the model specification provides an independent channel count, the position can range over those channels. The calorimetry and fluorescence tasks inspect one position. For SPR and BLI the blank can be acquired separately from the sample.

| Readout | Synthetic observable | Acceptance decision for this control |
| --- | --- | --- |
| Surface plasmon resonance (SPR) | Sensorgram and blank with shared bulk response at sample introduction | Reference-corrected signal rises and decays, and the blank stays stable |
| Biolayer interferometry (BLI) | Wavelength-shift trace and blank with an early tip-equilibration transient | Reference-corrected signal rises and decays, and the blank stays stable |
| Isothermal titration calorimetry (ITC) | 4 heat-flow pulses in either polarity with local baselines | Integrated pulses have consistent sign and decreasing area, and the baseline recovers |
| Differential scanning calorimetry (DSC) | Single-transition thermogram and sloping blank | Blank-corrected peak falls in the expected window with low signal outside it |
| Intrinsic differential scanning fluorimetry (nanoDSF) | 2 fluorescence intensity channels tracking a transition, optionally with common quenching | Both channels have usable intensity and the 350/330 ratio crosses its midpoint in the expected window |

The generator varies signal amplitude, offsets, noise or transition position with a reproducible seed. The policy receives the measured arrays without the scenario label. All values use dimensionless sample indices and normalized signal amplitudes. The acceptance bands belong to these invented reference controls. A held trace flags a control for review. Interpretation of an unknown analyte, kinetic constants and thermodynamic parameters requires a different task.

Multiple models of the same family share a readout simulator. Manufacturer links in `profiles.py` support identity and measurement method. They provide no calibration of these synthetic amplitudes, noise distributions or scoring bands. Hardware access, firmware behavior, optics, fluidics and timing remain untested. Some legacy instruments are listed for labs with existing units.

The Cytiva Biacore Insight API exports stored run data and evaluations through a licensed Data Integration extension. The Octet RH16 and RH96 vendor software documents an acquisition and analysis interface over RS-232 or TCP/IP. Gator Pivot and Prometheus Panta vendor pages offer automation integration with an API, with individual command contracts unverified. The profiles retain these distinctions in `api_kind` and `api_scope`. [Cytiva API guide](https://d3.cytivalifesciences.com/prod/IFU/29751155.pdf) [Octet software datasheet](https://www.sartorius.com/download/552468/octet-software-version-10-datasheet-en-sartorius-data.pdf#page=7) [Gator Pivot](https://www.gatorbio.com/instruments/gator-pivot/) [Prometheus Panta](https://nanotempertech.com/prometheus-panta/)

From the `instrument-twins` folder, run `python3 -m unittest expansion.biophysics.test_biophysics`.

## Stored Biacore results

The 6 profiled Biacore 1 and 8 series models with Insight support also expose a local adapter, `expansion.biophysics.insight.read_run_response`. It posts to the documented Get Run Data endpoint and returns the full response object. Supply the site's HTTPS base URL, the base64-encoded API token and the GetRunDataRequest object from the installed Data Integration package. The caller checks in-band errors and extracts the result using that package's DTO definitions. Transport tests use a fake connection. No licensed server or instrument was contacted. [Cytiva API guide, chapters 9 and 10](https://d3.cytivalifesciences.com/prod/IFU/29751155.pdf#page=22)
