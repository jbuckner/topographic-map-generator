import os

import gpxpy

from .util import haversine


class GPXManager:
    def __init__(self, gpx_filepath):
        if not gpx_filepath:
            raise ValueError("You must provide a path to a gpx file.")

        if not os.path.exists(gpx_filepath):
            raise ValueError("Invalid path to gpx file.")

        with open(gpx_filepath, 'r') as gpx_file:
            gpx = gpxpy.parse(gpx_file)
        self.gpx = gpx

        self.distance = []
        self.elevation = []

        self.north_lat = -300
        self.west_lng = 300
        self.south_lat = 300
        self.east_lng = -300

        self.parse()

    def _set_bounds(self, point):
        if point.latitude > self.north_lat:
            self.north_lat = point.latitude
        if point.latitude < self.south_lat:
            self.south_lat = point.latitude
        if point.longitude > self.east_lng:
            self.east_lng = point.longitude
        if point.longitude < self.west_lng:
            self.west_lng = point.longitude

    def parse(self):
        # returns ne, sw dictionary: {"ne": (x,y), "sw": (x,y)}

        prev_point = None
        distance = 0

        for track in self.gpx.tracks:
            for segment in track.segments:
                for point in segment.points:
                    self._set_bounds(point)
                    if prev_point:
                        distance += haversine(
                            prev_point.longitude, prev_point.latitude,
                            point.longitude, point.latitude)
                        self.distance.append(distance)
                    else:
                        self.distance.append(0)
                    self.elevation.append(point.elevation)

                    prev_point = point

    def get_boundaries(self):
        return {'ne': {'lat': self.north_lat, 'lng': self.east_lng},
                'sw': {'lat': self.south_lat, 'lng': self.west_lng}}

    def get_elevation_profile(self, show=True):
        """Plot elevation against distance with a cubic interpolation."""
        import matplotlib.pyplot as plt
        import numpy as np

        from scipy.interpolate import interp1d

        T = np.array(self.distance)
        elevation = np.array(self.elevation, dtype=float)

        # sample the track at 50 evenly spaced point indexes
        idx = np.floor(np.linspace(0, T.size - 1, 50)).astype(int)
        xnew = T[idx]

        f = interp1d(T, elevation, kind='cubic')
        plt.plot(T, elevation, '-', xnew, f(xnew), '-')
        if show:
            plt.show()
