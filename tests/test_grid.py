import numpy as np
import pandas as pd
import pytest
import shapely

from floody import grid

LON = np.arange(0., 4.)          # 3 columns, 1 degree
LAT = np.arange(40., 44.)        # 3 rows


def _shapes(**polys):
    import geopandas as gpd
    return gpd.GeoSeries(list(polys.values()), index=list(polys.keys()), crs=4269)


def _cell(i, j, lat=LAT, lon=LON):
    return grid.band_km2(lat[i], lat[i + 1], lon[j + 1] - lon[j])


def test_band_area_vs_geodesic():
    # a thin cell: parallels ~ geodesics; pyproj's ellipsoid area of the densified rectangle
    from pyproj import Geod
    lon = np.r_[np.linspace(-100, -99.9, 50), np.linspace(-99.9, -100, 50)]
    lat = np.r_[np.full(50, 35.), np.full(50, 35.1)]
    area, _ = Geod(ellps='GRS80').polygon_area_perimeter(lon, lat)
    assert grid.band_km2(35., 35.1, 0.1) == pytest.approx(abs(area) / 1e6, rel=1e-6)


def test_one_cell():
    w = grid.cell_weights(_shapes(a=shapely.box(1, 41, 2, 42)), LON, LAT)
    assert w[['i', 'j']].values.tolist() == [[1, 1]]
    assert w['km2'].iloc[0] == pytest.approx(_cell(1, 1))


def test_half_half_and_descending_rows():
    s = _shapes(a=shapely.box(0.5, 41, 1.5, 42))
    w = grid.cell_weights(s, LON, LAT)
    assert w[['i', 'j']].values.tolist() == [[1, 0], [1, 1]]
    assert w['km2'].tolist() == pytest.approx([_cell(1, 0) / 2, _cell(1, 1) / 2])
    # rows north to south (as PRISM): same cells, row index counted from the north
    wd = grid.cell_weights(s, LON, LAT[::-1])
    assert wd[['i', 'j']].values.tolist() == [[1, 0], [1, 1]]
    assert wd['km2'].tolist() == pytest.approx(w['km2'].tolist())
    s2 = _shapes(a=shapely.box(0, 40, 1, 41))
    assert grid.cell_weights(s2, LON, LAT[::-1])[['i', 'j']].values.tolist() == [[2, 0]]


def test_hole_and_total_area():
    ring = shapely.Polygon(shapely.box(0, 40, 3, 43).exterior.coords, [shapely.box(1, 41, 2, 42).exterior.coords])
    w = grid.cell_weights(_shapes(r=ring), LON, LAT)
    assert len(w) == 8
    assert (1, 1) not in set(zip(w['i'], w['j']))
    assert w['km2'].sum() == pytest.approx(sum(_cell(i, j) for i in range(3) for j in range(3)) - _cell(1, 1))


def test_irregular_polygon_area_and_small_chunks():
    from pyproj import Geod
    lon = np.arange(0., 4.01, 0.25)
    lat = np.arange(40., 44.01, 0.25)
    disc = shapely.Point(2, 42).buffer(1.3, quad_segs=64)
    tri = shapely.Polygon([(0.1, 40.1), (0.6, 40.2), (0.3, 40.7)])         # smaller than... a few cells
    s = _shapes(d=disc, t=tri)
    w = grid.cell_weights(s, lon, lat)
    geod = Geod(ellps='GRS80')
    for z, p in [('d', disc), ('t', tri)]:
        ref = abs(geod.geometry_area_perimeter(shapely.segmentize(p, 0.01))[0]) / 1e6
        assert w.loc[w['zone'] == z, 'km2'].sum() == pytest.approx(ref, rel=1e-4)
    # chunking does not change the result
    w2 = grid.cell_weights(s, lon, lat, chunk=7)
    pd.testing.assert_frame_equal(w, w2)


def test_outside_grid_and_invalid():
    bowtie = shapely.Polygon([(0.2, 40.2), (1.8, 41.8), (1.8, 40.2), (0.2, 41.8)])   # self-intersecting
    s = _shapes(out=shapely.box(10, 10, 11, 11), bow=bowtie)
    w = grid.cell_weights(s, LON, LAT)
    assert set(w['zone']) == {'bow'}
    assert w['km2'].sum() > 0


def test_zone_mean_linear_field():
    # field linear in longitude, value at the cell centre; rectangle covering half, one, half cell -> value at its centre
    v = np.tile(LON[:-1] + 0.5, (3, 1))
    w = grid.cell_weights(_shapes(a=shapely.box(0.5, 41, 2.5, 42)), LON, LAT)
    m, f = grid.zone_mean(w, v)
    assert m[0] == pytest.approx(1.5)
    assert f[0] == pytest.approx(1.)


def test_zone_mean_missing_cell_and_time():
    s = _shapes(a=shapely.box(0.5, 41, 1.5, 42), b=shapely.box(2, 40, 3, 41))
    w = grid.cell_weights(s, LON, LAT)
    v = np.zeros((2, 3, 3))
    v[:, 1, 0] = [10., 10.]
    v[:, 1, 1] = [20., np.nan]          # second time step: one of a's two cells missing
    v[:, 0, 2] = [np.nan, 5.]           # b's only cell missing in the first step
    m, f = grid.zone_mean(w, v, zones=['a', 'b', 'c'])
    a10, a11 = _cell(1, 0), _cell(1, 1)
    assert m[0, 0] == pytest.approx((10 * a10 + 20 * a11) / (a10 + a11))
    assert m[0, 1] == pytest.approx(10.)
    assert f[0].tolist() == pytest.approx([1., a10 / (a10 + a11)])
    assert np.isnan(m[1, 0]) and m[1, 1] == 5.
    assert f[1].tolist() == [0., 1.]
    assert np.isnan(m[2]).all() and (f[2] == 0).all()


def test_edges_from_centres():
    assert grid.edges_from_centres([1., 2., 3.]).tolist() == [0.5, 1.5, 2.5, 3.5]
    with pytest.raises(ValueError):
        grid.edges_from_centres([1., 2., 4.])


def test_centre_cells():
    # rectangle over the centres of cells (1, 0) and (1, 1) only; a tiny zone between centres gets none
    s = _shapes(a=shapely.box(0.4, 41.4, 1.6, 41.6), tiny=shapely.box(2.1, 40.1, 2.2, 40.2))
    c = grid.centre_cells(s, LON, LAT)
    assert c[['zone', 'i', 'j']].values.tolist() == [['a', 1, 0], ['a', 1, 1]]
    assert (c['w'] == 1.).all()
    # rows north to south
    assert grid.centre_cells(s, LON, LAT[::-1])[['i', 'j']].values.tolist() == [[1, 0], [1, 1]]
    v = np.arange(9.).reshape(3, 3)
    m, f = grid.zone_mean(c, v, zones=['a', 'tiny'], col='w')
    assert m[0] == 3.5 and np.isnan(m[1])


def test_prepare_undone_and_empty_weights():
    s = _shapes(a=shapely.box(0.5, 41, 1.5, 42))
    grid.cell_weights(s, LON, LAT)
    grid.centre_cells(s, LON, LAT)
    assert not shapely.is_prepared(s.values).any()          # the caller's geometries are left as they were
    w = grid.cell_weights(_shapes(out=shapely.box(10, 10, 11, 11)), LON, LAT)
    assert len(w) == 0
    m, f = grid.zone_mean(w, np.zeros((2, 3, 3)), zones=['out'])
    assert m.shape == (1, 2) and np.isnan(m).all() and (f == 0).all()
