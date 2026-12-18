# Quantos Q2 front panel

[Diagnostic](../drivers/readbacks/quantos_panel.py) · [Offline checks](../tests/test_quantos_panel.py) · [Q2 serial driver, lines 70 to 79](https://github.com/cooper-group-uol-robotics/mettler_toledo_quantos_q2/blob/a64e76944c88f6605233d568a1509146fe5bbeed/mettler_toledo_quantos_q2_driver/src/mettler_toledo_quantos_q2_driver/quantos_serial_driver.py#L70-L79)

The hall lists the Quantos family. This route is restricted to a host-confirmed
**Quantos Q2** with the cited serial interface. The earlier QB1 lead is separate.

The driver documents the front panel query, selects the fourth integer from the
response and uses 99 for a parse failure. It does not give an authoritative table
of status codes or an example capture. This reader requires the host to supply an
independently reviewed good response and its token before it will issue one query.
Only an exact reply from a restricted parser subset matches. The optional A field
and short unsigned integers in the tests are examples of the parser boundary,
not measured or authoritative reply formats. Other formats require review.
No callbacks for other commands, no retries and no interpretation of door position.

A matching response only records byte agreement. It does not identify a unit,
validate the physical door, verify a balance reading or authorize operation.
Independent Q2 evidence and hardware tests remain outstanding.
