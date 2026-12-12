# Case 101: water pipe flow monitoring

**Status** — Draft for discussion · **Date** 2026-12-09

This case is Saegim's first sample: flow monitoring in water pipes, first a pressurized water supply line, then a sewer line. It runs on the shared boards described in [the reference hardware overview](../README.md). The library itself stays general. The sample exists to give the first components a real job, real sensor data and events worth sending over DORAN.

## Why water pipes

A pipe network is a good first sample for an edge AI library that uses DORAN.

- **Events matter more than readings.** Operators care about leaks, bursts, blockages and overflow risk, not a stream of numbers. These are the events that DORAN's proposed event subscriptions ([DORAN #12](https://github.com/madang-io/doran/issues/12)) are meant to carry.
- **Several nodes must compare notes.** A leak shows as a difference between the flow entering and leaving a section of pipe. Detecting it needs one node upstream and one downstream, which exercises node-to-node exchange rather than a single sensor reporting to a server.
- **The models are small.** Classifying a short window of pressure and flow readings fits a small time-series model, which suits a small FPGA.
- **It can be prototyped safely.** A closed loop of clean water on a bench reproduces the conditions without touching a real network.

## System structure

```mermaid
flowchart TB
    subgraph rig["Bench rig"]
        direction LR
        pump["Pump loop<br/>reservoir and pump"] --> a["Node A<br/>upstream"]
        a --> valve["Leak valve<br/>simulated leak"]
        valve --> b["Node B<br/>downstream"]
    end

    subgraph every["Inside every node: node A, node B, …"]
        direction LR
        sensors["Sensors<br/>pressure and flow"] --> mcu["ESP32-C6<br/>reads, rules, DORAN"]
        mcu <-->|SPI| engine["iCE40 engine<br/>classifies windows"]
    end

    a -.- every
    b -.- every
    mcu -->|"DORAN events from each node"| gateway["Gateway or computer<br/>compares the nodes"]
    pipeline["Model pipeline<br/>simulate, train, quantize, size"] -.->|weights| engine
```

Every node is built the same way. Its microcontroller reads the sensors, applies simple rules such as catching a sensor stuck at one value, passes each window of readings to the engine, and sends the engine's verdict as a DORAN event. Deciding where a leak is happens above the nodes: the gateway compares what node A and node B report. The engine's weights come from the [model pipeline](../../../pipelines/case-101-water-pipe-example/README.md), which also checks that the model fits the chip.

## Why a model instead of fixed thresholds

Water networks are usually monitored with fixed thresholds, such as an alarm when pressure falls below a set value, with readings streamed to a central system. A small model at the node improves on that in four ways:

- **It reads the shape of a change, not a single value.** A threshold sees that pressure fell, but not why. Over a 64-second window, a burst, a leak and a rise in demand look different, and the first model tells them apart in more than 98 % of simulated windows.
- **It raises fewer false alarms.** A low threshold fires whenever demand peaks, and a high one misses small leaks. A model learns what normal variation looks like.
- **It decides at the node and sends only events.** Instead of streaming raw readings, a node sends events such as a suspected leak. This saves radio time and battery in places like manholes, and the node keeps judging while its connection is down.
- **It adapts by retraining, not by rewriting rules.** For a new site, the pipeline retrains on that site's data and checks again that the model fits the chip and runs in time, so nobody has to retune thresholds by hand.

Thresholds and rules still have a place. A stuck sensor is better caught by a rule than by the model, so each node combines both. A model also needs real data, which the Rev 0 bench rig will provide, and its decisions are harder to explain than a threshold's, so its events should carry the readings that led to them.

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

## Boards used

This case uses the shared boards without changes.

- **ESP32-C6:** the pulse counter reads the turbine flow sensor, and the ADC reads the analog pressure sensor, so both stage 1 sensors connect directly.
- **iCE40 UltraPlus:** the engine's first job is to classify a window of readings from one node into normal, leak, burst, demand change or sensor fault. Comparing upstream and downstream nodes happens above the engine, in the capability adapter or on the gateway.

## Sensors

| Stage | Measurement | First choice | Notes |
| --- | --- | --- | --- |
| 1 | Flow | Hall-effect turbine flow sensor | Cheap, gives pulses proportional to flow. Needs calibration against a measured volume |
| 1 | Pressure | Analog pressure transducer for water | Usually a 5 V supply with a ratiometric output, so it needs a divider for a 3.3 V ADC |
| 2 | Level | Waterproof ultrasonic distance sensor | Mounted above the channel. Sensitive to foam and condensation |
| 2 | Velocity | To be decided | Doppler ultrasonic and radar surface velocity sensors are candidates. On the bench, the pump's turbine sensor gives a reference flow |

Exact part numbers are recorded with the first board support code, once they are tested. [Model pipeline](../../../pipelines/case-101-water-pipe-example/README.md) · [Rev 0 parts list](rev0-parts.md) · [Rev 1 node carrier requirements](rev1-carrier-requirements.md)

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

- **Field deployment.** Real pipes sit in manholes and underground chambers with no power and no Wi-Fi coverage. Field nodes would need a long-range low-power radio such as LoRa or NB-IoT, which the ESP32-C6 does not include. This matches the gateway form in [edge-node-forms.md](../../edge-node-forms.md) and is planned after the bench rig works.
- **Hazardous environments.** Sewers contain flammable and toxic gases, so field hardware would need explosion-proof design and confined-space procedures. The bench rig uses clean water only.
- **Connection to real networks.** Any test on real supply or sewer pipes needs a utility or local government as a partner.

## Open questions

- Should stage 1 nodes compare flows themselves over DORAN, or report to a gateway that compares them?
- Which events and fields should the first DORAN event subscription carry for this sample?
- Is a public dataset of supply or sewer flow available to train the first model before the bench rig produces data?
