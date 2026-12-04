''' PRISM monthly precipitation grids (PRISM Group, Oregon State University): download and file metadata.

Source (checked 2026-12-04, workspace `docs/references.md` [9]): one zip per month,
`<BASE>/<yyyy>/prism_ppt_us_25m_<yyyymm>.zip`, holding a COG `.tif` (4 km = 2.5 arc-minutes, float32, mm, NAD83
geographic), `.xml` metadata, `.info.txt` (dataset type, version, creation date), `.prj`, `.stn.csv` (stations), `.stx`,
`.tif.aux.xml`. Dataset "AN" (all networks: best estimate, not temporally consistent): `an81` up to 2020, `an91` from 2021.
A monthly grid is remodelled up to 7 times over six months, then final. The server publishes no checksums.
'''
import hashlib
import os
import time
import zipfile

import pandas as pd
import requests

from floody.loca2 import download_file

BASE = 'https://data.prism.oregonstate.edu/time_series/us/an/4km/ppt/monthly'


def month_file(year, month):
    ''' zip name of one monthly 4 km precipitation grid '''
    return 'prism_ppt_us_25m_%04d%02d.zip' % (year, month)


def month_url(year, month, base=BASE):
    return '%s/%04d/%s' % (base, year, month_file(year, month))


def sha256_file(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(chunk), b''):
            h.update(b)
    return h.hexdigest()


def read_info(path):
    ''' fields of the zip's `.info.txt` ("KEY: value" lines), keys without the `PRISM_` prefix, lower case '''
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith('.info.txt')]
        if len(name) != 1:
            raise ValueError('%s: expected one .info.txt, found %d' % (path, len(name)))
        text = z.read(name[0]).decode('utf-8', errors='replace')
    info = {}
    for line in text.splitlines():
        key, sep, value = line.partition(':')
        if sep and key.startswith('PRISM_'):
            info[key[len('PRISM_'):].lower()] = value.strip()
    return info


def _geokeys(tag):
    ''' GeoTIFF GeoKeyDirectory (tag 34735) -> {key: value} for the keys stored inline (location 0) '''
    t = tuple(tag)
    n = t[3]
    return {t[4 + 4 * k]: t[4 + 4 * k + 3] for k in range(n) if t[4 + 4 * k + 1] == 0}


def read_grid(path):
    ''' The `.tif` of a monthly zip -> (values, lon_edges, lat_edges): values float32 (nrow, ncol) in mm, NaN where the
    file has its nodata value; cell edges from the GeoTIFF tags (rows north to south). Read with Pillow (no GDAL binding
    needed). Raises unless the file is geographic NAD83 (EPSG:4269), pixel-is-area, one float band, not rotated.
    '''
    import io
    import numpy as np
    from PIL import Image
    with zipfile.ZipFile(path) as z:
        name = [n for n in z.namelist() if n.endswith('.tif')]
        if len(name) != 1:
            raise ValueError('%s: expected one .tif' % path)
        im = Image.open(io.BytesIO(z.read(name[0])))
        tags = im.tag_v2
        if im.mode != 'F':
            raise ValueError('%s: mode %s, expected F (float32)' % (path, im.mode))
        keys = _geokeys(tags[34735])
        if keys.get(1024) != 2 or keys.get(2048) != 4269 or keys.get(1025) != 1:
            raise ValueError('%s: expected geographic EPSG:4269, pixel is area; keys %s' % (path, keys))
        sx, sy, _ = tags[33550]
        tie = tags[33922]
        if len(tie) != 6 or tie[0] != 0 or tie[1] != 0:
            raise ValueError('%s: unexpected tie point %s' % (path, tie))
        nodata = float(tags[42113])
        a = np.array(im, dtype=np.float32)
    a[a == nodata] = np.nan
    nrow, ncol = a.shape
    lon_edges = tie[3] + sx * np.arange(ncol + 1)
    lat_edges = tie[4] - sy * np.arange(nrow + 1)
    return a, lon_edges, lat_edges


def zone_months(paths, weights, zones=None, col='km2'):
    ''' Zone means (`grid.zone_mean`) of the monthly grids in `paths`, one file at a time. All grids must have the same
    edges. `col`: weight column. Returns (mean, frac): arrays (nzone, nfile), see `grid.zone_mean`. '''
    import numpy as np
    from floody.grid import zone_mean
    means, fracs, ref = [], [], None
    for p in paths:
        v, lo, la = read_grid(p)
        if ref is None:
            ref = (lo, la)
        elif not (np.array_equal(lo, ref[0]) and np.array_equal(la, ref[1])):
            raise ValueError('%s: grid differs from the first file' % p)
        m, f = zone_mean(weights, v, zones, col)
        means.append(m)
        fracs.append(f)
    return np.stack(means, axis=1), np.stack(fracs, axis=1)


def _check_zip(path):
    ''' raises unless the zip opens, its CRCs are right and it holds one .tif '''
    with zipfile.ZipFile(path) as z:
        bad = z.testzip()
        if bad is not None:
            raise ValueError('%s: corrupt member %s' % (path, bad))
        if sum(n.endswith('.tif') for n in z.namelist()) != 1:
            raise ValueError('%s: expected one .tif' % path)


def download_months(years, dest, months=range(1, 13), base=BASE, pause=1.0, session=None):
    ''' Download the monthly zips of `years` x `months` into `dest` (flat). Months already in `dest` are not fetched
    again. Each file goes to `<name>.part` (resumable), is checked (`_check_zip`: size vs Content-Length is checked by
    `download_file`) and only then renamed, so a stopped run leaves no file that looks complete. One file at a time,
    `pause` seconds between downloads.

    Returns one row per month: year, month, file, url, fetched (False = already there), bytes, sha256, and the
    `.info.txt` fields (`read_info`: dataset_type, dataset_version, dataset_create_date, ...).
    '''
    os.makedirs(dest, exist_ok=True)
    s = session or requests.Session()
    rows = []
    for year in years:
        for month in months:
            name = month_file(year, month)
            path = os.path.join(dest, name)
            url = month_url(year, month, base)
            fetched = not os.path.exists(path)
            if fetched:
                part = path + '.part'
                download_file(url, part, session=s)
                _check_zip(part)
                os.replace(part, path)
                time.sleep(pause)
            row = {'year': year, 'month': month, 'file': name, 'url': url, 'fetched': fetched,
                   'bytes': os.path.getsize(path), 'sha256': sha256_file(path)}
            row.update(read_info(path))
            rows.append(row)
    return pd.DataFrame(rows)
