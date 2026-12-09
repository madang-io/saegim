# Reference hardware

**Status** — Draft for discussion · **Date** 2026-12-09

This folder records the boards Saegim builds against and the sample applications that give them a real job. Boards are shared across samples. Each sample is a case in its own folder, with its sensors, bench rig and the events it produces.

## Layout

```
docs/reference-hardware/
├── README.md                          boards shared by every case, and the list of cases
└── case-<number>-<name>/
    └── README.md                      sample, sensors, bench rig, scope
```

A case folder can later hold wiring diagrams, a parts list and test results for that case. Case numbers start at 101 and only increase, so links to a case stay valid.

## Cases

| Case | Sample | Sensors | Status |
| --- | --- | --- | --- |
| [101](case-101-water-pipe-example/README.md) | Flow monitoring in water supply and sewer pipes | Pressure and flow, then level and velocity | Draft |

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

A new case should state:

- what the sample detects and why events matter more than raw readings for it,
- which sensors it uses on the shared boards, or why it needs a different board,
- how a bench rig reproduces its situations safely,
- what is out of scope until the bench rig works.

A case that needs a board not listed here adds it to this file in the same pull request.
