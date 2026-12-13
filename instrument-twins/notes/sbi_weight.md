# One weight from a Sartorius laboratory balance

[This reader](../drivers/readbacks/sbi_weight.py) sends the SBI print request `ESC P` once and parses one net weight. It sends no tare, zero, calibration or draft-shield command. A balance setting can still tare after a print, so check item 5 below first.

| Hall ID | Evidence | What to confirm on the unit |
| --- | --- | --- |
| `sartorius-cubis-ii-mca225s` | The MCA manual lists this model, the [port menus](https://cdn.shopify.com/s/files/1/0489/6990/8374/files/MCA224SU-S00_Manual.pdf#page=59) and [`ESC P`](https://cdn.shopify.com/s/files/1/0489/6990/8374/files/MCA224SU-S00_Manual.pdf#page=61). It does not print the record layout. | Model on the nameplate, port protocol and output format. |
| `sartorius-cubis-ii-mca6202s` | The same manual names the 6202 only in its FCC type series (PDF page 104). It is not in the model list or the technical data. | That this model offers the SBI protocol at all. |
| `sartorius-secura-224-1s` | The Secura manual prints the [record layout](https://www.bsilab.com/wp-content/uploads/2021/04/User_Manual_for_Sartorius_Secura__Quintix_and_Practum_Series_1400618393.pdf#page=83) and the [command table](https://www.bsilab.com/wp-content/uploads/2021/04/User_Manual_for_Sartorius_Secura__Quintix_and_Practum_Series_1400618393.pdf#page=87). | Model on the nameplate and the PC-SBI setting. |

The parser uses the 16 and 22 character layouts from the Secura manual. Applying them to the Cubis II is an assumption until a reply is captured.

## Settings that must be changed on the balance first

These are configuration changes, so the owner has to agree to them. Record the old values and restore them afterwards.

1. **Protocol.** On the MCA models the RS-232 and USB-B ports are off by default. Set the port in use to SBI. The RS-232 defaults are 9600 baud, 8 data bits, odd parity, 1 stop bit and hardware handshake.
2. **Output: with stability.** The MCA default is without stability, which can return a moving weight.
3. **Automatic output: off.** This is the MCA default. Check it on the balance. On an older Cubis MSE, `ESC P` stopped a running automatic output until the next zero, tare or front-panel restart, and this reader cannot detect a slow one.
4. **Format.** The MCA default includes the ID code header. Pass `with_header=True` for that layout. Without the header the record does not say whether the value is net or gross, so the receipt calls it `displayed_grams`.
5. **Tare after print: off.** The Secura menu Setup, Printout, Manual print can [tare the balance after printing](https://www.bsilab.com/wp-content/uploads/2021/04/User_Manual_for_Sartorius_Secura__Quintix_and_Practum_Series_1400618393.pdf#page=31), and `ESC P` is a print command. Turn the ISO/GLP printout off as well, because its header line is not a weight. Look for equivalent options on the Cubis II.

```python
from drivers.readbacks.sbi_weight import Session, read_weight

session = Session(port, host_confirmed_hall_id="sartorius-cubis-ii-mca225s",
                  with_header=True, stable_output=True, automatic_output_off=True,
                  tare_after_print_off=True)
receipt = read_weight(session, hall_id="sartorius-cubis-ii-mca225s")
```

Supply an open pySerial port with finite read and write timeouts. Each session allows one attempt, because a late reply carries no request identifier. A reply without a unit is rejected as unsettled. The open [sartoriuslib](https://github.com/GraysonBellamy/sartoriuslib) project reports that behavior on an older Cubis MSE.

For a first physical check, read a certified weight, compare the result with the display and the certificate, and keep the raw reply.
