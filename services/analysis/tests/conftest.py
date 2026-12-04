import pytest
from engine_synth import make_pair


@pytest.fixture(scope="session")
def pair():
    return make_pair()
