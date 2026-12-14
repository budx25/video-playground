import socket
import struct

import numpy as np
import pytest

from train import protocol as p

GOLDEN_STEP = bytes.fromhex("424f54310511000000" "0100" "01" "01ff09010300" "00002041" "0000a0c0")


def test_encode_step_golden():
    a = np.zeros(1, p.ACTION_DTYPE)
    a[0] = (1, -1, p.JUMP | p.ATTACK, 1, 3, 0, 10.0, -5.0)
    assert p.encode_step(np.array([True]), a) == GOLDEN_STEP


def test_action_dtype_is_14_bytes():
    assert p.ACTION_DTYPE.itemsize == 14


def test_obs_roundtrip():
    body = (np.uint64(77).tobytes() + np.array([1.5, 2.5, 3.5], "<f4").tobytes()
            + np.arange(6, dtype="<f4").tobytes())
    tick, ms, obs = p.decode_obs(body, n_bots=2, obs_dim=3)
    assert tick == 77 and ms == (1.5, 2.5, 3.5)
    assert obs.shape == (2, 3) and obs[1, 2] == 5.0


def test_encode_config_layout():
    # slots are per arena: 2 arenas x 2 slots is bots_per_arena 2 and exactly 2 slot records
    frame = p.encode_config(2, [(0, "a"), (1, "bb")], seed=7)
    payload = struct.pack("<HBI", 2, 2, 7) + b"\x00\x01a" + b"\x01\x02bb"
    assert frame == b"BOT1" + bytes([p.CONFIG]) + struct.pack("<I", len(payload)) + payload


def test_encode_config_rejects_over_255_slots():
    with pytest.raises(ValueError):
        p.encode_config(1, [(0, "a")] * 256, seed=0)


def test_encode_cmd():
    assert p.encode_cmd("say hi") == b"BOT1" + bytes([p.CMD]) + struct.pack("<I", 6) + b"say hi"


def test_decode_ready_and_cmd_result():
    assert p.decode_ready(struct.pack("<II", 5, 2) + b"{}") == (5, {})
    assert p.decode_cmd_result(struct.pack("<iI", -1, 3) + b"bad") == (-1, "bad")


def test_read_frame_reassembles_partial_reads():
    a, b = socket.socketpair()
    with a, b:
        frame = p.encode_cmd("hello")
        for i in range(len(frame)):  # one byte at a time
            a.send(frame[i:i + 1])
        assert p.read_frame(b) == (p.CMD, b"hello")


def test_read_frame_eof_raises():
    a, b = socket.socketpair()
    a.send(b"BOT1\x03")
    a.close()
    with b, pytest.raises(ConnectionError):
        p.read_frame(b)


def test_read_frame_rejects_bad_magic_and_oversize():
    a, b = socket.socketpair()
    with a, b:
        a.send(b"\0\0\0\0" + bytes([3]) + struct.pack("<I", 0))
        with pytest.raises(ValueError):
            p.read_frame(b)
    a, b = socket.socketpair()
    with a, b:
        a.send(b"BOT1" + bytes([3]) + struct.pack("<I", p.MAX_PAYLOAD + 1))
        with pytest.raises(ValueError):
            p.read_frame(b)
