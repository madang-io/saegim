# Reference hardware and first sample

**Status** — Draft for discussion · **Date** 2026-12-09

This note chooses the boards and sensors Saegim builds against first, and the sample application they serve. The sample is flow monitoring in water pipes: first a pressurized water supply line, then a sewer line. The library itself stays general. The sample exists to give the first components a real job, real sensor data and events worth sending over DORAN.

## Why water pipes

A pipe network is a good first sample for an edge AI library that uses DORAN.

- **Events matter more than readings.** Operators care about leaks, bursts, blockages and overflow risk, not a stream of numbers. These are the events that DORAN's proposed event subscriptions ([DORAN #12](https://github.com/madang-io/doran/issues/12)) are meant to carry.
- **Several nodes must compare notes.** A leak shows as a difference between the flow entering and leaving a section of pipe. Detecting it needs one node upstream and one downstream, which exercises node-to-node exchange rather than a single sensor reporting to a server.
- **The models are small.** Classifying a short window of pressure and flow readings fits a small time-series model, which suits a small FPGA.
- **It can be prototyped safely.** A closed loop of clean water on a bench reproduces the conditions without touching a real network.

## Staged plan

### Stage 1: water supply line (pressure and flow)

A supply pipe runs full and under pressure, so the water level carries no information. Each node measures two values on the same pipe: pressure and flow rate. Both sensors fit inline and give their values directly, with no geometry to compute.

| Situation | What the nodes see |
| --- | --- |
| Leak between two nodes | Upstream flow exceeds downstream flow, and minimum night-time flow rises |
| Burst | Sudden pressure drop with a flow spike |
| Demand surge or supply shortage | Supply pressure falls steadily while flow rises |
| Sensor fault | One value changes without the change the other value should show |

### Stage 2: sewer line (level and velocity)

A sewer pipe usually runs partly full under gravity. Flow is computed from the water level, which gives the wetted cross-section, and the flow velocity. This adds a second kind of measurement and a calculation on the node.

| Situation | What the nodes see |
| --- | --- |
| Overflow risk during rain | Level rises fast |
| Blockage | Level rises while velocity falls |
| Backflow | Velocity reverses |
| Infiltration or wrong connections | Flow rises at night in dry weather |

Stage 2 reuses the microcontroller, the FPGA and the event design from stage 1, and changes only the sensors and the model.

## Boards

### Track 1: microcontroller node — ESP32-C6

- A RISC-V core supported by Espressif's official Rust tools (`esp-hal`), with Embassy for async firmware without an operating system.
- Wi-Fi, BLE and IEEE 802.15.4 on one chip, so the same board can test a wired serial link to a computer, a BLE link to a gateway and a Wi-Fi link to a peer.
- A hardware pulse counter for turbine flow sensors and an ADC for analog pressure sensors, so both stage 1 sensors connect directly.
- Development boards are cheap and widely available.

The first milestone is unchanged from the README: the board completes the three RFC-0001 exchanges with DORAN's Python implementation over a serial link. Sensor reading and events follow.

### Track 2: inference engine — iCE40 UltraPlus, with KV260 for larger experiments

- **iCE40 UltraPlus (UP5K)** is the main target. It is a small, low-power FPGA with DSP blocks and on-chip RAM, which is enough for a small time-series classifier over pressure and flow windows. An open-source toolchain (Yosys and nextpnr) builds it, which fits the Python-based HDL tools under consideration.
- **AMD Kria KV260** is used only when a model does not fit the iCE40, for example to compare model sizes or to test a larger engine before shrinking it.

The engine's first job is to classify a window of readings from one node into normal, leak, burst, demand change or sensor fault. Comparing upstream and downstream nodes happens above the engine, in the capability adapter or on the gateway.

## Sensors

| Stage | Measurement | First choice | Notes |
| --- | --- | --- | --- |
| 1 | Flow | Hall-effect turbine flow sensor | Cheap, gives pulses proportional to flow. Needs calibration against a measured volume |
| 1 | Pressure | Analog pressure transducer for water | Usually a 5 V supply with a ratiometric output, so it needs a divider for a 3.3 V ADC |
| 2 | Level | Waterproof ultrasonic distance sensor | Mounted above the channel. Sensitive to foam and condensation |
| 2 | Velocity | To be decided | Doppler ultrasonic and radar surface velocity sensors are candidates. On the bench, the pump's turbine sensor gives a reference flow |

Exact part numbers are recorded with the first board support code, once they are tested.

## Bench rig

### Stage 1

A closed loop: a reservoir, a pump with adjustable speed, a pipe run, node A (pressure and flow), a branch with a valve, node B (pressure and flow), and a return to the reservoir.

- Opening the branch valve between the nodes simulates a leak.
- Closing a valve quickly simulates a burst or a pressure transient.
- Lowering the pump speed simulates a supply shortage.
- Disconnecting or blocking one sensor simulates a sensor fault.

### Stage 2

A sloped open channel, such as a half pipe or a gutter, fed by the same pump. An ultrasonic sensor above the channel measures level, and the turbine sensor at the pump outlet gives the reference flow. Changing the pump speed simulates rain, and partly blocking the channel end simulates a blockage.

## Out of scope for now

- **Field deployment.** Real pipes sit in manholes and underground chambers with no power and no Wi-Fi coverage. Field nodes would need a long-range low-power radio such as LoRa or NB-IoT, which the ESP32-C6 does not include. This matches the gateway form in [edge-node-forms.md](edge-node-forms.md) and is planned after the bench rig works.
- **Hazardous environments.** Sewers contain flammable and toxic gases, so field hardware would need explosion-proof design and confined-space procedures. The bench rig uses clean water only.
- **Connection to real networks.** Any test on real supply or sewer pipes needs a utility or local government as a partner.

## Open questions

- Should stage 1 nodes compare flows themselves over DORAN, or report to a gateway that compares them?
- Which events and fields should the first DORAN event subscription carry for this sample?
- Is a public dataset of supply or sewer flow available to train the first model before the bench rig produces data?
