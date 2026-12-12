# OT-2 attached module identity

The [adapter](../drivers/readbacks/ot2_modules.py) reads the module inventory of an already connected, host-selected OT-2. The host independently confirms the catalog entry, controller, exact model token and module serial. Only a matching type, generation and unique serial pass. No raw module identifiers, deck state or process parameters are returned. A controller inventory match cannot establish a live physical connection to the module, slot placement or operational readiness.

The pinned [OT-2 method](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/opentrons/ot2/ot2.py#L120-L123) issues a [GET inventory request](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/opentrons/api.py#L77-L79) and yields [ModuleInfo records](https://github.com/PyLabRobot/pylabrobot/blob/757081535b9897dc0de94cd946c90e6ee9ab6d18/pylabrobot/opentrons/types.py#L62-L87). The vendor's [robot-server model definitions](https://github.com/Opentrons/opentrons/blob/c449f1b9ee5be4da8c9bcc75193ecf168209893a/robot-server/robot_server/modules/module_models.py#L81-L105) and [module types and generations](https://github.com/Opentrons/opentrons/blob/c449f1b9ee5be4da8c9bcc75193ecf168209893a/api/src/opentrons/hardware_control/modules/types.py#L261-L328) define the identifiers. The installed server must expose all required identity fields. The supported serial subset uses 2 to 64 letters, digits, dots, underscores or hyphens with a leading alphanumeric character and a nonzero digit.

| Catalog label | Required model |
| --- | --- |
| Magnetic Module | `magneticModuleV1` or `magneticModuleV2` |
| Magnetic Module GEN1 | `magneticModuleV1` |
| Magnetic Module GEN2 | `magneticModuleV2` |
| Heater-Shaker Module GEN1 | `heaterShakerModuleV1` |
| Thermocycler Module | `thermocyclerModuleV1` or `thermocyclerModuleV2` |

The grouped magnetic entry overlaps the two generation-specific entries. No support is inferred for the passive Magnetic Block, OT-One or other controllers. This readback does not load a module or start a run. Use `python3 -B -I run.py test test_ot2_modules` for the offline contract tests.
