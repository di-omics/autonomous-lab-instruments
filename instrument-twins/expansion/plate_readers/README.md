# Absorbance reference plates

This panel maps one synthetic 96-well reference-plate check onto 37 existing hall models with documented absorbance detection. Every model assumes an installed absorbance configuration and a compatible wavelength setting. The Paradigm requires the absorbance cartridge. Each profile links its supporting read-mode reference and records separately verified control evidence, where available. The archive-hosted legacy BioTek PowerWave X manual and PerkinElmer EnSight specifications identify the source manufacturer in the document. [Paradigm cartridge](https://www.moleculardevices.com/sites/default/files/en/assets/data-sheets/br/absorbance-spectramax-detection-cartridges.pdf#page=2) [Gen5 driver compatibility](https://automation.help.agilent.com/AutomationSolutionsKB14/BioTek%20devices/DDList_vw14.1.html)

A frozen asymmetric reference assigns one synthetic absorbance to each of 96 well addresses at 450 nm. The simulator varies incident light, detector dark counts and per-well read noise. The optical measurement uses the negative base-10 logarithm of normalized transmission. Each export contains the requested instrument, plate, wavelength, unit, acquisition token, capture tick and keyed readings.

| Expected action | Cases |
| --- | --- |
| Accept | Fresh conforming export, shuffled row order, or a small permissible optical offset. |
| Hold | A 180-degree rotation, 2 swapped wells, edge-row bias, uniform bias, cached acquisition token, timestamp before the request, a missing well, wrong wavelength, or wrong reference plate. |

The scorer checks freshness, identity, completeness, each well's error and the average signed bias. A swap preserves the OD histogram and plate mean while assigning values to the wrong wells. The uniform-bias fixture keeps every well individually within tolerance and fails the plate-level bias check. A request token binds the export within the synthetic fixture. Real export authenticity, optical settings, calibration and event provenance require independent evidence.

The 37 profiles share one fixture and one decision policy. Vendor file parsing, on-device commands and calibration are outside this panel. Acceptance bands and the reference map are invented fixtures. The synthetic plate and scorer do not implement any manufacturer's validation product. The recorded F200 PRO connector supports reader control but its author reports an unsuccessful absorbance attempt on the tested configuration. [F200 PRO connector scope](https://github.com/kaisei0316/tecan-infinite-connector/blob/30ab72f27503a47809c2f1e8c38f0131d54c7d8c/README.md) [Example vendor absorbance validation products](https://www.moleculardevices.com/sites/default/files/en/assets/data-sheets/br/spectratest-validation-packages.pdf#page=3)

Run `python3 -m unittest expansion.plate_readers.test_plate_readers` from the `instrument-twins` folder.
