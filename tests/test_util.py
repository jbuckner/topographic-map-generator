import pytest

from topomap.util import bresenham_line, filled_circle, haversine


def test_haversine_one_degree_of_latitude():
    assert haversine(0, 0, 0, 1) == pytest.approx(111.1, abs=0.5)


def test_haversine_zero_distance():
    assert haversine(-122.4, 37.7, -122.4, 37.7) == 0


def test_bresenham_horizontal_and_diagonal():
    assert bresenham_line((0, 0), (3, 0)) == [(0, 0), (1, 0), (2, 0), (3, 0)]
    assert bresenham_line((0, 0), (2, 2)) == [(0, 0), (1, 1), (2, 2)]


def test_bresenham_includes_both_endpoints_when_steep():
    line = bresenham_line((0, 0), (1, 5))
    assert line[0] == (0, 0) and line[-1] == (1, 5)
    assert len(line) == 6


def test_filled_circle_contains_origin():
    assert (0, 0) in filled_circle(3)
