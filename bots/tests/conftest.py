import pytest

from train.server import launch, stop


@pytest.fixture(scope="session")
def server():
    proc = launch()
    try:
        yield proc
    finally:
        stop(proc)
