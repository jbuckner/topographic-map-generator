import os

import pytest

from topomap.srtm import FakeSRTMTile, SRTMManager, SRTMTile
from topomap.synthetic import VOID, synthetic_elevation, write_tile


def test_filename_coords():
    f = SRTMManager.filename_coords
    assert f(37, -123) == "N37W123"
    assert f(-5, 3) == "S05E003"


def test_tile_reads_what_was_written(tmp_path):
    path = write_tile(str(tmp_path), 37, -123, size=1201, seed=3, voids=False)
    tile = SRTMTile(path, 37, -123)
    data = synthetic_elevation(1201, seed=3, voids=False)
    # corner values: SW corner is last row, first column
    assert tile.getAltitudeFromLatLon(37.0, -123.0) == data[-1][0]
    assert tile.getAltitudeFromLatLon(37.5, -122.5) == pytest.approx(
        data[600][600], abs=1)


def test_voids_are_none_until_filled(tmp_path):
    path = write_tile(str(tmp_path), 37, -123, seed=1, voids=True)
    tile = SRTMTile(path, 37, -123)
    assert any(v == VOID for v in tile.data)
    tile.fill_nulls()
    assert not any(v == VOID for v in tile.data)


def test_manager_patches_and_reuses_patched_file(cachedir):
    mgr = SRTMManager(cachedir=str(cachedir.parent / "srtm"), srtm_format=1)
    # point the manager at the fixture's directory
    mgr.cachedir = str(cachedir)
    alt = mgr.get_altitude(37.5, -122.5)
    assert alt > -1
    assert os.path.exists(cachedir / "N37W123.patched.hgt.zip")
    # a second manager picks up the patched tile and agrees
    mgr2 = SRTMManager(cachedir=str(cachedir.parent / "srtm"))
    mgr2.cachedir = str(cachedir)
    assert mgr2.get_altitude(37.5, -122.5) == pytest.approx(alt)


def test_missing_tile_is_sea_level(tmp_path):
    mgr = SRTMManager(cachedir=str(tmp_path / "empty"))
    tile = mgr.getTile(10.5, 10.5)
    assert isinstance(tile, FakeSRTMTile)
    assert mgr.get_altitude(10.5, 10.5) == 0
