"""2022년 3월 울진·삼척 산불과 강릉 옥계·동해 산불에서, 두 번째 여름(2023)에 더디던 숲이 다섯 번째 여름(2026)에 어떻게 됐는지 계산한다.
사용: python analysis/uljin.py work/uljin uljin   (data/uljin.json을 만든다. 받는 자료는 1.2 GB쯤)
      python analysis/uljin.py work/donghae donghae"""
import json, os, sys, urllib.error, warnings
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy import ndimage as ni
import common as C
import fetch

# 산불마다 범위, 위성 타일, 숲 구분 타일만 다르고 영상 날짜와 기준은 같다
FIRES = {
    'uljin': ((514000, 4088000, 542000, 4124000), ('52SEG', '52SEF'), ('N36E129',)),
    'donghae': ((494000, 4140000, 516000, 4170000), ('52SEG', '52SDG'), ('N36E129', 'N36E126')),
}
FIRE = sys.argv[2]
C.BOUNDS, C.TILES, COVER = FIRES[FIRE]
C.W, C.H = (C.BOUNDS[2] - C.BOUNDS[0]) // C.RES, (C.BOUNDS[3] - C.BOUNDS[1]) // C.RES
fetch.BOUNDS, fetch.W, fetch.H = C.BOUNDS, C.W, C.H
BEFORE = {'2022년 2월 18일': 'S2B_20220218', '2021년 3월 25일': 'S2B_20210325'}
AFTER = 'S2A_20220404'
SUMMER = {
    2021: ['S2A_20210718', 'S2B_20210723', 'S2A_20210728', 'S2A_20210807', 'S2B_20210911'],
    2022: ['S2B_20220807', 'S2A_20220812', 'S2A_20220822', 'S2B_20220827'],
    2023: ['S2A_20230728', 'S2A_20230807', 'S2B_20230822', 'S2A_20230906'],
    2024: ['S2A_20240801', 'S2B_20240806', 'S2A_20240811', 'S2A_20240831', 'S2B_20240905'],
    2025: ['S2C_20250727', 'S2A_20250729', 'S2B_20250801', 'S2B_20250821', 'S2C_20250905'],
    2026: ['S2B_20260727', 'S2A_20260803', 'S2B_20260806', 'S2A_20260823'],
}
JUNE = {2023: ['S2B_20230603', 'S2A_20230628'], 2026: ['S2C_20260612']}


def get(work):
    os.makedirs(work + '/data', exist_ok=True)
    jobs = []
    spring = [(s, 'red,nir08,swir22,scl') for s in (*BEFORE.values(), AFTER)]
    rest = [(s, 'red,nir08,swir16,scl') for d in (SUMMER, JUNE) for v in d.values() for s in v]
    for s, bands in spring + rest:
        for t in C.TILES:
            i = C.item_id(s, t)
            todo = [(f'{work}/data/{i}_{b}.npy', b) for b in bands.split(',')]
            if any(not os.path.exists(p) for p, _ in todo):
                try:
                    it = fetch.item(i)
                except urllib.error.HTTPError as e:
                    if e.code != 404:
                        raise
                    print('영상 없음', i)  # 그날 이 타일이 찍히지 않았다. 빈 값으로 둔다.
                    for p, b in todo:
                        fetch.save(p, np.zeros((C.H, C.W), 'uint8' if b == 'scl' else 'uint16'))
                    continue
                jobs += [(p, it, b) for p, b in todo]
    with ThreadPoolExecutor(12) as ex:
        list(ex.map(fetch.band, jobs))
    if not os.path.exists(work + '/landcover.npy'):
        fetch.save(work + '/landcover.npy', fetch.on_grid([fetch.WORLDCOVER % t for t in COVER], fetch.Resampling.mode))


