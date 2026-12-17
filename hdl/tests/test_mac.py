import random

import pytest
from amaranth.sim import Simulator

from saegim_hdl.mac import MAC, reference


def run(dut, steps):
    """Drive (a, b, enable, clear) for each step and return the sums seen after each edge."""
    seen = []

    async def bench(ctx):
        for a, b, enable, clear in steps:
            ctx.set(dut.a, a)
            ctx.set(dut.b, b)
            ctx.set(dut.enable, enable)
            ctx.set(dut.clear, clear)
            await ctx.tick()
            seen.append(ctx.get(dut.acc))

    sim = Simulator(dut)
    sim.add_clock(1e-6)
    sim.add_testbench(bench)
    sim.run()
    return seen


def expected(steps, acc_width):
    acc, out = 0, []
    for a, b, enable, clear in steps:
        acc = reference(acc, a, b, enable, clear, acc_width)
        out.append(acc)
    return out


def test_dot_product():
    a = [3, -4, 7, 127, -128]
    b = [2, 5, -1, 127, -128]
    steps = [(x, y, 1, i == 0) for i, (x, y) in enumerate(zip(a, b))]
    sums = run(MAC(), steps)
    assert sums[-1] == sum(x * y for x, y in zip(a, b))


def test_hold_and_clear():
    steps = [(5, 5, 1, 1), (9, 9, 0, 0), (2, 3, 0, 1), (2, 3, 1, 0)]
    assert run(MAC(), steps) == [25, 25, 0, 6]


def test_wraps_like_twos_complement():
    # Eight products of -128 * -128 overflow a 16-bit sum.
    steps = [(-128, -128, 1, i == 0) for i in range(8)]
    assert run(MAC(width=8, acc_width=16), steps) == expected(steps, 16)


@pytest.mark.parametrize("width,acc_width", [(8, 24), (4, 12), (12, 32)])
def test_matches_reference(width, acc_width):
    rng = random.Random(width * 1000 + acc_width)
    low, high = -(1 << (width - 1)), (1 << (width - 1)) - 1
    steps = [
        (rng.randint(low, high), rng.randint(low, high), rng.random() < 0.8, rng.random() < 0.1)
        for _ in range(500)
    ]
    assert run(MAC(width, acc_width), steps) == expected(steps, acc_width)


def test_rejects_too_narrow_sum():
    with pytest.raises(ValueError):
        MAC(width=8, acc_width=15)
