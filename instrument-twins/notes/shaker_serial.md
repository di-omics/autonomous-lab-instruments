# Measured speed and temperature from two incubated shakers

[This reader](../drivers/readbacks/shaker_serial.py) asks for measured values only. It contains no setpoint, start, stop or profile command.

| Hall ID | Printed protocol | Request and reply |
| --- | --- | --- |
| `eppendorf-new-brunswick-innova-42` | Innova 42/42R guide M1335-0050, [Appendix A](https://wolflabs.co.uk/documents%5CEppendorf_Shaking_Incubator_Innova_42_42R_Manual.pdf#page=64) and [report commands](https://wolflabs.co.uk/documents%5CEppendorf_Shaking_Incubator_Innova_42_42R_Manual.pdf#page=69). 19200 baud by default, 8 data bits, no parity, 1 stop bit, no flow control. | `RV` and a carriage return. The shaker echoes each character, then sends tab-separated speed, temperature and further values. |
| `thermo-fisher-scientific-maxq-8000` | Manual 7010443 revision 8, [pages 1-14 and 1-15](https://knowledge1.thermofisher.com/@api/deki/files/49803/7010443r8_SHKE8000_Nov_2020_sm.pdf?revision=1#page=23). 1200 baud by default or 9600 with a board jumper, 8 data bits, no parity, 1 stop bit. | XON (`0x11`). The shaker sends one line with the timer, speed and temperature. The manual does not say whether the last two timer digits are minutes or hundredths of an hour, so the receipt keeps the printed field. |

## Before connecting

- The Innova port is off by default. Set its mode to Monitor on the COMM screen. The [manual](https://wolflabs.co.uk/documents%5CEppendorf_Shaking_Incubator_Innova_42_42R_Manual.pdf#page=38) says the shaker then answers only report requests, and `RV` is one. Use Slave only if Monitor does not answer, because Slave lets a computer fully control the shaker. Agree on the change first and set it back afterwards.
- The MaxQ sends a line one minute after power-on and every 60 minutes. XON also resets that interval, and it resumes output if someone had paused it. Tell the owner if a printer or logger shares the port.
- Open the port with finite timeouts and with software flow control disabled. Otherwise the host driver can swallow XON.
- The readers stop at the first wrong echo or malformed line. A session allows one attempt. Neither reply identifies the unit.

For a first physical check, compare one reading with the display. Use an independent thermometer and a tachometer or strobe before making any claim about accuracy.
