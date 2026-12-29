"""격자, 영상 목록, 판정 기준. 다른 스크립트가 모두 이 값을 쓴다."""
import os
import numpy as np

BOUNDS = (436000, 4006000, 546000, 4068000)  # EPSG:32652 (서, 남, 동, 북), Sentinel-2 20 m 격자에 맞춤
RES = 20
W, H = (BOUNDS[2] - BOUNDS[0]) // RES, (BOUNDS[3] - BOUNDS[1]) // RES
HA = RES * RES / 10000
TILES = ('52SEF', '52SDF')

BEFORE_FIRE, AFTER_FIRE = 'S2B_20250314', 'S2C_20250408'
SCENES = {
    '2024': ['S2B_20240806', 'S2A_20240811', 'S2A_20240831', 'S2B_20240905'],
    '2025': ['S2C_20250727', 'S2A_20250729', 'S2B_20250801', 'S2C_20250905'],
    '2026': ['S2A_20260803', 'S2B_20260806', 'S2A_20260823'],
    'jun24': ['S2A_20240612'],
    'jun26': ['S2C_20260612'],
}

BURN = 0.27        # dNBR: 이 값 이상을 뚜렷하게 탄 곳으로 본다
GREEN_BEFORE = 0.70  # 2024년 여름 NDVI: 산불 전에 숲이 우거져 있던 곳만 본다
SLOW = 0.50        # 2026년 6월과 8월 모두 이보다 낮으면 '더딤'
GOOD = 0.65        # 2026년 6월과 8월 모두 이 이상이면 '많이 푸르러짐'
DROP = 0.10        # 2025년보다 이만큼 넘게 줄면 '다시 줄어듦'
NODATA, SLOW_C, MID_C, GOOD_C, DROP_C = 9, 1, 2, 3, 4


def item_id(scene, tile):
    sat, date = scene.split('_')
    return f'{sat}_{tile}_{date}_0_L2A'


def ratio(a, b):
    """정규화 지수 (a-b)/(a+b)"""
    with np.errstate(all='ignore'):
        return ((a - b) / (a + b)).astype('float32')


def mosaic(work, scene, bands, ok):
    """같은 날의 두 타일을 합친다. ok에 든 화면 분류(SCL)만 쓰고 나머지는 NaN으로 둔다."""
    out = {b: np.full((H, W), np.nan, 'float32') for b in bands}
    for t in TILES:
        load = lambda b: np.load(os.path.join(work, 'data', f'{item_id(scene, t)}_{b}.npy'))
        d = {b: load(b) for b in bands}
        good = np.isin(load('scl'), ok) & np.isnan(out[bands[0]])
        for b in bands:
            good &= d[b] > 0
        for b in bands:
            out[b][good] = d[b][good] / 10000
    return out


def classify(before, y25, y26, jun26, k25, k26):
    """탄 숲의 회복 구분. k25, k26은 안 탄 숲에서 잰 해마다의 변화 비율(2024년 = 1)."""
    out = np.full(before.shape, MID_C, 'uint8')
    with np.errstate(invalid='ignore'):
        out[(y26 >= GOOD) & (jun26 >= GOOD)] = GOOD_C
        out[(y26 < SLOW) & (jun26 < SLOW)] = SLOW_C
        out[(y26 < y25 / k25 * k26 - DROP) & (jun26 < 0.6)] = DROP_C
    out[~(np.isfinite(y25) & np.isfinite(y26) & np.isfinite(jun26))] = NODATA
    return out


def join_patches(labels, sizes_ha, dist_fn, min_ha=20, reach=3000):
    """가장 큰 덩어리에서 시작해 reach(m) 안의 min_ha 이상 덩어리를 차례로 잇는다."""
    keep = [int(np.argmax(sizes_ha)) + 1]
    while True:
        d = dist_fn(keep)
        new = [k + 1 for k in range(len(sizes_ha)) if sizes_ha[k] >= min_ha and d[k] <= reach and k + 1 not in keep]
        if not new:
            return keep
        keep += new
