import matplotlib.image as mpimg
import pytest

from topomap import cli
from topomap.gpx_manager import GPXManager

GPX = """<?xml version="1.0"?>
<gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1">
<trk><trkseg>
<trkpt lat="37.45" lon="-122.55"><ele>100</ele></trkpt>
<trkpt lat="37.50" lon="-122.50"><ele>150</ele></trkpt>
<trkpt lat="37.55" lon="-122.45"><ele>120</ele></trkpt>
</trkseg></trk></gpx>
"""


@pytest.fixture
def gpx_path(tmp_path):
    p = tmp_path / "t.gpx"
    p.write_text(GPX)
    return p


def test_gpx_bounds_and_distance(gpx_path):
    m = GPXManager(str(gpx_path))
    b = m.get_boundaries()
    assert b["ne"] == {"lat": 37.55, "lng": -122.45}
    assert b["sw"] == {"lat": 37.45, "lng": -122.55}
    assert m.distance[0] == 0 and m.distance[-1] > m.distance[1] > 0


def test_gpx_rejects_missing_file(tmp_path):
    with pytest.raises(ValueError):
        GPXManager(str(tmp_path / "nope.gpx"))


def test_cli_renders_png_from_bounds(cachedir, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    # cli builds SRTMManager with the default "cache/srtm1" relative dir
    import shutil
    shutil.copytree(cachedir, tmp_path / "cache" / "srtm1")
    out = tmp_path / "out"
    rc = cli.main(["-b", "37.4,-122.6x37.6,-122.4", "-r", "40", "-w", "2",
                   "-e", "50", "--output_dir", str(out)])
    assert rc == 0
    pngs = list(out.glob("*.png"))
    assert len(pngs) == 1
    assert mpimg.imread(pngs[0]).shape[2] in (3, 4)


def test_cli_with_gpx_overlay(cachedir, gpx_path, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    import shutil
    shutil.copytree(cachedir, tmp_path / "cache" / "srtm1")
    rc = cli.main(["-f", str(gpx_path), "-g", "-r", "40", "-w", "2",
                   "--output_dir", str(tmp_path / "out")])
    assert rc == 0
    assert len(list((tmp_path / "out").glob("*.png"))) == 1
