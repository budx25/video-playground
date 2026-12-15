"""Python side of the lockstep bridge: one BotEnv.step() is exactly one server tick."""
import socket
from dataclasses import dataclass

import numpy as np

from train import protocol, server


class CommandError(RuntimeError):
    pass


@dataclass
class StepResult:
    tick: int
    obs: np.ndarray
    timings: tuple[float, float, float]  # ms: actions, tick, observation


def zero_actions(n_bots: int) -> np.ndarray:
    actions = np.zeros(n_bots, dtype=protocol.ACTION_DTYPE)
    actions["hotbar"] = -1
    return actions


class BotEnv:
    def __init__(self, n_arenas: int, slots: list[tuple[int, str]], seed: int = 0,
                 port: int = 25599, launch: bool = True):
        self.n_arenas = n_arenas
        self.n_bots = n_arenas * len(slots)
        self._proc = server.launch(port) if launch else None
        self.sock = None
        try:
            # A stalled server raises TimeoutError instead of hanging the trainer.
            self.sock = socket.create_connection(("127.0.0.1", port), timeout=120)
            self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.sock.sendall(protocol.encode_config(n_arenas, slots, seed))
            payload = self._expect(protocol.READY)
            self.obs_dim, info = protocol.decode_ready(payload)
        except BaseException:
            self.close()
            raise
        fields = info.pop("fields", {})
        self.layout = {name: slice(offset, offset + length) for name, (offset, length) in fields.items()}
        self.meta = info
        keep = np.ones(self.obs_dim, dtype=bool)
        for name in info.get("reward_only", []):
            keep[self.layout[name]] = False
        self._policy_columns = np.flatnonzero(keep)
        self.policy_dim = len(self._policy_columns)

    def _expect(self, msg_type: int) -> bytes:
        got, payload = protocol.read_frame(self.sock)
        if got != msg_type:
            raise RuntimeError(f"expected frame type {msg_type}, got {got}")
        return payload

    def command(self, cmd: str) -> int:
        self.sock.sendall(protocol.encode_cmd(cmd))
        result, error = protocol.decode_cmd_result(self._expect(protocol.CMD_RESULT))
        if error:
            raise CommandError(error)
        return result

    def step(self, actions: np.ndarray, reset=None) -> StepResult:
        """Runs one server tick. Arenas flagged in `reset` are rebuilt first with fresh bots, and their bots' rows in
        `actions` are ignored this tick (they were chosen for the episode that just ended)."""
        if reset is None:
            reset = np.zeros(self.n_arenas, dtype=bool)
        self.sock.sendall(protocol.encode_step(reset, actions))
        payload = self._expect(protocol.OBS)
        tick, timings, obs = protocol.decode_obs(payload, self.n_bots, self.obs_dim)
        return StepResult(tick, obs, timings)

    def policy_obs(self, obs: np.ndarray) -> np.ndarray:
        """The policy's input: obs without the reward_only fields (they would let a bot track an enemy's exact health).
        Reward code uses the full obs from step()."""
        return obs[:, self._policy_columns]

    def __enter__(self) -> "BotEnv":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        if self.sock is not None:
            self.sock.close()
        if self._proc is not None:
            server.stop(self._proc)
            self._proc = None
