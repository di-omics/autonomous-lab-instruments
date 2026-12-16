# Mechanical reference fixtures

The registry assigns one reference operation to each of 201 hall IDs across liquid handling, dispensing and washing, plate logistics, arms and rails, storage, thermal and shaking equipment, and incubation. Each row identifies the instrument type, the selected test family and a source retained from the pinned hall. A controller, loader or reader accessory has its own row. The passive magnetic blocks use a separate placement fixture. [Instrument mappings](models.tsv)

The 29 fixture families share 4 state models.

| State model | Physical or external evidence | Persistent fault |
| --- | --- | --- |
| Mass transfer | A normalized inert portion measured across receiver, spill collector and untransferred charge. Washers expose residual tracer and drain capture. | A diverted portion or retained tracer persists after the instrument indicates completion. |
| Scalar response | An external gauge, optical pickup or temperature probe measures one axis, frequency, pressure or temperature. Motion is stroke limited, rotary speed has inertia and thermal settling follows a first-order response. | An offset equilibrium or obstruction keeps the external observation outside the fixture tolerance. |
| Identity and location | An independent mark identifies the carrier at handoff, the chip at the access station, a printed tag or the reference module associated with a selected slot. | The neighboring identity is presented, printed or decoded. |
| Closure | 4 physical witness positions report contact at the rim of a dummy cap, lid or film. | A single witness remains in the opposite state after cycling. |

Each world begins with one fixture request in progress or completed. Observing the front-panel or fixture indication preserves time. Advancing one virtual service interval changes physical state. Inspection reads the simulated external witness. A transient fault settles in one interval. A persistent fault remains after repeated advances. Sensor offsets, tolerances, service intervals and actuator dynamics are invented. An operation profile's source supports model identification and selection of the test. A bench record and independent measurement are required to estimate performance of a particular unit.

Run `python3 -m unittest fleet.mechanical.test_mechanical` from the `instrument-twins` folder.
