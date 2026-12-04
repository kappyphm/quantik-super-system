import pytest
from engine_synth import make_pair


@pytest.fixture(scope="session")
def pair():
    return make_pair()


@pytest.fixture(autouse=True)
def _clear_garch_cache():
    from quantik_analysis import volatility

    volatility.clear_fit_cache()
    yield
