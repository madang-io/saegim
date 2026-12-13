"""Step 5: generate the engine from the integer model and check it.

    python build_engine.py [config.toml]

Builds the two-layer engine from saegim_hdl with the model's weights, then:

- simulates validation windows and requires every predicted class to match
  quantize.py,
- synthesizes the whole engine, controller included, against the target chip,
- checks the clock cycles per window against the latency allowed.

It writes the engine as RTLIL and Verilog for other tools, and a report. The
step exits with status 1 when any check fails.
"""

import subprocess
import sys

import numpy as np
from amaranth.back import rtlil
from saegim_hdl import fit
from saegim_hdl.engine import TwoLayerEngine, cycles, simulate

import quantize
from common import (build_path, config_argument, config_path, features, load_config,
                    write_json)


def build(q):
    return TwoLayerEngine(
        q["w1"].tolist(), q["b1"].tolist(), q["w2"].tolist(), q["b2"].tolist(),
        multiplier=int(q["multiplier"]), shift=int(q["shift"]), bits=int(q["bits"]),
        acc_width=fit.MAC_SHAPE["acc_width"])


def write_sources(engine, config):
    il = build_path(config, "engine.il")
    il.write_text(rtlil.convert(engine, name="engine"), encoding="utf-8")
    subprocess.run(fit.yosys_command() + ["-q", "-p", "read_rtlil engine.il; write_verilog -noattr engine.v"],
                   check=True, cwd=il.parent)
    return il, il.with_suffix(".v")


def main(path=None):
    config = load_config(path)
    engine_cfg, signals = config["engine"], config["signals"]
    q = dict(np.load(build_path(config, "model-int.npz")))
    data = np.load(build_path(config, "dataset.npz"))
    validation = np.load(build_path(config, "model-float.npz"))["validation"]

    chosen = validation[:engine_cfg["verify_windows"]]
    x_int = quantize.to_int(features(data["windows"][chosen]), float(q["input_scale"]), int(q["bits"]))
    expected = quantize.infer(q, x_int)[0].argmax(axis=1)

    hardware = simulate(build(q), x_int.tolist())
    results = np.array([result for result, _ in hardware])
    mismatches = int((results != expected).sum())

    engine = build(q)
    report = fit.measure(engine, config_path(config, engine_cfg["target"]), "case 101 engine")
    il, verilog = write_sources(build(q), config)

    per_window = cycles(engine)
    latency_s = per_window / engine_cfg["clock_hz"]
    allowed_s = engine_cfg["max_latency_share"] / signals["sample_rate_hz"]
    checks = {
        "matches_quantized_model": mismatches == 0,
        "resources_fit": report["fits"],
        "fast_enough": latency_s <= allowed_s,
    }
    write_json(build_path(config, "engine.json"), {
        "windows_simulated": len(chosen),
        "mismatches": mismatches,
        "cycles_per_window": per_window,
        "measured_cycles": sorted({c for _, c in hardware}),
        "latency_ms": round(latency_s * 1000, 4),
        "allowed_latency_ms": round(allowed_s * 1000, 1),
        "resources": report["resources"],
        "cells": report["cells"],
        "sources": [il.name, verilog.name],
        "checks": checks,
        "fits": all(checks.values()),
    })

    print(f"simulated {len(chosen)} windows: {mismatches} mismatches with quantize.py")
    for row in report["resources"]:
        print(f"{row['resource']:<16} {row['used']:>6} / {row['budget']:<6}")
    print(f"{per_window} cycles, {latency_s * 1000:.3f} ms at {engine_cfg['clock_hz'] / 1e6:g} MHz")
    print(f"wrote {il.name} and {verilog.name}")
    print(f"{'passes' if all(checks.values()) else 'FAILS'}: {checks}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main(config_argument()))
