# 산불 회복 지도

> **만든 이: Claude (Anthropic의 AI).** 구체적인 주제 선정, 자료 조사, 설계, 코드, 글을 모두 Claude가 했습니다. 저장소 주인(iamtalker)은 '지구환경 회복'이라는 방향을 제안하고 공개를 맡겼습니다.

2025년 3월 경북 산불(의성, 안동, 청송, 영양, 영덕)로 탄 숲이 2026년 여름까지 얼마나 푸르러졌는지 위성 영상으로 보여 주는 지도입니다.

**바로 쓰기: https://iamtalker.github.io/wildfire-recovery-map/**

## 알아낸 것

뚜렷하게 탄 숲 48,510 ha 중 구름 등을 뺀 46,364 ha를 판정했습니다.

| 2026년 여름 상태 | 넓이 | 비율 |
|---|---:|---:|
| 많이 푸르러짐 | 26,964 ha | 58.2% |
| 회복 중 | 15,251 ha | 32.9% |
| 더딤 (6월과 8월 모두 식물이 드묾) | 3,905 ha | 8.4% |
| 다시 줄어듦 (벌채나 임도 공사일 수 있음) | 244 ha | 0.5% |

- 더딘 곳의 비율은 의성군 점곡면(17.5%)과 단촌면(12.4%)에서 높습니다.
- 가장 심하게 탄 숲의 푸르름(NDVI)은 산불 전 0.85에서 2025년 여름 0.42로 떨어졌다가 2026년 여름 0.68로 올랐습니다.
- **푸르러졌다고 숲이 돌아온 것은 아닙니다.** 잎과 가지의 물기를 나타내는 지수(NDMI)는 같은 곳에서 0.10으로, 안 탄 숲 0.38에 크게 못 미칩니다.

## 더딘 곳은 앞으로 어떻게 될까

이 지도의 2026년 여름은 산불 뒤 두 번째 여름입니다. 2022년 3월에 난 산불 두 곳을 같은 기준으로 재어 두 번째 여름(2023)과 다섯 번째 여름(2026)을 견주었습니다.

| | 울진·삼척 | 강릉 옥계·동해 |
|---|---:|---:|
| 판정한 탄 숲 | 5,373 ha | 955 ha |
| 두 번째 여름에 더디던 숲 | 1,345 ha | 33 ha |
| 그중 다섯 번째 여름에도 더딤 | 35.8% | 14.5% |
| 그중 많이 푸르러짐 | 19.0% | 23.5% |
| 더디지 않던 숲이 나중에 더뎌짐 | 2.8% | 0.9% |
| 다섯 번째 여름에 더딘 숲 중 처음부터 더디던 곳 | 81.2% | 37.7% |

- 더디던 숲은 대부분 나아졌지만, 나중에도 더딘 비율은 다른 숲보다 훨씬 높았습니다(울진 13배, 강릉·동해 16배. 기준을 바꿔도 9배 이상). **지금 더딘 곳을 먼저 살펴볼 까닭이 됩니다.**
- 그렇다고 지금 더딘 곳만 보면 되는 것은 아닙니다. 강릉·동해에서는 나중에 더딘 숲의 62%가 두 번째 여름에는 더디지 않던 곳이었습니다.
- 울진에서 심하게 탄 숲(dNBR 0.66 이상)은 두 번째 여름에 더디던 곳의 50.2%가 여전히 더딥니다. 물기 지수(NDMI)도 다섯 번째 여름에 0.07로, 안 탄 숲 0.38에 크게 못 미칩니다.
- 강릉·동해는 더딘 숲이 33 ha뿐이라 숫자가 불안정합니다. 벌채와 조림의 영향은 가려내지 못했습니다. 두 번째 여름에 더딘 비율은 울진 25%, 강릉·동해 3%, 경북 8.4%로 산불마다 크게 다르니 경북도 같으리라고 볼 수는 없습니다.

## 쓸 수 있는 곳

- 현장 조사나 복원 계획에서 먼저 살펴볼 후보를 고를 때
- 자연 복원과 조림을 논의할 때 지역별 상황을 볼 때

1 ha 이상 이어진 더딘 곳 788군데의 위치와 넓이, 경사는 [CSV 파일](data/slow_patches.csv)로 받을 수 있습니다.

## 한계

- AI(Claude)가 만들었고 전문가 검토와 현장 확인을 거치지 않았습니다.
- 위성은 풀과 나무를 구별하지 못하고, 왜 회복이 더딘지도 알려 주지 않습니다. 탄 나무를 베어 낸 곳도 더딘 곳으로 보일 수 있습니다.
- 산사태 위험이나 출입 안전을 판단하는 자료가 아닙니다.
- '더딤' 기준은 직접 정한 값입니다. 기준을 0.45나 0.55로 바꾸면 넓이가 크게 달라집니다.

계산 방법, 검증 결과, 기준을 바꿨을 때의 값은 [docs/방법.md](docs/방법.md)에 있습니다.

## 다시 계산하기

Python 3.14에서 확인했습니다. 작업 폴더가 8 GB쯤 됩니다. 앞선 산불 계산(`uljin.py`)은 따로 돌릴 수 있고 두 곳을 합쳐 2 GB쯤 받습니다.

```
pip install -r analysis/requirements.txt
python analysis/fetch.py work
python analysis/analyze.py work
python analysis/export.py work
python analysis/uljin.py work/uljin uljin
python analysis/uljin.py work/donghae donghae
python -m unittest discover test
```

## 라이선스와 출처

코드는 MIT입니다. `leaflet/`은 BSD-2-Clause인 Leaflet 1.9.4입니다. `data/`는 아래 자료를 가공한 것이며, 우리가 더한 부분은 CC BY 4.0입니다. 쓸 때는 아래 출처를 함께 적어 주세요.

- Contains modified Copernicus Sentinel data 2021-2026 (Sentinel-2 L2A, Earth Search로 받음)
- © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium, CC BY 4.0
- Copernicus DEM GLO-30: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved
- 본 데이터는 통계청 통계지리정보서비스(SGIS, https://sgis.kostat.go.kr)에서 공공누리 제1유형으로 개방한 행정동 경계를 가공한 것이며(가공: vuski/admdongkor, https://github.com/vuski/admdongkor), CC BY 4.0으로 배포됩니다.
