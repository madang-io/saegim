"""Shared helpers for the case 101 steps: configuration, paths and features."""

import json
import sys
import tomllib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def load_config(path=None):
    """Read a case configuration. Relative paths in it resolve against its own directory."""
    path = Path(path) if path else HERE / "config.toml"
    config = tomllib.loads(path.read_text(encoding="utf-8"))
    config["_dir"] = path.resolve().parent
    return config


def build_path(config, name):
    directory = config["_dir"] / config["build_dir"]
    directory.mkdir(parents=True, exist_ok=True)
    return directory / name


def config_path(config, value):
    return (config["_dir"] / value).resolve()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


# Inputs are changes from the first sample of the window, so the model sees the
# shape of an event rather than the absolute pressure or flow of a given site.
PRESSURE_SCALE_BAR = 1.0
FLOW_SCALE_LPM = 5.0


def features(windows):
    """(N, window, 2) readings of pressure and flow -> (N, 2 * window) model inputs."""
    delta = windows - windows[:, :1, :]
    scaled = delta / np.array([PRESSURE_SCALE_BAR, FLOW_SCALE_LPM], dtype=np.float32)
    return scaled.reshape(len(windows), -1).astype(np.float32)


def config_argument():
    return sys.argv[1] if len(sys.argv) > 1 else None
