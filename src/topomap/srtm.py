"""Load and process SRTM elevation tiles from a local cache directory.

Adapted from
https://trac.openstreetmap.org/browser/subversion/applications/utils/import/srtm2wayinfo/python/srtm.py

Tiles are no longer downloaded: the original USGS server this module fetched
from now redirects to a login page, and current SRTM downloads require one. Put
`N37W123.hgt.zip` (or `.hgt`) files in the cache directory yourself.
"""

import logging
import math
import os
import sys
import zipfile
import array

logger = logging.getLogger(__name__)


class NoSuchTileError(Exception):
    """Raised when there is no tile for a region."""
    def __init__(self, lat, lon):
        self.lat = lat
        self.lon = lon

    def __str__(self):
        return "No SRTM tile for %d, %d available!" % (self.lat, self.lon)


class WrongTileError(Exception):
    """Raised when the value of a pixel outside the tile area is requested."""
    def __init__(self, tile_lat, tile_lon, req_lat, req_lon):
        self.tile_lat = tile_lat
        self.tile_lon = tile_lon
        self.req_lat = req_lat
        self.req_lon = req_lon

    def __str__(self):
        return "SRTM tile for %d, %d does not contain data for %d, %d!" % (
            self.tile_lat, self.tile_lon, self.req_lat, self.req_lon)


class InvalidTileError(Exception):
    """Raised when the SRTM tile file contains invalid data."""
    def __init__(self, lat, lon):
        self.lat = lat
        self.lon = lon

    def __str__(self):
        return "SRTM tile for %d, %d is invalid!" % (self.lat, self.lon)




class SRTMManager:
    """Manage SRTM tiles. Handles local caching and patching nulls.

    Sample calls:
    srtm_manager = SRTMManager()

    srtm_manager.get_altitude(32.2123, -121.3452)

    """
    def __init__(self, cachedir="cache/srtm", srtm_format=1,
                 patch_mode="auto"):
        self.tile_cache = {}
        self.patch_mode = patch_mode

        # local caching directory
        self.cachedir = cachedir + str(srtm_format)
        os.makedirs(self.cachedir, exist_ok=True)

    @staticmethod
    def filename_coords(lat, lon):
        lat_name = 'S' if lat < 0 else 'N'
        lon_name = 'E' if lon >= 0 else 'W'
        return '%s%02d%s%03d' % (lat_name, abs(int(lat)),
                                 lon_name, abs(int(lon)))

    def patched_file_name(self, lat, lon):
        return '%s.patched.hgt' % self.filename_coords(lat, lon)

    def get_altitude(self, lat, lon):
        tile = self.getTile(lat, lon)
        return tile.getAltitudeFromLatLon(lat, lon)

    def getTile(self, lat, lon):
        """Return a tile, first try the in-memory cache."""
        tile_lat = int(math.floor(lat))
        tile_lon = int(math.floor(lon))
        key = (tile_lat, tile_lon)

        if key not in self.tile_cache:
            logger.info("loading tile %s, %s", tile_lat, tile_lon)
            self.tile_cache[key] = self.fetchTile(tile_lat, tile_lon)
        return self.tile_cache[key]

    def _find_raw_tile(self, lat, lon):
        base = self.filename_coords(lat, lon)
        for name in (base + '.hgt.zip', base + '.hgt'):
            path = os.path.join(self.cachedir, name)
            if os.path.exists(path):
                return path
        return None

    def fetchTile(self, lat, lon):
        """Return a tile from the cache directory.

        Unpatched tiles get their voids filled and a patched copy saved.
        Missing tiles are treated as sea level (FakeSRTMTile).
        """
        lat, lon = int(lat), int(lon)
        base = self.filename_coords(lat, lon)
        srtm_needs_patching = False
        cached_filepath = None

        if self.patch_mode == "auto":
            # first a tile patched by SRTMFill, then a locally patched one
            for name in (base + '_fill.zip',
                         self.patched_file_name(lat, lon) + '.zip'):
                path = os.path.join(self.cachedir, name)
                if os.path.exists(path):
                    cached_filepath = path
                    break
            else:
                srtm_needs_patching = True
        elif self.patch_mode == "local":
            path = os.path.join(self.cachedir,
                                self.patched_file_name(lat, lon) + '.zip')
            if os.path.exists(path):
                cached_filepath = path
            else:
                srtm_needs_patching = True
        elif self.patch_mode == "reprocess":
            srtm_needs_patching = True

        if cached_filepath is None:
            cached_filepath = self._find_raw_tile(lat, lon)
            if cached_filepath is None:
                logger.warning("no tile for %s, %s in %s; treating as sea "
                               "level", lat, lon, self.cachedir)
                return FakeSRTMTile()

        if srtm_needs_patching and self.patch_mode != "none":
            srtm_tile = SRTMTile(cached_filepath, lat, lon)
            srtm_tile.fill_nulls()
            cached_filepath = srtm_tile.save_patched_file(
                cachedir=self.cachedir)

        return SRTMTile(cached_filepath, lat, lon)


