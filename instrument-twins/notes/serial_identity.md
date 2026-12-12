# Single-use serial readbacks

Each [adapter](../drivers/readbacks/serial_identity.py) accepts a `Session` around an already synchronized, dedicated `core.Transport`. The host confirms the exact model first. A session permits one exchange. The transport returns the first complete frame and can buffer later frames. The host must establish synchronization independently before every new session, including after a successful read. These protocols lack transaction IDs, so a buffered reply might be stale. No raw serial or label is returned. A match does not establish hardware qualification.

## QInstruments

The [manufacturer's integration manual 010.8](https://www.qinstruments.com/fileadmin/Article/MANUALS/Integration-manual-en.pdf) lists supported firmware families on page 2, framing and error behavior on page 6, the serial query on page 9, and order numbers on page 20. The driver accepts the nine exact articles in `Q_MODELS`. The host supplies `article_number`, `firmware` and `expected_serial` from independent records. The driver compares the reply byte for byte, including leading zeroes. The supported subset is a decimal serial of up to 32 characters. The all-zero placeholder, undocumented formats and alternate variants are excluded. The host is responsible for a quiet line and the manufacturer's timing between requests.

## Scanners

- [PyLabRobot KEYENCE source](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/keyence/barcode_scanner.py#L25-L86) names the BL-600HA and uses the motor query and two reply tokens. Only the carriage-return framing profile is accepted. This is an upstream implementation lead. Verify the installed serial configuration and the two replies with an operator. The different BL-1300 counter read remains pending.
- [PyLabRobot generic line scanner](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/generic/line_barcode_scanner/serial.py#L77-L126) reads incoming labels. The local reader accepts one complete printable ASCII test label up to 128 characters and a configured CR, LF or CRLF ending. It sends nothing. Supply a unique reference label for the session. A scanner model or unit cannot be inferred from a label.

Run `python3 -B -m unittest tests.test_serial_identity` for the virtual line tests, which use artificial split frames, timeouts and mismatches. No unit recordings were used.
