"""웹 지도가 쓰는 그림과 표를 data/에 만든다. 사용: python analysis/export.py work"""
import csv, json, os, sys
from PIL import Image
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject, transform, transform_bounds, transform_geom
from scipy import ndimage as ni
from common import *

work = sys.argv[1]
data = os.path.dirname(os.path.abspath(__file__)) + '/../data'
with np.load(work + '/result.npz') as f:
    R = {k: f[k] for k in ('cls', 'slope', 'zone', 'burned', 'ndvi_2024', 'ndvi_2025', 'ndvi_2026')}
cls, slope, zone, burned = R['cls'], R['slope'], R['zone'], R['burned']
T = from_origin(BOUNDS[0], BOUNDS[3], RES, RES)

# 읍면동 번호 붙이기
feats = [f for f in json.load(open(work + '/adm.geojson', encoding='utf-8'))['features'] if f['properties']['sidonm'] == '경상북도']
names = [f['properties']['adm_nm'].replace('경상북도 ', '') for f in feats]
adm = rasterize([(transform_geom('OGC:CRS84', 'EPSG:32652', f['geometry']), i + 1) for i, f in enumerate(feats)], out_shape=(H, W), transform=T, dtype='uint16')
used = np.unique(adm[zone & (adm > 0)])
short = np.zeros(len(names) + 1, 'uint8')
short[used] = np.arange(1, len(used) + 1)
place = [''] + [names[i - 1] for i in used]
area = short[adm]

# 지역별 표
ha = lambda m: round(float(m.sum()) * HA, 1)
rows = []
for i, nm in enumerate(place):
    q = burned & (area == i) & (cls != NODATA)
    if i and ha(q) >= 50:
        rows.append({'name': nm, 'burned': ha(q), 'slow': ha(q & (cls == SLOW_C)), 'mid': ha(q & (cls == MID_C)), 'good': ha(q & (cls == GOOD_C)), 'drop': ha(q & (cls == DROP_C))})

# 웹 지도 좌표(EPSG:3857)로 옮기기
yy, xx = np.where(zone)
box = (BOUNDS[0] + xx.min() * RES - 1500, BOUNDS[3] - yy.max() * RES - 1500, BOUNDS[0] + xx.max() * RES + 1500, BOUNDS[3] - yy.min() * RES + 1500)
w, s, e, n_ = transform_bounds('EPSG:32652', 'EPSG:3857', *box)
CELL = 25
w, n_ = np.floor(w / CELL) * CELL, np.ceil(n_ / CELL) * CELL
gw, gh = int(np.ceil((e - w) / CELL)), int(np.ceil((n_ - s) / CELL))
D = from_origin(w, n_, CELL, CELL)
def warp(a, kind=Resampling.nearest):
    o = np.zeros((gh, gw), a.dtype)
    reproject(a, o, src_transform=T, src_crs='EPSG:32652', dst_transform=D, dst_crs='EPSG:3857', resampling=kind, num_threads=4, tolerance=0)
    return o
show = warp(cls)

# 회복이 더딘 덩어리 1 ha 이상
lab, n = ni.label(cls == SLOW_C, structure=np.ones((3, 3)))
idx = np.arange(1, n + 1)
size = ni.sum(cls == SLOW_C, lab, idx) * HA
patches = []
for k, sl in enumerate(ni.find_objects(lab)):
    if size[k] < 1:
        continue
    m = lab[sl] == k + 1
    # 대표 지점: 덩어리의 가장 안쪽이면서, 칸 모양이 다른 웹 지도에서도 '더딤'으로 나오는 곳
    ys, xs = np.where(m)
    deep = np.argsort(-ni.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1][ys, xs], kind='stable')
    ys, xs = ys[deep] + sl[0].start, xs[deep] + sl[1].start
    lons, lats = (np.round(v, 5) for v in transform('EPSG:32652', 'EPSG:4326', BOUNDS[0] + (xs + .5) * RES, BOUNDS[3] - (ys + .5) * RES))
    px, py = (np.array(v) for v in transform('EPSG:4326', 'EPSG:3857', lons, lats))  # 공개하는 좌표 그대로 확인
    best = np.argmax(show[((n_ - py) // CELL).astype(int), ((px - w) // CELL).astype(int)] == SLOW_C)
    y, x, lon, lat = ys[best], xs[best], float(lons[best]), float(lats[best])
    v = lambda key: round(float(np.nanmean(R[key][sl][m])), 2)
    patches.append([place[area[y, x]], round(float(size[k]), 1), round(float(slope[sl][m].mean())), round(float((slope[sl][m] >= 30).mean()) * 100), v('ndvi_2024'), v('ndvi_2025'), v('ndvi_2026'), lat, lon])
patches.sort(key=lambda p: -p[1])
head = ['읍면동', '넓이_ha', '평균경사_도', '경사30도이상_%', 'NDVI_2024여름', 'NDVI_2025여름', 'NDVI_2026여름', '위도', '경도']
with open(data + '/slow_patches.csv', 'w', encoding='utf-8-sig', newline='') as f:
    out = csv.writer(f)
    out.writerow(['번호'] + head)
    out.writerows([i + 1, *p] for i, p in enumerate(patches))

colors = {SLOW_C: '#d9480f', MID_C: '#c9a227', GOOD_C: '#1a8f6a', DROP_C: '#6d3bd1', NODATA: '#8a8a8a'}
im = Image.frombytes('P', (gw, gh), show.tobytes())
pal = [0] * 768
for c, h in colors.items():
    pal[c * 3:c * 3 + 3] = [int(h[i:i + 2], 16) for i in (1, 3, 5)]
im.putpalette(pal)
im.save(data + '/class.png', transparency=0, optimize=True)
q = lambda a: np.where(np.isfinite(a), np.clip(np.round(np.nan_to_num(a) * 100), 1, 100), 0).astype('uint8')  # 0 = 자료 없음
keep = burned
Image.fromarray(np.dstack([warp(np.where(keep, q(R['ndvi_' + y]), 0).astype('uint8')) for y in ('2024', '2025', '2026')])).save(data + '/ndvi.png', optimize=True)
Image.fromarray(np.dstack([show, warp(np.where(keep, np.round(slope), 0).astype('uint8')), warp(np.where(keep, area, 0).astype('uint8'))])).save(data + '/info.png', optimize=True)
for nm in ('before', 'fire', 'now'):
    c = np.load(f'{work}/color_{nm}.npy')
    rgb = np.dstack([warp(c[..., i], Resampling.bilinear) for i in range(3)]).astype('float32')
    Image.fromarray(np.clip(rgb * 1.45, 0, 255).astype('uint8')).save(f'{data}/{nm}.webp', quality=72, method=4)
lonlat = transform_bounds('EPSG:3857', 'EPSG:4326', w, n_ - gh * CELL, w + gw * CELL, n_)
json.dump({'bounds': [[lonlat[1], lonlat[0]], [lonlat[3], lonlat[2]]], 'merc': [w, n_, CELL, gw, gh], 'places': place, 'regions': rows, 'patches': patches},
          open(data + '/map.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('덩어리', len(patches), '개', round(sum(p[1] for p in patches)), 'ha, 지역', len(rows), '그림', gw, gh)
print(sorted(rows, key=lambda r: -r['slow'])[:8]); print(patches[:5])
