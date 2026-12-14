"""Place and route a design on a target chip and check its timing.

    python -m saegim_hdl.pnr --target targets/ice40-up5k.toml --clock-hz 12000000 engine-demo

The design is synthesized with Yosys as in the resource check, then placed and
routed with nextpnr for the device and package named in the target. The result
gives the resources the placed design uses, which can be higher than the
synthesis counts because flip-flops and carries that do not share a logic cell
with a lookup table take cells of their own, and the highest clock frequency
the routed design reaches. Every top-level port takes a pin.

nextpnr's placement depends on a seed, so the same seed gives the same result.
The exit status is 1 when the design cannot be placed and routed or misses the
clock.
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

from . import fit
from .engine import TwoLayerEngine

# nextpnr's cell types counted toward each budget entry, per family.
PLACED = {
    "ice40": {
        "logic_cells": "ICESTORM_LC",
        "dsp_blocks": "ICESTORM_DSP",
        "block_ram": "ICESTORM_RAM",
        "single_port_ram": "ICESTORM_SPRAM",
        "pins": "SB_IO",
    },
}

TOOLS = {
    "ice40": "yowasp-nextpnr-ice40",
}

# Clock pins tied to a constant, such as those of a DSP block without
# registers, show up as clocks named after the constant net. They drive
# nothing and are left out of the timing check.
CONSTANT_CLOCKS = ("$PACKER_GND_NET", "$PACKER_VCC_NET")

DEMO_DESIGNS = {
    # A small generated engine, enough to exercise every step quickly.
    "engine-demo": lambda: TwoLayerEngine(
        [[(7 * i + 3 * j) % 255 - 127 for j in range(4)] for i in range(8)], [0] * 4,
        [[(5 * i + j) % 255 - 127 for j in range(3)] for i in range(4)], [0] * 3,
        multiplier=1 << 14, shift=20),
}


def nextpnr_command(family):
    """Use $NEXTPNR if set, otherwise the pinned YoWASP build."""
    if os.environ.get("NEXTPNR"):
        return [os.environ["NEXTPNR"]]
    tool = TOOLS[family]
    found = shutil.which(tool) or shutil.which(tool, path=str(Path(sys.executable).parent))
    if not found:
        sys.exit(f"{tool} not found: install the package with pip or set $NEXTPNR")
    return [found]


def place_and_route(design, target_path, clock_hz, name="design", seed=1, log=None):
    """Synthesize, place and route any Amaranth design and check it against the clock.

    `log`, if given, is a path where nextpnr's output is written.
    """
    target = tomllib.loads(Path(target_path).read_text(encoding="utf-8"))
    family, pnr = target["family"], target["place_and_route"]
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "top.il").write_text(rtlil.convert(design, name="top"), encoding="utf-8")
        # Relative paths, because the YoWASP builds can only see their working directory.
        synth = f"read_rtlil top.il; {fit.SYNTH[family].format(top='top')} -json top.json"
        subprocess.run(fit.yosys_command() + ["-q", "-p", synth], check=True, cwd=work)
        command = nextpnr_command(family) + [
            f"--{pnr['device']}", "--package", pnr["package"],
            "--freq", f"{clock_hz / 1e6:g}", "--seed", str(seed),
            # Report the clock reached even when it misses, and judge it below.
            "--timing-allow-fail",
            "--json", "top.json", "--report", "report.json"]
        run = subprocess.run(command, cwd=work, capture_output=True, text=True)
        if log:
            Path(log).write_text(run.stdout + run.stderr, encoding="utf-8")
        report_path = work / "report.json"
        report = json.loads(report_path.read_text(encoding="utf-8")) if run.returncode == 0 else None

    budget = dict(target["budget"], pins=pnr["pins"])
    rows, fmax = [], None
    if report:
        used = report["utilization"]
        rows = [
            {"resource": r, "used": used.get(cell, {}).get("used", 0), "budget": budget[r],
             "share": round(used.get(cell, {}).get("used", 0) / budget[r], 4) if budget.get(r) else None}
            for r, cell in PLACED[family].items() if r in budget
        ]
        clocks = [c["achieved"] for net, c in report["fmax"].items()
                  if not net.startswith(CONSTANT_CLOCKS)]
        fmax = min(clocks) * 1e6 if clocks else None
    routed = report is not None
    return {
        "design": name,
        "target": target["name"],
        "device": pnr["device"],
        "package": pnr["package"],
        "seed": seed,
        "routed": routed,
        "resources": rows,
        "clock_hz": clock_hz,
        "fmax_hz": round(fmax) if fmax else None,
        "meets_timing": routed and fmax is not None and fmax >= clock_hz,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("design", choices=sorted(DEMO_DESIGNS))
    parser.add_argument("--target", required=True, help="target file (TOML)")
    parser.add_argument("--clock-hz", type=float, required=True)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--json", type=Path, help="also write the result to this file")
    args = parser.parse_args(argv)

    result = place_and_route(DEMO_DESIGNS[args.design](), args.target, args.clock_hz,
                             args.design, args.seed)
    for row in result["resources"]:
        share = "n/a" if row["share"] is None else f"{row['share']:.1%}"
        print(f"{row['resource']:<16} {row['used']:>6} / {row['budget']:<6} {share:>7}")
    if result["routed"]:
        print(f"highest clock {result['fmax_hz'] / 1e6:.1f} MHz, "
              f"against {args.clock_hz / 1e6:g} MHz: {'meets' if result['meets_timing'] else 'MISSES'} timing")
    else:
        print("could not place and route")
    if args.json:
        args.json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["meets_timing"] else 1


if __name__ == "__main__":
    sys.exit(main())
