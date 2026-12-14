"""Check whether a design fits the resource budget of a target chip.

    python -m saegim_hdl.fit --target targets/ice40-up5k.toml mac

The design is converted to Yosys's RTLIL format with Amaranth and synthesized with Yosys
for the target family. The cell counts are compared with the target's budget
and written as JSON, so later steps and other cases can read them. The exit
status is 1 when any resource is over budget.

Synthesis alone does not place or route the design, so the counts are a lower
bound: placed designs can use noticeably more logic cells. saegim_hdl.pnr places
and routes a design and checks its timing.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from amaranth.back import rtlil

from .mac import MAC

# The multiply-accumulate shape that engines are sized against.
MAC_SHAPE = {"width": 8, "acc_width": 24}

DESIGNS = {
    "mac": lambda: MAC(**MAC_SHAPE),
}

# Yosys cell types counted toward each budget entry, per family.
CELLS = {
    "ice40": {
        "logic_cells": ("SB_LUT4", "SB_CARRY"),
        "flip_flops": ("SB_DFF",),
        "dsp_blocks": ("SB_MAC16",),
        "block_ram": ("SB_RAM40_4K",),
        "single_port_ram": ("SB_SPRAM256KA",),
    },
}

SYNTH = {
    "ice40": "synth_ice40 -dsp -top {top}",
}


def yosys_command():
    """Use $YOSYS if set, otherwise the pinned YoWASP build."""
    if os.environ.get("YOSYS"):
        return [os.environ["YOSYS"]]
    # Look beside the running interpreter too, so an unactivated virtual
    # environment still finds the pinned build.
    found = shutil.which("yowasp-yosys") or shutil.which(
        "yowasp-yosys", path=str(Path(sys.executable).parent))
    if not found:
        sys.exit("Yosys not found: install the package with pip or set $YOSYS")
    return [found]


def synthesize(design, family, workdir, top="top"):
    source = workdir / f"{top}.il"
    stats = workdir / "stat.json"
    source.write_text(rtlil.convert(design, name=top), encoding="utf-8")
    # Relative paths, because the YoWASP build can only see its working directory.
    script = f"read_rtlil {source.name}; {SYNTH[family].format(top=top)}; tee -q -o {stats.name} stat -json"
    subprocess.run(yosys_command() + ["-q", "-p", script], check=True, cwd=workdir)
    report = json.loads(stats.read_text(encoding="utf-8"))
    return report["modules"][f"\\{top}"]["num_cells_by_type"]


def count(cells, family):
    """Sum cell counts into the budget's resource names.

    A pattern ending in a cell family name, such as SB_DFF, also counts its
    variants, such as SB_DFFE and SB_DFFSR.
    """
    totals = {}
    for resource, patterns in CELLS[family].items():
        totals[resource] = sum(
            n for cell, n in cells.items()
            if any(cell == p or (p == "SB_DFF" and cell.startswith(p)) for p in patterns)
        )
    # SB_CARRY cells share logic cells with SB_LUT4 on iCE40, so a carry does
    # not cost a cell of its own. Count the larger of the two, not the sum.
    if family == "ice40":
        totals["logic_cells"] = max(cells.get("SB_LUT4", 0), cells.get("SB_CARRY", 0))
    return totals


def check(name, target_path):
    """Check a named design from DESIGNS."""
    return measure(DESIGNS[name](), target_path, name)


def measure(design, target_path, name="design"):
    """Synthesize any Amaranth design for the target and compare it with the budget."""
    target = tomllib.loads(Path(target_path).read_text(encoding="utf-8"))
    family = target["family"]
    with tempfile.TemporaryDirectory() as tmp:
        cells = synthesize(design, family, Path(tmp))
    used = count(cells, family)
    rows = [
        {"resource": r, "used": used.get(r, 0), "budget": b,
         "share": round(used.get(r, 0) / b, 4) if b else None}
        for r, b in target["budget"].items()
    ]
    return {
        "design": name,
        "target": target["name"],
        "fits": all(row["used"] <= row["budget"] for row in rows),
        "resources": rows,
        "cells": cells,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("design", choices=sorted(DESIGNS))
    parser.add_argument("--target", required=True, help="target budget file (TOML)")
    parser.add_argument("--json", type=Path, help="also write the result to this file")
    args = parser.parse_args(argv)

    result = check(args.design, args.target)
    for row in result["resources"]:
        share = "n/a" if row["share"] is None else f"{row['share']:.1%}"
        print(f"{row['resource']:<16} {row['used']:>6} / {row['budget']:<6} {share:>7}")
    print(f"{result['design']} on {result['target']}: {'fits' if result['fits'] else 'DOES NOT FIT'}")
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["fits"] else 1


if __name__ == "__main__":
    sys.exit(main())
