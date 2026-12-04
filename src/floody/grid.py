''' Area weights of the cells of a regular longitude/latitude grid over polygons ("zones", e.g. ZCTAs), and zone means of
gridded values. General: used for PRISM (4 km = 1/24 deg) and LOCA2 (1/16 deg).

Not interpolation: a zone gets the cells it overlaps, each weighted by the overlap area (a zone smaller than a cell gets its
1-2 cells). Areas on the GRS80 ellipsoid: the exact area of the cell (a lon/lat rectangle), shared among its pieces in
proportion to their area in degrees^2 (cos(latitude) is constant to O(cell^2) inside a cell). Polygons and grid must be in
the same geographic CRS (lon/lat degrees); NAD83 vs WGS84 (~1 m) is ignored.

Order of operations for the rain covariates (user, 2026-12-04): average the cells into one monthly series per zone first
(`zone_mean`), then the yearly wettest month and its statistics.
'''
import numpy as np
import pandas as pd

A_KM = 6378.137                     # GRS80 semi-major axis
E2 = 0.00669438002290               # GRS80 first eccentricity squared


def _q(lat_deg):
    ''' authalic q(phi) (Snyder 1987, "Map Projections: A Working Manual", eq. 3-12): ellipsoid area between the
    equator and phi, per radian of longitude, = A^2 / 2 * q(phi) '''
    s = np.sin(np.radians(lat_deg))
    e = np.sqrt(E2)
    return (1 - E2) * (s / (1 - E2 * s ** 2) - np.log((1 - e * s) / (1 + e * s)) / (2 * e))


def band_km2(lat1, lat2, dlon_deg):
    ''' exact ellipsoid area (km^2) between latitudes lat1, lat2 over `dlon_deg` degrees of longitude '''
    return np.abs(A_KM ** 2 / 2 * (_q(lat2) - _q(lat1)) * np.radians(dlon_deg))


def edges_from_centres(c, rtol=1e-6):
    ''' cell edges (n + 1) from regularly spaced cell centres (n); raises if the spacing is not regular '''
    c = np.asarray(c, float)
    d = np.diff(c)
    if len(c) < 2 or not np.allclose(d, d[0], rtol=rtol, atol=0):
        raise ValueError('centres not regularly spaced')
    return np.concatenate([c - d[0] / 2, [c[-1] + d[0] / 2]])


def _ascending(edges):
    ''' (ascending edges, map from ascending cell index to the caller's index) '''
    e = np.asarray(edges, float)
    n = len(e) - 1
    if np.all(np.diff(e) > 0):
        return e, np.arange(n)
    if np.all(np.diff(e) < 0):
        return e[::-1], np.arange(n)[::-1]
    raise ValueError('edges must be strictly monotonic')


def _pairs(g, lon, lat, chunk):
    ''' candidate (zone, cell) pairs: every cell of each zone's bounding box, in chunks of about `chunk` pairs.
    `lon`, `lat`: ascending edges. Yields (k, ia, ja): zone position, ascending row, column per pair. '''
    import shapely
    b = shapely.bounds(g)
    j0 = np.clip(np.searchsorted(lon, b[:, 0], side='right') - 1, 0, len(lon) - 1)
    j1 = np.clip(np.searchsorted(lon, b[:, 2], side='left'), 0, len(lon) - 1)
    i0 = np.clip(np.searchsorted(lat, b[:, 1], side='right') - 1, 0, len(lat) - 1)
    i1 = np.clip(np.searchsorted(lat, b[:, 3], side='left'), 0, len(lat) - 1)
    nj = np.maximum(j1 - j0, 0)
    n = np.maximum(i1 - i0, 0) * nj
    starts = np.concatenate([[0], np.cumsum(n)])
    z = 0
    while z < len(g):
        z1 = min(max(z + 1, int(np.searchsorted(starts, starts[z] + chunk, side='right')) - 1), len(g))
        k = np.repeat(np.arange(z, z1), n[z:z1])
        if len(k):
            r = np.arange(len(k)) - np.repeat(starts[z:z1] - starts[z], n[z:z1])
            shapely.prepare(g[z:z1])
            yield k, i0[k] + r // nj[k], j0[k] + r % nj[k]
            shapely.destroy_prepared(g[z:z1])         # prepare acts on the caller's geometry objects: undo it
        z = z1


def _geoms(shapes):
    ''' (geometry array with invalid polygons made valid, zone ids) '''
    import shapely
    geom = shapes.geometry if hasattr(shapes, 'geometry') else shapes
    g = np.asarray(geom.values, dtype=object)
    bad = ~shapely.is_valid(g)
    if bad.any():
        g = g.copy()
        g[bad] = shapely.make_valid(g[bad])
    return g, np.asarray(geom.index)


def _frame(parts, cols):
    w = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=cols)
    w = w.astype({'i': np.int64, 'j': np.int64, cols[-1]: np.float64})      # also typed when empty
    return w.sort_values(['zone', 'i', 'j'], kind='stable').reset_index(drop=True)


