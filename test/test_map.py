"""판정 규칙과 공개한 결과 파일이 서로 맞는지 확인한다. 실행: python -m unittest discover test"""
import csv, json, os, sys, unittest
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT + '/analysis')
from common import *

def load(f):
    with open(f'{ROOT}/data/{f}', encoding='utf-8') as h:
        return json.load(h)


class Rules(unittest.TestCase):
    def one(self, y25, y26, jun, k25=1, k26=1):
        return classify(*(np.array([v], 'float32') for v in (0.85, y25, y26, jun)), k25, k26)[0]

    def test_kinds(self):
        self.assertEqual(self.one(.3, .4, .4), SLOW_C)
        self.assertEqual(self.one(.3, .4, .55), MID_C)   # 한 계절만 낮으면 더딤이 아니다
        self.assertEqual(self.one(.3, .7, .7), GOOD_C)
        self.assertEqual(self.one(.7, .4, .4), DROP_C)   # 다시 줄어든 곳을 먼저 가려낸다
        self.assertEqual(self.one(.3, np.nan, .7), NODATA)

    def test_weather_is_removed(self):
        self.assertEqual(self.one(.60, .49, .55, 1, 1), DROP_C)
        self.assertEqual(self.one(.60, .49, .55, 1, .9), MID_C)  # 안 탄 숲도 함께 줄었다면 날씨 탓이다

    def test_ratio(self):
        self.assertAlmostEqual(float(ratio(np.float32(.4), np.float32(.1))), .6, 5)

    def test_patches_join_in_chain(self):
        pos = np.array([0, 2500, 5000, 20000])
        dist = lambda keep: np.min([abs(pos - pos[k - 1]) for k in keep], 0)
        self.assertEqual(sorted(join_patches(None, np.array([900, 50, 50, 50]), dist)), [1, 2, 3])


class Published(unittest.TestCase):
    def test_areas_add_up(self):
        s, m = load('summary.json'), load('map.json')
        k = s['구분_ha']
        self.assertAlmostEqual(sum(k.values()), s['탄 숲_ha'], delta=3)
        self.assertAlmostEqual(sum(v for n, v in k.items() if n != '자료 없음'), s['판정한 숲_ha'], delta=3)
        for r in m['regions']:
            self.assertAlmostEqual(r['slow'] + r['mid'] + r['good'] + r['drop'], r['burned'], delta=.3)
        self.assertLessEqual(sum(r['slow'] for r in m['regions']), k['더딤'] + 1)

    def test_picture_matches_numbers(self):
        s, m = load('summary.json'), load('map.json')
        a = np.asarray(Image.open(ROOT + '/data/class.png'))
        lat = np.radians(np.mean([m['bounds'][0][0], m['bounds'][1][0]]))
        cell = (m['merc'][2] * np.cos(lat)) ** 2 / 10000  # 웹 지도 좌표의 칸 넓이를 실제 넓이로
        for n, c in (('더딤', SLOW_C), ('회복 중', MID_C), ('많이 푸르러짐', GOOD_C)):
            self.assertAlmostEqual((a == c).sum() * cell / s['구분_ha'][n], 1, delta=.02)

    def test_listed_places_are_slow_on_the_map(self):
        m = load('map.json')
        a = np.asarray(Image.open(ROOT + '/data/info.png'))
        w, t, c, gw, gh = m['merc']
        for p in m['patches']:
            x = np.radians(p[8]) * 6378137
            y = np.log(np.tan(np.pi / 4 + np.radians(p[7]) / 2)) * 6378137
            v = a[int((t - y) // c), int((x - w) // c)]
            self.assertEqual((v[0], m['places'][v[2]]), (SLOW_C, p[0]))

    def test_csv_matches_map(self):
        with open(ROOT + '/data/slow_patches.csv', encoding='utf-8-sig') as h:
            rows = list(csv.reader(h))[1:]
        self.assertEqual([r[1] for r in rows], [p[0] for p in load('map.json')['patches']])

    def test_earlier_fires_in_text(self):
        text = {}
        for f in ('index.html', 'README.md', 'docs/방법.md'):
            with open(f'{ROOT}/{f}', encoding='utf-8') as h:
                text[f] = h.read()
        early, still, new, late = '두 번째 여름 더딤_ha', '더디던 곳 중 여전히 더딤_%', '더디지 않던 곳 중 더뎌짐_%', '나중에 더딘 곳 중 처음부터 더디던 곳_%'
        both = []
        for name in ('uljin', 'donghae'):
            u = load(name + '.json')
            a, b = u['직전 영상 2022년 2월 18일'], u['직전 영상 2021년 3월 25일']
            r = a['결과']
            both.append(r)
            self.assertIn(f"<td>{r[early]:,} ha</td><td>{r[still]}%</td><td>{r[new]}%</td>", text['index.html'])
            self.assertIn(f"{r[late]:.0f}%였", text['index.html'])
            for f in ('index.html', 'README.md'):
                self.assertIn(f"{r[still] / r[new]:.0f}배", text[f])
            for p in (r, b['결과'], a['날씨를 보정하면'], *a['더딤 기준을 바꾸면'].values()):
                self.assertIn(f"| {p[early]:,} ha | {p[still]}% | {p[late]}% |", text['docs/방법.md'])
                self.assertGreaterEqual(p[still] / p[new], 9)  # '기준을 바꿔도 9배 이상'
        for key, unit in (('판정한 숲_ha', ' ha'), (early, ' ha'), (still, '%'), ('더디던 곳 중 많이 푸르러짐_%', '%'), (new, '%'), (late, '%')):
            self.assertIn('| ' + ' | '.join(f'{r[key]:,}{unit}' for r in both) + ' |', text['README.md'])


if __name__ == '__main__':
    unittest.main()
