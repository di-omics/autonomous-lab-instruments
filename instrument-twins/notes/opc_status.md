# OPC DA status checks

These [readbacks](../drivers/readbacks/opc_status.py) stop at the monitoring
server. The caller must confirm the exact model and its exclusive mapping,
hold a read-only session, enforce a native call deadline and synchronize
clocks. No server creation, group changes, browsing, control writes, software
installation or hardware validation. A pass conveys neither instrument
identity nor permission to start work.

## Cytiva ÄKTA avant, go and pure

For the [UNICORN family](https://d3.cytivalifesciences.com/prod/IFU/29117084.pdf#page=10)
this route requires the separately installed [UNICORN DA 2.05A System1
server](https://cdn.cytivalifesciences.com/api/public/content/digi-37039-pdf#page=36)
and the [read-only connection item](https://cdn.cytivalifesciences.com/api/public/content/digi-37039-pdf#page=70)
in the 7.6 manual. The reference documents a software interface. Availability
on any individual instrument or license is unverified. Integer zero means the
server reports connected. Partial, disconnected and malformed responses fail.
This flag does not assess the hardware, its operation or results.

## Sartorius ambr 15 cell culture and ambr 250 high throughput

The [ambr 15 software option](https://shop.sartorius.com/in/p/ambr-15-cell-culture/M-ambr-15-cell-culture-systems)
and [ambr 250 interface reference](https://www.sartorius.com/resource/blob/291640/dfeca2c0b90404163ef69525e328fa8f/data-biopat-mfcs-win-sbi2040-e-data.pdf#page=2)
identify Kepware as an intermediary. This conditional reader requires a
separately confirmed KEPServerEX v6 **classic DA** endpoint, an exclusive device
mapping, and three existing device-level [system tags](https://support.ptc.com/help/kepware/kepware_server/en/kepware/server/system-tags.html).
An OPC UA endpoint alone does not qualify. Neither cited reference establishes
a live DA installation, model mapping or an instrument-side signal.

The caller passes a tuple of the enabled, simulation and error items in that
order. The reader expects enabled true, simulation false and error false.
A simulated gateway can return good quality, so quality alone is insufficient.
The reads are sequential, not atomic. They describe only gateway flags.
No instrument measurements, control settings or writes are involved.

## Common contract

Use existing early-bound [OPC Automation 2.02 items](https://cht.nahua.com.tw/opcserver/opcauto/opcda20_auto.pdf#page=97)
from the standard type library. Each item must expose the
[device-source read](https://cht.nahua.com.tw/opcserver/opcauto/opcda20_auto.pdf#page=76)
as a single value, quality and timestamp tuple. Unsupported wrappers,
changed handles, a different build or group, ambiguous quality, missing time
zones, future samples and stale samples all fail. The host supplies its own
maximum sample age within the adapter's 1 to 60 second software range. These
limits are simulator policy. A server may retain the timestamp of an unchanged
value, which can produce conservative rejections.

The [tests](../tests/test_opc_status.py) use in-memory doubles with fictitious
nodes and versions. Neither the Windows wrapper nor either server has been
tested against an installation.
