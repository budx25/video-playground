import numpy as np
import pytest

from train.env import BotEnv, CommandError, zero_actions
from train.protocol import ATTACK, JUMP, SNEAK, SPRINT, START_ELYTRA, SWAP_OFFHAND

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


def face_off(env, z0, z1):
    """Puts b0_0 at z0 facing +z and b0_1 at z1 facing -z, then lets attack strength refill."""
    env.step(zero_actions(2))
    env.command(f"tp b0_0 0.5 100 {z0} 0 0")
    env.command(f"tp b0_1 0.5 100 {z1} 180 0")
    for _ in range(20):
        env.step(zero_actions(2))        # attack strength refills


def attack(env):
    """b0_0 attacks once; returns the observation a tick later."""
    a = zero_actions(2)
    a["flags"][0] = ATTACK
    env.step(a)
    return env.step(zero_actions(2)).obs


def attack_target_at(env, z0, z1):
    face_off(env, z0, z1)
    return attack(env)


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


def start_gliding(env):
    """Gives b0_0 an elytra, checks START_ELYTRA does nothing on the ground, lifts it 20 blocks and starts a glide."""
    env.step(zero_actions(2))
    env.command("item replace entity b0_0 armor.chest with minecraft:elytra")
    a = zero_actions(2)
    a["flags"][0] = START_ELYTRA
    assert env.step(a).obs[0, env.layout["self_fall_flying"]][0] == 0    # on the ground: no
    env.command("execute as b0_0 at @s run tp @s ~ ~20 ~")
    env.step(zero_actions(2))
    env.step(zero_actions(2))
    return env.step(a).obs, a


def test_elytra_starts_only_when_falling(server):
    with two_bots() as env:
        obs, _ = start_gliding(env)
        assert obs[0, env.layout["self_fall_flying"]][0] == 1


def test_start_elytra_while_gliding_keeps_gliding(server):
    with two_bots() as env:
        _, a = start_gliding(env)
        assert env.step(a).obs[0, env.layout["self_fall_flying"]][0] == 1


def test_no_attack_while_using_item(server):
    with two_bots() as env:
        face_off(env, -1.0, 1.5)
        a = zero_actions(2)
        a["use"][0] = 1                  # b0_0 raises its shield
        assert env.step(a).obs[0, env.layout["self_using_item"]][0] == 1
        obs = attack(env)
        assert obs[1, env.layout["self_health"]][0] == 1.0


def test_attack_miss_cooldown(server):
    with two_bots() as env:
        face_off(env, -1.0, 4.5)         # 5.5 apart: out of reach
        a = zero_actions(2)
        a["flags"][0] = ATTACK
        env.step(a)                      # a miss starts the 10-tick miss cooldown
        env.command("tp b0_1 0.5 100 1.5 180 0")
        env.step(a)                      # button still held: ignored
        obs = env.step(zero_actions(2)).obs
        assert obs[1, env.layout["self_health"]][0] == 1.0
        obs = attack(env)                # released for a tick: the cooldown is gone
        assert obs[1, env.layout["self_health"]][0] < 1.0


def test_no_attack_in_the_tick_a_hotbar_switch_ends_a_use(server):
    with two_bots() as env:
        face_off(env, -1.0, 1.5)
        a = zero_actions(2)
        a["hotbar"][0] = 8
        a["use"][0] = 1                  # b0_0 starts eating a golden apple
        assert env.step(a).obs[0, env.layout["self_using_item"]][0] == 1
        a = zero_actions(2)
        a["hotbar"][0] = 0
        a["flags"][0] = ATTACK           # back to the sword and hit, in one tick
        env.step(a)
        obs = env.step(zero_actions(2)).obs
        assert obs[1, env.layout["self_health"]][0] == 1.0


def horizontal_speed(obs, env, bot):
    return np.linalg.norm(obs[bot, env.layout["self_vel"]][[0, 2]])


