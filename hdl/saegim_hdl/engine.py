"""A fixed-function engine for a two-layer integer perceptron.

The engine is generated from a quantized model: its weights become read-only
memories, its biases and rescale factor become constants. It computes

    hidden = clip((x @ w1 + b1) * multiplier + round >> shift, 0, 2**(bits-1) - 1)
    scores = hidden @ w2 + b2
    result = argmax(scores), the first index on a tie

with one multiply-accumulate per clock cycle, so it needs one DSP block for the
products. Reads from memory are pipelined: the next product's operands are
fetched while the current one is added, so a window takes about
inputs * hidden + hidden * classes cycles.

Use it by writing the window's inputs through the x_* port while the engine is
idle, then pulsing ``start``. ``done`` pulses for one cycle when ``result`` is
valid. ``reference`` gives the same answer in software, for tests.
"""

from amaranth import Array, Const, Module, Mux, Signal, signed
from amaranth.lib import wiring
from amaranth.lib.memory import Memory
from amaranth.lib.wiring import In, Out



class TwoLayerEngine(wiring.Component):
    def __init__(self, w1, b1, w2, b2, multiplier, shift, bits=8, acc_width=24):
        self.inputs, self.hidden = len(w1), len(w1[0])
        self.classes = len(w2[0])
        if len(w2) != self.hidden:
            raise ValueError("w2 must have one row per hidden unit")
        if not 0 < shift < 64 or multiplier <= 0:
            raise ValueError("the rescale needs a positive multiplier and shift")
        top = 2 ** (bits - 1) - 1
        worst = max(top * top * self.inputs + max(abs(int(b)) for b in b1),
                    top * top * self.hidden + max(abs(int(b)) for b in b2))
        if worst.bit_length() + 1 > acc_width:
            raise ValueError(f"a sum can need {worst.bit_length() + 1} bits; acc_width is {acc_width}")

        self.bits, self.acc_width = bits, acc_width
        self.multiplier, self.shift = int(multiplier), int(shift)
        # Weights are stored one output at a time, so each layer reads them in order.
        self._w1 = [int(w1[i][j]) for j in range(self.hidden) for i in range(self.inputs)]
        self._w2 = [int(w2[j][k]) for k in range(self.classes) for j in range(self.hidden)]
        self._b1 = [int(b) for b in b1]
        self._b2 = [int(b) for b in b2]
        super().__init__({
            "x_addr": In(range(self.inputs)),
            "x_data": In(signed(bits)),
            "x_we": In(1),
            "start": In(1),
            "busy": Out(1),
            "done": Out(1),
            "result": Out(range(self.classes)),
        })

    def elaborate(self, platform):
        m = Module()
        bits, acc_width = self.bits, self.acc_width
        top = 2 ** (bits - 1) - 1

        m.submodules.w1 = w1 = Memory(shape=signed(bits), depth=len(self._w1), init=self._w1)
        m.submodules.w2 = w2 = Memory(shape=signed(bits), depth=len(self._w2), init=self._w2)
        m.submodules.x = x = Memory(shape=signed(bits), depth=self.inputs, init=[])
        m.submodules.h = h = Memory(shape=signed(bits), depth=self.hidden, init=[])
        w1_rd, w2_rd, x_rd, h_rd = w1.read_port(), w2.read_port(), x.read_port(), h.read_port()
        x_wr, h_wr = x.write_port(), h.write_port()
        b1 = Array(Const(b, signed(acc_width)) for b in self._b1)
        b2 = Array(Const(b, signed(acc_width)) for b in self._b2)

        # Issue stage: which product to fetch next.
        layer = Signal()                       # 0: inputs -> hidden, 1: hidden -> scores
        inner = Signal(range(max(self.inputs, self.hidden)))
        outer = Signal(range(max(self.hidden, self.classes)))
        w_addr = Signal(range(max(len(self._w1), len(self._w2))))
        issuing = Signal()
        n_inner = Mux(layer, self.hidden - 1, self.inputs - 1)
        n_outer = Mux(layer, self.classes - 1, self.hidden - 1)

        m.d.comb += [
            w1_rd.addr.eq(w_addr), w2_rd.addr.eq(w_addr),
            x_rd.addr.eq(inner), h_rd.addr.eq(inner),
            x_wr.addr.eq(self.x_addr), x_wr.data.eq(self.x_data),
            x_wr.en.eq(self.x_we & ~self.busy),
        ]

        # Multiply stage: the operands fetched in the previous cycle.
        v1, layer1, first1, last1 = Signal(), Signal(), Signal(), Signal()
        outer1 = Signal.like(outer)
        a = Mux(layer1, h_rd.data, x_rd.data)
        b = Mux(layer1, w2_rd.data, w1_rd.data)
        product = Signal(signed(2 * bits))
        m.d.comb += product.eq(a * b)
        acc = Signal(signed(acc_width))
        bias = Mux(layer1, b2[outer1], b1[outer1])

        # Finish stage: a whole sum is ready in acc.
        fin, fin_layer, fin_last = Signal(), Signal(), Signal()
        fin_outer = Signal.like(outer)
        scaled = Signal(signed(acc_width + self.multiplier.bit_length() + 1))
        m.d.comb += scaled.eq((acc * self.multiplier + (1 << (self.shift - 1))) >> self.shift)
        best, best_index = Signal(signed(acc_width)), Signal.like(self.result)

        m.d.sync += [
            v1.eq(issuing), layer1.eq(layer), outer1.eq(outer),
            first1.eq(inner == 0), last1.eq(inner == n_inner),
            fin.eq(v1 & last1), fin_layer.eq(layer1), fin_outer.eq(outer1),
            self.done.eq(0),
        ]
        m.d.sync += fin_last.eq(v1 & last1 & layer1 & (outer1 == self.classes - 1))

        with m.If(v1):
            m.d.sync += acc.eq(Mux(first1, bias, acc) + product)

        m.d.comb += [h_wr.addr.eq(fin_outer), h_wr.en.eq(fin & ~fin_layer)]
        m.d.comb += h_wr.data.eq(Mux(scaled < 0, 0, Mux(scaled > top, top, scaled)))
        with m.If(fin & fin_layer):
            with m.If((fin_outer == 0) | (acc > best)):
                m.d.sync += [best.eq(acc), best_index.eq(fin_outer)]
        with m.If(fin_last):
            m.d.sync += [self.busy.eq(0), self.done.eq(1),
                         self.result.eq(Mux((fin_outer == 0) | (acc > best), fin_outer, best_index))]

        # Issue sequencing.
        with m.If(self.start & ~self.busy):
            m.d.sync += [self.busy.eq(1), issuing.eq(1), layer.eq(0),
                         inner.eq(0), outer.eq(0), w_addr.eq(0)]
        with m.Elif(issuing):
            with m.If(inner == n_inner):
                m.d.sync += inner.eq(0)
                with m.If(outer == n_outer):
                    m.d.sync += [outer.eq(0), w_addr.eq(0)]
                    with m.If(layer):
                        m.d.sync += issuing.eq(0)
                    with m.Else():
                        m.d.sync += layer.eq(1)
                with m.Else():
                    m.d.sync += [outer.eq(outer + 1), w_addr.eq(w_addr + 1)]
            with m.Else():
                m.d.sync += [inner.eq(inner + 1), w_addr.eq(w_addr + 1)]
        return m


