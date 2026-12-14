import socket

import pytest

from train.env import BotEnv, CommandError, zero_actions

pytestmark = pytest.mark.server


def test_one_tick_per_step(server):
    env = BotEnv(1, [], launch=False)
    t0 = env.step(zero_actions(0)).tick
    for _ in range(10):
        t = env.step(zero_actions(0)).tick
    assert t == t0 + 10
    env.close()


def test_command_result(server):
    env = BotEnv(1, [], launch=False)
    assert env.command("time set day") == 1000  # the command's own result
    with pytest.raises(CommandError):
        env.command("this_is_not_a_command")
    env.close()


def test_reconnect_after_abrupt_close(server):
    env = BotEnv(1, [], launch=False)
    env.step(zero_actions(0))
    env.sock.close()  # simulate a crashed trainer
    env2 = BotEnv(1, [], launch=False)
    assert env2.step(zero_actions(0)).tick > 0
    env2.close()


def test_garbage_then_reconnect(server):
    s = socket.create_connection(("127.0.0.1", 25599))
    s.sendall(b"\x00" * 64)
    s.close()
    env = BotEnv(1, [], launch=False)
    assert env.step(zero_actions(0)).tick > 0
    env.close()


def test_ticks_advance_past_pause_when_empty(server):
    env = BotEnv(1, [], launch=False)
    t0 = env.step(zero_actions(0)).tick
    for _ in range(1300):
        t = env.step(zero_actions(0)).tick
    assert t == t0 + 1300
    env.close()
