# topomap

Render topographic relief and contour maps from SRTM elevation tiles, with an
optional GPX track drawn on top.

| Relief | Contours | GPX overlay |
|---|---|---|
| ![relief](docs/relief.png) | ![contours](docs/contour.png) | ![gpx overlay](docs/gpx-overlay.png) |

*These samples are rendered from synthetic terrain (see below), not real
elevation data.*

## Install

Requires Python 3.10+.

```sh
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
```

## Elevation data

The tool reads SRTM1 (1 arc-second, 3601x3601) or SRTM3 (1201x1201) tiles from
`cache/srtm1/` (the directory is `cache/srtm<--srtm_format>`). Name them in
the standard way, zipped or raw: `N37W123.hgt.zip` or `N37W123.hgt`.

Automatic downloading was removed: the USGS server the old code fetched from
now redirects to a login page, and current SRTM downloads (USGS EarthExplorer, NASA Earthdata) need
a free login. Download the tiles you need and drop them in the cache
directory. A tile that is missing is rendered as sea level.

Void (-32768) cells are filled by interpolation the first time a tile is used,
and the filled copy is saved next to the original as `*.patched.hgt.zip`.

### Try it without downloading anything

```sh
python -m topomap.synthetic 37 -123          # writes cache/srtm1/N37W123.hgt.zip
topomap -b "37.2,-122.9x37.8,-122.3" -r 400 -c terrain -e 50
```

## Usage

```sh
# relief map of a bounding box (south,west x north,east)
topomap -b "37.704467,-122.520905x37.836903,-122.35611"

# contour bands every 50 m, different colormap, larger output
topomap -b "..." -e 50 -c terrain -w 20 -r 1000

# map sized to a GPX track, with the track overlaid
topomap -f gpx/sf.gpx -g -e 40 -c magma
```

`topomap --help` lists every option. Images are written to `images/` (or
`--output_dir`). `python elevation.py ...` and `python -m topomap ...` still
work.

## Development

```sh
pip install -e ".[test]"
pytest
```

Tests run on small synthetic elevation tiles; no network or data download is
needed. CI runs them on Python 3.10-3.14.
