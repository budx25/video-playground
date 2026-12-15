import re
import time

import numpy as np
import pytest

from train.env import BotEnv, CommandError, zero_actions
from train.protocol import ATTACK
from train.server import LOG_PATH, RUN_DIR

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


def saved_player_files():
    world = RUN_DIR / "world"
    return {p: p.stat().st_mtime_ns for d in ("playerdata", "stats", "advancements") for p in (world / d).glob("*")}


def test_resets_save_no_player_files_and_log_no_joins(server):
    before = saved_player_files()
    log_start = LOG_PATH.stat().st_size
    with BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        for _ in range(5):
            env.step(zero_actions(2), reset=np.array([True]))
    with BotEnv(1, [], launch=False) as env:
        env.step(zero_actions(0))                             # the last session's bots are gone by now
    time.sleep(2)                                             # gradle forwards the server's output with a delay
    assert saved_player_files() == before
    log = LOG_PATH.read_bytes()[log_start:].decode("utf-8", "replace")
    assert not re.search(r"b0_\d+(\[local\] logged in| joined the game| left the game)", log), log


def test_reset_bot_starts_fresh(server):
    with BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        env.step(zero_actions(2))
        env.command("effect give b0_0 minecraft:slowness infinite 1 true")
        env.command("damage b0_0 6")
        env.command("clear b0_0")
        obs = env.step(zero_actions(2), reset=np.array([True])).obs
        assert obs[0, env.layout["self_health"]][0] == 1.0
        assert env.command("clear b0_0 minecraft:diamond_sword 0") == 1
        with pytest.raises(CommandError):
            env.command("effect clear b0_0")                  # no effects to remove


def test_first_step_in_newly_loaded_arena_can_hit(server):
    # No other test uses arena 3, so this CONFIG loads its chunks. Their entity sections load asynchronously; until
    # they do, entity searches (the crosshair pick, the observation) find nobody there. Seen after a fresh launch.
    with BotEnv(4, [(0, "overworld_army"), (1, "overworld_army")], launch=False) as env:
        x = 3 * 256 + 0.5
        env.command(f"tp b3_0 {x} 100 -1.0 0 0")
        env.command(f"tp b3_1 {x} 100 1.5 180 0")
        a = zero_actions(8)
        a["flags"][6] = ATTACK                                # b3_0 hits b3_1, 2.5 ahead, on the first step
        env.step(a)
        obs = env.step(zero_actions(8)).obs
        assert obs[7, env.layout["self_health"]][0] < 1.0
