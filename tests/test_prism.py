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
