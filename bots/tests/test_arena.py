import numpy as np
import pytest

from train.env import BotEnv, CommandError, zero_actions

pytestmark = pytest.mark.server


def test_bots_spawn_on_circle(server):
    with BotEnv(2, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        obs = env.step(zero_actions(4)).obs
        pos = obs[:, env.layout["self_pos"]]
        assert np.allclose(np.linalg.norm(pos[:, [0, 2]], axis=1), 8, atol=0.6)   # relative to own arena
        assert np.allclose(pos[:, 1], 0, atol=0.1)


def test_kit_applied(server):
    with BotEnv(1, [(0, "nether_army"), (1, "end_army")], launch=False) as env:
        env.step(zero_actions(2))
        assert env.command("clear b0_0 minecraft:netherite_sword 0") == 1
        assert env.command("clear b0_1 minecraft:netherite_chestplate 0") == 1


def test_reset_restores_health_and_position(server):
    with BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        assert env.command("damage b0_0 10") != 0
        assert env.command("execute as b0_0 at @s run tp @s ~ ~ ~5") != 0
        obs = env.step(zero_actions(2)).obs
        assert obs[0, env.layout["self_health"]][0] == 0.5
        assert abs(np.linalg.norm(obs[0, env.layout["self_pos"]][[0, 2]]) - np.hypot(8, 5)) < 0.6
        obs = env.step(zero_actions(2), reset=np.array([True])).obs
        assert obs[0, env.layout["self_health"]][0] == 1.0
        assert abs(np.linalg.norm(obs[0, env.layout["self_pos"]][[0, 2]]) - 8) < 0.6


def test_unknown_kit_drops_connection(server):
    with pytest.raises(ConnectionError):
        BotEnv(1, [(0, "no_such_kit")], launch=False)
    with BotEnv(1, [(0, "overworld_army")], launch=False) as env:
        assert env.step(zero_actions(1)).obs.shape == (1, env.obs_dim)


def test_reset_ignores_this_steps_actions(server):
    with BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        fresh = env.step(zero_actions(2)).obs
        a = zero_actions(2)
        a["dyaw"][:] = 45
        a["hotbar"][:] = 3
        obs = env.step(a, reset=np.array([True])).obs
        assert (obs[:, env.layout["self_selected_slot"]].argmax(axis=1) == 0).all()
        assert np.allclose(obs[:, env.layout["self_yaw_sincos"]], fresh[:, env.layout["self_yaw_sincos"]], atol=1e-5)


def test_clear_releases_forced_chunks(server):
    with BotEnv(2, [], launch=False) as env:
        assert env.command("forceload query 256 0") == 1     # arena 1
    with BotEnv(1, [], launch=False) as env:
        with pytest.raises(CommandError):
            env.command("forceload query 256 0")
