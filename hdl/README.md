# Saegim hardware blocks

Hardware blocks for Saegim's inference engines, written in Amaranth. The toolchain and the reasons for it are in [docs/hdl-toolchain.md](../docs/hdl-toolchain.md).

## Set up

From this directory, with Python 3.11 or later:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

## Run the tests

```sh
pytest
```

## Check a design against a chip

```sh
python -m saegim_hdl.fit --target targets/ice40-up5k.toml mac
```

The first run takes longer while the YoWASP build of Yosys prepares itself.

## Layout

| Path | Contents |
| --- | --- |
| `saegim_hdl/` | Blocks, each with a software reference model, and the resource check |
| `targets/` | Resource budgets for target chips |
| `tests/` | Simulation tests and resource check tests |
