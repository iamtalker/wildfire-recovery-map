"""분석에 쓰는 자료를 받는다. 이미 받은 파일은 건너뛴다. 사용: python analysis/fetch.py work"""
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.windows import from_bounds
from common import *

API = 'https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/'
ENV = dict(AWS_NO_SIGN_REQUEST='YES', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_MULTIRANGE='YES',
           GDAL_HTTP_MAX_RETRY='4', GDAL_HTTP_RETRY_DELAY='1', GDAL_HTTP_TIMEOUT='40')
ADM = 'https://raw.githubusercontent.com/vuski/admdongkor/master/ver20261001/HangJeongDong_ver20261001.geojson'
WORLDCOVER = 'https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_%s_Map.tif'
DEM = 'https://copernicus-dem-30m.s3.amazonaws.com/{0}/{0}.tif'


def save(path, a):
    with open(path + '.part', 'wb') as f:
        np.save(f, a)
    os.replace(path + '.part', path)


def download(url, path):
    if not os.path.exists(path):
        urllib.request.urlretrieve(url, path + '.part')
        os.replace(path + '.part', path)


def item(id):
    return json.load(urllib.request.urlopen(API + id, timeout=40))


def band(job):
    path, it, b = job
    if os.path.exists(path):
        return
    p = it['properties']
    kind = Resampling.nearest if b == 'scl' else Resampling.average
    with rasterio.Env(**ENV), rasterio.open(it['assets'][b]['href']) as src:
        a = src.read(1, window=from_bounds(*BOUNDS, src.transform), out_shape=(H, W), boundless=True, fill_value=0, resampling=kind)
    # 2022년부터의 처리 방식은 반사율에 1000을 더해 둔다. 제공처가 빼지 않은 영상만 여기서 뺀다.
    if b != 'scl' and float(p['s2:processing_baseline']) >= 4 and not p.get('earthsearch:boa_offset_applied'):
        a = np.where(a == 0, 0, np.clip(a.astype('int32') - 1000, 1, 65535)).astype('uint16')
    save(path, a)
    print(os.path.basename(path), flush=True)


def color(job):
    path, scene = job
    if os.path.exists(path):
        return
    out = np.zeros((H, W, 3), 'uint8')
    for t in TILES:
        with rasterio.Env(**ENV), rasterio.open(item(item_id(scene, t))['assets']['visual']['href']) as src:
            a = src.read(window=from_bounds(*BOUNDS, src.transform), out_shape=(3, H, W), boundless=True, fill_value=0, resampling=Resampling.average).transpose(1, 2, 0)
        empty = out.max(2) == 0
        out[empty] = a[empty]
    save(path, out)


def on_grid(files, kind):
    out = None
    for f in files:
        with rasterio.Env(**ENV), rasterio.open(f) as s, WarpedVRT(s, crs='EPSG:32652', width=W, height=H, resampling=kind,
                                                                 transform=from_origin(BOUNDS[0], BOUNDS[3], RES, RES)) as v:
            a = v.read(1)
        out = a if out is None else np.where(out != 0, out, a)
    return out


if __name__ == '__main__':
    work = sys.argv[1]
    os.makedirs(work + '/data', exist_ok=True)
    jobs = []
    want = [(s, 'red,nir08,swir16,scl') for s in sum(SCENES.values(), [])] + [(s, 'red,nir08,swir22,scl') for s in (BEFORE_FIRE, AFTER_FIRE)]
    for s, bands in want:
        for t in TILES:
            i = item_id(s, t)
            todo = [(f'{work}/data/{i}_{b}.npy', b) for b in bands.split(',')]
            if any(not os.path.exists(p) for p, _ in todo):
                it = item(i)
                jobs += [(p, it, b) for p, b in todo]
    with ThreadPoolExecutor(12) as ex:
        list(ex.map(band, jobs))
        list(ex.map(color, [(f'{work}/color_{n}.npy', s) for n, s in (('before', SCENES['jun24'][0]), ('fire', AFTER_FIRE), ('now', SCENES['jun26'][0]))]))
    download(ADM, work + '/adm.geojson')
    if not os.path.exists(work + '/landcover.npy'):
        save(work + '/landcover.npy', on_grid([WORLDCOVER % t for t in ('N36E126', 'N36E129')], Resampling.mode))
    if not os.path.exists(work + '/dem.npy'):
        for lon in ('E128', 'E129'):
            download(DEM.format(f'Copernicus_DSM_COG_10_N36_00_{lon}_00_DEM'), f'{work}/dem_{lon}.tif')
        save(work + '/dem.npy', on_grid([f'{work}/dem_{x}.tif' for x in ('E128', 'E129')], Resampling.bilinear).astype('float32'))