def test_use_slows_movement_in_the_same_tick(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        a = zero_actions(2)
        a["forward"][:] = 1
        a["use"][0] = 1                  # b0_0 raises its shield as it starts walking
        obs = env.step(a).obs
        assert 0 < horizontal_speed(obs, env, 0) < 0.5 * horizontal_speed(obs, env, 1)


def test_walk_speed_matches_client(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        a = zero_actions(2)
        a["forward"][:] = 1
        a["strafe"][1] = 1               # b0_1 walks diagonally
        positions = [env.step(a).obs[:, env.layout["self_pos"]] for _ in range(20)]
        per_tick = np.linalg.norm(positions[19] - positions[9], axis=1) / 10
        # 1.21.11 client: input 0.98 straight (4.317 m/s); modifyInput's square-movement step stretches a diagonal
        # back to length 1 after its 0.98. Times 0.1 speed over (1 - 0.546 ground friction).
        assert np.allclose(per_tick, [0.98 * 0.1 / (1 - 0.546), 0.1 / (1 - 0.546)], atol=0.001)


def test_use_on_block_behind_entity_does_nothing(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        env.command("item replace entity b0_0 weapon.mainhand with minecraft:stone 16")
        env.command("item replace entity b0_0 weapon.offhand with minecraft:air")
        env.command("tp b0_0 0.5 100 -1.0 0 25")     # looks down at the floor 3.5 ahead, through b0_1
        env.command("tp b0_1 0.5 100 1.5 180 0")
        a = zero_actions(2)
        a["use"][0] = 1
        env.step(a)
        assert env.command("execute if block 0 100 2 minecraft:air") == 1
        env.command("tp b0_1 5.5 100 1.5 180 0")     # out of the way: the same click places stone
        env.step(a)
        assert env.command("execute if block 0 100 2 minecraft:stone") == 1


def test_offhand_swap_that_ends_a_use_still_slows_that_tick(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        a = zero_actions(2)
        a["use"][0] = 1                  # b0_0 raises its shield
        assert env.step(a).obs[0, env.layout["self_using_item"]][0] == 1
        a = zero_actions(2)
        a["forward"][:] = 1
        a["flags"][0] = SWAP_OFFHAND     # the swap ends the use on the server, but the client still sees it
        obs = env.step(a).obs
        assert obs[0, env.layout["self_using_item"]][0] == 0
        assert 0 < horizontal_speed(obs, env, 0) < 0.5 * horizontal_speed(obs, env, 1)


def sprinting(env, bot):
    """The server's sprint flag, which decides sprint knockback."""
    try:
        return env.command(f"execute as {bot} if predicate {{condition:'minecraft:entity_properties',"
                           "entity:'this',predicate:{flags:{is_sprinting:true}}}") == 1
    except CommandError as e:
        assert "failed" in str(e).lower(), e
        return False


def sprint_hit_speeds(env, release_between, sneak_between=False):
    """b0_0 holds forward + sprint and hits b0_1 twice, 21 ticks apart; returns b0_1's speed after each hit. Between
    the hits it releases forward for a tick, or taps sneak (with forward + sprint held) for one."""
    env.step(zero_actions(2))
    env.command("tp b0_0 0.5 100 -8 0 0")
    run = zero_actions(2)
    run["forward"][0] = 1
    run["flags"][0] = SPRINT
    hit = run.copy()
    hit["flags"][0] = SPRINT | ATTACK
    sneak = run.copy()
    sneak["flags"][0] = SPRINT | SNEAK
    speeds = []
    for _ in range(2):
        env.command("tp b0_1 6.5 100 0.5")                   # out of the way
        for i in range(20):
            env.step(zero_actions(2) if release_between and i == 10 else sneak if sneak_between and i == 10 else run)
        assert sprinting(env, "b0_0") != (bool(speeds) and not (release_between or sneak_between))
        env.command("execute as b0_1 at b0_0 run tp @s ~ ~ ~2.5 180 0")
        speeds.append(horizontal_speed(env.step(hit).obs, env, 1))
    return speeds


def test_held_sprint_gives_one_sprint_hit(server):
    with two_bots() as env:
        first, second = sprint_hit_speeds(env, release_between=False)
        assert second < 0.75 * first, (first, second)


def test_forward_release_resets_sprint(server):
    with two_bots() as env:
        first, second = sprint_hit_speeds(env, release_between=True)
        assert abs(second - first) < 0.1 * first, (first, second)


def test_sneak_resets_sprint_after_held_sprint_hit(server):
    with two_bots() as env:
        # The sneak press changes the server's shared-flags byte; the client copies it a tick later (sprint bit off) while
        # its crouching still follows last tick's key, so it cannot sprint again and sends STOP; the tick after, START.
        first, second = sprint_hit_speeds(env, release_between=False, sneak_between=True)
        assert abs(second - first) < 0.1 * first, (first, second)


def test_no_sprint_on_low_food(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        env.command("tp b0_1 0.5 100 12")                    # out of b0_0's path
        run = zero_actions(2)
        run["forward"][0] = 1
        run["flags"][0] = SPRINT
        for _ in range(3):
            env.step(run)
        assert sprinting(env, "b0_0")
        env.command("effect give b0_0 minecraft:hunger infinite 255 true")
        for _ in range(300):
            env.command("tp b0_0 8.5 100 0.5")               # stays on the platform, keeps its rotation
            if round(env.step(run).obs[0, env.layout["self_food"]][0] * 20) <= 6:
                break
        env.command("effect clear b0_0")
        env.step(run)
        assert not sprinting(env, "b0_0")                    # food 6 or less: a sprinting bot stops
        env.step(zero_actions(2))
        for _ in range(3):
            env.step(run)
        assert not sprinting(env, "b0_0")                    # and cannot start again


def sprint_run(env, hit, jump_at=None, ticks_after=12):
    """b0_0 holds forward + sprint for 20 ticks, then (if hit) hits b0_1 once and keeps running. Returns b0_0's
    horizontal speed for the hit tick and each tick after; it jumps on tick jump_at after the hit."""
    env.step(zero_actions(2))
    env.command("tp b0_0 0.5 100 -12 0 0")
    env.command("tp b0_1 6.5 100 0.5")                       # out of the way
    run = zero_actions(2)
    run["forward"][0] = 1
    run["flags"][0] = SPRINT
    for _ in range(20):
        env.step(run)
    a = run.copy()
    if hit:
        env.command("execute as b0_1 at b0_0 run tp @s ~ ~ ~2.5 180 0")
        a["flags"][0] |= ATTACK
    speeds = [horizontal_speed(env.step(a).obs, env, 0)]
    env.command("tp b0_1 6.5 100 0.5")                       # knocked away; keep it out of b0_0's path
    for i in range(ticks_after):
        a = run.copy()
        if i == jump_at:
            a["flags"][0] |= JUMP
        speeds.append(horizontal_speed(env.step(a).obs, env, 0))
    return speeds


def test_held_sprint_hit_keeps_sprint_speed(server):
    with two_bots() as env:
        base = sprint_run(env, hit=False)
    with two_bots() as env:
        hit = sprint_run(env, hit=True)
    # The hit slows b0_0 to 0.6 once (twice would be about 0.65 of base). The client still holds forward + sprint, so
    # it sprints again locally at once and speeds back up to sprint speed, though the server's flag stays off.
    assert 0.72 < hit[0] / base[0] < 0.85, (hit, base)
    assert np.allclose(hit[-3:], base[-3:], rtol=0.01), (hit, base)


def test_sprint_jump_boost_after_held_sprint_hit(server):
    with two_bots() as env:
        base = sprint_run(env, hit=False, jump_at=10)
    with two_bots() as env:
        hit = sprint_run(env, hit=True, jump_at=10)
    assert base[11] > base[10] + 0.1                         # the sprint-jump boost
    assert abs(hit[11] - base[11]) < 0.02 * base[11], (hit, base)


def sprint_along_wall(env, x, yaw):
    """b0_0 sprints from (x, -10) at yaw towards a wall whose west face is at x = 3; returns the server's sprint flag."""
    env.step(zero_actions(2))
    env.command("fill 3 100 -16 3 101 15 minecraft:stone")
    env.command(f"tp b0_0 {x} 100 -10 {yaw} 0")
    env.command("tp b0_1 -6.5 100 0.5")
    run = zero_actions(2)
    run["forward"][0] = 1
    run["flags"][0] = SPRINT
    for _ in range(15):
        env.step(run)
    return sprinting(env, "b0_0")


def test_glancing_wall_contact_keeps_sprint(server):
    with two_bots() as env:
        assert sprint_along_wall(env, 2.65, -5)               # 5 degrees into the wall: under the client's 8
        pos = env.step(zero_actions(2)).obs[0, env.layout["self_pos"]]
        assert pos[0] + 0.5 > 2.69                            # pressed against the wall (x is relative to 0.5)


def test_head_on_wall_collision_stops_sprint(server):
    with two_bots() as env:
        assert not sprint_along_wall(env, 2.0, -90)


def exhaustion(env, bot="b0_0"):
    return env.command(f"data get entity {bot} foodExhaustionLevel 1000") / 1000


def run_for_exhaustion(env, flags, ticks=20):
    """b0_0 runs forward with flags for ticks; returns (exhaustion gained, horizontal distance)."""
    env.step(zero_actions(2))
    env.command("tp b0_0 0.5 100 -12 0 0")
    env.command("tp b0_1 6.5 100 0.5")
    p0 = env.step(zero_actions(2)).obs[0, env.layout["self_pos"]]
    e0 = exhaustion(env)
    a = zero_actions(2)
    a["forward"][0] = 1
    a["flags"][0] = flags
    for _ in range(ticks):
        obs = env.step(a).obs
    p1 = obs[0, env.layout["self_pos"]]
    return exhaustion(env) - e0, float(np.linalg.norm((p1 - p0)[[0, 2]]))


def test_sprint_exhaustion_follows_distance(server):
    with two_bots() as env:
        gained, distance = run_for_exhaustion(env, SPRINT)
        assert distance > 4
        assert abs(gained - 0.1 * distance) < 0.05 * 0.1 * distance, (gained, distance)   # 0.1 per metre


def test_walk_exhaustion_is_none(server):
    with two_bots() as env:
        gained, distance = run_for_exhaustion(env, 0)
        assert distance > 3
        assert gained < 0.005, gained


def test_sprint_jump_exhaustion_counts_once(server):
    with two_bots() as env:
        run_for_exhaustion(env, SPRINT)
        e0 = exhaustion(env)
        a = zero_actions(2)
        a["forward"][0] = 1
        a["flags"][0] = SPRINT | JUMP
        assert env.step(a).obs[0, env.layout["self_vel"]][1] > 0   # left the ground: no ground-movement exhaustion
        assert abs(exhaustion(env) - e0 - 0.2) < 0.005, exhaustion(env) - e0


def test_sneak_slowdown_follows_last_ticks_key(server):
    with two_bots() as env:
        env.step(zero_actions(2))
        env.command("tp b0_0 0.5 100 -12 0 0")
        env.command("tp b0_1 4.5 100 -12 0 0")                # b0_1 walks beside it without sneaking
        a = zero_actions(2)
        a["forward"][:] = 1
        for _ in range(15):
            env.step(a)
        speeds = []
        for i in range(8):                                     # sneak held on ticks 0-4, released on tick 5
            a["flags"][0] = SNEAK if i < 5 else 0
            obs = env.step(a).obs
            speeds.append((horizontal_speed(obs, env, 0), horizontal_speed(obs, env, 1)))
        s0 = [s for s, _ in speeds]
        # LocalPlayer.aiStep sets crouching from the keys before ClientInput.tick reads this tick's, so the slowdown
        # starts the tick after the press and ends the tick after the release.
        assert abs(s0[0] - speeds[0][1]) < 1e-4 * speeds[0][1], speeds
        assert s0[1] < 0.9 * speeds[1][1], speeds
        assert s0[5] < s0[4], speeds
        assert s0[6] > s0[5], speeds
