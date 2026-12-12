# Analytical chemistry reference traces

Select an instrument, scenario and seed with the expansion runner. Each profile maps an exact instrument model to a family-specific synthetic acquisition and a check an operator might perform on a reference trace. Model identity seeds the deterministic nuisance variation. Models in the same family share the physics approximation, axis and acceptance limits. Vendor links in the catalog establish the model and interface evidence.

| Family | Observable | Failures exercised | Limits of the fixture |
| --- | --- | --- | --- |
| Optical spectrometer | Reference line on a 485 to 515 nm display grid | Displaced line, attenuation, detector clipping | A simulated visible-range configuration. Native pixel counts, spectral response, dark current and optics depend on the installed configuration. |
| Potentiostat | Current versus potential across an ideal resistive dummy load | Open circuit, gain error, offset | The fixture covers one channel and a single resistor. Firmware protocols, impedance spectra and electrochemical kinetics are outside the model. |
| Differential scanning calorimeter | Heat-flow transition versus temperature | Displaced or weak transition, drifting baseline | The reference area is in mW times degrees C. Enthalpy requires time and mass information. |
| Thermogravimetric analyzer | Mass versus temperature for a single sigmoidal loss step | Incorrect loss, shifted midpoint, mass rebound | The invented step approximates a trace for integrity checks. It carries no material or decomposition kinetics. |
| Rotational rheometer | Stress versus shear rate for a reference of 0.50 Pa.s | Apparent slip, stress bias, viscosity bias | The observable is reported stress. Torque conversion, geometry, loading and temperature control require separate evidence. |
| Liquid chromatograph | Two detector-response peaks versus retention time | Retention shift, poor separation, missing second peak | A downstream detector is assumed. Detector response uses arbitrary units. The pair represents a reference mixture without compound identities. Fluidics, acquisition timing and native data formats require separate models. |

Every family also exercises a missing sample, a trace from a different instrument, and two passing cases with different signal variation. Cases sharing one template and different seeds are repeated draws. The scorer checks the source identity, both axis labels, sample grid and measured signal. Limits here apply exclusively to the invented reference acquisitions.

## Interface evidence

OceanDirect names the spectrometers and compatible software and FPGA versions. PalmSens lists its models and minimum firmware versions in its .NET SDK compatibility table. Both entries describe a callable path. [OceanDirect technical note](https://www.oceanoptics.com/wp-content/uploads/2024/10/HighSpeedAveragingMode_SNR-Tech-Note-rev2.2_March2023.pdf#page=16) and [PalmSens SDK compatibility](https://dev.palmsens.com/wpf/latest/installation.html).

The eight Waters systems have a documented vendor CDS acquisition route. The catalog records that route separately while the exact-model external API investigation stays open. TA Instruments advertises a REST API for three Discovery families. The precise model, installed software and enabled API still need confirmation for the selected units. The SCIEX, Shimadzu and Anton Paar rows also have open exact-model API checks. [Waters analytical driver pack](https://help.waters.com/content/dam/waters/en/support/releasenotes/2025/715009098/715009098v01.pdf#page=9) and [TA Instruments TRIOS](https://www.tainstruments.com/trios-software/).

Run the regression suite from the repository root with `python3 -m unittest expansion.chemistry.test_chemistry`. It includes a gain fault constructed directly from each passing waveform, separately from the simulator's fault implementations.

## OceanDirect spectrum readback

All seven Ocean Optics profiles point to `oceandirect.read_pixel_spectrum`. An operator who has already selected and configured the device supplies its SDK handle, expected serial number and native pixel count. The adapter verifies the serial, requests one formatted spectrum, checks its length and numeric values, and returns intensities in native pixel order. Its two SDK calls are documented in the vendor Python example on pages 13 and 14. Wrong-unit, incomplete, invalid, and failed reads are covered by tests with an independent fake device. [OceanDirect implementation example](https://www.oceanoptics.com/wp-content/uploads/2024/10/HighSpeedAveragingMode_SNR-Tech-Note-rev2.2_March2023.pdf#page=13).

```python
from expansion.chemistry.oceandirect import read_pixel_spectrum

result = read_pixel_spectrum(device, expected_serial=unit_serial, expected_pixels=pixel_count)
```

The simulator uses normalized signal on a synthetic wavelength grid. A physical reference comparison needs the unit's calibrated wavelength axis, acquisition metadata, reference limits and an independent measurement. No physical spectrum was acquired in these tests.