def reference(engine, x):
    """The engine's answer for one window of integer inputs, computed in software."""
    top = 2 ** (engine.bits - 1) - 1
    hidden = []
    for j in range(engine.hidden):
        total = engine._b1[j] + sum(
            int(x[i]) * engine._w1[j * engine.inputs + i] for i in range(engine.inputs))
        value = (total * engine.multiplier + (1 << (engine.shift - 1))) >> engine.shift
        hidden.append(min(max(value, 0), top))
    scores = [engine._b2[k] + sum(hidden[j] * engine._w2[k * engine.hidden + j]
                                  for j in range(engine.hidden)) for k in range(engine.classes)]
    return scores.index(max(scores)), scores


def cycles(engine):
    """Clock cycles from start to done."""
    return engine.inputs * engine.hidden + engine.hidden * engine.classes + 3


def simulate(engine, windows, limit=1_000_000):
    """Run windows through the engine in Amaranth's simulator.

    Returns (result, cycles from start to done) for each window.
    """
    from amaranth.sim import Simulator

    seen = []

    async def bench(ctx):
        for window in windows:
            for i, value in enumerate(window):
                ctx.set(engine.x_addr, i)
                ctx.set(engine.x_data, int(value))
                ctx.set(engine.x_we, 1)
                await ctx.tick()
            ctx.set(engine.x_we, 0)
            ctx.set(engine.start, 1)
            await ctx.tick()
            ctx.set(engine.start, 0)
            elapsed = 1
            while not ctx.get(engine.done):
                await ctx.tick()
                elapsed += 1
                if elapsed > limit:
                    raise RuntimeError("the engine did not finish")
            seen.append((ctx.get(engine.result), elapsed))

    sim = Simulator(engine)
    sim.add_clock(1e-6)
    sim.add_testbench(bench)
    sim.run()
    return seen