def main(work):
    warnings.filterwarnings('ignore', category=RuntimeWarning)
    get(work)

    def index(s):
        m = C.mosaic(work, s, ['red', 'nir08', 'swir16'], [4, 5])
        return np.stack([C.ratio(m['nir08'], m['red']), C.ratio(m['nir08'], m['swir16'])])
    median = lambda scenes: np.nanmedian(np.stack([index(s) for s in scenes]), 0)
    with ThreadPoolExecutor(3) as ex:
        summer = dict(zip(SUMMER, ex.map(median, SUMMER.values())))
        june = dict(zip(JUNE, ex.map(median, JUNE.values())))
    nbr = lambda s: (lambda m: C.ratio(m['nir08'], m['swir22']))(C.mosaic(work, s, ['red', 'nir08', 'swir22'], [2, 4, 5, 6, 7]))
    after = nbr(AFTER)
    s23, j23, s26, j26 = summer[2023][0], june[2023][0], summer[2026][0], june[2026][0]
    ha = lambda m: round(float(m.sum()) * C.HA)
    pct = lambda a, b: round(float(a.sum() / b.sum()) * 100, 1)

    def track(where, s23=s23, j23=j23, slow=C.SLOW, good=C.GOOD):
        known = where & np.isfinite(s23) & np.isfinite(j23) & np.isfinite(s26) & np.isfinite(j26)
        early, late = known & (s23 < slow) & (j23 < slow), known & (s26 < slow) & (j26 < slow)
        green = known & (s26 >= good) & (j26 >= good)
        return {'판정한 숲_ha': ha(known), '두 번째 여름 더딤_ha': ha(early), '다섯 번째 여름 더딤_ha': ha(late),
                '더디던 곳 중 여전히 더딤_%': pct(early & late, early), '더디던 곳 중 많이 푸르러짐_%': pct(early & green, early),
                '더디지 않던 곳 중 더뎌짐_%': pct(known & ~early & late, known & ~early),
                '나중에 더딘 곳 중 처음부터 더디던 곳_%': pct(early & late, late)}

    out = {}
    for name, scene in BEFORE.items():
        dnbr = nbr(scene) - after
        core = ni.binary_opening(np.nan_to_num(dnbr) >= C.BURN)
        lab, n = ni.label(ni.binary_dilation(core, iterations=10))
        size = ni.sum(core, lab, range(1, n + 1)) * C.HA
        dist = lambda keep: ni.minimum(ni.distance_transform_edt(~np.isin(lab, keep)) * C.RES, lab, range(1, n + 1))
        zone = ni.binary_fill_holes(np.isin(lab, C.join_patches(lab, size, dist)))
        near = ni.distance_transform_edt(~zone) * C.RES
        tree = (np.load(work + '/landcover.npy') == 10) & (summer[2021][0] >= C.GREEN_BEFORE)
        control = tree & (near > 500) & (near < 5000) & (np.abs(dnbr) < 0.1)
        burned = zone & tree & (dnbr >= C.BURN)
        mid = lambda x, m: float(np.nanmedian(x[m]))
        severe = burned & (dnbr >= 0.66)
        early = burned & (s23 < C.SLOW) & (j23 < C.SLOW)
        part = out[f'직전 영상 {name}'] = {'탄 숲_ha': ha(burned), '결과': track(burned)}
        part['날씨를 보정하면'] = track(burned, s23 * mid(s26, control) / mid(s23, control), j23 * mid(j26, control) / mid(j23, control))
        part['더딤 기준을 바꾸면'] = {str(t): track(burned, slow=t) for t in (0.45, 0.55)}
        part['탄 정도별'] = {k: track(burned & (dnbr >= lo) & (dnbr < hi)) for k, lo, hi in (('0.27~0.44', .27, .44), ('0.44~0.66', .44, .66), ('0.66 이상', .66, 9))}
        part['여름 중앙값'] = {nm: {str(y): {k: round(mid(summer[y][b], m), 3) for k, m in (('안 탄 숲', control), ('0.66 이상', severe), ('두 번째 여름에 더디던 숲', early))}
                               for y in SUMMER} for b, nm in enumerate(('NDVI', 'NDMI'))}
    here = os.path.dirname(os.path.abspath(__file__))
    with open(here + f'/../data/{FIRE}.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
