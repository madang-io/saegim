# Reference hardware

**Status** — Draft for discussion · **Date** 2026-12-09

This folder records the boards Saegim builds against and the sample applications that give them a real job. Boards are shared across samples. Each sample is a case in its own folder, with its sensors, bench rig and the events it produces.

## Layout

```
docs/reference-hardware/
├── README.md                          boards shared by every case, and the list of cases
└── case-<number>-<name>/
    ├── README.md                      sample, sensors, bench rig, scope
    ├── rev0-parts.md                  development-board build and its checks
    └── rev1-<board>-requirements.md   requirements for each custom board
```

A case folder can later hold wiring diagrams, a parts list and test results for that case. Case numbers start at 101 and only increase, so links to a case stay valid.

## Cases

| Case | Sample | Sensors | Status |
| --- | --- | --- | --- |
| [101](case-101-water-pipe-example/README.md) | Flow monitoring in water supply and sewer pipes | Pressure and flow, then level and velocity | Draft |
| 102 | Air quality monitoring | To be decided | Planned |

## Boards

### Track 1: microcontroller node — ESP32-C6

- A RISC-V core supported by Espressif's official Rust tools (`esp-hal`), with Embassy for async firmware without an operating system.
- Wi-Fi, BLE and IEEE 802.15.4 on one chip, so the same board can test a wired serial link to a computer, a BLE link to a gateway and a Wi-Fi link to a peer.
- Peripherals for common sensors, such as a pulse counter, an ADC, I2C, SPI and UART.
- Development boards are cheap and widely available.

The first milestone is unchanged from the README: the board completes the three RFC-0001 exchanges with DORAN's Python implementation over a serial link. Sensor reading and events follow, driven by a case.

### Track 2: inference engine — iCE40 UltraPlus, with KV260 for larger experiments

- **iCE40 UltraPlus (UP5K)** is the main target. It is a small, low-power FPGA with DSP blocks and on-chip RAM, enough for small classifiers over sensor windows. An open-source toolchain (Yosys and nextpnr) builds it, which fits the Python-based HDL tools under consideration.
- **AMD Kria KV260** is used only when a model does not fit the iCE40, for example to compare model sizes or to test a larger engine before shrinking it.

## Adding a case

### Before case 102: extract the shared toolkit

Case 101 builds its tools as separate, configuration-driven steps: data generation, training, quantization, a resource check against the target chip, and later code generation for the engine and the firmware. Each step reads a case configuration file and writes files for the next step, so no case-specific values are hard-coded.

Before case 102 or any other node starts, review those steps and extract what both cases share into a common toolkit, so the second case does not copy the first. The review should cover:

- **Node manifest.** One file per node that describes its sensors, its DORAN capability descriptions, the protocol version and extensions it supports, its model and its target chips. Align it with DORAN's proposals for capability descriptions ([#26](https://github.com/madang-io/doran/issues/26)) and for version and extension compatibility ([#27](https://github.com/madang-io/doran/issues/27)), whatever they have become by then.
- **Pipeline.** Which steps become commands of a shared tool, and which stay case-specific.
- **Resource check.** Whether the budget check for each target chip covers both cases unchanged.
- **Prior art.** What Edge Impulse, CFU Playground, ESPHome and the Matter code generator do for the same steps, so the toolkit borrows proven ideas instead of reinventing them.

This review is deliberately postponed until a second case exists. Generalizing from one case tends to produce the wrong abstraction.

### What a case states

A new case should state:

- what the sample detects and why events matter more than raw readings for it,
- which sensors it uses on the shared boards, or why it needs a different board,
- how a bench rig reproduces its situations safely,
- what is out of scope until the bench rig works.

A case that needs a board not listed here adds it to this file in the same pull request.

## Designing circuit boards

Cases start on development boards and move to a custom board once the circuit is proven.

- **Rev 0** uses off-the-shelf development boards and sensor modules on a breadboard or with jumper wires. It proves the sensors, the wiring and the firmware before any board is ordered. Parts are chosen so the same sensors carry over to Rev 1.
- **Rev 1 and later** are custom boards designed in [KiCad](https://www.kicad.org/). A custom board carries a certified radio module rather than a bare chip, so the first boards need no antenna or radio design.

### Files and fabrication

- KiCad projects live under `hardware/<case>/<board>/`, for example `hardware/case-101-water-pipe-example/node-carrier/`. KiCad files are text, so changes are reviewed in pull requests like code.
- Every part placed by the assembler carries its manufacturer part number and, where available, an LCSC part number in the schematic fields. This lets the board be assembled by JLCPCB or by any other service that accepts a parts list.
- Fabrication outputs, such as Gerber files, the parts list and the placement file, are generated for each order and attached to a release. They are not committed.
- Each board revision has a bring-up checklist in its case folder, and the results are recorded before the next revision is ordered.

### Design rules for first boards

- Prefer parts the assembler stocks as standard parts, to keep assembly cost and lead time low.
- Add test points on power rails and on every sensor and actuator signal.
- Add a way around likely mistakes: 0 Ω links on signals that might need rerouting, footprints that can be left unpopulated, and headers that accept a jumper wire.
- Keep water away from the board. Sensors and actuators connect through locking connectors on cables.
