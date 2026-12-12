# Imaging reference acquisitions

These 28 instrument profiles map four off-instrument QC exercises. The existing hall includes the original IVIS Spectrum, Vevo 3100 and ImageXpress Confocal HT.ai, which are keyed by their existing hall IDs. The other 25 have separate model identities. For example, Revvity lists a distinct part number for each of the five Lumina models and the SpectrumCT 2. The base Vevo F2 and IVIS Spectrum 2 are already mentioned in older hall family notes and are omitted from this expansion. [Revvity model comparison](https://www.revvity.com/category/optical-imaging)

| Acquisition | Profiles | What the scorer can observe |
| --- | ---: | --- |
| Light-sheet stack | 7 | Five planes of a reference grid. Contrast falls with depth and varies by acquisition. Two detection views are scored on MuVi SPIM and Papilio5D. The policy checks each plane for focus loss and lateral shadows, and verifies the stack sequence. |
| Planar optical image | 9 | A compact projected spot and a matching dark frame. The policy measures the net reference signal and its centroid, and checks whether the detector clipped. |
| Ultrasound cine | 3 | A synthetic curved echo in a speckled background. The policy checks time order, the number of scan lines that resolve the reflector and median interframe movement. |
| Brightfield time lapse | 9 | A dark disk in transmitted light. The policy accepts modest radius changes and checks for missing acquisitions, loss of edge contrast and field drift. |

Every frame is 12 by 12 synthetic pixels. The tests use arbitrary intensity, tick and plane units. The detector response, optics, motion and noise are constructed examples. Two profiles with the same acquisition and view count intentionally share the same physics and policy. A passing trial establishes coverage of that reference operation. Calibration to optics, device timing, acquisition transport, hardware performance and biological outcomes all require further evidence.

The two dual-view profiles use the number of detection paths Bruker documents. For other microscopes the fixture selects a single view. All IVIS models exercise only the planar optical channel. The SpectrumCT 2 profile does not simulate CT. The ultrasound profiles exercise B-mode. The time-lapse profiles exercise a single brightfield field independently of optional fluorescence or automated plate exchange. The registry records a product reference for each model. [Bruker geometry comparison](https://www.bruker.com/en/products-and-solutions/fluorescence-microscopy/light-sheet-microscopes/faq.html) [IVIS modalities by model](https://www.revvity.com/product/ivis-spectrumct-2-imaging-system-cls158737) [Axion Omni model comparison](https://www.axionbiosystems.com/sites/default/files/resources/Axion%20Bio%20-%20Brochure%20-%20Omni.pdf#page=6)

CellXpress.ai contributes the transmitted-light monitoring step of an automated organoid platform. The test uses synthetic target images. [Manufacturer application note](https://www.moleculardevices.com/en/assets/app-note/dd/3d-biology/cellxpress-ai-for-patient-derived-crc-organoid-expansion-monitoring)

## Luxendo API and captured status

All five Bruker profiles identify a vendor-documented Luxendo microscope-control interface. The installed software version and supported commands require confirmation on each unit. For the other 23 profiles, the registry marks programmatic control as unverified. [Luxendo API](https://github.com/Luxendo/luxendo-api/blob/2e9a03cf9b2052c0ed510aaadcd1178a60b8e613/README.md)

The separate `decode_capabilities(topic, payload, expected_serial=...)` function in `luxendo.py` accepts one captured system capability announcement. It checks the addressed unit, topic and message form, and returns the reported microscope type and installed modules. Its MuVi-SPIM tests construct synthetic payloads in the published message shape. The vendor describes the messages as configuration-dependent examples. A captured capabilities message establishes what was reported at capture time. No live MQTT session or device command is part of the decoder. [Luxendo capabilities response](https://github.com/Luxendo/luxendo-api/blob/2e9a03cf9b2052c0ed510aaadcd1178a60b8e613/README.md#get-capabilities-response-microscope)

Run the family, malformed-input and decoder tests from the repository root with `python3 -m unittest expansion.imaging.test_imaging`.
