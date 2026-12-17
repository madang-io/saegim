"""Step 4: estimate whether the integer model fits the target chip and runs in time.

    python size.py [config.toml]

The estimate covers the engine's datapath and memories: the multiply-accumulate
units, measured by synthesizing them with Yosys, and the block RAM that holds
weights, biases and one input window. The controller that sequences them is not
built yet, so logic use is a lower bound. The step exits with status 1 when the
model does not fit, needs a wider accumulator than the hardware has, or is too
slow for the sample rate.
"""

import math
import sys

import numpy as np
from saegim_hdl import fit

from common import build_path, config_argument, config_path, load_config, read_json, write_json

BRAM_BITS = 4096        # one iCE40 SB_RAM40_4K block
BIAS_BITS = 32


def estimate(config):
    q = np.load(build_path(config, "model-int.npz"))
    quant = read_json(build_path(config, "model-int.json"))
    engine, signals = config["engine"], config["signals"]
    bits = int(q["bits"])
    layers = [q["w1"].shape, q["w2"].shape]

    weights = sum(i * o for i, o in layers)
    biases = sum(o for _, o in layers)
    window_inputs = layers[0][0]
    memory_bits = weights * bits + biases * BIAS_BITS + window_inputs * bits
    # Each block holds one kind of data, so round up per memory.
    blocks = sum(math.ceil(b / BRAM_BITS) for b in (
        weights * bits, biases * BIAS_BITS, window_inputs * bits))

    units = engine["mac_units"]
    # Per output: the products, then one cycle to add the bias and one to rescale.
    cycles = sum(math.ceil(i / units) * o + 2 * o for i, o in layers)
    latency_s = cycles / engine["clock_hz"]
    allowed_s = engine["max_latency_share"] / signals["sample_rate_hz"]

    mac = fit.check("mac", config_path(config, engine["target"]))
    per_unit = {row["resource"]: row["used"] for row in mac["resources"]}
    budget = {row["resource"]: row["budget"] for row in mac["resources"]}
    used = {
        "logic_cells": per_unit["logic_cells"] * units,
        "flip_flops": per_unit["flip_flops"] * units,
        "dsp_blocks": per_unit["dsp_blocks"] * units,
        "block_ram": blocks,
    }
    acc_needed = max(quant["accumulator_bits"]["layer1_worst_case"],
                     quant["accumulator_bits"]["layer2_worst_case"])

    checks = {
        "resources_fit": all(used[r] <= budget[r] for r in used),
        "accumulator_wide_enough": acc_needed <= fit.MAC_SHAPE["acc_width"],
        "fast_enough": latency_s <= allowed_s,
    }
    return {
        "target": mac["target"],
        "layers": [list(map(int, shape)) for shape in layers],
        "multiply_accumulates": int(weights),
        "memory_bits": int(memory_bits),
        "mac_units": units,
        "cycles": int(cycles),
        "latency_ms": round(latency_s * 1000, 4),
        "allowed_latency_ms": round(allowed_s * 1000, 1),
        "accumulator_bits": {"needed": acc_needed, "available": fit.MAC_SHAPE["acc_width"]},
        "resources": [
            {"resource": r, "used": used[r], "budget": budget[r],
             "share": round(used[r] / budget[r], 4)} for r in used
        ],
        "checks": checks,
        "fits": all(checks.values()),
        "integer_validation_accuracy": quant["validation_accuracy"],
        "note": "Datapath and memory only; the controller is not included.",
    }


def main(path=None):
    config = load_config(path)
    report = estimate(config)
    write_json(build_path(config, "size.json"), report)
    for row in report["resources"]:
        print(f"{row['resource']:<12} {row['used']:>5} / {row['budget']:<5} {row['share']:>6.1%}")
    print(f"accumulator  {report['accumulator_bits']['needed']} of "
          f"{report['accumulator_bits']['available']} bits")
    print(f"latency      {report['latency_ms']} ms of {report['allowed_latency_ms']} ms "
          f"({report['cycles']} cycles, {report['mac_units']} MAC unit)")
    print(f"{'fits' if report['fits'] else 'DOES NOT FIT'}: {report['checks']}")
    return 0 if report["fits"] else 1


if __name__ == "__main__":
    sys.exit(main(config_argument()))
