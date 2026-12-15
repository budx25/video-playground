import socket

import numpy as np
import pytest

from train.env import BotEnv, CommandError, zero_actions

pytestmark = pytest.mark.server


def test_one_tick_per_step(server):
    with BotEnv(1, [], launch=False) as env:
        t0 = env.step(zero_actions(0)).tick
        for _ in range(10):
            t = env.step(zero_actions(0)).tick
        assert t == t0 + 10


def test_command_result(server):
    with BotEnv(1, [], launch=False) as env:
        assert env.command("time set day") == 1000  # the command's own result
        with pytest.raises(CommandError):
            env.command("this_is_not_a_command")


def test_reconnect_after_abrupt_close(server):
    with BotEnv(1, [], launch=False) as env:
        env.step(zero_actions(0))
        env.sock.close()  # simulate a crashed trainer
    with BotEnv(1, [], launch=False) as env2:
        assert env2.step(zero_actions(0)).tick > 0


def test_garbage_then_reconnect(server):
    s = socket.create_connection(("127.0.0.1", 25599))
    s.sendall(b"\x00" * 64)
    s.close()
    with BotEnv(1, [], launch=False) as env:
        assert env.step(zero_actions(0)).tick > 0


def test_ticks_advance_past_pause_when_empty(server):
    with BotEnv(1, [], launch=False) as env:
        t0 = env.step(zero_actions(0)).tick
        for _ in range(1300):
            t = env.step(zero_actions(0)).tick
        assert t == t0 + 1300


def test_all_timings_reported(server):
    with BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        env.step(zero_actions(2))
        timings = env.step(zero_actions(2)).timings
        assert all(0 < t < 1e6 for t in timings), timings


def test_ready_marks_reward_only_fields(server):
    with BotEnv(1, [], launch=False) as env:
        assert env.meta["reward_only"] == ["ev_damage_dealt", "ev_kills"]
        assert all(name in env.layout for name in env.meta["reward_only"])


def test_policy_obs_drops_reward_only_fields(server):
    with BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        obs = env.step(zero_actions(2)).obs
        removed = [env.layout[name] for name in env.meta["reward_only"]]
        keep = np.ones(env.obs_dim, dtype=bool)
        for s in removed:
            keep[s] = False
        policy = env.policy_obs(obs)
        assert env.policy_dim == env.obs_dim - sum(s.stop - s.start for s in removed)
        assert policy.shape == (2, env.policy_dim)
        assert np.array_equal(policy, obs[:, keep])            # the rest, in order
        assert env.step(zero_actions(2)).obs.shape == (2, env.obs_dim)   # step() still gives the full obs
