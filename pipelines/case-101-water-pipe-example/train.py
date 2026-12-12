"""Step 2: train a small classifier on the simulated windows.

    python train.py [config.toml]

The model is a two-layer perceptron, small enough to run on a handful of
multiply-accumulate units: inputs -> hidden (ReLU) -> one score per class.
It is trained with plain NumPy so the step needs no machine learning framework.
"""

import numpy as np

from common import build_path, config_argument, features, load_config, write_json


def split(config, count, rng):
    order = rng.permutation(count)
    held_out = int(count * config["model"]["validation_share"])
    return order[held_out:], order[:held_out]


def forward(params, x):
    hidden = np.maximum(x @ params["w1"] + params["b1"], 0)
    return hidden, hidden @ params["w2"] + params["b2"]


def predict(params, x):
    return forward(params, x)[1].argmax(axis=1)


def confusion(labels, predicted, classes):
    matrix = np.zeros((classes, classes), dtype=int)
    np.add.at(matrix, (labels, predicted), 1)
    return matrix


def train(config, x, y, rng):
    m = config["model"]
    inputs, hidden, classes = x.shape[1], m["hidden"], len(config["signals"]["classes"])
    params = {
        "w1": rng.normal(0, np.sqrt(2 / inputs), (inputs, hidden)).astype(np.float32),
        "b1": np.zeros(hidden, np.float32),
        "w2": rng.normal(0, np.sqrt(2 / hidden), (hidden, classes)).astype(np.float32),
        "b2": np.zeros(classes, np.float32),
    }
    adam = {k: (np.zeros_like(v), np.zeros_like(v)) for k, v in params.items()}
    step, (beta1, beta2), lr = 0, (0.9, 0.999), m["learning_rate"]
    onehot = np.eye(classes, dtype=np.float32)[y]

    for _ in range(m["epochs"]):
        order = rng.permutation(len(x))
        for start in range(0, len(x), m["batch"]):
            batch = order[start:start + m["batch"]]
            xb, tb = x[batch], onehot[batch]
            hidden_out, scores = forward(params, xb)
            scores -= scores.max(axis=1, keepdims=True)
            probs = np.exp(scores)
            probs /= probs.sum(axis=1, keepdims=True)
            d_scores = (probs - tb) / len(batch)
            d_hidden = (d_scores @ params["w2"].T) * (hidden_out > 0)
            grads = {
                "w2": hidden_out.T @ d_scores, "b2": d_scores.sum(axis=0),
                "w1": xb.T @ d_hidden, "b1": d_hidden.sum(axis=0),
            }
            step += 1
            for k, g in grads.items():
                mean, var = adam[k]
                mean[:] = beta1 * mean + (1 - beta1) * g
                var[:] = beta2 * var + (1 - beta2) * g * g
                corrected = mean / (1 - beta1**step) / (np.sqrt(var / (1 - beta2**step)) + 1e-8)
                params[k] -= lr * corrected
    return params


def main(path=None):
    config = load_config(path)
    data = np.load(build_path(config, "dataset.npz"))
    x, y = features(data["windows"]), data["labels"]
    rng = np.random.default_rng(config["seed"] + 1)
    train_idx, val_idx = split(config, len(y), rng)
    params = train(config, x[train_idx], y[train_idx], rng)

    classes = config["signals"]["classes"]
    predicted = predict(params, x[val_idx])
    matrix = confusion(y[val_idx], predicted, len(classes))
    accuracy = float((predicted == y[val_idx]).mean())
    np.savez(build_path(config, "model-float.npz"), validation=val_idx, **params)
    write_json(build_path(config, "model-float.json"), {
        "validation_accuracy": round(accuracy, 4),
        "classes": classes,
        "confusion": matrix.tolist(),
        "shape": [x.shape[1], config["model"]["hidden"], len(classes)],
    })
    print(f"validation accuracy {accuracy:.3f}")
    for name, row in zip(classes, matrix):
        print(f"  {name:<13} {row.tolist()}")


if __name__ == "__main__":
    main(config_argument())
