import time

import numpy as np
import pytest

from tests.test_actions import face_off
from train.env import BotEnv, zero_actions
from train.protocol import ACTION_DTYPE, ATTACK

pytestmark = pytest.mark.server


def others(env, obs, bot): return obs[bot, env.layout["others"]].reshape(8, 18)


def two_bots():
    return BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False)


def ev(env, obs, bot, name): return obs[bot, env.layout[name]][0]


def test_no_exact_health_of_others(server):
    with two_bots() as env:
        assert [k for k in env.layout if "health" in k] == ["self_health"]


def test_facing_away_unseen_then_seen(server):
    with two_bots() as env:
        env.command("tp b0_0 0.5 100 -3 180 0"); env.command("tp b0_1 0.5 100 3 180 0")   # b0_0 faces away
        obs = env.step(zero_actions(2)).obs
        assert others(env, obs, 0)[0, 0] == 0
        env.command("tp b0_0 0.5 100 -3 0 0"); obs = env.step(zero_actions(2)).obs
        assert others(env, obs, 0)[0, :2].tolist() == [1, 1]


def test_wall_blocks_sight_and_memory_ages(server):
    with two_bots() as env:
        env.command("tp b0_0 0.5 100 -3 0 0"); env.command("tp b0_1 0.5 100 3 180 0")
        obs = env.step(zero_actions(2)).obs
        assert others(env, obs, 0)[0, :2].tolist() == [1, 1]
        assert env.command("fill -3 100 0 3 103 0 minecraft:stone") != 0
        for _ in range(10):
            obs = env.step(zero_actions(2)).obs
        o = others(env, obs, 0)
        assert o[0, 0] == 1 and o[0, 1] == 0 and o[0, 9] == np.float32(10 / 200)   # present, visible_now, seen_ago
        for _ in range(200):
            obs = env.step(zero_actions(2)).obs
        assert others(env, obs, 0)[0, 0] == 0


def test_events_damage_and_death(server):
    with two_bots() as env:
        face_off(env, -1.0, 1.5)
        a = zero_actions(2)
        a["flags"][0] = ATTACK
        obs = env.step(a).obs            # the attack lands in this tick
        assert ev(env, obs, 0, "ev_damage_dealt") > 0
        assert ev(env, obs, 1, "ev_damage_taken") > 0
        env.command("kill b0_1")
        obs = env.step(zero_actions(2)).obs
        assert ev(env, obs, 1, "ev_died") == 1
        assert ev(env, obs, 0, "ev_kills") == 0


def random_actions(rng, n):
    a = np.zeros(n, dtype=ACTION_DTYPE)
    a["forward"] = rng.integers(-1, 2, n)
    a["strafe"] = rng.integers(-1, 2, n)
    a["flags"] = rng.integers(0, 64, n)
    a["use"] = rng.integers(0, 3, n)
    a["hotbar"] = rng.integers(-1, 9, n)
    a["dyaw"] = rng.uniform(-90, 90, n)
    a["dpitch"] = rng.uniform(-90, 90, n)
    return a


def test_dead_bot_ignores_actions(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        env.command("kill b0_1")
        rng = np.random.default_rng(0)
        for _ in range(20):
            obs = env.step(random_actions(rng, 2)).obs
            assert ev(env, obs, 1, "ev_died") == 1
        obs = env.step(zero_actions(2), reset=np.array([True])).obs
        assert ev(env, obs, 1, "ev_died") == 0


def test_obs_finite_far_away(server):
    with two_bots() as env:
        env.command("tp b0_0 5000 300 5000")
        env.command("tp b0_1 0.5 100 0.5 facing 5000 300 5000")   # looks toward the far bot
        for _ in range(50):
            start = time.perf_counter()
            obs = env.step(zero_actions(2)).obs
            assert time.perf_counter() - start < 1.0
            assert others(env, obs, 1)[:, 1].sum() == 0                # too far to be seen
        assert np.isfinite(obs).all()


def test_swing_seen_then_over(server):
    with two_bots() as env:
        face_off(env, -1.0, 1.5)
        a = zero_actions(2)
        a["flags"][1] = ATTACK               # b0_1 swings at b0_0
        o = others(env, env.step(a).obs, 0)
        assert o[0, :2].tolist() == [1, 1] and o[0, 16] == 1                  # visible, swinging
        for _ in range(10):
            obs = env.step(zero_actions(2)).obs
        assert others(env, obs, 0)[0, 16] == 0


def test_arenas_isolated(server):
    with BotEnv(2, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        for i in range(30): obs = env.step(zero_actions(4)).obs
        assert (others(env, obs, 0)[:, 0].sum() <= 1) and (others(env, obs, 2)[:, 0].sum() <= 1)


def below(env, obs, bot):
    """Voxel cells at dy = -1, the layer the bot stands on."""
    return obs[bot, env.layout["voxels"]].reshape(7, 7, 7)[-1 + 4]


def test_voxels_see_platform_and_drop(server):
    with two_bots() as env:
        obs = env.step(zero_actions(2)).obs
        assert (below(env, obs, 0) == 1).all()
        env.command("tp b0_0 16.0 100 0.5")      # platform edge: centre x 0.5 + 15.5
        obs = env.step(zero_actions(2)).obs
        assert (below(env, obs, 0) == 0).any()
