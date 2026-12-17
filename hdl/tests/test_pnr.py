from pathlib import Path

from saegim_hdl import pnr

TARGET = Path(__file__).resolve().parents[1] / "targets" / "ice40-up5k.toml"


def test_demo_engine_meets_12_mhz_on_up5k():
    result = pnr.place_and_route(pnr.DEMO_DESIGNS["engine-demo"](), TARGET, 12e6)
    used = {row["resource"]: row["used"] for row in result["resources"]}
    assert result["routed"] and result["meets_timing"]
    assert used["dsp_blocks"] == 1
    assert 0 < used["pins"] <= 39


def test_same_seed_gives_same_result():
    first = pnr.place_and_route(pnr.DEMO_DESIGNS["engine-demo"](), TARGET, 12e6, seed=3)
    second = pnr.place_and_route(pnr.DEMO_DESIGNS["engine-demo"](), TARGET, 12e6, seed=3)
    assert first == second


def test_a_clock_out_of_reach_is_routed_but_misses():
    result = pnr.place_and_route(pnr.DEMO_DESIGNS["engine-demo"](), TARGET, 500e6)
    assert result["routed"] and not result["meets_timing"]
    assert result["fmax_hz"] < 500e6
    assert pnr.main(["engine-demo", "--target", str(TARGET), "--clock-hz", "500e6"]) == 1
