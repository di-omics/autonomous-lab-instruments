# PAA KX2 barcode reader firmware check

Hall id: paa-kx2-onboard-barcode-reader

Catalog entry `paa-kx2-onboard-barcode-reader` refers to the optional serial reader.
This slice requests its firmware version over a dedicated, single-owner serial
connection. PyLabRobot documents 9600 baud, 8-N-1 and disabled RTS/CTS. The pinned
implementation sends the firmware query as an ESC-prefixed ASCII command with CRLF,
reads through CR, and waits at most five seconds for the reply. The adapter treats
the version as opaque printable text and requires a resynchronized transport after
an incomplete or malformed read.
[PyLabRobot serial guide](https://docs.pylabrobot.org/stable/user_guide/paa/kx2/barcode-reader.html#connect) ·
[Pinned firmware implementation](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/paa/kx2/barcode_reader.py#L49-L74)

```sh
python3 -I run.py test test_kx2_barcode_version
```

The loopback checks a valid reply, an empty reply, malformed bytes and a late or
missing reply. `SIM 2.4` is a synthetic fixture. The catalog identity and response
format should be verified on the exact installed reader before any hardware claim.
For a host check, record the reader model and installed configuration and compare
the observed firmware readback with the version reported separately by the
operator's vendor utility or service record. Physical verification is pending.
