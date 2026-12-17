# Case 101 · Rev 1 node carrier requirements

**Status** — Draft for discussion · **Date** 2026-12-10

Rev 1 replaces the Rev 0 breadboard with a custom board, the node carrier. One carrier makes one node: it reads one pressure sensor and one flow sensor, can drive the pump and the leak valve, and connects to the FPGA board. Both nodes in [case 101](README.md) use the same carrier, with unused parts left unpopulated.

Sensors in real water networks usually follow industrial instrumentation practice, not 3.3 V logic: a 24 V supply, a 4–20 mA current loop or a 0–10 V output, and 24 V PNP or NPN pulse outputs, as a PLC expects. The carrier accepts these signals as well as the 5 V hobby sensors used on Rev 0, so a node can move from the bench to field instruments without a new board.

The circuit values below are confirmed by the [Rev 0 checks](rev0-parts.md#checks-before-rev-1) before the board is ordered. The KiCad project will live in `hardware/case-101-water-pipe-example/node-carrier/`.

## Functions

| Block | Requirement |
| --- | --- |
| Microcontroller | ESP32-C6-WROOM-1 module, with its antenna clear of copper and over the board edge as the module datasheet specifies |
| USB | USB-C connected to the ESP32-C6's built-in USB serial and JTAG pins, for flashing, logs and the serial link to a computer. No separate USB-to-serial chip |
| Buttons and LED | Reset and boot buttons, and one status LED |
| Power input | 12–24 V through a locking connector or screw terminal, with a fuse, reverse polarity protection and a TVS diode |
| Power rails | 3.3 V for the module, 5 V for hobby sensors, and the input voltage passed through a resettable fuse as sensor excitation for 24 V instruments. The module also runs from USB when the input is absent, for flashing on a desk |
| Analog inputs | Two identical inputs. Each is set by jumpers or populated parts to one of: a 4–20 mA loop through a precision shunt resistor, a 0–10 V signal, or a 0.5–4.5 V ratiometric signal. Each has a series resistor, an RC filter and clamping to the 3.3 V rail, and survives a sustained 24 V fault on its input pin |
| Current loop checks | The shunt and its protection let firmware tell a broken loop (below about 3.6 mA) and a shorted or saturated loop (above about 21 mA) from a valid reading |
| Supply measurement | A divider from the 5 V sensor rail to an ADC input, so firmware can correct ratiometric readings |
| Pulse input | One input that accepts 3.3 V, 5 V and 24 V pulses from push-pull, open-collector (NPN) or PNP outputs, through an optocoupler or an equivalent isolated input, into a pin the pulse counter can use. Jumpers select the pull-up or pull-down for NPN and PNP |
| Field wiring | Analog and pulse inputs on pluggable screw terminals, labeled with the signal type, so field instruments wire up as they would to a PLC |
| Pump driver | Low-side logic-level MOSFET driven by PWM, switching the input voltage, so the pump must match it (12 V on the bench rig), with a flyback diode and a gate pull-down so the pump stays off during reset |
| Valve driver | A second, identical low-side driver for the solenoid valve |
| FPGA connector | A Pmod-compatible 12-pin header carrying SPI, one interrupt line, 3.3 V and ground, so the iCEBreaker used in Rev 0 connects with a cable |
| Expansion | A header with I2C and one UART, for a later sensor or a gateway radio |

## Design for bring-up

- Test points on 12 V, 5 V, 3.3 V and ground, and on the pressure, supply, flow, PWM and SPI signals.
- 0 Ω links between each sensor or driver circuit and its module pin, so a wrong pin can be moved with a wire.
- Pump and valve drivers can be left unpopulated on node B.
- Sensor and actuator connectors are locking and keyed, and labeled on the silkscreen.
- A wiring mistake on a field terminal, such as 24 V on an analog input, must not damage the module. Verify this on the bench before connecting instruments.

## Board

- Two layers, standard thickness and finish, within the assembler's standard process.
- Parts on one side only, so the assembler places them in one pass.
- Size around 60 × 80 mm with four mounting holes. Final size is set by the layout.
- Prefer parts the assembler stocks as standard parts. Each part carries a manufacturer part number and an LCSC part number where available.

## Bring-up checklist

Record the results in this folder before Rev 2 is considered.

1. Inspect the board for shorts between power rails, then power it from a current-limited supply.
2. Measure each rail and its ripple with the pump running.
3. Flash the module over USB and read the serial log.
4. Repeat the Rev 0 pressure, flow and leak checks with the carrier and compare the results.
5. Check each analog input mode with a calibrated source: 4, 12 and 20 mA, 0, 5 and 10 V, and a broken and a shorted loop. Apply 24 V to each input pin and confirm the board survives.
6. Drive the pump through its PWM range and switch the valve, and check that the readings stay within the noise recorded on Rev 0.
7. Exchange SPI data with the FPGA board through the Pmod header.
8. Complete the three RFC-0001 exchanges with DORAN's Python implementation over USB serial, once the DORAN node firmware supports it.

## Open questions

- Should the carrier also carry the iCE40 itself, or keep the FPGA on a separate board until the engine is stable?
- Does node B need its own pump and valve drivers, or should the leak valve move to node A?
- Should the pulse input be fully isolated, with its own isolated supply, or is an optocoupler on a shared ground enough for the first field tests?
- Should the expansion header follow a common module format, such as Qwiic or STEMMA QT for I2C?
