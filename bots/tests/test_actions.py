import numpy as np
import pytest

from train.env import BotEnv, zero_actions
from train.protocol import ATTACK, START_ELYTRA

pytestmark = pytest.mark.server


def two_bots():
    return BotEnv(1, [(0, "overworld_army"), (1, "overworld_army")], launch=False)


def test_walk_forward_moves_toward_centre(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        a = zero_actions(2)
        a["forward"][0] = 1
        for _ in range(20):
            obs = env.step(a).obs
        assert np.linalg.norm(obs[0, env.layout["self_pos"]][[0, 2]]) < 8 - 3   # walked >3 blocks toward centre


def test_turn_is_capped(server):
    with two_bots() as env:
        o0 = env.step(zero_actions(2)).obs
        a = zero_actions(2)
        a["dyaw"][0] = 170
        o1 = env.step(a).obs
        s0, s1 = o0[0, env.layout["self_yaw_sincos"]], o1[0, env.layout["self_yaw_sincos"]]
        turned = np.degrees(np.arccos(np.clip(np.dot(s0, s1), -1, 1)))
        assert abs(turned - 45) < 0.5


def attack_target_at(env, z0, z1):
    """Puts b0_0 at z0 facing +z and b0_1 at z1 facing -z, lets attack strength refill, attacks once."""
    env.step(zero_actions(2))
    env.command(f"tp b0_0 0.5 100 {z0} 0 0")
    env.command(f"tp b0_1 0.5 100 {z1} 180 0")
    for _ in range(20):
        env.step(zero_actions(2))        # attack strength refills
    a = zero_actions(2)
    a["flags"][0] = ATTACK
    env.step(a)
    return env.step(zero_actions(2)).obs


def test_attack_in_range_damages_target(server):
    with two_bots() as env:
        obs = attack_target_at(env, -1.0, 1.5)   # 2.5 apart, facing
        assert obs[1, env.layout["self_health"]][0] < 1.0


def test_attack_out_of_reach_does_nothing(server):
    with two_bots() as env:
        obs = attack_target_at(env, -3.0, 3.0)   # 6 apart, facing
        assert obs[1, env.layout["self_health"]][0] == 1.0


def test_hotbar_switch(server):
    with two_bots() as env:
        a = zero_actions(2)
        a["hotbar"][0] = 1
        obs = env.step(a).obs
        assert obs[0, env.layout["self_selected_slot"]].argmax() == 1


def test_shield_raise_and_lower(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        a = zero_actions(2)
        a["use"][0] = 1
        assert env.step(a).obs[0, env.layout["self_using_item"]][0] == 1
        a["use"][0] = 2
        assert env.step(a).obs[0, env.layout["self_using_item"]][0] == 0


def test_elytra_starts_only_when_falling(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        env.command("item replace entity b0_0 armor.chest with minecraft:elytra")
        a = zero_actions(2)
        a["flags"][0] = START_ELYTRA
        assert env.step(a).obs[0, env.layout["self_fall_flying"]][0] == 0    # on the ground: no
        env.command("execute as b0_0 at @s run tp @s ~ ~20 ~")
        env.step(zero_actions(2))
        env.step(zero_actions(2))
        assert env.step(a).obs[0, env.layout["self_fall_flying"]][0] == 1
