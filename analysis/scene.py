"""영상 하나의 NDVI와 NDMI를 계산해 저장한다. analyze.py가 여러 개를 동시에 부른다."""
import sys
from common import *

for s in sys.argv[2:]:
    m = mosaic(sys.argv[1], s, ['red', 'nir08', 'swir16'], [4, 5])  # 식생과 맨땅으로 분류된 화소만 쓴다
    np.save(f'{sys.argv[1]}/index_{s}.npy', np.stack([ratio(m['nir08'], m['red']), ratio(m['nir08'], m['swir16'])]))
