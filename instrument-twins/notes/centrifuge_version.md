# Agilent Microplate Centrifuge version comparison

The [Agilent ActiveX 8 guide, PDF pages 16 and 17](https://www.agilent.com/cs/library/usermanuals/public/G5405-90003_R00_CentrifugeActiveX_UG_S_EN.pdf#page=16)
documents two string getters, `GetActiveXVersion` and `GetHardwareVersion`.
The second requires an initialized profile. Its signature and Visual Basic
example agree. A different spelling in the C++ example is never tried.
The [Agilent name change table](https://www.agilent.com/cs/library/usermanuals/public/G5415-90034_DDUG_EN.pdf#page=3)
links the older VSpin name to the Microplate Centrifuge. The two Hall records
are distinct catalog entries and may represent the same product lineage.

The host must confirm the profile, physical label, generated dispatch and
class GUIDs independently and supply an already initialized session, isolated
with a host deadline. No Windows setup or profile selection is implemented.
The installed type library must expose the two documented methods. This
comparison accepts only exact numeric dotted strings. Their format in the
fixtures is illustrative. The hardware version is distinct from firmware.
A timeout, changed handle, unsupported version or error ends the check.
Neither getter verifies a unit serial, motion, readiness or performance.

Run `python3 -B -m unittest tests.test_centrifuge_version` from
`instrument-twins`. Both reported pairs and every error are simulated.
