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
| `pytest` | 9.2.0 | Tests |

The versions are pinned exactly in `hdl/pyproject.toml`. YoWASP builds run anywhere Python runs, so contributors and CI need no system packages. To use a native Yosys instead, set `$YOSYS` to its path.

Upgrade the tools together in one pull request that updates this table, runs every test, and compares the resource reports before and after.

## Tests

Each block has a software reference model, and its tests compare the simulated block with the model: fixed cases for behavior that matters, such as clearing and overflow, and random sequences for everything else. Tests use Amaranth's built-in simulator, so they need no external simulator.

## Resource check

`python -m saegim_hdl.fit --target targets/ice40-up5k.toml <design>` synthesizes a design for the target family and compares its cell counts with the target's budget. It prints a table, can write JSON for later steps, and exits with status 1 when the design does not fit.

- A target is a TOML file with the chip family and its resource budget. A case can add a target with a smaller budget, for example to keep part of the chip free for other blocks.
- Synthesis does not place or route the design, so the counts are close to, but not exactly, what fits on the chip. Placement, routing and timing checks with nextpnr come once an engine has its own pins and clock.

This is the first step of the configuration-driven pipeline described in the [reference hardware overview](reference-hardware/README.md#before-case-102-extract-the-shared-toolkit). Target files are expected to become part of the node manifest when the toolkit is extracted.

## Blocks

| Block | File | Notes |
| --- | --- | --- |
| Multiply-accumulate | `hdl/saegim_hdl/mac.py` | Signed, parameterized widths. At 8 × 8 bits with a 24-bit sum, it uses one of the UP5K's eight DSP blocks for the multiply, and logic cells for the sum |
| Two-layer engine | `hdl/saegim_hdl/engine.py` | Generated from a quantized two-layer perceptron. Weights in block RAM, one multiply-accumulate per cycle with pipelined memory reads, an integer rescale between layers and an argmax. Tested against a software reference, including ties and accumulator overflow |

## Next steps

- Use the DSP blocks' own accumulators, so a sum no longer costs logic cells, and fold the rescale into fewer DSP blocks.
- Connect the engine to the ESP32-C6 over SPI.
- Add placement, routing and timing checks with nextpnr.
