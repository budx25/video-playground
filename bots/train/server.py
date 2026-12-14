"""Launches and stops the Fabric training server (gradlew runServer in bots/mod)."""
import glob
import os
import socket
import subprocess
import time
from pathlib import Path

MOD_DIR = Path(__file__).resolve().parents[1] / "mod"
RUN_DIR = MOD_DIR / "run"
LOG_PATH = Path(__file__).resolve().parents[1] / "runs" / "server.log"

SERVER_PROPERTIES = {
    "server-ip": "127.0.0.1",
    "level-type": "minecraft\\:flat",
    "max-tick-time": "-1",
    "view-distance": "3",
    "simulation-distance": "3",
    "spawn-protection": "0",
    "sync-chunk-writes": "false",
    "pause-when-empty-seconds": "0",
}


def find_jdk21() -> str:
    explicit = os.environ.get("PVPBOTS_JAVA_HOME")
    if explicit:
        return explicit
    patterns = [
        os.path.join(os.path.expanduser("~"), ".jdks", "jdk-21*"),
        "C:/Program Files/Eclipse Adoptium/jdk-21*",
    ]
    for pattern in patterns:
        found = sorted(glob.glob(pattern))
        if found:
            return found[-1]
    raise RuntimeError(
        "JDK 21 not found. Set PVPBOTS_JAVA_HOME, or install it under "
        + " or ".join(patterns)
    )


def _check_eula() -> None:
    eula = RUN_DIR / "eula.txt"
    if not eula.exists() or "eula=true" not in eula.read_text():
        raise RuntimeError(f"Accept the Minecraft EULA first: set eula=true in {eula}")


def _write_properties() -> None:
    path = RUN_DIR / "server.properties"
    lines = path.read_text().splitlines() if path.exists() else []
    out, seen = [], set()
    for line in lines:
        key = line.split("=", 1)[0]
        if key in SERVER_PROPERTIES:
            out.append(f"{key}={SERVER_PROPERTIES[key]}")
            seen.add(key)
        else:
            out.append(line)
    out += [f"{k}={v}" for k, v in SERVER_PROPERTIES.items() if k not in seen]
    path.write_text("\n".join(out) + "\n")


def _port_accepts(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        return True
    except OSError:
        return False


def launch(port: int = 25599, timeout_s: float = 900) -> subprocess.Popen:
    if _port_accepts(port):
        # Otherwise the wait below returns at once and BotEnv talks to whatever already listens there.
        raise RuntimeError(f"port {port} is already in use (an old server still running?); stop it first")
    _check_eula()
    jdk = find_jdk21()
    RUN_DIR.mkdir(exist_ok=True)
    _write_properties()
    LOG_PATH.parent.mkdir(exist_ok=True)
    env = dict(os.environ, JAVA_HOME=jdk, PVPBOTS_MODE="train", PVPBOTS_PORT=str(port))
    with open(LOG_PATH, "wb") as log:
        proc = subprocess.Popen(
            [str(MOD_DIR / "gradlew.bat"), "runServer", "--args=nogui"],
            cwd=MOD_DIR, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
        )
    deadline = time.monotonic() + timeout_s
    while not _port_accepts(port):
        if proc.poll() is not None:
            raise RuntimeError(f"server exited with {proc.returncode}; see {LOG_PATH}")
        if time.monotonic() > deadline:
            stop(proc)
            raise TimeoutError(f"server did not open port {port} within {timeout_s}s; see {LOG_PATH}")
        time.sleep(1)
    return proc


def _kill_tree(pid: int) -> None:
    subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)], capture_output=True)


def stop(proc: subprocess.Popen, timeout_s: float = 60) -> None:
    """Ask the server to `stop`; kill the process tree if it does not exit in time."""
    if proc.poll() is not None:
        return
    try:
        proc.stdin.write(b"stop\n")
        proc.stdin.flush()
        proc.wait(timeout=timeout_s)
    except (OSError, subprocess.TimeoutExpired):
        _kill_tree(proc.pid)  # gradle then cancels the build and the daemon kills the server JVM
        proc.wait()
    finally:
        if proc.stdin:
            proc.stdin.close()
