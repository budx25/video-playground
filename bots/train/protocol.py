"""Wire format shared with the Fabric mod (bots/mod .../bridge/Protocol.java). Little-endian."""
import json
import struct

import numpy as np

MAGIC = b"BOT1"
CONFIG, READY, CMD, CMD_RESULT, STEP, OBS = 1, 2, 3, 4, 5, 6
MAX_PAYLOAD = 64 << 20

JUMP, SNEAK, SPRINT, ATTACK, START_ELYTRA, SWAP_OFFHAND = 1, 2, 4, 8, 16, 32

ACTION_DTYPE = np.dtype([
    ("forward", "i1"), ("strafe", "i1"), ("flags", "u1"), ("use", "u1"),
    ("hotbar", "i1"), ("pad", "u1"), ("dyaw", "<f4"), ("dpitch", "<f4"),
])

_HEADER = struct.Struct("<4sBI")


def _frame(msg_type: int, payload: bytes) -> bytes:
    return _HEADER.pack(MAGIC, msg_type, len(payload)) + payload


def encode_config(n_arenas: int, slots: list[tuple[int, str]], seed: int) -> bytes:
    """slots: one (team, kit) per bot slot of an arena; every arena gets the same slots."""
    if len(slots) > 255:
        raise ValueError("at most 255 bots per arena")
    body = struct.pack("<HBI", n_arenas, len(slots), seed)
    for team, kit in slots:
        k = kit.encode("utf-8")
        body += struct.pack("<BB", team, len(k)) + k
    return _frame(CONFIG, body)


def encode_cmd(cmd: str) -> bytes:
    return _frame(CMD, cmd.encode("utf-8"))


def encode_step(reset: np.ndarray, actions: np.ndarray) -> bytes:
    flags = np.asarray(reset, dtype=bool).astype("u1").tobytes()
    body = struct.pack("<H", len(flags)) + flags + np.asarray(actions, dtype=ACTION_DTYPE).tobytes()
    return _frame(STEP, body)


def _recv_exact(sock, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise ConnectionError("socket closed")
        buf += chunk
    return bytes(buf)


def read_frame(sock) -> tuple[int, bytes]:
    magic, msg_type, length = _HEADER.unpack(_recv_exact(sock, _HEADER.size))
    if magic != MAGIC:
        raise ValueError(f"bad magic {magic!r}")
    if length > MAX_PAYLOAD:
        raise ValueError(f"payload too large: {length}")
    return msg_type, _recv_exact(sock, length)


def decode_ready(payload: bytes) -> tuple[int, dict]:
    obs_dim, json_len = struct.unpack_from("<II", payload)
    return obs_dim, json.loads(payload[8:8 + json_len].decode("utf-8"))


def decode_cmd_result(payload: bytes) -> tuple[int, str]:
    result, msg_len = struct.unpack_from("<iI", payload)
    return result, payload[8:8 + msg_len].decode("utf-8")


def decode_obs(payload: bytes, n_bots: int, obs_dim: int):
    tick, a, t, o = struct.unpack_from("<Qfff", payload)
    obs = np.frombuffer(payload, "<f4", n_bots * obs_dim, 20).reshape(n_bots, obs_dim)
    return tick, (a, t, o), obs
