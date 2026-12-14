# Case 101 · model pipeline

Simulated data, a small classifier and a size estimate for stage 1 of [case 101](../../docs/reference-hardware/case-101-water-pipe-example/README.md): one node on a pressurized supply line, measuring pressure and flow.

Every step reads [`config.toml`](config.toml) and writes its results to `build/`, where the next step reads them. Nothing case-specific is hard-coded in the steps, so they can be extracted into a shared toolkit before case 102 ([why](../../docs/reference-hardware/README.md#before-case-102-extract-the-shared-toolkit)).

## Run

From the repository root, with Python 3.11 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r pipelines/case-101-water-pipe-example/requirements.txt
cd pipelines/case-101-water-pipe-example
python simulate.py && python train.py && python quantize.py && python size.py && python build_engine.py
pytest
```

The whole run takes under a minute on a laptop, most of it simulating the engine.

## Steps

| Step | Reads | Writes |
| --- | --- | --- |
| `simulate.py` | `config.toml` | `dataset.npz`: labeled 64-second windows of pressure and flow |
| `train.py` | dataset | `model-float.npz` and a report with the validation accuracy and confusion matrix |
| `quantize.py` | dataset, float model | `model-int.npz`: 8-bit weights and activations, 32-bit biases, an integer rescale between layers. Its `infer` function is the reference the hardware engine will be tested against |
| `size.py` | integer model, target chip | `size.json`: a quick estimate of resources, accumulator width and latency, before any hardware is generated. Exits with status 1 when the model cannot fit |
| `build_engine.py` | integer model, dataset, target chip | `engine.il`, `engine.v` and `engine.json`: the generated engine, simulated at the register-transfer level on validation windows with its predicted class checked against `quantize.py`, synthesized with its controller, placed and routed on the chip, and checked against the clock. Exits with status 1 when any check fails |

## First results

With the configuration as committed:

| Measure | Result |
| --- | --- |
| Model | 128 inputs → 16 hidden (ReLU) → 5 classes, 2,128 multiply-accumulates per window |
| Validation accuracy | 92.9 % in floating point, 92.6 % with integers |
| Accumulator | 22 bits needed in the worst case, 24 available |
| UP5K use, estimated by `size.py` | 1 of 8 DSP blocks, 7 of 30 block RAMs, 48 logic cells for the datapath |
| Latency | 2,170 cycles with one MAC unit, estimated at 0.18 ms for a 12 MHz clock, against 100 ms allowed. This is a cycle-count estimate, not latency measured on a chip |
| Generated engine | In a full run over all 2,000 synthetic validation windows, reported in #14, the simulated engine predicted the same class as the integer model for every window, so its accuracy on those windows is the same 92.6 %. The simulation compares the final predicted class, not intermediate values. By default, and in CI, the pipeline checks the first 100 windows (`verify_windows` in `config.toml`). With its controller, placed and routed on the UP5K in its 48-pin package, the engine uses 415 of 5,280 logic cells, 3 of 8 DSP blocks, 6 of 30 block RAMs and 24 of 39 pins, and takes 2,131 cycles per window in simulation. Synthesis alone counts 304 logic cells |
| Timing | The routed engine reaches 40 to 45 MHz across four placement seeds, against the 12 MHz clock. Seed 1, used in the pipeline, reaches 41.3 MHz. Not yet loaded onto a board |

The model fits the UP5K with a wide margin, and one multiply-accumulate unit is fast enough. This supports the choice of the iCE40 for this case. The engine uses two more DSP blocks than the estimate, for the rescale between the layers.

### Finding: a stuck pressure sensor needs a rule, not the model

Leaks, bursts, demand changes, flow sensor dropouts and pressure spikes are each recognized in more than 98 % of windows. A pressure sensor stuck at one value is caught in only about 5 %. A stuck sensor shows up as noise disappearing, and inputs measured as changes from the first sample barely show that. Adding per-sample differences as inputs did not help.

A stuck sensor is better caught by a simple rule in the firmware, such as a number of identical readings in a row, than by a larger model. The rule costs almost nothing on the microcontroller and leaves the engine to the events that need it.

## Limits

- The data is simulated with simple physics. It checks the pipeline and the model size, not how well the model works on real pipes. Data from the Rev 0 bench rig replaces it.
- `size.py` estimates the datapath and memories only. `build_engine.py` places and routes the whole engine and checks its timing, but the engine has not been built into a bitstream or run on a board. Its 24 pins are its own test ports; behind the SPI link to the microcontroller it will need far fewer.
- Leak and demand change are told apart here by their shape within one window. On a real network, comparing an upstream and a downstream node is the stronger signal, and that comparison happens above the engine.
