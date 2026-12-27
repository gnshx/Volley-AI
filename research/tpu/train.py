"""Exercise a temporal head on synthetic features. No match data or model claims."""
import json
from pathlib import Path
import time

import jax
import jax.numpy as jnp
import numpy as np

devices = jax.devices("tpu")
print(devices, flush=True)
rng = np.random.default_rng(42)


def batch(size):
    # Encode three different contact times in a noisy 16-frame sequence.
    x = rng.normal(size=(size, 16, 64)).astype("float32")
    y = rng.integers(3, size=size)
    x[np.arange(size), 3 + 5 * y, :16] += 2
    return jnp.asarray(x), jax.nn.one_hot(y, 3)


def loss(params, x, y):
    hidden = jax.nn.relu(x.reshape(len(x), -1) @ params[0])
    return -jnp.mean(jnp.sum(y * jax.nn.log_softmax(hidden @ params[1]), axis=1))


@jax.jit
def train(params, data):
    def step(weights, inputs):
        grad = jax.grad(loss)(weights, *inputs)
        return tuple(w - 0.05 * g for w, g in zip(weights, grad)), None

    return jax.lax.scan(step, params, data)[0]


with jax.default_device(devices[0]):
    weights = tuple(jnp.asarray(rng.normal(size=(a, b)).astype("float32") / np.sqrt(float(a)).astype("float32"))
                    for a, b in [(1024, 256), (256, 3)])
    test = batch(1024)
    data = tuple(x.reshape(128, 256, *x.shape[1:]) for x in batch(128 * 256))
    initial = float(loss(weights, *test))
    start = time.monotonic()
    weights = train(weights, data)
    final = float(loss(weights, *test))
    result = dict(device=str(weights[0].devices().pop()), kind=devices[0].device_kind,
                  jax=jax.__version__, initial=initial, final=final,
                  seconds_including_compile=time.monotonic() - start)
    print(result, flush=True)
    assert final < initial
    Path("metrics.json").write_text(json.dumps(result))
