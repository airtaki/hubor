from collections import Counter

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
from mlx.utils import tree_flatten, tree_map

from hubor_model.model import Model, ModelArgs
from hubor_model.pretrain import SHIFT, WeightedBatches, decay_start_step, load_checkpoint, save_checkpoint, wsd_lr


def test_wsd_warms_up_holds_and_decays_to_zero():
    peak, warmup, total, decay = 1.0, 10, 100, 0.2
    assert wsd_lr(0, peak, warmup, total, decay) == 0.1
    assert wsd_lr(9, peak, warmup, total, decay) == 1.0
    assert decay_start_step(total, decay) == 80
    assert wsd_lr(50, peak, warmup, total, decay) == wsd_lr(79, peak, warmup, total, decay) == 1.0
    assert wsd_lr(90, peak, warmup, total, decay) == 0.5
    assert wsd_lr(100, peak, warmup, total, decay) == 0.0


def stream(start, n):
    return mx.arange(start, start + n, dtype=mx.uint16)


def windows_of_epoch(b):
    """First tokens of the windows of one epoch (the call that starts it included)."""
    seen = Counter()
    x, _ = b()
    for i in range(b.units // b.rows):
        if i:
            x, _ = b()
        for row in x.tolist():
            seen[row[0]] += 1
    return seen


def test_weighted_epoch_visits_each_window_by_its_weight_and_shifts_borders():
    context = 8
    a, w = stream(0, 8 * 20 + 1), stream(1000, 8 * 10 + 1)  # 20 windows weight 1, 10 windows weight 2
    b = WeightedBatches([(a, 1), (w, 2)], context, rows=2, seed=3)
    first = windows_of_epoch(b)
    assert {k: v for k, v in first.items() if k < 1000} == {i * 8: 1 for i in range(20)}
    assert {k: v for k, v in first.items() if k >= 1000} == {1000 + i * 8: 2 for i in range(10)}
    second = windows_of_epoch(b)  # the borders moved by SHIFT tokens
    shift = SHIFT % context
    assert all((k % 1000 - shift) % context == 0 for k in second)
    assert sum(second.values()) == 36  # 19 + 2 × 9 windows, the last odd one left over for the next epoch
    assert max(second.values()) == 2


def test_batches_resume_at_the_same_place():
    a = stream(0, 8 * 50 + 1)
    b1 = WeightedBatches([(a, 1)], 8, rows=4, seed=1)
    for _ in range(17):  # crosses into the second epoch
        b1()
    saved = b1.state()
    b2 = WeightedBatches([(a, 1)], 8, rows=4, seed=1)
    b2.restore(saved)
    for _ in range(5):
        x1, y1 = b1()
        x2, y2 = b2()
        assert mx.array_equal(x1, x2) and mx.array_equal(y1, y2)


def tiny():
    return ModelArgs(vocab_size=64, hidden_size=32, num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2)


def train(model, opt, batches):
    def loss_fn(m, x, y):
        return nn.losses.cross_entropy(m(x), y, reduction="mean")
    grad = nn.value_and_grad(model, loss_fn)
    for x, y in batches:
        _, g = grad(model, x, y)
        opt.update(model, g)
        mx.eval(model.parameters(), opt.state)


def test_checkpoint_resumes_weights_and_optimizer_exactly(tmp_path):
    mx.random.seed(0)
    data = [(mx.random.randint(0, 64, (2, 8)), mx.random.randint(0, 64, (2, 8))) for _ in range(6)]
    mx.random.seed(1)
    m1 = Model(tiny())
    start = dict(tree_flatten(m1.parameters()))
    o1 = optim.AdamW(learning_rate=1e-2, betas=[0.9, 0.95], weight_decay=0.1)
    train(m1, o1, data[:3])
    save_checkpoint(tmp_path / "cp", m1, o1, {"step": 3})
    train(m1, o1, data[3:])

    m2 = Model(tiny())
    m2.load_weights(list(start.items()))
    o2 = optim.AdamW(learning_rate=1e-2, betas=[0.9, 0.95], weight_decay=0.1)
    assert load_checkpoint(tmp_path / "cp", m2, o2) == {"step": 3}
    o2.init(m2.trainable_parameters())
    train(m2, o2, data[3:])
    for (n, p1), (_, p2) in zip(tree_flatten(m1.parameters()), tree_flatten(m2.parameters())):
        assert mx.array_equal(p1, p2), n
    assert o2.state["step"].item() == 6


def test_stop_request_remembers_a_signal_and_gives_the_second_back():
    import os
    import signal

    from hubor_model.pretrain import StopRequest

    before = signal.getsignal(signal.SIGTERM)
    request = StopRequest()
    request.install()
    try:
        assert not request
        os.kill(os.getpid(), signal.SIGTERM)
        assert request and request.name == "SIGTERM"
        assert signal.getsignal(signal.SIGTERM) is before  # a second signal acts as usual
    finally:
        request.uninstall()
    assert signal.getsignal(signal.SIGTERM) is before


def test_running_pid_ignores_a_stale_file(tmp_path):
    import os

    from hubor_model.pretrain import running_pid

    assert running_pid(tmp_path) is None
    (tmp_path / "run.pid").write_text(f"{os.getpid()}\n")
    assert running_pid(tmp_path) is None  # alive, but pytest is not a pretraining run
    (tmp_path / "run.pid").write_text("999999\n")
    assert running_pid(tmp_path) is None
