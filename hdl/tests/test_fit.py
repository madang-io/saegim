from pathlib import Path

from saegim_hdl import fit

TARGETS = Path(__file__).resolve().parents[1] / "targets"


def test_mac_fits_up5k_with_one_dsp_block():
    result = fit.check("mac", TARGETS / "ice40-up5k.toml")
    used = {row["resource"]: row["used"] for row in result["resources"]}
    assert result["fits"]
    assert used["dsp_blocks"] == 1
    assert used["flip_flops"] == 24


def test_over_budget_fails(tmp_path):
    tight = tmp_path / "tight.toml"
    tight.write_text(
        'name = "No DSP blocks"\nfamily = "ice40"\n[budget]\ndsp_blocks = 0\n',
        encoding="utf-8",
    )
    assert fit.main(["mac", "--target", str(tight)]) == 1


def test_flip_flop_variants_are_counted_together():
    cells = {"SB_DFF": 2, "SB_DFFE": 3, "SB_DFFESR": 4, "SB_LUT4": 10, "SB_CARRY": 12}
    totals = fit.count(cells, "ice40")
    assert totals["flip_flops"] == 9
    assert totals["logic_cells"] == 12
