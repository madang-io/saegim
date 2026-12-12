"""Step 1: generate labeled windows of pressure and flow for one supply-line node.

    python simulate.py [config.toml]

The physics is deliberately simple: pressure falls with the square of the flow
through the pipe downstream of the node, and each event changes the flow in
its own way. The data checks that the pipeline and the model size work. It is
not evidence that the model will work on real pipes; data from the Rev 0 bench
rig replaces it.
"""

import numpy as np

from common import build_path, config_argument, load_config, write_json


def uniform(rng, bounds):
    return rng.uniform(*bounds)


def one_window(rng, label, sim, length):
    t = np.arange(length, dtype=np.float64)
    onset = rng.integers(length // 4, 3 * length // 4)
    after = t >= onset

    base = uniform(rng, sim["base_flow_lpm"])
    supply = uniform(rng, sim["supply_pressure_bar"])
    friction = uniform(rng, sim["pressure_drop_bar_at_base"]) / base**2

    # Consumers drift slowly even when nothing happens.
    flow = base + np.cumsum(rng.normal(0.0, 0.01, length))
    transient = np.zeros(length)

    if label == "leak":
        ramp = rng.integers(2, 5)
        flow += uniform(rng, sim["leak_lpm"]) * np.clip((t - onset + 1) / ramp, 0, 1)
    elif label == "burst":
        flow += uniform(rng, sim["burst_lpm"]) * after
        # A fast opening rings the line like water hammer, decaying over seconds.
        amplitude, decay, period = rng.uniform(0.3, 0.6), rng.uniform(3, 8), rng.uniform(3, 6)
        since = np.where(after, t - onset, 0)
        transient = -amplitude * np.exp(-since / decay) * np.cos(2 * np.pi * since / period) * after
    elif label == "demand":
        ramp = uniform(rng, sim["demand_ramp_s"])
        flow += uniform(rng, sim["demand_lpm"]) * np.clip((t - onset) / ramp, 0, 1)

    flow = np.clip(flow, 0, None)
    pressure = supply - friction * flow**2 + transient
    pressure += rng.normal(0, sim["pressure_noise_bar"], length)
    measured = flow + rng.normal(0, sim["flow_noise_lpm"], length)
    step = sim["flow_resolution_lpm"]
    measured = np.clip(np.round(measured / step) * step, 0, None)

    if label == "sensor_fault":
        kind = rng.integers(3)
        if kind == 0:      # pressure sensor stuck at its last value
            pressure[after] = pressure[onset]
        elif kind == 1:    # flow sensor stops pulsing while pressure is unchanged
            measured[after] = 0.0
        else:              # electrical spikes on the pressure input
            for i in rng.choice(np.arange(onset, length), size=rng.integers(2, 5), replace=False):
                pressure[i] += rng.choice([-1, 1]) * rng.uniform(1.0, 2.0)

    return np.stack([pressure, measured], axis=1)


def simulate(config):
    sim, signals = config["simulation"], config["signals"]
    rng = np.random.default_rng(config["seed"])
    classes, length = signals["classes"], signals["window"]
    windows, labels = [], []
    for index, label in enumerate(classes):
        for _ in range(sim["windows_per_class"]):
            windows.append(one_window(rng, label, sim, length))
            labels.append(index)
    order = rng.permutation(len(labels))
    return np.asarray(windows, np.float32)[order], np.asarray(labels, np.int64)[order]


def main(path=None):
    config = load_config(path)
    windows, labels = simulate(config)
    out = build_path(config, "dataset.npz")
    np.savez_compressed(out, windows=windows, labels=labels)
    counts = np.bincount(labels, minlength=len(config["signals"]["classes"]))
    write_json(build_path(config, "dataset.json"), {
        "windows": int(len(labels)),
        "window": config["signals"]["window"],
        "per_class": dict(zip(config["signals"]["classes"], map(int, counts))),
    })
    print(f"{len(labels)} windows -> {out}")


if __name__ == "__main__":
    main(config_argument())
