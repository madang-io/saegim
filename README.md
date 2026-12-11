<p align="center">
  <img src=".github/assets/saegim_github_140x140.png" width="140" alt="Saegim logo">
</p>

<h1 align="center">Saegim (새김)</h1>

<p align="center"><em>Edge AI at the Sensor.</em></p>

<p align="center">Saegim is an open-source edge AI hardware library for <a href="https://github.com/madang-io/doran">DORAN</a> nodes.</p>

<p align="center">
  <img src=".github/assets/madang_github_24x24.png" width="24" alt="">
  A project by Madang (마당)
</p>

It provides the parts a small device needs to sit next to a sensor, turn what the sensor captures into metadata a peer can use, and exchange that metadata with other nodes over DORAN.

The name comes from *saegim* (새김), a Korean word for engraving, as in carving a design into wood or stone. Some of what this library builds is meant to be carved into silicon.

## Why edge AI next to the sensor

Many devices collect more raw data than they can or should send: audio, motion, vibration, radar or environmental readings. A small model running next to the sensor can turn that stream into compact results, such as an event, a class label, an embedding or a short description. A more capable peer, such as a server running a large model, can then work with those results without receiving the raw data. DORAN defines how the two sides describe what they can do and exchange tasks. Saegim provides the hardware side of that exchange.

## Status

Saegim is incubating. Interfaces and layouts may change without notice. [Madang project profile](https://github.com/madang-io/roadmap/blob/main/projects/saegim.md)

The first work runs on two tracks that can progress independently.

1. **A DORAN node on a microcontroller.** A board runs a DORAN node, talks to a computer over a serial link, and completes the three RFC-0001 exchanges with DORAN's Python PoC.
2. **A small inference engine on an FPGA.** A fixed-function engine classifies sensor input on an FPGA board. It does not depend on DORAN and is later placed behind the node from the first track.

## What the library will contain

| Area | Contents | Relation to DORAN |
| --- | --- | --- |
| Transport drivers | Drivers that carry DORAN messages over a device's peripherals, such as UART, SPI or BLE | Connect DORAN's message framing to hardware |
| Board support | Firmware and configuration that start a DORAN node on specific boards | Use DORAN's protocol library |
| Capability adapters | Code that answers a DORAN task by calling an inference engine, for example a sensor classification capability | Connect DORAN's task handling to an engine |
| Inference engines | Fixed-function engines for small models that turn sensor input into metadata | Independent of DORAN |
| Hardware blocks | HDL for those engines, prototyped on FPGA before any silicon work | Independent of DORAN |
| Edge requirement notes | Limits and needs found on real hardware, such as message size, memory and serial links, written up for proposal to DORAN | Proposed in the DORAN repository |

Later work includes signing results inside the chip that produced them, so a peer can check where a message came from.

## Relation to DORAN

Saegim builds on DORAN's own implementation of the protocol and does not reimplement it. Parsing, validating and matching DORAN messages belong in DORAN, where every implementation is checked against the same specification. Saegim proposes the protocol library that microcontrollers need, along with any limits constrained devices require, in the DORAN repository.

Complete devices that combine Saegim components with application software belong in separate solution projects.

## Tools

Firmware is planned in Rust, which runs without an operating system on many microcontrollers and keeps message handling memory-safe. For hardware blocks, Python-based tools such as Amaranth or hls4ml, with cocotb for verification, are under consideration. These choices are recorded as the first components land.

## Contributing

Work arrives in `develop` through pull requests and is released to `main`. See [CONTRIBUTING.md](CONTRIBUTING.md). Madang's organization rules are in the [roadmap repository](https://github.com/madang-io/roadmap/blob/main/GOVERNANCE.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).
