import random

import pytest
from saegim_hdl.engine import TwoLayerEngine, cycles, reference, simulate


def random_model(rng, inputs, hidden, classes):
    w1 = [[rng.randint(-127, 127) for _ in range(hidden)] for _ in range(inputs)]
    w2 = [[rng.randint(-127, 127) for _ in range(classes)] for _ in range(hidden)]
    b1 = [rng.randint(-3000, 3000) for _ in range(hidden)]
    b2 = [rng.randint(-3000, 3000) for _ in range(classes)]
    return TwoLayerEngine(w1, b1, w2, b2, multiplier=rng.randint(1 << 14, (1 << 15) - 1),
                          shift=rng.randint(18, 24))


def run_windows(engine, windows):
    return simulate(engine, windows, limit=100_000)


@pytest.mark.parametrize("shape", [(8, 4, 3), (12, 6, 5), (5, 3, 2)])
def test_matches_reference(shape):
    rng = random.Random(sum(shape))
    engine = random_model(rng, *shape)
    windows = [[rng.randint(-127, 127) for _ in range(shape[0])] for _ in range(12)]
    for window, (result, elapsed) in zip(windows, run_windows(engine, windows)):
        assert result == reference(engine, window)[0]
        assert elapsed == cycles(engine)


def test_ties_pick_the_first_class():
    # Zero weights in layer 2 make every score equal its bias.
    engine = TwoLayerEngine([[1, 2], [3, 4]], [0, 0], [[0, 0, 0], [0, 0, 0]], [5, 9, 9],
                            multiplier=1 << 14, shift=14)
    [(result, _)] = run_windows(engine, [[10, -10]])
    assert result == 1


@pytest.mark.filterwarnings("ignore")
def test_rejects_an_accumulator_that_can_overflow():
    with pytest.raises(ValueError, match="acc_width"):
        TwoLayerEngine([[127]] * 2000, [0], [[1]], [0], multiplier=1, shift=1, acc_width=24)
