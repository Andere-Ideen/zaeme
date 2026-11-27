import pytest

from zaeme.testing import *  # noqa: F401,F403 - the fixtures: demo, client_for …
from zaeme.testing import entry_point


@pytest.fixture
def external_modules():
    """Load this package's module in the test app, as if installed and allowed."""
    return [entry_point("hello", "zaeme_hello:MODULE")]
