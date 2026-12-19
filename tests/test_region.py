import numpy as np
import pytest

from topomap.region import Region
from topomap import srtm


@pytest.fixture
def region(cachedir, tmp_path, monkeypatch):
    real = srtm.SRTMManager

    def manager(**kw):
        m = real(cachedir=str(tmp_path / "unused"), **kw)
        m.cachedir = str(cachedir)
        return m

    monkeypatch.setattr("topomap.region.SRTMManager", manager)
    r = Region(37.6, -122.4, 37.4, -122.6, resolution=40, padding_pct=0,
               base_cache_dir=str(tmp_path / "parsed"), auto_parse=False)
    r.overlay_map()
    return r


def test_samples_fill_the_grid(region):
    assert region.outfile.shape == (region.lat_sample_points,
                                    region.lng_sample_points)
    assert region.peak["alt"] > region.valley["alt"] >= 0
    assert region.outfile.max() == region.peak["alt"]


def test_cache_roundtrip(region, tmp_path):
    again = Region(37.6, -122.4, 37.4, -122.6, resolution=40, padding_pct=0,
                   base_cache_dir=str(tmp_path / "parsed"), auto_parse=False)
    again.overlay_map()  # loads from the cache written by the fixture
    assert np.array_equal(again.outfile, region.outfile)
    assert again.peak == region.peak


def test_contour_produces_bands(region):
    levels_before = len(np.unique(region.outfile))
    region.contour(50)
    levels_after = len(np.unique(region.outfile))
    assert 1 < levels_after < levels_before


def test_median_filter_keeps_shape(region):
    shape = region.outfile.shape
    region.median_filter(3)
    assert region.outfile.shape == shape


def test_padding_grows_bounds():
    r = Region(37.6, -122.4, 37.4, -122.6, resolution=10, padding_pct=20,
               auto_parse=False)
    assert r.north_lat > 37.6 and r.south_lat < 37.4
    assert r.east_lng > -122.4 and r.west_lng < -122.6
