import math

import pytest

from train.bench import run_config
from train.env import BotEnv

pytestmark = pytest.mark.server


def test_run_config_smoke(server):
    r = run_config(lambda n, s: BotEnv(n, s, launch=False), n_arenas=1, bots=2, warmup=5, steps=20)
    assert set(r) == {"ticks_per_s", "bot_steps_per_s", "ms_actions", "ms_tick", "ms_obs", "ms_python"}
    assert all(v > 0 and math.isfinite(v) for v in r.values()), r
