"""A signed multiply-accumulate unit, the basic step of a small neural network layer."""

from amaranth import Module, Signal, signed
from amaranth.lib import wiring
from amaranth.lib.wiring import In, Out


class MAC(wiring.Component):
    """Multiply two signed inputs and add the product to a running sum.

    On each clock edge:

    - ``clear`` and ``enable``: the sum restarts at ``a * b``.
    - ``clear`` only: the sum restarts at zero.
    - ``enable`` only: ``a * b`` is added to the sum.
    - neither: the sum is held.

    The sum wraps around at ``acc_width`` bits, like two's complement
    arithmetic in software. Choose ``acc_width`` so a layer's longest sum
    cannot overflow: ``2 * width + ceil(log2(terms))`` bits is enough.
    """

    def __init__(self, width=8, acc_width=24):
        if width < 2 or acc_width < 2 * width:
            raise ValueError("acc_width must hold at least one full product")
        self.width = width
        self.acc_width = acc_width
        super().__init__({
            "a": In(signed(width)),
            "b": In(signed(width)),
            "enable": In(1),
            "clear": In(1),
            "acc": Out(signed(acc_width)),
        })

    def elaborate(self, platform):
        m = Module()
        product = Signal(signed(2 * self.width))
        m.d.comb += product.eq(self.a * self.b)

        with m.If(self.clear):
            with m.If(self.enable):
                m.d.sync += self.acc.eq(product)
            with m.Else():
                m.d.sync += self.acc.eq(0)
        with m.Elif(self.enable):
            m.d.sync += self.acc.eq(self.acc + product)
        return m


def reference(acc, a, b, enable, clear, acc_width):
    """The next sum, computed in software, for testing the hardware."""
    if clear:
        value = a * b if enable else 0
    elif enable:
        value = acc + a * b
    else:
        value = acc
    value &= (1 << acc_width) - 1
    return value - (1 << acc_width) if value >> (acc_width - 1) else value
