"""Run every step on a small configuration and check what each one hands on."""

import tomllib
from pathlib import Path

import numpy as np
import pytest

import build_engine
import quantize
import simulate
import size
import train
from common import HERE, build_path, load_config, read_json


@pytest.fixture
def small_config(tmp_path):
    config = tomllib.loads((HERE / "config.toml").read_text(encoding="utf-8"))
    config["simulation"]["windows_per_class"] = 80
    config["model"]["epochs"] = 5
    config["quantization"]["calibration_windows"] = 100
    config["engine"]["verify_windows"] = 10
    config["engine"]["target"] = str((HERE / config["engine"]["target"]).resolve())
    lines = []
    for key, value in config.items():
        if not isinstance(value, dict):
            lines.append(f"{key} = {value!r}".replace("'", '"'))
    for section, values in config.items():
        if isinstance(values, dict):
            lines.append(f"[{section}]")
            lines += [f"{k} = {v!r}".replace("'", '"') for k, v in values.items()]
    path = tmp_path / "config.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_steps_hand_on_their_files(small_config):
    simulate.main(small_config)
    train.main(small_config)
    quantize.main(small_config)
    assert size.main(small_config) == 0
    assert build_engine.main(small_config) == 0

    config = load_config(small_config)
    data = np.load(build_path(config, "dataset.npz"))
    assert data["windows"].shape == (400, 64, 2)
    assert read_json(build_path(config, "model-int.json"))["bits"] == 8
    report = read_json(build_path(config, "size.json"))
    assert report["layers"] == [[128, 16], [16, 5]]
    assert report["checks"]["accumulator_wide_enough"]
    engine = read_json(build_path(config, "engine.json"))
    assert engine["mismatches"] == 0
    assert engine["measured_cycles"] == [engine["cycles_per_window"]]
    assert engine["placed"]["routed"] and engine["checks"]["meets_clock"]
    assert (build_path(config, "engine.v")).stat().st_size > 0


def test_simulation_is_reproducible(small_config):
    config = load_config(small_config)
    first, labels = simulate.simulate(config)
    second, _ = simulate.simulate(config)
    assert np.array_equal(first, second)
    assert np.bincount(labels).tolist() == [80] * 5


def test_integer_inference_matches_a_direct_computation():
    rng = np.random.default_rng(0)
    q = {
        "bits": 8, "multiplier": 20000, "shift": 22,
        "w1": rng.integers(-127, 128, (6, 4)), "b1": rng.integers(-500, 500, 4),
        "w2": rng.integers(-127, 128, (4, 3)), "b2": rng.integers(-500, 500, 3),
    }
    x = rng.integers(-127, 128, (10, 6))
    scores, _ = quantize.infer(q, x)
    for row, out in zip(x, scores):
        hidden = []
        for j in range(4):
            total = int(sum(int(a) * int(w) for a, w in zip(row, q["w1"][:, j]))) + int(q["b1"][j])
            value = (total * 20000 + (1 << 21)) >> 22
            hidden.append(min(max(value, 0), 127))
        expected = [sum(h * int(w) for h, w in zip(hidden, q["w2"][:, k])) + int(q["b2"][k])
                    for k in range(3)]
        assert out.tolist() == expected
