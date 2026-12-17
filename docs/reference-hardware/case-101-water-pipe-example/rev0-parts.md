# Case 101 · Rev 0 parts list

**Status** — Draft for discussion · **Date** 2026-12-17

Rev 0 proves stage 1 of [case 101](README.md) on development boards before a custom board is ordered. It builds the closed water loop with two nodes, A upstream and B downstream, and checks that each node reads pressure and flow correctly.

Sensors, the pump and the valves are chosen so they carry over to the Rev 1 carrier board unchanged. Prices are recorded when parts are ordered.

## Per node (order two sets)

| Part | Example | Qty | Purpose | Carries over to Rev 1 |
| --- | --- | --- | --- | --- |
| Microcontroller board | Espressif ESP32-C6-DevKitC-1-N8 | 1 | Runs the node firmware | No. Rev 1 uses the ESP32-C6-WROOM-1 module |
| FPGA board | 1BitSquared iCEBreaker v1.1, with an iCE40 UltraPlus UP5K in the 48-pin SG48 package | 1 | Runs the inference engine. Connects to the microcontroller over SPI through a Pmod port | Yes. The Rev 1 carrier connects to it through its Pmod header |
| Pressure transducer | Stainless water pressure sensor, G1/4 thread, 5 V supply, 0.5–4.5 V output | 1 | Line pressure | Yes |
| Flow sensor | Hall-effect turbine sensor for 1/2" pipe, such as the YF-S201 type | 1 | Flow rate as pulses | Yes |
| Resistors | 1 % metal film, values set by the divider calculation | Set | Scale the 5 V sensor signals for the 3.3 V inputs | Values carry over |
| Capacitors | 100 nF and 1 µF ceramic | Set | Filter the analog input and decouple sensor supplies | Values carry over |
| Breadboard and jumper wires | — | 1 | Wiring for Rev 0 | No |

## Shared rig

| Part | Example | Qty | Purpose |
| --- | --- | --- | --- |
| Pump | 12 V DC diaphragm pump with 1/2" or 3/8" ports | 1 | Pressurizes the loop. Speed set by PWM |
| Pump driver | Logic-level N-channel MOSFET module with a flyback diode | 1 | Lets node A set the pump speed |
| Leak valve | 12 V normally closed solenoid valve, 1/2" | 1 | Opens a leak between the nodes on command, so tests are repeatable |
| Valve driver | Same MOSFET module | 1 | Lets a node or the test computer open the leak valve |
| Manual valves | 1/2" ball valves | 3 | Branch leak, downstream restriction and drain |
| Tubing and fittings | 1/2" hose, barbs, G1/4 tee for each pressure sensor, clamps | Set | Pipe run |
| Reservoir | Food-safe plastic container with a lid | 1 | Holds the loop's water |
| Power supply | 12 V adapter, rated for the pump and valve current with margin | 1 | Pump and valve |
| 5 V supply | 12 V to 5 V buck module | 1 | Sensor supply |
| Measuring jug | Graduated, 1 L or more | 1 | Calibrates the flow sensors |
| Spare microcontroller board | Espressif ESP32-C6-DevKitC-1-N8 | 1 | Replaces a damaged board, or runs a gateway on the bench |

## Industrial interface check (optional)

These parts let Rev 0 also test the industrial signals the Rev 1 carrier must accept. Sensors in water networks usually use a 24 V supply and a 4–20 mA output, as a PLC expects, rather than 3.3 V or 5 V logic.

| Part | Example | Qty | Purpose |
| --- | --- | --- | --- |
| Pressure transmitter | 24 V, 4–20 mA output, G1/4 thread, same range as the 5 V sensor | 1 | Compare with the 5 V sensor on the same tee |
| Power supply | 24 V DIN-rail or desktop supply | 1 | Loop excitation |
| Shunt resistor | Precision, 0.1 %, value set so 20 mA stays inside the ADC range | 2 | Converts the loop current to a voltage |
| Loop calibrator or adjustable current source | Any 4–20 mA source | 1 | Checks the input at 4, 12 and 20 mA without plumbing |

## Choice of FPGA board

Both nodes use the iCEBreaker v1.1, so they share one pin assignment, one build and one test setup.

- It is built for the open toolchain that Saegim uses (Yosys, nextpnr and Amaranth, which has a board definition for it), and its on-board programmer works with the open programming tools.
- Its three Pmod ports carry the SPI link to the microcontroller and later the Rev 1 carrier, and accept off-the-shelf Pmod modules.
- It carries the UP5K in the SG48 package, the package the engine is placed and routed for in [the HDL target](../../../hdl/targets/ice40-up5k.toml).
- It costs less than the Lattice iCE40 UltraPlus Breakout Board, the alternative considered. The breakout board is designed for measuring the chip's current, so one may be added later to measure the engine's power.
- Distributor stock of the iCEBreaker runs out between production runs, so check availability before ordering more.

## Checks before Rev 1

Rev 0 is complete when every item below is recorded in this folder.

1. **Pressure:** readings at no flow, full pump speed and with the restriction valve closed, compared with a reference gauge or the pump's rated pressure.
2. **Supply correction:** the pressure sensor's output follows its 5 V supply, so the node measures that supply and corrects for it. Record the error with and without the correction.
3. **Flow:** pulses per liter for each flow sensor, calibrated with the measuring jug at three pump speeds.
4. **Flow signal level:** the voltage of the flow sensor's pulses, and whether it needs a divider or only a pull-up to 3.3 V.
5. **Leak:** the difference between node A's and node B's flow with the leak valve closed and open.
6. **Noise:** pressure and flow readings while the pump and the solenoid valve switch, to size the filters on Rev 1.
7. **Current loop (optional):** readings from the 4–20 mA transmitter compared with the 5 V sensor, and the input at 4, 12 and 20 mA from the calibrator.
8. **Pins:** the pin of the ESP32-C6 used for each signal, checked against the datasheet for ADC channels, strapping pins and the USB pins.

## Safety

- Keep the electronics above the water level and away from fittings. Use a drip tray under the loop.
- Power the pump and the valve from the 12 V supply only, never from a development board's USB power.
- Never connect a 24 V instrument or its supply to a development board pin directly. Go through the shunt or divider and check the voltage first.
- Use clean water only.
