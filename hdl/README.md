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

## Place, route and check timing

```sh
python -m saegim_hdl.pnr --target targets/ice40-up5k.toml --clock-hz 12000000 engine-demo
```

## Layout

| Path | Contents |
| --- | --- |
| `saegim_hdl/` | Blocks, each with a software reference model, the resource check and the place-and-route check |
| `targets/` | Resource budgets, device and package for target chips |
| `tests/` | Simulation tests, resource check tests and place-and-route tests |
