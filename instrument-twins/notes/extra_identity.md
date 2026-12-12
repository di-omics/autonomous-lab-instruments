# Read-only inventory on separate PyLabRobot review snapshots

These three optional bindings require a trusted, already selected host handle from the exact source file linked below. Each source was read separately from the main PyLabRobot pin. These PR versions may be unavailable in a standard installation. The adapter checks the qualified class and the SHA-256 of the method's source file before calling the getter. This checks compatibility of source bytes. It cannot authenticate installed code or the physical device.

- [HighRes MicroServe](https://github.com/PyLabRobot/pylabrobot/blob/f472ef851b534135ce45629413ca76536960f9df/pylabrobot/high_res/micro_serve/micro_serve.py#L418) returns a firmware string.
- [Hamilton MPE2](https://github.com/PyLabRobot/pylabrobot/blob/eed384e76f803528048c6840c7ffbc0985a8616e/pylabrobot/hamilton/mpe2/mpe2.py#L624) returns the controller version.
- [Beckman Coulter Biomek i7](https://github.com/PyLabRobot/pylabrobot/blob/a951009521e5c8e009b033d4cf64ed23fb91084a/pylabrobot/beckman_coulter/biomek_i7/driver/master.py#L370) reads a cached chassis serial for comparison against a host-supplied label. The cache may be stale. Serial numbers are omitted from the receipt.

The usage contract requires an independently confirmed Hall ID. The firmware parser accepts only a compact version with optional v prefix, a leading digit and alphanumeric or dot, dash and underscore characters. The serial parser accepts 3 to 64 ASCII identifier characters with a digit. These conservative local rules may reject valid devices. Only synthetic SDK doubles were exercised. The tests check refusal of a mismatched implementation before substituting a source digest for in-memory responses. No hardware qualification, setup or control.
