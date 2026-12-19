import pytest

from topomap.synthetic import write_tile


@pytest.fixture
def cachedir(tmp_path):
    """A cache directory holding one small synthetic tile at N37 W123."""
    d = tmp_path / "srtm1"
    write_tile(str(d), 37, -123, size=1201, seed=1)
    return d
