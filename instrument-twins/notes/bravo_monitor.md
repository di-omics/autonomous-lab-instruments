# Bravo component comparisons

## Orbital shaker, high-speed option only

[Reader](../drivers/readbacks/bravo_monitor.py) · [Offline tests](../tests/test_bravo_monitor.py)

Agilent's [parts table on page 31](https://www.alpaqua.com/wp-content/uploads/2025/06/C0011-5991-0369en.pdf#page=31) distinguishes the standard G5431B/H from option 001 with a Teleshake 1536. The [manufacturer's catalog](https://www.agilent.com/cs/library/catalogs/Public/5991-0369EN.pdf#page=31) warns that components can be customized. The option number alone is insufficient. The host must separately identify the installed component and verify that a compatible metadata exchange exists.

On two preidentified receive-only copies, observe one information request and its reply. The [Bravo framing reference](https://github.com/kelsorj/pyBravo/blob/c035915022a2732c8cfa2085864554ec1eb86e62/pybravo/accessories/teleshake.py#L175-L181) uses address one. The [component field reference](https://github.com/OSLA-project/Teleshake-1536/blob/1bb4914478386c760d3cddc06fe8d514bbac2ca1/src/sila2_driver/thermoscientific/teleshake1536/api/teleshake.py#L153-L158) and [frame layout](https://github.com/OSLA-project/Teleshake-1536/blob/1bb4914478386c760d3cddc06fe8d514bbac2ca1/src/sila2_driver/thermoscientific/teleshake1536/api/frame.py#L33-L128) describe a comparison value and status bits. The reader rejects a different address or identifier, checksum failure, movement, debug mode, an error, or a missing or ambiguous response.

The interface cannot send a query or start a shaker. The available sources do not establish that an Agilent controller emits this exchange or that the comparison value uniquely identifies a unit. A local confirmation of the field's meaning and capture format is required. No evidence for the standard variant, motion or physical performance follows. The [separate standalone comparison](controller_identity.md#teleshake-1536) uses address zero and is never used as a fallback here.

## Vacuum filtration, confirmed pump kit only

The [Bravo catalog, page 19](https://www.alpaqua.com/wp-content/uploads/2025/06/C0011-5991-0369en.pdf#page=19) distinguishes the pump kit from option 001 with valves. [Page 20](https://www.alpaqua.com/wp-content/uploads/2025/06/C0011-5991-0369en.pdf#page=20) lists a CVC 3000 on the Agilent pump package. [Page 31](https://www.alpaqua.com/wp-content/uploads/2025/06/C0011-5991-0369en.pdf#page=31) identifies the pump family. Only a host-confirmed G5432B/G pump configuration with the G5498B/G option 027 package and the named controller qualifies. A valve-only station, a different pump, VACUU SELECT or unverified wiring is out of scope.

The observer uses the [existing CVC version parser](../drivers/vacuubrand_cvc3000.py) against one already occurring exchange on two isolated mirrors. It never writes to the controller or changes its mode. The normal test takes its reply from the [CVC twin](../twins/vacuubrand_cvc3000.py) in a compatible configuration. The default simulated mode provides no such reply. Missing evidence, unexpected format and revision changes are holds. The test says nothing about the manifold or vacuum performance.

## Reproduce

Run `python3 -B -m unittest tests.test_bravo_monitor` inside the instrument-twins directory. All frames in the tests are fictional.
