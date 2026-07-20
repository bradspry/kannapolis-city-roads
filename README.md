# kannapolis-city-roads

by Brad Spry, Kannapolitan

Draws a map of city-maintained roads in Kannapolis, NC, distinguishing them
from state-maintained (NCDOT) highways.

In North Carolina, NCDOT maintains interstates, US routes, NC routes, and
secondary state roads, while cities are responsible for local streets built
within their incorporated limits. This script approximates that split using
[OpenStreetMap](https://www.openstreetmap.org/) highway classification tags.

![Kannapolis city-maintained roads](kannapolis_city_roads.png)

## Requirements

- Python 3.9+
- [osmnx](https://github.com/gboeing/osmnx)
- matplotlib
- geopandas
- contextily
- requests
- shapely

```bash
pip install -r requirements.txt
```

## Usage

```bash
python kannapolis_city_roads.py
```

This fetches the Kannapolis city limits from NCDOT's Powell Bill boundary
layer, fetches the road network within that boundary via OSM/Overpass,
classifies each segment as city- or state-maintained, and renders
`kannapolis_city_roads.png`.

Query results are cached locally by osmnx in a `cache/` directory (not
tracked in this repo) to speed up repeat runs.

## Data & attribution

- Road data: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL 1.0
- City boundary: [NCDOT Powell Bill Program](https://www.arcgis.com/home/item.html?id=ee098aeaf28d44138d63446fbdaac1ee) municipal boundary layer
- Basemap tiles: CartoDB Dark Matter

These sources are also credited in the caption printed at the bottom of the
output image.

## License

GPLv3 — see [LICENSE](LICENSE).
