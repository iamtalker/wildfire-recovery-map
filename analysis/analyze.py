"""산불 구역을 정하고 회복을 구분해 work/result.npz와 data/summary.json을 만든다. 사용: python analysis/analyze.py work"""
import json, os, subprocess, sys, warnings
from scipy import ndimage as ni
from common import *

warnings.filterwarnings('ignore', category=RuntimeWarning)
work = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))
need = [s for s in sum(SCENES.values(), []) if not os.path.exists(f'{work}/index_{s}.npy')]
ps = [subprocess.Popen([sys.executable, here + '/scene.py', work, *need[k::4]]) for k in range(4) if need[k::4]]
assert all(p.wait() == 0 for p in ps)

# 1. 얼마나 탔나: 산불 직전과 직후의 NBR 차이
a, b = (mosaic(work, s, ['red', 'nir08', 'swir22'], [2, 4, 5, 6, 7]) for s in (BEFORE_FIRE, AFTER_FIRE))
dnbr = ratio(a['nir08'], a['swir22']) - ratio(b['nir08'], b['swir22'])
after = ratio(b['nir08'], b['red'])
core = ni.binary_opening(np.nan_to_num(dnbr) >= BURN)
lab, n = ni.label(ni.binary_dilation(core, iterations=10))
size = ni.sum(core, lab, range(1, n + 1)) * HA
dist = lambda keep: ni.minimum(ni.distance_transform_edt(~np.isin(lab, keep)) * RES, lab, range(1, n + 1))
zone = ni.binary_fill_holes(np.isin(lab, join_patches(lab, size, dist)))

# 2. 여름 식생 지수: 해마다 여러 영상의 중앙값
near = ni.distance_transform_edt(~zone) * RES
roi = near < 5000
def median(year, k):
    o = np.full((H, W), np.nan, 'float32')
    o[roi] = np.nanmedian(np.stack([np.load(f'{work}/index_{s}.npy', mmap_mode='r')[k][roi] for s in SCENES[year]]), 0)
    return o
ndvi, ndmi = ({y: median(y, k) for y in SCENES} for k in (0, 1))

# 3. 안 탄 숲(대조): 산불 구역에서 0.5~5 km, dNBR 0.1 미만
tree = (np.load(work + '/landcover.npy') == 10) & (ndvi['2024'] >= GREEN_BEFORE)
control = tree & (near > 500) & roi & (np.abs(dnbr) < 0.1)
k25, k26 = (float(np.nanmedian(ndvi[y][control] / ndvi['2024'][control])) for y in ('2025', '2026'))
burned = zone & tree & (dnbr >= BURN)
cls = np.zeros((H, W), 'uint8')
cls[burned] = classify(*(x[burned] for x in (ndvi['2024'], ndvi['2025'], ndvi['2026'], ndvi['jun26'])), k25, k26)

gy, gx = np.gradient(np.load(work + '/dem.npy'), RES)
slope = np.degrees(np.arctan(np.hypot(gx, gy))).astype('float32')
np.savez(work + '/result.npz', dnbr=dnbr, zone=zone, control=control, burned=burned, cls=cls, slope=slope, near=near.astype('float32'),
         **{f'ndvi_{y}': v for y, v in ndvi.items()}, **{f'ndmi_{y}': v for y, v in ndmi.items()})

med = lambda x, m: round(float(np.nanmedian(x[m])), 3)
ha = lambda m: round(float(m.sum()) * HA)
levels = {'0.27~0.44': (0.27, 0.44), '0.44~0.66': (0.44, 0.66), '0.66 이상': (0.66, 9)}
known = burned & (cls != NODATA)
out = {
    '탄 숲_ha': ha(burned), '판정한 숲_ha': ha(known),
    '구분_ha': {k: ha(cls == c) for k, c in (('더딤', SLOW_C), ('회복 중', MID_C), ('많이 푸르러짐', GOOD_C), ('다시 줄어듦', DROP_C), ('자료 없음', NODATA))},
    '더딤이면서 경사 30도 이상_ha': ha((cls == SLOW_C) & (slope >= 30)),
    '여름 중앙값': {name: {y: {'안 탄 숲': med(d[y], control), **{k: med(d[y], burned & (dnbr >= lo) & (dnbr < hi)) for k, (lo, hi) in levels.items()}}
                      for y in ('2024', '2025', '2026')} for name, d in (('NDVI', ndvi), ('NDMI', ndmi))},
    '기준을 바꿨을 때 더딤_ha': {str(t): ha(known & (ndvi['2026'] < t) & (ndvi['jun26'] < t)) for t in (0.4, 0.45, 0.5, 0.55, 0.6)},
    '안 탄 숲에서 같은 기준에 걸리는 비율_%': round(float(((ndvi['2026'] < SLOW) & (ndvi['jun26'] < SLOW))[control].mean()) * 100, 2),
    '2026년 6월과 8월의 상관': round(float(np.corrcoef(ndvi['2026'][known], ndvi['jun26'][known])[0, 1]), 3),
}
rf = (ndvi['2025'] / k25 - after) / (ndvi['2024'] - after)
out['1년차 회복률 비교'] = {'논문(Lee 외 2026, 표 4)': [0.940, 0.692, 0.512, 0.336],
                      '이 분석': [med(rf, zone & (dnbr >= lo) & (dnbr < hi)) for lo, hi in [(0.10, 0.27), *levels.values()]]}
json.dump(out, open(here + '/../data/summary.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(out, ensure_ascii=False, indent=1))
