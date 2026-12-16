import pytest

from tests.synthetic import build_synthetic


@pytest.fixture()
def synthetic_font(tmp_path):
    return build_synthetic(str(tmp_path / "synthetic.ttf"))
