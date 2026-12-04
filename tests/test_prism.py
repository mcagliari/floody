import os
import zipfile

import pytest

from floody import prism

INFO = ('PRISM_DATASET_FILENAME: prism_ppt_us_25m_202512.tif\n'
        'PRISM_DATASET_CREATE_DATE: 20260625-0900\n'
        'PRISM_DATASET_TYPE: an91/r2112\n'
        'PRISM_DATASET_VERSION: M3\n'
        'PRISM_DATASET_RELEASE_NUMBER: 7\n'
        'PRISM_DATASET_REMARKS: text: with a colon\n')


def _zip(path, info=INFO, tif=True):
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(os.path.basename(path).replace('.zip', '.info.txt'), info)
        if tif:
            z.writestr(os.path.basename(path).replace('.zip', '.tif'), b'\0' * 16)


def test_url():
    assert prism.month_file(1990, 1) == 'prism_ppt_us_25m_199001.zip'
    assert prism.month_url(2025, 12) == (
        'https://data.prism.oregonstate.edu/time_series/us/an/4km/ppt/monthly/2025/prism_ppt_us_25m_202512.zip')


def test_read_info(tmp_path):
    p = str(tmp_path / 'prism_ppt_us_25m_202512.zip')
    _zip(p)
    info = prism.read_info(p)
    assert info['dataset_type'] == 'an91/r2112'
    assert info['dataset_version'] == 'M3'
    assert info['dataset_release_number'] == '7'
    assert info['dataset_remarks'] == 'text: with a colon'


def test_download_months(tmp_path, monkeypatch):
    calls = []

    def fake_download(url, path, session=None):
        calls.append(url)
        _zip(path, tif='199002' not in url)      # 1990-02 arrives without its .tif
        return os.path.getsize(path), ''

    monkeypatch.setattr(prism, 'download_file', fake_download)
    _zip(str(tmp_path / 'prism_ppt_us_25m_199001.zip'))          # already there: not fetched
    with pytest.raises(ValueError, match='expected one .tif'):
        prism.download_months([1990], str(tmp_path), months=[1, 2], pause=0)
    assert calls == [prism.month_url(1990, 2)]
    assert not os.path.exists(tmp_path / 'prism_ppt_us_25m_199002.zip')     # a bad file never gets the final name

    out = prism.download_months([1990], str(tmp_path), months=[1], pause=0)
    assert out['fetched'].tolist() == [False]
    assert out['dataset_type'].tolist() == ['an91/r2112']
    assert len(out['sha256'].iloc[0]) == 64


def _geotiff(path, a, lon0=-125.0, lat0=50.0, step=0.25, epsg=4269, nodata=-9999.):
    ''' a minimal GeoTIFF as PRISM writes it (float32, geographic, pixel is area), inside a zip '''
    import io
    import numpy as np
    from PIL import Image, TiffImagePlugin
    ifd = TiffImagePlugin.ImageFileDirectory_v2()
    for tag, typ, val in [(33550, 12, (step, step, 0.)), (33922, 12, (0., 0., 0., lon0, lat0, 0.)),
                          (34735, 3, (1, 1, 0, 3, 1024, 0, 1, 2, 1025, 0, 1, 1, 2048, 0, 1, epsg)),
                          (42113, 2, '%g' % nodata)]:
        ifd[tag] = val
        ifd.tagtype[tag] = typ
    buf = io.BytesIO()
    Image.fromarray(np.asarray(a, np.float32), mode='F').save(buf, format='TIFF', tiffinfo=ifd)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(os.path.basename(path).replace('.zip', '.tif'), buf.getvalue())


def test_read_grid(tmp_path):
    import numpy as np
    a = np.array([[1., 2., -9999.], [4., 5., 6.]])
    p = str(tmp_path / 'g.zip')
    _geotiff(p, a)
    v, lon, lat = prism.read_grid(p)
    assert v.shape == (2, 3) and np.isnan(v[0, 2]) and v[1, 2] == 6.
    assert lon.tolist() == [-125., -124.75, -124.5, -124.25]
    assert lat.tolist() == [50., 49.75, 49.5]
    _geotiff(p, a, epsg=4326)
    with pytest.raises(ValueError, match='EPSG:4269'):
        prism.read_grid(p)
