# Luxendo capability readback

The [conditional adapter](../drivers/readbacks/luxendo_status.py) checks one capability response for a host-selected Bruker Luxendo microscope. It covers four product names in the [Bruker comparison](https://www.bruker.com/en/products-and-solutions/fluorescence-microscopy/light-sheet-microscopes/faq.html).

| Catalog ID | Product |
| --- | --- |
| bruker-invi-spim-lattice-pro | [InVi SPIM Lattice Pro](https://www.dbs.nus.edu.sg/2022/07/13/cbis-lm-core-bruker-luxendo-invi-spim-lattice-pro-light-sheet-microscope/) |
| bruker-lcs-spim | [LCS SPIM](https://www.bruker.com/en/products-and-solutions/fluorescence-microscopy/light-sheet-microscopes/lcs-spim.html) |
| bruker-papilio5d | [Papilio5D](https://www.bruker.com/en/products-and-solutions/fluorescence-microscopy/light-sheet-microscopes/papilio5d.html) |
| bruker-trulive3d-imager | [TruLive3D Imager](https://www.bruker.com/en/products-and-solutions/fluorescence-microscopy/light-sheet-microscopes/trulive3d-imager.html) |

## Evidence and limits

[Luxendo documents a family-wide MQTT interface](https://github.com/Luxendo/luxendo-api/blob/2e9a03cf9b2052c0ed510aaadcd1178a60b8e613/README.md#L27-L49) and [one capability query and reply](https://github.com/Luxendo/luxendo-api/blob/2e9a03cf9b2052c0ed510aaadcd1178a60b8e613/README.md#L73-L127). Its example describes a MuVi-SPIM. No captured reply for these four models was available. The product names in the table do **not** establish the exact firmware tokens. Before any use the host must independently verify that its installed LuxLogger trace matches this contract, including the exact topic, message layout and scope token. Unsupported spellings or layouts require review. The serial comes from the topic. A message alone cannot authenticate the sender, establish readiness or confirm any physical action.

## Contract

The caller provides an exclusive [Eclipse Paho Python client](https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html) with an active network loop, a confirmed subscription to this unit’s system replies, and no other callbacks, pending replies, concurrent queries or reconnects. Keep the calling thread separate from the network thread. The adapter neither establishes a session nor changes subscriptions. Its only outgoing message is the fixed capability inquiry. It sends no acquisition or configuration changes.

Call `read_status(client, hall_id=key, host_confirmed_hall_id=operator_key, expected_serial=label, expected_scope=observed_token, timeout_s=5)`. The independently recorded token must match the full product name up to case, spaces and hyphens. The returned token must match the recorded token exactly. The adapter checks the [Paho 2.1.0 receive timestamp and flags](https://github.com/eclipse-paho/paho.mqtt.python/blob/v2.1.0/src/paho/mqtt/client.py#L4091-L4145) and fails on a retained, duplicate-flagged, malformed, late or ambiguous reply. The receive timestamp reflects local packet processing. The example protocol lacks a request identifier, so a delayed or unsolicited packet arriving within the window can still pass. The host must enforce its own deadline on the transport.

Run `python3 -B -m unittest tests.test_luxendo_status -v` from the instrument-twins directory. All payloads and tokens are synthetic. No broker or instrument was contacted.
