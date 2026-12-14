# HDL toolchain

**Status** — Draft for discussion · **Date** 2026-12-12

This note records how Saegim writes, tests and checks its hardware blocks. The blocks live in [`hdl/`](../hdl/README.md).

## Choice: Amaranth

Hardware blocks are written in [Amaranth](https://amaranth-lang.org/), a hardware description language embedded in Python.

- **One language from model to circuit.** Training, quantization and weight conversion are done in Python. With Amaranth, the same code can read a quantized model and generate the engine for it, so an engine can be resized and rechecked without hand-editing HDL.
- **No lock-in.** Amaranth produces Verilog and Yosys's RTLIL format, so a block can move to other tools or other FPGAs through its generated Verilog.
- **Open toolchain for iCE40.** Amaranth works directly with Yosys and nextpnr, which build iCE40 bitstreams without vendor tools.

Known costs:

- Amaranth has not reached 1.0, and releases change its syntax. Every tool is pinned, see below.
- It has fewer users, examples and answers than Verilog, and AI coding assistants know it less well. Generated or suggested Amaranth code needs careful review.

## Pinned versions

| Tool | Version | Purpose |
| --- | --- | --- |
| Python | 3.11 or later, 3.12 in CI | Runs everything else |
| `amaranth` | 0.5.10 | Hardware description and simulation |
| `yowasp-yosys` | 0.71.0.0.post1285 | Synthesis, as a WebAssembly build installed with pip |
| `yowasp-nextpnr-ice40` | 0.11.1.0.post826 | Placement, routing and timing for iCE40, installed the same way |
| `pytest` | 9.2.0 | Tests |

The versions are pinned exactly in `hdl/pyproject.toml`. YoWASP builds run anywhere Python runs, so contributors and CI need no system packages. To use a native Yosys or nextpnr instead, set `$YOSYS` or `$NEXTPNR` to its path.

Upgrade the tools together in one pull request that updates this table, runs every test, and compares the resource reports before and after.

## Tests

Each block has a software reference model, and its tests compare the simulated block with the model: fixed cases for behavior that matters, such as clearing and overflow, and random sequences for everything else. Tests use Amaranth's built-in simulator, so they need no external simulator.

## Resource check

`python -m saegim_hdl.fit --target targets/ice40-up5k.toml <design>` synthesizes a design for the target family and compares its cell counts with the target's budget. It prints a table, can write JSON for later steps, and exits with status 1 when the design does not fit.

- A target is a TOML file with the chip family and its resource budget. A case can add a target with a smaller budget, for example to keep part of the chip free for other blocks.
- Synthesis does not place or route the design, so its counts are a lower bound. On iCE40, flip-flops and carries that do not share a logic cell with a lookup table take cells of their own: the case 101 engine counts 304 logic cells after synthesis and uses 415 once placed. Use the check below for the real numbers.

## Placement, routing and timing

`python -m saegim_hdl.pnr --target targets/ice40-up5k.toml --clock-hz 12000000 engine-demo` synthesizes a design, places and routes it with nextpnr for the device and package in the target's `[place_and_route]` section, and reports the resources it uses, pins included, and the highest clock it reaches. It exits with status 1 when the design cannot be routed or misses the clock. Pipelines call `place_and_route` directly on their own engines.

- Placement depends on a seed. The seed is fixed so a run repeats, and results differ by a few MHz between seeds.
- Every top-level port takes a pin, so an engine checked on its own uses more pins than it will once it sits behind an SPI link.
- Clock pins tied to a constant, such as those of a DSP block without registers or of a weight memory that is never written, appear in nextpnr's report as extra clocks. They drive nothing and are left out of the timing check.
- The routed design is not yet turned into a bitstream or loaded onto a board.

This is the first step of the configuration-driven pipeline described in the [reference hardware overview](reference-hardware/README.md#before-case-102-extract-the-shared-toolkit). Target files are expected to become part of the node manifest when the toolkit is extracted.

## Blocks

| Block | File | Notes |
| --- | --- | --- |
| Multiply-accumulate | `hdl/saegim_hdl/mac.py` | Signed, parameterized widths. At 8 × 8 bits with a 24-bit sum, it uses one of the UP5K's eight DSP blocks for the multiply, and logic cells for the sum |
| Two-layer engine | `hdl/saegim_hdl/engine.py` | Generated from a quantized two-layer perceptron. Weights in block RAM, one multiply-accumulate per cycle with pipelined memory reads, an integer rescale between layers and an argmax. Tested against a software reference, including ties and accumulator overflow |

## Next steps

- Use the DSP blocks' own accumulators, so a sum no longer costs logic cells, and fold the rescale into fewer DSP blocks.
- Connect the engine to the ESP32-C6 over SPI.
- Build a bitstream and load it onto the Rev 0 board.
