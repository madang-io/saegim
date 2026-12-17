"""Step 3: convert the trained model to integers, as the hardware will run it.

    python quantize.py [config.toml]

Weights and activations become signed 8-bit integers with one scale per tensor.
Biases become 32-bit integers in the accumulator's units. Between the layers,
the 32-bit sums are rescaled with an integer multiply and a right shift, so the
hardware needs no floating point. `infer` below is the reference the hardware
engine's predicted class is checked against.
"""

import numpy as np

from common import build_path, config_argument, features, load_config, write_json

MULTIPLIER_BITS = 15   # the rescaling multiplier fits a signed 16-bit DSP input


def scale_for(values, bits):
    return float(np.abs(values).max()) / (2 ** (bits - 1) - 1)


def to_int(values, scale, bits):
    limit = 2 ** (bits - 1) - 1
    return np.clip(np.round(values / scale), -limit, limit).astype(np.int64)


def fixed_point(real):
    """real ~= multiplier / 2**shift, with the multiplier using MULTIPLIER_BITS bits."""
    shift = 0
    while real * 2 ** (shift + 1) < 2 ** MULTIPLIER_BITS:
        shift += 1
    return int(round(real * 2**shift)), shift


def infer(q, x_int):
    """Integer-only inference. Returns class scores and both layers' raw sums."""
    sum1 = x_int @ q["w1"] + q["b1"]
    rounded = (sum1 * q["multiplier"] + (1 << (q["shift"] - 1))) >> q["shift"]
    hidden = np.clip(rounded, 0, 2 ** (q["bits"] - 1) - 1)        # ReLU and saturation
    sum2 = hidden @ q["w2"] + q["b2"]
    return sum2, sum1


def quantize(config, params, calibration):
    bits = config["quantization"]["bits"]
    s_x = scale_for(calibration, bits)
    s_w1, s_w2 = scale_for(params["w1"], bits), scale_for(params["w2"], bits)
    hidden = np.maximum(calibration @ params["w1"] + params["b1"], 0)
    s_h = float(hidden.max()) / (2 ** (bits - 1) - 1)
    multiplier, shift = fixed_point(s_x * s_w1 / s_h)
    return {
        "bits": bits,
        "input_scale": s_x,
        "w1": to_int(params["w1"], s_w1, bits),
        "b1": np.round(params["b1"] / (s_x * s_w1)).astype(np.int64),
        "w2": to_int(params["w2"], s_w2, bits),
        "b2": np.round(params["b2"] / (s_h * s_w2)).astype(np.int64),
        "multiplier": multiplier,
        "shift": shift,
    }


def bits_needed(values):
    """Signed bits that hold every value."""
    largest = int(np.abs(values).max())
    return largest.bit_length() + 1


def main(path=None):
    config = load_config(path)
    data = np.load(build_path(config, "dataset.npz"))
    model = np.load(build_path(config, "model-float.npz"))
    x, y = features(data["windows"]), data["labels"]
    val = model["validation"]
    train = np.setdiff1d(np.arange(len(y)), val)
    rng = np.random.default_rng(config["seed"] + 2)
    calibration = x[rng.choice(train, config["quantization"]["calibration_windows"], replace=False)]

    params = {k: model[k] for k in ("w1", "b1", "w2", "b2")}
    q = quantize(config, params, calibration)
    x_int = to_int(x[val], q["input_scale"], q["bits"])
    scores, sum1 = infer(q, x_int)
    accuracy = float((scores.argmax(axis=1) == y[val]).mean())

    limit = 2 ** (q["bits"] - 1) - 1
    worst1 = limit * limit * q["w1"].shape[0] + int(np.abs(q["b1"]).max())
    worst2 = limit * limit * q["w2"].shape[0] + int(np.abs(q["b2"]).max())
    float_accuracy = None
    report_path = build_path(config, "model-float.json")
    if report_path.exists():
        import json
        float_accuracy = json.loads(report_path.read_text())["validation_accuracy"]

    np.savez(build_path(config, "model-int.npz"), **{k: np.asarray(v) for k, v in q.items()})
    write_json(build_path(config, "model-int.json"), {
        "validation_accuracy": round(accuracy, 4),
        "float_validation_accuracy": float_accuracy,
        "bits": q["bits"],
        "rescale": {"multiplier": q["multiplier"], "shift": q["shift"]},
        "accumulator_bits": {
            "layer1_seen": bits_needed(sum1), "layer1_worst_case": bits_needed(np.array([worst1])),
            "layer2_seen": bits_needed(scores), "layer2_worst_case": bits_needed(np.array([worst2])),
        },
    })
    print(f"integer validation accuracy {accuracy:.3f} (float {float_accuracy})")
    print(f"accumulator bits, worst case: layer 1 {bits_needed(np.array([worst1]))}, "
          f"layer 2 {bits_needed(np.array([worst2]))}")


if __name__ == "__main__":
    main(config_argument())