def cell_weights(shapes, lon_edges, lat_edges, chunk=200_000):
    ''' Overlap area of each zone with each grid cell.

    `shapes`: GeoSeries / GeoDataFrame (geometry column) in lon/lat degrees, index = zone id; invalid polygons are made
    valid first (`shapely.make_valid`). `lon_edges` (ncol + 1), `lat_edges` (nrow + 1): strictly monotonic, either
    direction (PRISM rows run north to south); cell (i, j) spans lat_edges[i..i+1] x lon_edges[j..j+1]. Regular spacing
    is not required.

    Returns DataFrame `zone`, `i` (row), `j` (column), `km2` (overlap area), only pairs with km2 > 0, sorted by zone, i, j.
    Zones outside the grid get no row. Cells are not masked here (missing values are handled in `zone_mean`).
    '''
    import shapely
    g, zones = _geoms(shapes)
    lon, jmap = _ascending(lon_edges)
    lat, imap = _ascending(lat_edges)
    row_km2_per_deg = band_km2(lat[:-1], lat[1:], 1.0)      # exact area per ascending row and degree of longitude
    out = []
    for k, ia, ja in _pairs(g, lon, lat, chunk):
        box = shapely.box(lon[ja], lat[ia], lon[ja + 1], lat[ia + 1])
        gk = g[k]
        inside = shapely.contains_properly(gk, box)
        edge = ~inside & shapely.intersects(gk, box)
        deg2 = np.zeros(len(k))
        deg2[inside] = shapely.area(box[inside])
        deg2[edge] = shapely.area(shapely.intersection(gk[edge], box[edge]))
        cell_deg2 = (lon[ja + 1] - lon[ja]) * (lat[ia + 1] - lat[ia])
        km2 = deg2 / cell_deg2 * row_km2_per_deg[ia] * (lon[ja + 1] - lon[ja])
        keep = km2 > 0
        out.append(pd.DataFrame({'zone': zones[k[keep]], 'i': imap[ia[keep]], 'j': jmap[ja[keep]], 'km2': km2[keep]}))
    return _frame(out, ['zone', 'i', 'j', 'km2'])


def centre_cells(shapes, lon_edges, lat_edges, chunk=200_000):
    ''' Cells whose centre lies inside each zone (strictly; the rule of raster zonal statistics, e.g. Hahn's PRISM zipcode
    file: plain mean of those cells). Same arguments as `cell_weights`. A zone smaller than a cell may get none.

    Returns DataFrame `zone`, `i`, `j`, `w` (= 1.0, for `zone_mean(..., col='w')`), sorted by zone, i, j.
    '''
    import shapely
    g, zones = _geoms(shapes)
    lon, jmap = _ascending(lon_edges)
    lat, imap = _ascending(lat_edges)
    out = []
    for k, ia, ja in _pairs(g, lon, lat, chunk):
        keep = shapely.contains_xy(g[k], (lon[ja] + lon[ja + 1]) / 2, (lat[ia] + lat[ia + 1]) / 2)
        out.append(pd.DataFrame({'zone': zones[k[keep]], 'i': imap[ia[keep]], 'j': jmap[ja[keep]], 'w': 1.0}))
    return _frame(out, ['zone', 'i', 'j', 'w'])


def zone_mean(weights, values, zones=None, col='km2'):
    ''' Area-weighted mean over each zone of gridded values.

    `weights`: output of `cell_weights` (or `centre_cells` with `col='w'`); `col`: its weight column. `values`: array
    (nrow, ncol) or (ntime, nrow, ncol), NaN = missing. In each time
    step the weights are renormalised over the zone's cells that have a value; a zone with no valid cell gets NaN.
    `zones`: order of the output rows (default: the zones of `weights`, sorted); zones without weights get NaN.

    Returns (mean, frac), arrays (nzone,) or (nzone, ntime): `frac` = valid overlap area / total overlap area.
    '''
    v = np.asarray(values)
    two_d = v.ndim == 2
    if two_d:
        v = v[None]
    w = weights.sort_values('zone', kind='stable')
    code, uniq = pd.factorize(w['zone'], sort=True)
    x = v[:, w['i'].to_numpy(), w['j'].to_numpy()].astype(np.float64)        # (ntime, npairs)
    a = w[col].to_numpy(dtype=np.float64)
    ok = np.isfinite(x)
    start = np.flatnonzero(np.r_[len(code) > 0, code[1:] != code[:-1]])     # empty when there are no weights
    if len(start):
        num = np.add.reduceat(np.where(ok, x * a, 0.), start, axis=1)
        den = np.add.reduceat(ok * a, start, axis=1)
        tot = np.add.reduceat(a, start)
    else:
        num = den = np.zeros((v.shape[0], 0))
        tot = np.zeros(0)
    with np.errstate(invalid='ignore', divide='ignore'):
        mean = np.where(den > 0, num / den, np.nan).T
    frac = (den / tot).T
    if zones is not None:
        pos = pd.Index(uniq).get_indexer(pd.Index(zones))
        found = pos >= 0
        m, f = np.full((len(pos), mean.shape[1]), np.nan), np.zeros((len(pos), mean.shape[1]))
        m[found], f[found] = mean[pos[found]], frac[pos[found]]
        mean, frac = m, f
    return (mean[:, 0], frac[:, 0]) if two_d else (mean, frac)