class SRTMTile:
    """Base class for all SRTM tiles.
        Each SRTM tile is size x size pixels big and contains
        data for the area from (lat, lon) to (lat+1, lon+1) inclusive.
        This means there is a 1 pixel overlap between tiles. This makes it
        easier for as to interpolate the value, because for every point we
        only have to look at a single tile.
        """
    def __init__(self, f, lat, lon):
        if str(f).endswith('.zip'):
            with zipfile.ZipFile(f, 'r') as zipf:
                names = zipf.namelist()
                if len(names) != 1:
                    raise InvalidTileError(lat, lon)
                data = zipf.read(names[0])
        else:
            with open(f, 'rb') as raw:
                data = raw.read()
        self.size = int(math.sqrt(len(data) // 2))  # 2 bytes per sample
        # Currently only SRTM1/3 is supported
        if self.size not in (1201, 3601):
            raise InvalidTileError(lat, lon)
        self.data = array.array('h', data)
        if sys.byteorder == 'little':  # SRTM is big-endian
            self.data.byteswap()
        if len(self.data) != self.size * self.size:
            raise InvalidTileError(lat, lon)
        self.lat = lat
        self.lon = lon

    @staticmethod
    def _avg(value1, value2, weight):
        """
        Returns the weighted average of two values and handles the case where
        one value is None. If both values are None, None is returned.
        """
        if value1 is None:
            return value2
        if value2 is None:
            return value1
        return value2 * weight + value1 * (1 - weight)

    def calcOffset(self, x, y):
        """Calculate offset into data array. Only uses to test correctness
            of the formula."""
        # Datalayout
        # X = longitude
        # Y = latitude
        # Sample for size 1201x1201
        #  (   0/1200)     (   1/1200)  ...    (1199/1200)    (1200/1200)
        #  (   0/1199)     (   1/1199)  ...    (1199/1199)    (1200/1199)
        #       ...            ...                 ...             ...
        #  (   0/   1)     (   1/   1)  ...    (1199/   1)    (1200/   1)
        #  (   0/   0)     (   1/   0)  ...    (1199/   0)    (1200/   0)
        #  Some offsets:
        #  (0/1200)     0
        #  (1200/1200)  1200
        #  (0/1199)     1201
        #  (1200/1199)  2401
        #  (0/0)        1201*1200
        #  (1200/0)     1201*1201-1
        return x + self.size * (self.size - y - 1)

    def _getPixelValue(self, x, y):
        """Get the value of a pixel from the data, handling voids in the
            SRTM data."""
        assert x < self.size, "x: %d<%d" % (x, self.size)
        assert y < self.size, "y: %d<%d" % (y, self.size)
        # Same as calcOffset, inlined for performance reasons
        offset = x + self.size * (self.size - y - 1)
        #print offset
        value = self.data[offset]
        if value == -32768:
            return None  # -32768 is a special value for areas with no data
        return value

    def _getPixelAverage(self, x, y):
        x_int = int(x)
        y_int = int(y)

        if x_int < 0:
            x_int = 0
        if x_int >= self.size:
            x_int = self.size - 1
        if y_int < 0:
            y_int = 0
        if y_int >= self.size:
            y_int = self.size - 1

        x_frac = x - x_int
        y_frac = y - y_int

        # if x_frac > 0 or y_frac > 0:
        #     print "x, y, frac", x, y, x_int, x_frac, y_int, y_frac

        x_offset = x_int + 1 if x_int + 1 < self.size else x_int
        y_offset = y_int + 1 if y_int + 1 < self.size else y_int

        value00 = self._getPixelValue(x_int, y_int)
        value10 = self._getPixelValue(x_offset, y_int)
        value01 = self._getPixelValue(x_int, y_offset)
        value11 = self._getPixelValue(x_offset, y_offset)

        value1 = self._avg(value00, value10, x_frac)
        value2 = self._avg(value01, value11, x_frac)
        value = self._avg(value1, value2, y_frac)

        # print value

        # print "%4d %4d | %4d\n%4d %4d | %4d\n-------------\n%4d" % (
        #      value00, value10, value1, value01, value11, value2, value)

        return value

    def getAltitudeFromLatLon(self, lat, lon):
        """Get the altitude of a lat lon pair, using the four neighbouring
            pixels for interpolation.
        """
        # print "-----\nFromLatLon", lon, lat
        lat -= self.lat
        lon -= self.lon
        if lat < 0.0 or lat >= 1.0 or lon < 0.0 or lon >= 1.0:
            raise WrongTileError(self.lat, self.lon,
                                 self.lat + lat, self.lon + lon)
        x = lon * (self.size - 1)
        y = lat * (self.size - 1)

        return self._getPixelAverage(x, y)

    def interpolate(self, x, y, dist=1):
        """Retun a pixel value as a weighted average of the surrounding pixels.
        This is brute force right now. Need to algorithm this shit.
        dist is the distance from the target pixel for the average to be
        calculated

        tl2      t2      tr2
            tl1  t1  tr1
        l2  l1   **  r1  r2
            bl1  b1  br1
        bl2      b2      br2

        5 5 5 5 5
        5 6 6 6 5
        4 5 * 5 4
        4 4 3 4 3
        3 4 4 4 4
        """

        # bottom row
        bl1 = self._getPixelAverage(x - 1, y - 1)
        # bl2 = self._getPixelAverage(x - dist, y - dist)
        b1 = self._getPixelAverage(x, y - 1)
        # b2 = self._getPixelAverage(x, y - dist)
        br1 = self._getPixelAverage(x + 1, y - 1)
        # br2 = self._getPixelAverage(x + dist, y - dist)

        # left and right
        l1 = self._getPixelAverage(x - 1, y)
        # l2 = self._getPixelAverage(x - dist, y)
        r1 = self._getPixelAverage(x + 1, y)
        # r2 = self._getPixelAverage(x + dist, y)

        # top row
        tl1 = self._getPixelAverage(x - 1, y + 1)
        # tl2 = self._getPixelAverage(x - dist, y + dist)
        t1 = self._getPixelAverage(x, y + 1)
        # t2 = self._getPixelAverage(x, y + dist)
        tr1 = self._getPixelAverage(x + 1, y + 1)
        # tr2 = self._getPixelAverage(x + dist, y + dist)

        vectors = []

        # we are appending the next guess for the middle number from each angle
        # so if b1 = 3 and b2 = 4, the next number should be lower, so we have
        # b1 - b2 = -1
        # b1 + (b1 - b2) = 2 (this is the same as b1 * 2 - b2)
        # we append the 2
        # once we have an estimate from every angle, we just average that
        if bl1 is not None:
            vectors.append(bl1)
        if b1 is not None:
            vectors.append(b1)
        if br1 is not None:
            vectors.append(br1)
        if l1 is not None:
            vectors.append(l1)
        if r1 is not None:
            vectors.append(r1)
        if tl1 is not None:
            vectors.append(tl1)
        if t1 is not None:
            vectors.append(t1)
        if tr1 is not None:
            vectors.append(tr1)

        try:
            average = float(sum(vectors)) / float(len(vectors))
        except:
            average = 0

        # TODO:
        # I don't like this at all. I'm not sure why it's working, but it's
        # working. I think I might need to find standard deviation of the
        # tile and filter out the anomolies from that instead of 10000 and -1
        if average > 5000:
            average = None
        if average < -1:
            average = None

        return average

    def fill_nulls(self, srtm3_tile=None):
        '''
        You can optionally pass in an srtm3 tile to help patch the srtm1
        version
        '''
        logger.info("filling nulls")
        size = self.size
        # same x-major visiting order as before, so filled values feed into
        # the neighbours of later voids exactly as they used to
        voids = [i for i, v in enumerate(self.data) if v == -32768]
        voids.sort(key=lambda i: (i % size, -(i // size)))
        for offset in voids:
            x = offset % size
            y = size - 1 - offset // size
            interpolated_value = self.interpolate(x, y)
            if interpolated_value is not None:
                self.data[offset] = int(interpolated_value)
        logger.info("finished filling nulls")

    @property
    def patched_filename(self):
        return '%s.patched.hgt' % SRTMManager.filename_coords(
            self.lat, self.lon)

    def save_patched_file(self, cachedir):
        compression = zipfile.ZIP_DEFLATED

        patched_filepath = os.path.join(cachedir, self.patched_filename)

        out = array.array('h', self.data)
        if sys.byteorder == 'little':
            out.byteswap()
        with open(patched_filepath, 'wb') as patched_file:
            out.tofile(patched_file)

        zipped_filepath = patched_filepath + ".zip"
        with zipfile.ZipFile(zipped_filepath, 'w') as zipped_file:
            zipped_file.write(patched_filepath,
                              arcname=os.path.basename(patched_filepath),
                              compress_type=compression)

        os.remove(patched_filepath)

        return zipped_filepath


class FakeSRTMTile(SRTMTile):
    '''
    This is just a fake tile for data that's missing. It's sort of safe to
    assume it's just water data and can be rendered as 0
    '''
    def __init__(self):
        pass

    def getAltitudeFromLatLon(self, lat, lon):
        return 0
