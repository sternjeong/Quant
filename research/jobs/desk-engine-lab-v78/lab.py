"""판단 엔진 공용 코드 78판 (desk-engine-lab-v78) — 77판(지금 판단판) 위에서 종목 아래쪽(q0.1·q0.25) 좁히기 세기를 1.5 → 2.0: s_아래 = min(r ** 2, 1), 위쪽은 1(좁히지 않음).
업종은 77판 그대로(대칭 min(r ** 1.5, 1)). r = √(w·κ_78² + 1 − w). 중앙값은 6판 그대로, 배우는 값 없음. 확률은 65판 = 77판 그대로. 판단판 비교는 같은 ctx 에 종목 q_pow 1.5(77판).

77판 결과: 종목 아래쪽 세기 1.0 → 1.5 에 종목 수익 분포 63일 10판 대비 +0.002789 → +0.003738(예상보다 큼), 자동 교체(판단판 77판). 종목 아래쪽 용량 반응이 아직 살아 있어 한 걸음 더 올린다.
표본 밖(2024-10 이후) 종목은 좁힐수록 조금씩 나빠졌다(126일 −0.0002) — 멈춤 0.002 로 지킨다.

규칙은 SPEC.md 에 고정되어 있다(결과를 보기 전에 고정 — 바꾸려면 새 id). 6·10·20~77판 파일은 고치지 않는다. QW_POW_STK_LO2 를 더했다.
numpy·pandas 만 쓴다. 주문·엔진과 연결되어 있지 않다.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

LAB_VERSION = "desk-engine-lab/v78"
IMPLIED_LO, IMPLIED_HI, IMPLIED_ITERS = 1e-4, 3.0, 60          # σ* 이분법 범위·횟수
SKEW_H = 63                                            # 종목 바탕의 기울기 ρ 를 읽는 기간(일, 26판)
ANCHOR_H = 63                                          # 이론값 폭의 바탕을 읽는 기간(일) — 다른 기간은 √(h/ANCHOR_H) 로 늘린다
POOL_EPS = 1e-6                                        # 32판: 로짓 전에 [ε, 1 − ε] 로 자름
MATCH_ITERS = 60                                       # 31판: a_h 이분법 횟수, 구간 [0.5, 2]
TAIL_PI, TAIL_K21 = 0.2, 1.5                           # 30판: 고분산 갈래 무게, 21일 초과 첨도 — 33판: K_h = 1.5·√(21/h)
ASOF_DAYS = 31                                         # 종목: 기준일 이전(같은 날 포함) 31일 안의 가장 최근 시장 기준일 k̃
BETA_WIN, BETA_MIN = 252, 200                          # w: 기준일까지 252일(최소 200일) 일 로그 수익
HIST_SHORT, HIST_SHORT_MIN = 21, 15                    # σ_hist = exp((ln s21 + ln s252)/2), 시장 일 로그 수익 표준편차
HIST_LONG, HIST_LONG_MIN = 252, 200
NORM_WIN, NORM_MIN = 60, 24                            # k̃ = k / 직전 시장 기준일 60개(최소 24개)의 k 중앙값
K_LO, K_HI = 0.5, 2.0                                  # k̃ 자르기(34판 ρ_rel 도 같은 범위)
REL_MIN = 5                                            # 34판: 같은 기준일 ρ 중앙값을 내는 최소 업종 수
DRIFT_LAM = 2.0                                        # 37판: 이론값 표류 = m + DRIFT_LAM·(자기 μ − m), m = 같은 기준일 중앙값
IND_LAM = 2.0                                          # 39판: 업종 층 표류 배율(ctx["lam"], 37판 값 — 38판 3 은 버림); 종목 층은 자기 μ(배율 1)
VOL_POW = 0.5                                          # 39판: 자산 국면 배율 ρ_v = clip(v / 같은 날 중앙값, K_LO, K_HI) ** VOL_POW
CS_POW = 1.0                                           # 41판: κ = clip(κ · c̃ ** 지수, K_LO, K_HI), ctx["cs_pow"] 가 없을 때의 지수
CS_POW_IND = 1.0                                       # 44판: 업종 층 지수(41판 그대로 — 42판 1.5 는 멈춤 규칙)
CS_POW_STK = 1.0                                       # 44판: 종목 층 지수(41판 그대로 — 로짓 무게는 지수 1 에서 묻는다)
W_REG = 0.5                                            # 44판: 로짓 평균에서 REG 의 무게, ctx["wreg"] 가 없을 때(= 1 − 10판 MIX, 41판)
W_REG_IND = 0.65                                       # 44판: 업종 층 REG 무게(결과 전에 고정)
W_REG_STK = 0.9                                        # 44판: 종목 층 REG 무게(결과 전에 고정)
CS_WIN, CS_MIN = 756, 600                              # 50판(48판 그대로): 업종 층(기본값) c̃ 의 바탕 = 그날 앞 756일(최소 600일) 스프레드 중앙값(49판 1260일은 버림)
CS_WIN_STK, CS_MIN_STK = 252, 200                      # 50판(48판 그대로): 종목 층 c̃ 의 바탕 = 그날 앞 252일(최소 200일)(40~45판 그대로; 46판 63·50, 47판 756·600)
CS_ASOF = 10                                           # 40판: 기준일 이전(같은 날 포함) 10일 안의 가장 최근 스프레드
TS_WIN, TS_MIN = 252, 200                              # 50판: 장단기 금리차 역전을 보는 창 = 그날까지(같은 날 포함) 252일(최소 200일)
TS_MULT = 1.2                                          # 50판: 창 안에 T10Y3M < 0 이 있으면 c̃ 에 곱하는 배율 g(결과 전에 고정), mult 를 주지 않을 때
TS_MULT_IND = 1.0                                      # 53판: 업종 층 g(52판 1.2 는 멈춤 규칙 — 쓰지 않음 = 48판)
TS_MULT_STK = 1.2                                      # 53판: 종목 층 g(52판 그대로, 다시 가팔라진 때만)
TS_TREND_STK = False                                   # 61판: 종목 층 g 는 늘(59판 — 60판 True 는 멈춤 규칙)
TS_STEEP = True                                        # 52판: g 는 그날 금리차 ≥ 0 일 때만(역전 뒤 다시 가팔라짐), 50·51판은 False
TS_ASOF = 10                                           # 50판: 기준일 이전(같은 날 포함) 10일 안의 가장 최근 금리차
IP_MULT_IND = 1.0                                      # 58·59판: 업종 층 h(54판 모든 업종·57판 β 로 나눔은 멈춤 — 쓰지 않음 = 56판)
IP_MULT_STK = 1.2                                      # 59·60판: 종목 층 h — 시장 추세가 꺾인 날만(54~56판은 늘, 57판은 β ≥ 1 종목만, 58판은 c̃ ≥ IP_CONFIRM_CS 인 날만)
TREND_WIN = 200                                        # 59판: SPY 로그 종가를 견줄 직전 거래일 평균의 길이(그날 포함, 결과 전에 고정)
TREND_MIN = 200                                        # 59판: 평균을 내는 최소 거래일 수(모자라면 모름 → h = 1)
TREND_ASOF = 10                                        # 59판: 기준일 이전(같은 날 포함) 10일 안의 가장 최근 SPY 값이어야 쓴다
MKT_TREND_STK = 1.0                                    # 63판: 종목 층 시장 추세 배율 m 은 끔(62판 1.1 은 멈춤 규칙)
MKT_CALM_IND = 1.0 / 1.1                               # 65판: 업종 층 시장 평온 배율 — 두 배 세기(64판 1/1.05 = L64.MKT_CALM_IND, 돌려 보지 않음, 결과 전에 고정)
MKT_CALM_STK = 1.0 / 1.1                               # 65판(63·64판 1/1.05 = L64.MKT_CALM_STK): 종목 층 시장 평온 배율 q — SPY 로그 종가 ≥ 직전 TREND_WIN 거래일 평균인 날 q, 아니면(모르면) 1(결과 전에 고정)
RECAL_YEARS = 10                                       # 66판: 눈금 맞춤 창 — 기준일 앞 10년(결과 확정일 < 기준일 인 점만, 결과 전에 고정)
RECAL_MIN = 2000                                       # 66판: 창 안 점이 이보다 적으면 절편 0(그대로)
RECAL_SHRINK = 0.5                                     # 66판: 절편의 반만 옮긴다
RECAL_CLIP = 1.0                                       # 66판: 절편을 ±1(로짓)로 자른다
WREG_GRID = (0.3, 0.5, 0.65, 0.8, 0.9, 1.0)            # 67판: 온라인 로짓 무게 격자(결과 전에 고정)
WREG_YEARS = 10                                        # 67판: 무게 고르기 창 — 기준일 앞 10년(결과 확정일 < 기준일 인 점만)
WREG_MIN = 2000                                        # 67판: 창 안 점(국면 입력을 아는 점)이 이보다 적으면 44판 고정 무게
QW_POW = 0.5                                           # 70판: 기본 지수 = 68판(지금 판단판)·종목 — ctx q_pow 가 없으면 이것
QW_POW_DESK = 0.5                                      # 68판(지금 판단판)의 지수 — 같은 실행 판단판 비교용
QW_POW_IND = 1.0                                       # 70판: 업종 지수(69판 값) — 좁히는 쪽만 쓴다
QW_CAP_IND = 1.0                                       # 70판: 업종 s 상한 — 거친 때 넓히지 않는다(좁히기만, 결과 전에 고정)
QW_POW_UP_STK = 1.0                                    # 71판: 종목 넓히는 쪽(r > 1) 지수 — 72판은 쓰지 않음(71판 멈춤)
QW_CAP_STK = 1.0                                       # 72판: 종목 s 상한 — 거친 때 넓히지 않는다(좁히기만, 결과 전에 고정)
QW_POW_STK = 1.0                                       # 73판: 종목 좁히기 지수(72판 0.5 = QW_POW) — 업종과 같게(결과 전에 고정)
QW_POW_IND_NARROW = 1.5                                # 74판: 업종 좁히기 지수(73판 1.0 = QW_POW_IND) — 용량 반응(결과 전에 고정)
QW_LO_FRAC = 0.5                                       # 75판: 아래쪽 분위수(q0.1·q0.25) 배율 = s ** QW_LO_FRAC(위쪽은 s) — 76판은 쓰지 않음(75판 멈춤)
QW_HI_FRAC_STK = 0.0                                   # 76판: 종목 위쪽 분위수(q0.75·q0.9) 배율 = s ** 0 = 1(좁히지 않음) — 결과 전에 고정
QW_POW_STK_LO = 1.5                                    # 77판: 종목 좁히기 지수(아래쪽에만 걸림 — 위쪽은 s ** 0) 1.0 → 1.5, 결과 전에 고정
QW_POW_STK_LO2 = 2.0                                   # 78판: 종목 아래쪽 좁히기 지수 1.5 → 2.0(용량 반응 한 걸음 더), 결과 전에 고정
OWN_TREND_ON = False                                   # 62판: 종목 자기 추세 배율은 끔(61판 True 는 멈춤 규칙)
OWN_MULT_STK = 1.1                                     # 61판: 종목 자기 추세 배율 τ — 종목 로그 종가 < 직전 OWN_WIN 거래일 평균이면 τ, 아니면 1/τ, 모르면 1(결과 전에 고정)
OWN_WIN, OWN_MIN, OWN_ASOF = 200, 200, 10              # 61판: 59판 시장 추세와 같은 창·최소·기준일 이전 날 수(돌려 보지 않음)
IP_CONFIRM_CS = 1.0                                    # 58판(59판은 판단판 비교에만): 신용 스프레드 비율 c̃(g 를 곱하기 전)가 이 값 이상이어야 h 를 건다 — 스프레드가 직전 중앙값보다 넓음(결과 전에 고정)
IP_BETA_CUT = 1.0                                      # 57판: 기준일까지 252일(최소 200일) 시장 β 가 이 값 이상이면 경기 민감 — h 를 건다(결과 전에 고정)
IP_LOW_IND = 1.0 / 1.2                                 # 57판(58판은 쓰지 않음): 업종 층에서 β < IP_BETA_CUT 인 업종의 배율(h 가 켜진 날만) — 층 수준을 크게 바꾸지 않고 업종 사이만 벌린다
IP_LOW_STK = 1.0                                       # 57판: 종목 층 β < IP_BETA_CUT 종목의 배율(h 를 걸지 않음)
IP_YOY = 12                                            # 54판: 몇 달 전과 견주나(12개월 로그 변화)
IP_LAG = 2                                             # 54판: m 월 값은 m + 2 월 1일부터 안다(발표는 m + 1 월 중순 — 하루 늦은 발표도 견디게)
IP_ASOF = 62                                           # 54판: 알게 된 날이 기준일 이전 62일 안이어야 쓴다(캐시가 멈추면 1)
SAHM_THR = 0.5                                         # 55판: 실시간 삼 법칙(SAHMREALTIME, %p) 문턱 — 삼 법칙의 정의값
SAHM_RISE = 3                                          # 55판: 몇 달 전 값보다 커야 하나(실업이 아직 빨리 오름 — 회복기 헛경보를 뺀다)
SAHM_MULT_IND = 1.0                                    # 56판: 업종 층 s(55판 1.2 는 멈춤 규칙 — 쓰지 않음 = 53판)
SAHM_LAG = 2                                           # 55판: m 월 값은 m + 2 월 1일부터 안다(발표는 m + 1 월 첫 금요일)
SAHM_ASOF = 62                                         # 55판: 알게 된 날이 기준일 이전 62일 안이어야 쓴다
_HERE = Path(__file__).resolve().parent


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _HERE.parent / rel / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


L10 = _load("desk_engine_lab_v10", "desk-engine-lab-v10")
L20 = _load("desk_engine_lab_v20", "desk-engine-lab-v20")
L21 = _load("desk_engine_lab_v21", "desk-engine-lab-v21")
L22 = _load("desk_engine_lab_v22", "desk-engine-lab-v22")
L23 = _load("desk_engine_lab_v23", "desk-engine-lab-v23")
L24 = _load("desk_engine_lab_v24", "desk-engine-lab-v24")
L26 = _load("desk_engine_lab_v26", "desk-engine-lab-v26")
L27 = _load("desk_engine_lab_v27", "desk-engine-lab-v27")
L30 = _load("desk_engine_lab_v30", "desk-engine-lab-v30")
L31 = _load("desk_engine_lab_v31", "desk-engine-lab-v31")
L32 = _load("desk_engine_lab_v32", "desk-engine-lab-v32")
L33 = _load("desk_engine_lab_v33", "desk-engine-lab-v33")
L34 = _load("desk_engine_lab_v34", "desk-engine-lab-v34")
L35 = _load("desk_engine_lab_v35", "desk-engine-lab-v35")
L36 = _load("desk_engine_lab_v36", "desk-engine-lab-v36")
L37 = _load("desk_engine_lab_v37", "desk-engine-lab-v37")
L38 = _load("desk_engine_lab_v38", "desk-engine-lab-v38")
L39 = _load("desk_engine_lab_v39", "desk-engine-lab-v39")
L40 = _load("desk_engine_lab_v40", "desk-engine-lab-v40")
L41 = _load("desk_engine_lab_v41", "desk-engine-lab-v41")
L42 = _load("desk_engine_lab_v42", "desk-engine-lab-v42")
L44 = _load("desk_engine_lab_v44", "desk-engine-lab-v44")
L47 = _load("desk_engine_lab_v47", "desk-engine-lab-v47")
L48 = _load("desk_engine_lab_v48", "desk-engine-lab-v48")
L50 = _load("desk_engine_lab_v50", "desk-engine-lab-v50")
L51 = _load("desk_engine_lab_v51", "desk-engine-lab-v51")
L52 = _load("desk_engine_lab_v52", "desk-engine-lab-v52")
L53 = _load("desk_engine_lab_v53", "desk-engine-lab-v53")
L54 = _load("desk_engine_lab_v54", "desk-engine-lab-v54")
L55 = _load("desk_engine_lab_v55", "desk-engine-lab-v55")
L56 = _load("desk_engine_lab_v56", "desk-engine-lab-v56")
L57 = _load("desk_engine_lab_v57", "desk-engine-lab-v57")
L58 = _load("desk_engine_lab_v58", "desk-engine-lab-v58")
L59 = _load("desk_engine_lab_v59", "desk-engine-lab-v59")
L60 = _load("desk_engine_lab_v60", "desk-engine-lab-v60")
L61 = _load("desk_engine_lab_v61", "desk-engine-lab-v61")
L62 = _load("desk_engine_lab_v62", "desk-engine-lab-v62")
L63 = _load("desk_engine_lab_v63", "desk-engine-lab-v63")
L64 = _load("desk_engine_lab_v64", "desk-engine-lab-v64")
L65 = _load("desk_engine_lab_v65", "desk-engine-lab-v65")
L6, L3, L2, V = L10.L6, L10.L3, L10.L2, L10.V
HORIZONS, TAUS, EVENTS, KINDS, H = L10.HORIZONS, L10.TAUS, L10.EVENTS, L10.KINDS, L10.H
MODELS78 = L10.MODELS10 + ("REG78", "V78")
M78 = len(MODELS78)
I_REG78, I_V78 = M78 - 2, M78 - 1
I_CLIM, I_ENS1, I_V3, I_V5, I_V6 = L10.I_CLIM, L10.I_ENS1, L10.I_V3, L10.I_V5, L10.I_V6
I_BAR10, I_V10 = L10.I_BAR10, L10.I_V10
I_DD = L10.I_DD
walk_one, merge6 = L6.walk_one, L6.merge6
sigma_of, factor_dd = L20.sigma_of, L20.factor_dd
_HD = np.asarray(HORIZONS, float)


# ---------------------------------------------------------------- 1) 시장 민감 몫
def share_inputs(ind: pd.DataFrame, mlp: pd.Series, names: list, asset: np.ndarray, date: np.ndarray) -> np.ndarray:
    """업종 일 단순 수익 표(열 = 업종 이름)·시장 로그 가격 → 점마다 w = cov252(a, m)²/(var252(m)·var252(a)), 0~1. 기준일 종가까지. 모르면 nan."""
    n = len(date)
    w_out = np.full(n, np.nan)
    if ind is None or mlp is None or n == 0:
        return w_out
    rm = mlp.astype(float).diff()
    ra = np.log1p(ind.astype(float)).reindex(rm.index)
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    for k, nm in enumerate(names):
        sel = np.asarray(asset) == k
        if not sel.any() or nm not in ra.columns:
            continue
        ok = ra[nm].notna() & rm.notna()
        a_, m_ = ra[nm].where(ok), rm.where(ok)
        c = a_.rolling(BETA_WIN, min_periods=BETA_MIN).cov(m_)
        w = c ** 2 / (m_.rolling(BETA_WIN, min_periods=BETA_MIN).var() * a_.rolling(BETA_WIN, min_periods=BETA_MIN).var())
        w_out[sel] = w.reindex(d[sel]).to_numpy(dtype=float)
    return np.where(np.isfinite(w_out), np.clip(w_out, 0.0, 1.0), np.nan)


def asset_hist_sigma(ret: pd.DataFrame, names: list, asset: np.ndarray, date: np.ndarray) -> np.ndarray:
    """자산 일 단순 수익 표(열 = 자산 이름) → 점마다 σ_hist = exp((ln s21 + ln s252)/2)(그 자산 일 로그 수익 표준편차, 기준일 종가까지, 39판). 모르면 nan.
    시장 층의 market_hist_sigma 와 같은 창(HIST_SHORT·HIST_LONG)."""
    n = len(date)
    out = np.full(n, np.nan)
    if ret is None or n == 0:
        return out
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    for k, nm in enumerate(names):
        sel = np.asarray(asset) == k
        if not sel.any() or nm not in ret.columns:
            continue
        r = np.log1p(ret[nm].astype(float))
        s1 = r.rolling(HIST_SHORT, min_periods=HIST_SHORT_MIN).std()
        s2 = r.rolling(HIST_LONG, min_periods=HIST_LONG_MIN).std()
        sh = np.exp((np.log(s1.where(s1 > 0)) + np.log(s2.where(s2 > 0))) / 2.0)
        out[sel] = sh.reindex(d[sel]).to_numpy(dtype=float)
    return np.where(np.isfinite(out) & (out > 0), out, np.nan)


# ---------------------------------------------------------------- 2) 시장 국면 배율
def market_hist_sigma(mlp: pd.Series, mdate: np.ndarray) -> np.ndarray:
    """시장 기준일마다 σ_hist = exp((ln s21 + ln s252)/2) (일 로그 수익 표준편차, 기준일 종가까지). 모르면 nan."""
    if mlp is None or len(mdate) == 0:
        return np.full(len(mdate), np.nan)
    rm = mlp.astype(float).diff()
    s1 = rm.rolling(HIST_SHORT, min_periods=HIST_SHORT_MIN).std()
    s2 = rm.rolling(HIST_LONG, min_periods=HIST_LONG_MIN).std()
    sh = np.exp((np.log(s1.where(s1 > 0)) + np.log(s2.where(s2 > 0))) / 2.0)
    return sh.reindex(pd.DatetimeIndex(pd.to_datetime(np.asarray(mdate)))).to_numpy(dtype=float)


def market_ratio(mdate: np.ndarray, mq: np.ndarray, mlp: pd.Series) -> tuple:
    """시장 층 6판 분위수 mq[기준일, 기간, 분위수]·시장 로그 가격 → (정렬된 기준일, k̃ [기준일, 기간]).
    k = σ_M6(h)/(√h·σ_hist), k̃ = k / 직전 기준일 NORM_WIN 개(최소 NORM_MIN 개, 그날 제외)의 k 중앙값, [K_LO, K_HI] 로 자름. 모르면 nan."""
    mdate = np.asarray(mdate)
    order = np.argsort(mdate, kind="stable")
    md = mdate[order]
    if len(md) == 0:
        return md, np.full((0, H), np.nan)
    sm = sigma_of(np.asarray(mq, float)[order])
    sh = market_hist_sigma(mlp, md)
    k = sm / (np.sqrt(_HD)[None, :] * sh[:, None])
    return md, _normalise(k)


def _normalise(k: np.ndarray) -> np.ndarray:
    """[정렬된 기준일, 기간] k → k / 직전 기준일 NORM_WIN 개(최소 NORM_MIN 개, 그날 제외)의 k 중앙값, [K_LO, K_HI] 로 자름. 모르면 nan."""
    k = np.where(np.isfinite(k) & (k > 0), k, np.nan)
    base = pd.DataFrame(k).rolling(NORM_WIN, min_periods=NORM_MIN).median().shift(1).to_numpy(dtype=float)
    kt = k / base
    return np.where(np.isfinite(kt), np.clip(kt, K_LO, K_HI), np.nan)


def implied_sigma(mu: np.ndarray, p: np.ndarray) -> np.ndarray:
    """[..., 기간] 중앙값 μ·낙폭 확률 p → 10판 barrier 식(factor_dd)이 p 를 내는 폭 σ*(이분법, [IMPLIED_LO, IMPLIED_HI]).
    p 가 범위 끝의 확률 밖이거나 μ 가 문턱 아래(확률이 폭에 따라 늘지 않음)거나 모르면 nan."""
    mu, p = np.asarray(mu, float), np.asarray(p, float)
    ok = np.isfinite(mu) & np.isfinite(p) & (mu > V.DD_LOG)
    m = np.where(ok, mu, 0.0)
    lo, hi = np.full(m.shape, IMPLIED_LO), np.full(m.shape, IMPLIED_HI)
    plo, phi = factor_dd(m, lo), factor_dd(m, hi)
    ok &= (p > plo) & (p < phi)
    for _ in range(IMPLIED_ITERS):
        mid = 0.5 * (lo + hi)
        up = factor_dd(m, mid) < p
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return np.where(ok, 0.5 * (lo + hi), np.nan)


def market_tail_ratio(mdate: np.ndarray, mq: np.ndarray, mp: np.ndarray) -> tuple:
    """시장 층 6판 분위수 mq[기준일, 기간, 분위수]·시장 V10 낙폭 확률 mp[기준일, 기간] → (정렬된 기준일, k̃* [기준일, 기간]).
    k* = σ*(중앙값, V10 낙폭 확률) / σ_M6, k̃* = k* / 직전 기준일 중앙값(k̃ 와 같은 창·자르기). 모르면 nan."""
    mdate = np.asarray(mdate)
    order = np.argsort(mdate, kind="stable")
    md = mdate[order]
    if len(md) == 0:
        return md, np.full((0, H), np.nan)
    q = np.asarray(mq, float)[order]
    k = implied_sigma(q[:, :, 2], np.asarray(mp, float)[order]) / sigma_of(q)
    return md, _normalise(k)


def combine_ratio(kt: np.ndarray, ks: np.ndarray) -> np.ndarray:
    """κ = clip(k̃ · k̃*, K_LO, K_HI). k̃* 를 모르면 k̃, k̃ 를 모르면 nan."""
    kt, ks = np.asarray(kt, float), np.asarray(ks, float)
    return np.where(np.isfinite(kt), np.clip(kt * np.where(np.isfinite(ks), ks, 1.0), K_LO, K_HI), np.nan)


def ratio_at(date: np.ndarray, md: np.ndarray, kt: np.ndarray) -> np.ndarray:
    """점의 기준일과 **같은 날** 시장 기준일의 k̃ → [점, 기간]. 같은 날이 없으면 nan. md 는 정렬되어 있어야 한다."""
    out = np.full((len(date), H), np.nan)
    if len(md) == 0:
        return out
    i = np.searchsorted(md, np.asarray(date))
    i_ = np.minimum(i, len(md) - 1)
    hit = (i < len(md)) & (md[i_] == np.asarray(date))
    out[hit] = kt[i_[hit]]
    return out


def ratio_asof(date: np.ndarray, md: np.ndarray, kt: np.ndarray, max_days: int = ASOF_DAYS) -> np.ndarray:
    """점의 기준일 이전(같은 날 포함) max_days 일 안의 가장 최근 시장 기준일 k̃ → [점, 기간]. 없으면 nan. md 는 정렬되어 있어야 한다."""
    out = np.full((len(date), H), np.nan)
    if len(md) == 0:
        return out
    d = np.asarray(date).astype("datetime64[ns]")
    m = np.asarray(md).astype("datetime64[ns]")
    i = np.searchsorted(m, d, side="right") - 1
    i_ = np.maximum(i, 0)
    hit = (i >= 0) & ((d - m[i_]) <= np.timedelta64(max_days, "D"))
    out[hit] = kt[i_[hit]]
    return out


def sigma_down(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] 아래쪽 반폭 (q0.5 − q0.1)/z0.9. 모르거나 ≤ 0 이면 nan."""
    q = np.asarray(q, float)
    s = (q[..., 2] - q[..., 0]) / L10.Z90
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def sigma_skew63(q: np.ndarray) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] σ_대칭(h) · ρ63, ρ63 = 같은 점 SKEW_H 일의 아래쪽 반폭 / 대칭 폭.
    SKEW_H 일에서는 sigma_down 과 같다. 하나라도 모르면 nan."""
    sym, dn = sigma_of(q), sigma_down(q)
    k = HORIZONS.index(SKEW_H)
    rho = dn[..., k] / sym[..., k]
    s = sym * np.asarray(rho)[..., None]
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def sigma_anchor63(q: np.ndarray, down: bool = False) -> np.ndarray:
    """q[..., 기간, 분위수 5](로그 수익) → [..., 기간] σ_바탕(ANCHOR_H) · √(h / ANCHOR_H). 바탕 = 대칭 폭, down 이면 아래쪽 반폭(종목).
    ANCHOR_H 일에서는 26판 바탕과 같다. 모르면 nan."""
    b = sigma_down(q) if down else sigma_of(q)
    k = HORIZONS.index(ANCHOR_H)
    s = np.asarray(b[..., k])[..., None] * np.sqrt(_HD / ANCHOR_H)
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def rel_skew(q: np.ndarray, dates: np.ndarray) -> np.ndarray:
    """[점, 기간, 분위수 5] · 점의 기준일 → [점] ρ_rel = clip(ρ / 같은 기준일 ρ 중앙값, K_LO, K_HI), ρ = ANCHOR_H 일 아래쪽 반폭 / 대칭 폭.
    ρ 를 모르거나 그날 ρ 를 아는 점이 REL_MIN 개 미만이면 1."""
    k = HORIZONS.index(ANCHOR_H)
    with np.errstate(invalid="ignore", divide="ignore"):
        rho = np.asarray(sigma_down(q)[..., k], float) / np.asarray(sigma_of(q)[..., k], float)
    rho = np.where(np.isfinite(rho) & (rho > 0), rho, np.nan)
    d = pd.Series(rho).groupby(pd.Index(np.asarray(dates)))
    med, cnt = d.transform("median").to_numpy(float), d.transform("count").to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        rel = np.clip(rho / med, K_LO, K_HI)
    return np.where(np.isfinite(rel) & (cnt >= REL_MIN), rel, 1.0)


def anchor34(q: np.ndarray, down, rel: Optional[np.ndarray] = None) -> np.ndarray:
    """[점, 기간, 분위수 5] → [점, 기간] 바탕. down == "rel" 이면 대칭 바탕 × rel[점](업종, 34판), 아니면 sigma_anchor63(q, bool(down))."""
    if isinstance(down, str) and down == "rel":
        return sigma_anchor63(q, False) * np.asarray(rel, float)[..., None]
    return sigma_anchor63(q, bool(down))


def vol_rel(q: np.ndarray, sh: np.ndarray, dates: np.ndarray, pw: float = VOL_POW) -> np.ndarray:
    """[점, 기간, 분위수 5] · 점마다 σ_hist · 점의 기준일 → [점] ρ_v = clip(v / 같은 기준일 v 중앙값, K_LO, K_HI) ** pw (39판),
    v = √ANCHOR_H · σ_hist / 6판 ANCHOR_H 일 대칭 폭. v 를 모르거나 그날 v 를 아는 점이 REL_MIN 개 미만이면 1."""
    k = HORIZONS.index(ANCHOR_H)
    with np.errstate(invalid="ignore", divide="ignore"):
        v = np.sqrt(ANCHOR_H) * np.asarray(sh, float) / np.asarray(sigma_of(q)[..., k], float)
    v = np.where(np.isfinite(v) & (v > 0), v, np.nan)
    g = pd.Series(v).groupby(pd.Index(np.asarray(dates)))
    med, cnt = g.transform("median").to_numpy(float), g.transform("count").to_numpy(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        rel = np.clip(v / med, K_LO, K_HI) ** pw
    return np.where(np.isfinite(rel) & (cnt >= REL_MIN), rel, 1.0)


def credit_ratio(cs: Optional[pd.Series], date: np.ndarray, win: Optional[int] = None, min_n: Optional[int] = None) -> np.ndarray:
    """신용 스프레드 일 시계열(%p) · 점의 기준일 → [점] c̃ = clip(c / 직전 win 일(최소 min_n, 그날 제외) c 중앙값, K_LO, K_HI) (40판; 48판: 창을 인자로, 없으면 CS_WIN·CS_MIN).
    c 는 기준일 이전(같은 날 포함) CS_ASOF 일 안의 가장 최근 값. 모르면 nan."""
    n = len(date)
    if cs is None or n == 0:
        return np.full(n, np.nan)
    c = pd.to_numeric(cs, errors="coerce").dropna()
    c = c[c > 0].sort_index()
    if c.empty:
        return np.full(n, np.nan)
    base = c.rolling(CS_WIN if win is None else int(win), min_periods=CS_MIN if min_n is None else int(min_n)).median().shift(1)
    r = np.clip((c / base).to_numpy(float), K_LO, K_HI)
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    pos = c.index.searchsorted(d, side="right") - 1
    ok = pos >= 0
    ix = np.where(ok, pos, 0)
    lag = np.asarray((d - c.index[ix]).days, float)
    return np.where(ok & (lag <= CS_ASOF) & np.isfinite(r[ix]), r[ix], np.nan)


def term_mult(ts: Optional[pd.Series], date: np.ndarray, win: Optional[int] = None, min_n: Optional[int] = None, mult: Optional[float] = None, steep: Optional[bool] = None) -> np.ndarray:
    """장단기 금리차 일 시계열(%p, T10Y3M) · 점의 기준일 → [점] g = mult(기본 TS_MULT) — 그날까지(같은 날 포함) 직전 win 일(최소 min_n) 금리차의 최솟값 < 0 이면, 아니면 1 (50판).
    steep(기본 TS_STEEP, 52판) 이면 그날 금리차도 ≥ 0 이어야 한다(역전 뒤 다시 가팔라진 때만; 역전 중에는 1).
    값은 기준일 이전(같은 날 포함) TS_ASOF 일 안의 가장 최근 날의 창. 모르면 1(신용 배율만 쓴다)."""
    n = len(date)
    if ts is None or n == 0:
        return np.ones(n)
    t = pd.to_numeric(ts, errors="coerce").dropna().sort_index()
    if t.empty:
        return np.ones(n)
    lo = t.rolling(TS_WIN if win is None else int(win), min_periods=TS_MIN if min_n is None else int(min_n)).min().to_numpy(float)
    st = TS_STEEP if steep is None else bool(steep)
    g = np.where((lo < 0) & ((t.to_numpy(float) >= 0) if st else True), TS_MULT if mult is None else float(mult), 1.0)
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    pos = t.index.searchsorted(d, side="right") - 1
    ok = pos >= 0
    ix = np.where(ok, pos, 0)
    lag = np.asarray((d - t.index[ix]).days, float)
    return np.where(ok & (lag <= TS_ASOF) & np.isfinite(lo[ix]), g[ix], 1.0)



def ip_mult(ip: Optional[pd.Series], date: np.ndarray, mult: Optional[float] = None) -> np.ndarray:
    """산업 생산 월 시계열(INDPRO, 지수) · 점의 기준일 → [점] h = mult(기본 IP_MULT_IND) — 기준일에 아는 가장 최근 달의 IP_YOY 개월 로그 변화 < 0 이면, 아니면 1 (54판).
    m 월 값은 m + IP_LAG 월 1일부터 안다. 알게 된 날이 기준일 이전 IP_ASOF 일 안이 아니거나 IP_YOY 개월 전 값을 모르면 1."""
    n = len(date)
    if ip is None or n == 0:
        return np.ones(n)
    v = pd.to_numeric(ip, errors="coerce").dropna()
    v = v[v > 0]
    if v.empty:
        return np.ones(n)
    v = v.groupby(pd.DatetimeIndex(v.index).to_period("M")).last().sort_index()
    prev = v.reindex(v.index - IP_YOY).to_numpy(float)
    yoy = np.log(v.to_numpy(float)) - np.log(prev)
    h = np.where(np.isfinite(yoy) & (yoy < 0), IP_MULT_IND if mult is None else float(mult), 1.0)
    known = (v.index + IP_LAG).to_timestamp(how="start")
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    pos = known.searchsorted(d, side="right") - 1
    ok = pos >= 0
    ix = np.where(ok, pos, 0)
    lag = np.asarray((d - known[ix]).days, float)
    return np.where(ok & (lag <= IP_ASOF), h[ix], 1.0)



def sahm_mult(sahm: Optional[pd.Series], date: np.ndarray, mult: Optional[float] = None) -> np.ndarray:
    """실시간 삼 법칙 월 시계열(SAHMREALTIME, %p) · 점의 기준일 → [점] s = mult(기본 SAHM_MULT_IND) — 기준일에 아는 가장 최근 달 m 의 값 ≥ SAHM_THR 이고 m − SAHM_RISE 월 값보다 크면, 아니면 1 (55판).
    m 월 값은 m + SAHM_LAG 월 1일부터 안다. 알게 된 날이 기준일 이전 SAHM_ASOF 일 안이 아니거나 m − SAHM_RISE 월 값을 모르면 1."""
    n = len(date)
    if sahm is None or n == 0:
        return np.ones(n)
    v = pd.to_numeric(sahm, errors="coerce").dropna()
    if v.empty:
        return np.ones(n)
    v = v.groupby(pd.DatetimeIndex(v.index).to_period("M")).last().sort_index()
    x, prev = v.to_numpy(float), v.reindex(v.index - SAHM_RISE).to_numpy(float)
    on = np.isfinite(prev) & (x >= SAHM_THR) & (x > prev)
    g = np.where(on, SAHM_MULT_IND if mult is None else float(mult), 1.0)
    known = (v.index + SAHM_LAG).to_timestamp(how="start")
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    pos = known.searchsorted(d, side="right") - 1
    ok = pos >= 0
    ix = np.where(ok, pos, 0)
    lag = np.asarray((d - known[ix]).days, float)
    return np.where(ok & (lag <= SAHM_ASOF), g[ix], 1.0)


def beta_inputs(ind: pd.DataFrame, mlp: pd.Series, names: list, asset: np.ndarray, date: np.ndarray) -> np.ndarray:
    """57판: 자산 일 단순 수익 표(열 = 이름)·시장 로그 가격 → 점마다 β = cov252(a, m)/var252(m)(share_inputs 와 같은 창·같은 짝지음). 기준일 종가까지. 모르면 nan."""
    n = len(date)
    b_out = np.full(n, np.nan)
    if ind is None or mlp is None or n == 0:
        return b_out
    rm = mlp.astype(float).diff()
    ra = np.log1p(ind.astype(float)).reindex(rm.index)
    d = pd.DatetimeIndex(pd.to_datetime(np.asarray(date)))
    for k, nm in enumerate(names):
        sel = np.asarray(asset) == k
        if not sel.any() or nm not in ra.columns:
            continue
        ok = ra[nm].notna() & rm.notna()
        a_, m_ = ra[nm].where(ok), rm.where(ok)
        b = a_.rolling(BETA_WIN, min_periods=BETA_MIN).cov(m_) / m_.rolling(BETA_WIN, min_periods=BETA_MIN).var()
        b_out[sel] = b.reindex(d[sel]).to_numpy(dtype=float)
    return np.where(np.isfinite(b_out), b_out, np.nan)


def beta_mult(h: np.ndarray, beta: np.ndarray, low: float = 1.0, cut: float = IP_BETA_CUT) -> np.ndarray:
    """57판: 실물 배율 h [점] · β [점] → h 가 켜진 점(h ≠ 1)에서 β ≥ cut 이면 h, β < cut 이면 low, β 를 모르면 1. 꺼진 점은 1."""
    h, b = np.asarray(h, float), np.asarray(beta, float)
    on = h != 1.0
    return np.where(on & np.isfinite(b), np.where(b >= cut, h, float(low)), 1.0)


def confirm_mult(h: np.ndarray, c: np.ndarray, cut: float = IP_CONFIRM_CS) -> np.ndarray:
    """58판: 실물 배율 h [점] · 신용 스프레드 비율 c̃ [점](금리차 g 를 곱하기 전) → c̃ ≥ cut 인 점만 h, 아니면 1. c̃ 를 모르면 1(신용이 확인하지 않음)."""
    h, c = np.asarray(h, float), np.asarray(c, float)
    return np.where(np.isfinite(c) & (c >= cut), h, 1.0)


def trend_down(mlp: Optional[pd.Series], date: np.ndarray, win: int = TREND_WIN, min_n: int = TREND_MIN, asof: int = TREND_ASOF) -> np.ndarray:
    """59판: 점마다 기준일(같은 날 포함) 이전 가장 최근 SPY 로그 종가가 그날까지 직전 win 거래일 로그 종가 평균보다 낮으면 1, 아니면 0.
    그 값이 asof 일보다 묵었거나 평균에 쓸 값이 min_n 개보다 적거나 SPY 를 모르면 nan(추세를 모름)."""
    date = np.asarray(date).astype("datetime64[ns]")
    out = np.full(len(date), np.nan)
    if mlp is None:
        return out
    s = pd.to_numeric(pd.Series(mlp), errors="coerce").dropna().sort_index()
    if s.empty:
        return out
    x = s.to_numpy(float)
    avg = pd.Series(x).rolling(win, min_periods=min_n).mean().to_numpy()
    idx = s.index.to_numpy().astype("datetime64[ns]")
    j = np.searchsorted(idx, date, side="right") - 1
    ok = j >= 0
    jj = np.where(ok, j, 0)
    ok &= (date - idx[jj]) <= np.timedelta64(asof, "D")
    ok &= np.isfinite(avg[jj])
    out[ok] = (x[jj][ok] < avg[jj][ok]).astype(float)
    return out


def trend_confirm(h: np.ndarray, td: np.ndarray) -> np.ndarray:
    """59판: 실물 배율 h [점] · 시장 추세 td [점](trend_down) → td = 1(추세가 꺾임)인 점만 h, 아니면 1. 추세를 모르면 1."""
    h, td = np.asarray(h, float), np.asarray(td, float)
    return np.where(td == 1.0, h, 1.0)


def own_trend(ret: Optional[pd.DataFrame], names: list, asset: np.ndarray, date: np.ndarray, win: int = OWN_WIN, min_n: int = OWN_MIN, asof: int = OWN_ASOF) -> np.ndarray:
    """61판: 자산 일 단순 수익 표(열 = 이름) → 점마다 그 자산의 로그 가격(있는 날의 log(1 + r) 누적합)이 trend_down 과 같은 규칙으로 꺾였으면 1, 아니면 0, 모르면 nan.
    기준일 종가까지. 자산마다 수익이 있는 날만 센다(빈 날은 건너뜀)."""
    n = len(date)
    out = np.full(n, np.nan)
    if ret is None or n == 0:
        return out
    d = np.asarray(date)
    for k, nm in enumerate(names):
        sel = np.asarray(asset) == k
        if not sel.any() or nm not in ret.columns:
            continue
        r = pd.to_numeric(ret[nm], errors="coerce").astype(float).dropna()
        if r.empty:
            continue
        out[sel] = trend_down(np.log1p(r).cumsum(), d[sel], win, min_n, asof)
    return out


def own_mult(ot: np.ndarray, tau: float = OWN_MULT_STK) -> np.ndarray:
    """61판: 자기 추세 ot [점](own_trend) → ot = 1 이면 τ, ot = 0 이면 1/τ, 모르면 1."""
    ot = np.asarray(ot, float)
    return np.where(ot == 1.0, float(tau), np.where(ot == 0.0, 1.0 / float(tau), 1.0))


def calm_mult(td: np.ndarray, mult: float = MKT_CALM_STK) -> np.ndarray:
    """63판: 시장 추세 td [점](trend_down) → td = 0(SPY 가 200일 평균 이상)인 점은 mult, 꺾였거나 모르면 1."""
    td = np.asarray(td, float)
    return np.where(td == 0.0, float(mult), 1.0)


def ip_cs(cs: np.ndarray, h: np.ndarray) -> np.ndarray:
    """54판: c̃·g 에 실물 배율 h(55판 업종은 실업 배율 s)를 곱한다. h = 1 인 점은 그대로(모르면 모름 — 53판과 같다), h ≠ 1 이면 c̃ 를 모르는 점도 1 · h(57판 h < 1 포함)."""
    c, h = np.asarray(cs, float), np.asarray(h, float)
    return np.where(h == 1.0, c, np.where(np.isfinite(c), c, 1.0) * h)


def credit_kappa(kappa: np.ndarray, cs: np.ndarray, pw: float = CS_POW) -> np.ndarray:
    """κ [점, 기간] · c̃ [점] → clip(κ · c̃ ** pw, K_LO, K_HI). c̃ 를 모르면 κ 그대로(40판)."""
    c = np.asarray(cs, float)
    f = np.where(np.isfinite(c), c, 1.0) ** pw
    return np.clip(np.asarray(kappa, float) * f[:, None], K_LO, K_HI)


def fill_kappa(kt: np.ndarray) -> np.ndarray:
    """κ [점, 기간] → 모르는 곳은 1(국면 배율 없음, 35판). 그 점의 σ_78 는 바탕 그대로가 된다."""
    kt = np.asarray(kt, float)
    return np.where(np.isfinite(kt), kt, 1.0)


def drift_median(q: np.ndarray, dates: np.ndarray) -> np.ndarray:
    """[점, 기간, 분위수 5] · 점의 기준일 → [점, 기간] 같은 기준일 6판 중앙값(q0.5)들의 중앙값(36판, 기간마다).
    그날 μ 를 아는 점이 REL_MIN 개 미만이거나 자기 μ 를 모르면 자기 μ."""
    mu = np.asarray(q, float)[..., 2]
    out = mu.copy()
    idx = pd.Index(np.asarray(dates))
    for hi in range(mu.shape[1]):
        g = pd.Series(mu[:, hi]).groupby(idx)
        med, cnt = g.transform("median").to_numpy(float), g.transform("count").to_numpy(float)
        out[:, hi] = np.where(np.isfinite(mu[:, hi]) & np.isfinite(med) & (cnt >= REL_MIN), med, mu[:, hi])
    return out


def drift_spread(q: np.ndarray, dates: np.ndarray, lam: float = DRIFT_LAM) -> np.ndarray:
    """[점, 기간, 분위수 5] · 점의 기준일 → [점, 기간] m + lam·(자기 μ − m), m = drift_median(37판). lam = 0 이면 36판, 1 이면 자기 μ(35판).
    m 을 못 내는 점(그날 아는 점 REL_MIN 개 미만)은 m = 자기 μ 라 자기 μ."""
    mu = np.asarray(q, float)[..., 2]
    m = drift_median(q, dates)
    return m + lam * (mu - m)


def regime_sigma(s6: np.ndarray, w: np.ndarray, kt: np.ndarray) -> np.ndarray:
    """[점, 기간] σ_78 = σ_바탕 · √(w·k̃² + 1 − w) (바탕 = 63일 6판 대칭 폭 × √(h/63), 종목 층은 63일 아래쪽 반폭 × √(h/63)). 하나라도 모르면 nan."""
    w = np.asarray(w, float)[:, None]
    s = np.asarray(s6, float) * np.sqrt(w * np.asarray(kt, float) ** 2 + 1.0 - w)
    return np.where(np.isfinite(s) & (s > 0), s, np.nan)


def tail_scales() -> tuple:
    """기간마다 혼합 배율 (c_저 [기간], c_고 [기간]). 초과 첨도 K_h = TAIL_K21·√(21/h)(33판, 30~32판은 21/h), d = √(K_h·(1 − π)/(3π)),
    c_고² = 1 + d(무게 π), c_저² = 1 − d·π/(1 − π)(무게 1 − π) — 평균 분산 1, 초과 첨도 3·분산(c²) = K_h."""
    k = TAIL_K21 * np.sqrt(21.0 / _HD)
    d = np.sqrt(k * (1.0 - TAIL_PI) / (3.0 * TAIL_PI))
    return np.sqrt(1.0 - d * TAIL_PI / (1.0 - TAIL_PI)), np.sqrt(1.0 + d)


def match_scale() -> np.ndarray:
    """기간마다 a_h [기간]: (1 − π)·Φ(z0.9/(a·c_저)) + π·Φ(z0.9/(a·c_고)) = 0.9 (혼합의 0.9 분위수 = z0.9, 대칭이라 0.1 분위수도). 이분법, 구간 [0.5, 2]."""
    lo, hi = tail_scales()
    a0, a1 = np.full(H, 0.5), np.full(H, 2.0)
    for _ in range(MATCH_ITERS):
        m = 0.5 * (a0 + a1)
        v = (1.0 - TAIL_PI) * L10._ncdf(L10.Z90 / (m * lo)) + TAIL_PI * L10._ncdf(L10.Z90 / (m * hi))
        big = v > 0.9                                                                  # 0.9 분위수가 z0.9 보다 안쪽 → 더 넓힌다
        a0, a1 = np.where(big, m, a0), np.where(big, a1, m)
    return 0.5 * (a0 + a1)


def matched_scales() -> tuple:
    """(a_h·c_저, a_h·c_고) [기간] — 분위수 폭을 맞춘 두 갈래 배율."""
    lo, hi = tail_scales()
    a = match_scale()
    return a * lo, a * hi


def mix_dd(mu: np.ndarray, sig: np.ndarray) -> np.ndarray:
    """[..., 기간] 중앙값 μ·폭 σ → (1 − π)·factor_dd(μ, σ·a·c_저) + π·factor_dd(μ, σ·a·c_고). 폭을 모르면 nan."""
    lo, hi = matched_scales()
    sig = np.asarray(sig, float)
    return (1.0 - TAIL_PI) * factor_dd(mu, sig * lo) + TAIL_PI * factor_dd(mu, sig * hi)


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), POOL_EPS, 1.0 - POOL_EPS)
    return np.log(p) - np.log1p(-p)


def pool_dd(p6: np.ndarray, preg: np.ndarray, use: np.ndarray, wreg: float = W_REG) -> np.ndarray:
    """[..., 기간] → use 인 곳은 σ((1 − wreg)·logit 6판 + wreg·logit 이론값)(44판, wreg = 0.5 이면 41판), 아닌 곳은 MIX·6판 + (1 − MIX)·이론값(10판). 한쪽만 알면 그쪽, 둘 다 모르면 nan.
    그 뒤 기간 축으로 누적 최댓값(모르는 기간은 건너뛴다). use 가 모두 거짓이면 10판 v10_dd 와 같다."""
    p6, preg = np.asarray(p6, float), np.asarray(preg, float)
    both = np.isfinite(p6) & np.isfinite(preg)
    with np.errstate(invalid="ignore", over="ignore"):
        lg = 1.0 / (1.0 + np.exp(-((1.0 - wreg) * _logit(p6) + wreg * _logit(preg))))
    lin = L10.MIX * p6 + (1.0 - L10.MIX) * preg
    mix = np.where(both, np.where(np.asarray(use, bool), lg, lin), np.where(np.isfinite(p6), p6, preg))
    run = np.fmax.accumulate(np.where(np.isfinite(mix), mix, -np.inf), axis=-1)
    return np.where(np.isfinite(mix), run, np.nan)


def recal_offset(p: np.ndarray, y: np.ndarray, date: np.ndarray, end: np.ndarray, years: int = RECAL_YEARS, min_n: int = RECAL_MIN, clip: float = RECAL_CLIP) -> np.ndarray:
    """[n] 한 기간(66판): 점마다 절편 d = clip(logit ȳ − logit p̄, ±clip). ȳ·p̄ = 결과 확정일 end < 그 기준일 이고 기준일 ≥ 그 기준일 − years 년인 점(예측·결과를 아는 점)들의 평균.
    창 안 점이 min_n 개 미만이면 0. years 년이 가장 긴 기간보다 길어 '기준일 < 기준일 − years' 인 점은 모두 확정돼 있다 → 두 누적합의 차로 정확히 낸다."""
    p, y = np.asarray(p, float), np.asarray(y, float)
    date = np.asarray(date, "datetime64[D]")
    end = np.asarray(end, "datetime64[D]")
    ok = np.isfinite(p) & np.isfinite(y) & ~np.isnat(end)
    out = np.zeros(len(p))
    if not ok.any():
        return out
    pe, ye, ee, de = p[ok], y[ok], end[ok], date[ok]
    oe, od = np.argsort(ee, kind="stable"), np.argsort(de, kind="stable")
    cp_e, cy_e = np.concatenate([[0.0], np.cumsum(pe[oe])]), np.concatenate([[0.0], np.cumsum(ye[oe])])
    cp_d, cy_d = np.concatenate([[0.0], np.cumsum(pe[od])]), np.concatenate([[0.0], np.cumsum(ye[od])])
    ie = np.searchsorted(ee[oe], date, side="left")                                     # 결과 확정일 < 기준일
    lo = date - np.timedelta64(int(round(365.25 * years)), "D")
    idl = np.searchsorted(de[od], lo, side="left")                                      # 기준일 < 기준일 − years 년(모두 확정됨)
    n = ie - idl
    with np.errstate(invalid="ignore", divide="ignore"):
        pb = (cp_e[ie] - cp_d[idl]) / n
        yb = (cy_e[ie] - cy_d[idl]) / n
        d = _logit(yb) - _logit(pb)
    return np.where((n >= min_n) & np.isfinite(d), np.clip(d, -clip, clip), 0.0)


def recal_dd(fp: np.ndarray, truth: np.ndarray, date: np.ndarray, end: np.ndarray, shrink: float = RECAL_SHRINK, **kw) -> tuple:
    """[n, 기간] 낙폭 확률 → (σ(logit p + shrink·d), d)(66판, 기간마다 recal_offset, 그 뒤 기간 축 누적 최댓값; 모르는 값은 그대로 nan, 절편 0 인 곳은 p 그대로)."""
    fp = np.asarray(fp, float)
    d = np.stack([recal_offset(fp[:, k], truth[:, k], date, end[:, k], **kw) for k in range(fp.shape[1])], axis=1)
    with np.errstate(invalid="ignore", over="ignore"):
        q = np.where(d == 0.0, fp, 1.0 / (1.0 + np.exp(-(_logit(fp) + shrink * d))))   # 절편 0 이면 그대로(자르기 없이)
    q = np.where(np.isfinite(fp), q, np.nan)
    run = np.fmax.accumulate(np.where(np.isfinite(q), q, -np.inf), axis=-1)
    return np.where(np.isfinite(q), run, np.nan), d


def recal_live(p: np.ndarray, d: np.ndarray, shrink: float = RECAL_SHRINK) -> np.ndarray:
    """실시간(66판): 기간마다 낙폭 확률 p 에 연구 마지막 기준일의 절편 d(model.json recal.offset)를 반만 더하고 기간 누적 최댓값."""
    p = np.asarray(p, float)
    with np.errstate(invalid="ignore", over="ignore"):
        d = np.nan_to_num(np.asarray(d, float))
        q = np.where(d == 0.0, p, 1.0 / (1.0 + np.exp(-(_logit(p) + shrink * d))))
    q = np.where(np.isfinite(p), q, np.nan)
    run = np.fmax.accumulate(np.where(np.isfinite(q), q, -np.inf), axis=-1)
    return np.where(np.isfinite(q), run, np.nan)



def trailing_sums(vals: np.ndarray, date: np.ndarray, end: np.ndarray, ok: np.ndarray, years: int = WREG_YEARS) -> tuple:
    """(67판) vals [n, m] → (창 합 [n, m], 창 점 수 [n]). 점 i 의 창 = ok 이고 결과 확정일 end < date_i 이고 기준일 ≥ date_i − years 년인 점.
    years 년이 가장 긴 기간보다 길어 '기준일 < date_i − years 년' 인 점은 모두 확정돼 있다 → 66판 recal_offset 과 같은 두 누적합의 차."""
    vals = np.asarray(vals, float)
    date = np.asarray(date, "datetime64[D]")
    end = np.asarray(end, "datetime64[D]")
    ok = np.asarray(ok, bool) & ~np.isnat(end)
    n, m = vals.shape
    if not ok.any():
        return np.zeros((n, m)), np.zeros(n, int)
    ve, ee, de = vals[ok], end[ok], date[ok]
    oe, od = np.argsort(ee, kind="stable"), np.argsort(de, kind="stable")
    ce = np.vstack([np.zeros(m), np.cumsum(ve[oe], axis=0)])
    cd = np.vstack([np.zeros(m), np.cumsum(ve[od], axis=0)])
    ie = np.searchsorted(ee[oe], date, side="left")                                     # 결과 확정일 < 기준일
    idl = np.searchsorted(de[od], date - np.timedelta64(int(round(365.25 * years)), "D"), side="left")
    return ce[ie] - cd[idl], ie - idl


def wreg_online(p6: np.ndarray, preg: np.ndarray, y: np.ndarray, use: np.ndarray, date: np.ndarray, end: np.ndarray, w_fixed: float,
                min_n: int = WREG_MIN, grid=WREG_GRID, years: int = WREG_YEARS) -> np.ndarray:
    """[n] 한 기간(67판): 점마다 고른 로짓 무게. 창(trailing_sums, 국면 입력을 알고 6판·REG·결과를 아는 점)에서 격자 무게마다 σ((1 − w)·logit p6 + w·logit preg) 의 브라이어 합이
    가장 작은 무게(같으면 작은 쪽). 창 점이 min_n 개 미만이면 w_fixed."""
    p6, preg, y = (np.asarray(a, float) for a in (p6, preg, y))
    ok = np.asarray(use, bool) & np.isfinite(p6) & np.isfinite(preg) & np.isfinite(y)
    a, b, yz = _logit(np.where(ok, p6, 0.5)), _logit(np.where(ok, preg, 0.5)), np.where(ok, y, 0.0)
    br = np.stack([(1.0 / (1.0 + np.exp(-((1.0 - w) * a + w * b))) - yz) ** 2 for w in grid], axis=1)
    s, cnt = trailing_sums(br, date, end, ok, years)
    return np.where(cnt >= min_n, np.asarray(grid, float)[np.argmin(s, axis=1)], w_fixed)


def wreg_pick(p6: np.ndarray, preg: np.ndarray, y: np.ndarray, use: np.ndarray, date: np.ndarray, end: np.ndarray, w_fixed: float, min_n: int = WREG_MIN) -> np.ndarray:
    """[n, 기간](67판): 기간마다 wreg_online."""
    return np.stack([wreg_online(p6[:, k], preg[:, k], y[:, k], use[:, k], date, end[:, k], w_fixed, min_n) for k in range(np.shape(p6)[1])], axis=1)



def q_ratio(w: np.ndarray, kap: np.ndarray) -> np.ndarray:
    """(68판) w [n], κ [n, 기간] → r = √(w·κ² + 1 − w) = regime_sigma 의 폭 배율(σ_78 / σ_바탕). 모르거나 0 이하이면 1."""
    w = np.asarray(w, float)[:, None]
    with np.errstate(invalid="ignore"):
        r = np.sqrt(w * np.asarray(kap, float) ** 2 + 1.0 - w)
    return np.where(np.isfinite(r) & (r > 0), r, 1.0)


def regime_quantiles(q: np.ndarray, scale: np.ndarray) -> np.ndarray:
    """(68판) 분위수 q [..., 기간, 분위수 5](τ = 0.1·0.25·0.5·0.75·0.9), scale [..., 기간] → 중앙값(τ 0.5) 둘레로 폭만 scale 배: q0.5 + scale·(q − q0.5).
    scale 이 1 이거나 모르면(또는 0 이하) q 그대로. scale > 0 이라 분위수 순서는 바뀌지 않는다."""
    q = np.asarray(q, float)
    s = np.asarray(scale, float)[..., None]
    med = q[..., 2:3]
    with np.errstate(invalid="ignore"):
        out = med + s * (q - med)
    return np.where(np.isfinite(s) & (s > 0) & (s != 1.0), out, q)


def regime_quantiles_asym(q: np.ndarray, s_hi: np.ndarray, s_lo: np.ndarray) -> np.ndarray:
    """(75판) 분위수 q [..., 기간, 분위수 5] → 중앙값 둘레로 아래쪽(τ 0.1·0.25)은 s_lo 배, 위쪽(τ 0.75·0.9)은 s_hi 배. 배율을 모르거나 0 이하이면 그쪽은 그대로.
    s > 0 이라 분위수 순서는 바뀌지 않는다."""
    q = np.asarray(q, float)
    med = q[..., 2:3]
    out = q.copy()
    for s, cols in ((np.asarray(s_lo, float)[..., None], slice(0, 2)), (np.asarray(s_hi, float)[..., None], slice(3, 5))):
        ok = np.isfinite(s) & (s > 0)
        with np.errstate(invalid="ignore"):
            out[..., cols] = np.where(ok, med + s * (q[..., cols] - med), q[..., cols])
    return out


# ---------------------------------------------------------------- 3) REG78 · V78
def extend78(out: dict, P: dict, ctx: Optional[dict] = None) -> dict:
    """10판 extend10(MODELS10) + REG78 + V78. ctx = {"w": [n], "kt": [n, 기간] (= κ), "down": bool | "rel", "mu": "spread"(37·38판, "lam" = 배율, 없으면 DRIFT_LAM) | "median"(36판) | "own", 없거나 "own" 이면 자기 μ, "kr": k̃, "ks": k̃*, "hv": 점마다 σ_hist(39판, 없으면 ρ_v = 1), "cs": 점마다 c̃(40판, 없으면 κ 그대로)} (업종·종목 층, down = 63일 바탕을 아래쪽 반폭으로 — 종목 층; kr·ks 는 보고용). 없으면 REG78 = BAR10, V78 = V10. 있으면 V78 낙폭 = pool_dd(6판, REG78, 국면 입력을 아는 점).
    out['sigma_r'] = 점마다 σ_78 [n, 기간] (모르면 nan), out['regime'] = {"w", "kt"}."""
    o = L10.extend10(out, P)
    fp6 = o["FP"][:, I_V6].astype(float)
    q6 = o["FQ"][:, I_V6].astype(float)
    pbar = L10.barrier_dd(q6)                                       # extend10 과 같은 계산(float32 로 저장하기 전 값)
    n = len(P["date"])
    rel = None if ctx is None or ctx.get("down") != "rel" else rel_skew(q6, P["date"])
    hv = None if ctx is None or ctx.get("hv") is None else vol_rel(q6, ctx["hv"], P["date"])   # 39판: 자산 국면 배율 ρ_v(40판은 넣지 않음)
    kap = None if ctx is None else fill_kappa(ctx["kt"]) if ctx.get("cs") is None else credit_kappa(fill_kappa(ctx["kt"]), ctx["cs"], ctx.get("cs_pow", CS_POW))   # 42판: κ · c̃^지수(층마다)
    sr = np.full((n, H), np.nan) if ctx is None else regime_sigma(anchor34(q6, ctx.get("down"), rel) * (1.0 if hv is None else hv[:, None]), ctx["w"], kap)   # 35판: κ 를 모르면 1
    mode = None if ctx is None else ctx.get("mu")
    mu = drift_spread(q6, P["date"], ctx.get("lam", DRIFT_LAM)) if mode == "spread" else drift_median(q6, P["date"]) if mode == "median" else q6[:, :, 2]   # 38판: m + λ·(자기 μ − m), λ = ctx["lam"]
    pr = mix_dd(mu, sr)
    known = np.isfinite(fp6[:, :, I_DD])
    preg = np.where(known, np.where(np.isfinite(pr), pr, pbar), np.nan)
    fpr, fp78 = fp6.copy(), fp6.copy()
    fpr[:, :, I_DD] = preg
    fp78[:, :, I_DD] = pool_dd(fp6[:, :, I_DD], preg, np.isfinite(sr), W_REG if ctx is None else ctx.get("wreg", W_REG))   # 국면 입력이 있는 점만 로짓 평균(44판: 층마다 무게)
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])
    wr = None
    if ctx is not None and ctx.get("wreg_online"):                             # 67판: 층·기간별 온라인 로짓 무게(결과가 확정된 직전 WREG_YEARS 년의 브라이어가 가장 작은 격자 무게)
        wr = wreg_pick(fp6[:, :, I_DD], preg, truth[:, :, I_DD], np.isfinite(sr), P["date"], P["END"], float(ctx.get("wreg", W_REG)), int(ctx.get("wreg_min", WREG_MIN)))   # wreg_min 은 스모크만
        fp78[:, :, I_DD] = pool_dd(fp6[:, :, I_DD], preg, np.isfinite(sr), wr)
    rc = None
    if ctx is not None and ctx.get("recal"):                                    # 66판: 온라인 눈금 맞춤(결과가 확정된 과거 점의 직전 RECAL_YEARS 년, 절편의 반)
        fp78[:, :, I_DD], rc = recal_dd(fp78[:, :, I_DD], truth[:, :, I_DD], P["date"], P["END"], min_n=int(ctx.get("recal_min", RECAL_MIN)))   # recal_min 은 스모크만
    fq78, lq78, qs = o["FQ"][:, I_V6], o["LQ"][:, I_V6], None
    if ctx is not None and ctx.get("q_regime"):                                 # 68판: 분위수 폭에 국면 배율 s = r ** QW_POW(국면 입력을 아는 점만, 중앙값 둘레)
        qs = np.where(known & np.isfinite(sr), q_ratio(ctx["w"], kap) ** float(ctx.get("q_pow", QW_POW)), 1.0)
        if ctx.get("q_pow_up") is not None:                                     # 71판: 넓히는 쪽(r > 1)만 다른 지수(종목 1.0)
            rr = q_ratio(ctx["w"], kap)
            qs = np.where(known & np.isfinite(sr) & (rr > 1.0), rr ** float(ctx["q_pow_up"]), qs)
        if ctx.get("q_cap") is not None:                                        # 70판: s 상한(업종 1 — 좁히기만)
            qs = np.minimum(qs, float(ctx["q_cap"]))
        if ctx.get("q_lo_frac") is not None or ctx.get("q_hi_frac") is not None:   # 75판 아래쪽 · 76판 위쪽 지수 비율(없으면 1 = 대칭)
            lo = 1.0 if ctx.get("q_lo_frac") is None else float(ctx["q_lo_frac"])
            hi = 1.0 if ctx.get("q_hi_frac") is None else float(ctx["q_hi_frac"])
            fq78 = regime_quantiles_asym(q6, qs ** hi, qs ** lo).astype(np.float32)
        else:
            fq78 = regime_quantiles(q6, qs).astype(np.float32)
        lq78 = np.stack([V.pinball(P["RET"][:, hi], fq78[:, hi].astype(float)) for hi in range(H)], axis=1)
    o["FQ"] = np.concatenate([o["FQ"], o["FQ"][:, I_V6:I_V6 + 1], fq78[:, None]], axis=1)
    o["LQ"] = np.concatenate([o["LQ"], o["LQ"][:, I_V6:I_V6 + 1], lq78[:, None]], axis=1)
    o["FP"] = np.concatenate([o["FP"], fpr[:, None].astype(np.float32), fp78[:, None].astype(np.float32)], axis=1)
    o["LB"] = np.concatenate([o["LB"], ((fpr - truth) ** 2)[:, None], ((fp78 - truth) ** 2)[:, None]], axis=1)
    o["sigma_r"] = np.where(known, sr, np.nan)
    o["recal"] = rc                                                            # 66판: 점마다 절편 [n, 기간](맞추지 않았으면 None)
    o["wreg"] = wr                                                             # 67판: 점마다 고른 무게 [n, 기간](고르지 않았으면 None)
    o["qscale"] = qs                                                           # 68판: 점마다 분위수 폭 배율 [n, 기간](쓰지 않았으면 None)
    nan = np.full((n, H), np.nan)
    o["regime"] = None if ctx is None else {"w": np.asarray(ctx["w"], float), "kt": np.asarray(ctx["kt"], float), "down": ctx.get("down") is True, "mu": np.asarray(mu, float), "rel": None if rel is None else np.asarray(rel, float), "hv": None if hv is None else np.asarray(hv, float), "cs": np.asarray(ctx.get("cs", np.full(n, np.nan)), float), "wreg": float(ctx.get("wreg", W_REG)),
                                            "kr": np.asarray(ctx.get("kr", nan), float), "ks": np.asarray(ctx.get("ks", nan), float)}
    return o


# ---------------------------------------------------------------- 4) 보고
def _r(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 4)


def _corr(a: np.ndarray, b: np.ndarray):
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3 or np.std(a[ok]) == 0 or np.std(b[ok]) == 0:
        return None
    return _r(np.corrcoef(a[ok], b[ok])[0, 1])


def regime_stats78(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """기간마다(판정 기간, 낙폭 결과를 아는 점): σ_78 을 낸 점의 비율, w·k̃ 평균, k̃ 가 1.2 이상·0.8 이하인 점의 비율,
    σ_78·6판 σ·실현 로그 수익 크기(√평균 제곱) 평균, 아래쪽 반폭 / 대칭 폭 평균(down_ratio, 23·24판 바탕)·27판 바탕 / 6판 대칭 폭 평균(base_ratio), k̃*를 아는 비율·k̃·k̃* 평균(k̃* ≥ 1.2·≤ 0.8 비율)·k̃ 와 k̃* 의 상관 — 전체·시대별. kt 는 κ."""
    res = {}
    if out.get("regime") is None:
        return res
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    s6 = sigma_of(out["FQ"][:, I_V6].astype(float))
    sd = sigma_down(out["FQ"][:, I_V6].astype(float))
    sk = sigma_anchor63(out["FQ"][:, I_V6].astype(float), bool(out["regime"]["down"]))
    w, kt, kr, ks = out["regime"]["w"], out["regime"]["kt"], out["regime"]["kr"], out["regime"]["ks"]
    mu6 = out["FQ"][:, I_V6, :, 2].astype(float)
    hvv = out["regime"].get("hv")
    csv = np.asarray(out["regime"].get("cs", np.full(len(w), np.nan)), float)   # 40판: c̃(cs_share = 아는 비율, cs = 평균, cs_hi·cs_lo = ≥ 1.2·≤ 0.8 비율)
    hvv = np.ones(len(w)) if hvv is None else hvv                            # 39판: ρ_v(hv = 평균, hv_hi·hv_lo = ≥ 1.1·≤ 0.9 비율)
    mu = out["regime"]["mu"]                                                 # 36판: 이론값이 쓴 표류(mu_gap = |μ − 자기 μ| 평균, mu_moved = 바뀐 점의 비율)
    for hi, h in enumerate(HORIZONS):
        base = (np.isfinite(out["FP"][:, I_V78, hi, I_DD]) & np.isfinite(P["MN"][:, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
                & (P["date"] >= first) & (P["date"] <= last))
        if not base.any():
            continue

        def st(sel):
            f = sel & np.isfinite(out["sigma_r"][:, hi])
            fk = f & np.isfinite(kt[:, hi])                                  # 35판: κ 를 아는 점(통계는 여기서만)
            if not f.any():
                return {"n": int(sel.sum()), "regime_share": 0.0}
            return {"n": int(sel.sum()), "regime_share": _r(f.sum() / max(sel.sum(), 1)), "w": _r(np.mean(w[f])), "kt_share": _r(fk.sum() / max(sel.sum(), 1)),
                    "kt": _r(np.mean(kt[fk, hi])) if fk.any() else None,
                    "kt_hi": _r(np.mean(kt[fk, hi] >= 1.2)) if fk.any() else None, "kt_lo": _r(np.mean(kt[fk, hi] <= 0.8)) if fk.any() else None,
                    "sigma_r": _r(np.mean(out["sigma_r"][f, hi])), "sigma_v6": _r(np.nanmean(s6[f, hi])),
                    "realized": _r(np.sqrt(np.nanmean(P["RET"][f, hi] ** 2))), "down_ratio": _r(np.nanmean(sd[f, hi] / s6[f, hi])), "base_ratio": _r(np.nanmean(sk[f, hi] / s6[f, hi])),
                    "ks_share": _r(np.mean(np.isfinite(ks[f, hi]))), "kr": _r(np.nanmean(kr[f, hi])), "ks": _r(np.nanmean(ks[f, hi])),
                    "ks_hi": _r(np.mean(ks[f, hi] >= 1.2)), "ks_lo": _r(np.mean(ks[f, hi] <= 0.8)), "corr_kr_ks": _corr(kr[f, hi], ks[f, hi]),
                    "mu_gap": _r(np.nanmean(np.abs(mu[f, hi] - mu6[f, hi]))), "mu_moved": _r(np.mean(mu[f, hi] != mu6[f, hi])),
                    "hv": _r(np.mean(hvv[f])), "hv_hi": _r(np.mean(hvv[f] >= 1.1)), "hv_lo": _r(np.mean(hvv[f] <= 0.9)),
                    "cs_share": _r(np.mean(np.isfinite(csv[f]))), "cs": _r(np.nanmean(csv[f])) if np.isfinite(csv[f]).any() else None,
                    "cs_hi": _r(np.mean(csv[f][np.isfinite(csv[f])] >= 1.2)) if np.isfinite(csv[f]).any() else None,
                    "cs_lo": _r(np.mean(csv[f][np.isfinite(csv[f])] <= 0.8)) if np.isfinite(csv[f]).any() else None}

        d = st(base)
        d["by_era"] = {nm: st(base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (base & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


def dd_stats78(P: dict, out: dict, eras: list, judged_end: str) -> dict:
    """낙폭 칸마다(판정 기간, 결과를 아는 점): 실제 빈도와 6판·BAR10·REG78·V10·V78 평균 확률(전체·시대별)."""
    res = {}
    truth = V.event_truth(P["RET"], P["MN"], P["EX"])[:, :, I_DD]
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    fp = out["FP"][:, :, :, I_DD].astype(float)
    cols = (("V6", I_V6), ("BAR10", I_BAR10), ("REG78", I_REG78), ("V10", I_V10), ("V78", I_V78))
    for hi, h in enumerate(HORIZONS):
        ok = (np.isfinite(truth[:, hi]) & np.isfinite(fp[:, I_V78, hi]) & (P["END"][:, hi] <= np.datetime64(judged_end))
              & (P["date"] >= first) & (P["date"] <= last))
        if not ok.any():
            continue

        def means(sel):
            return {"rate": _r(truth[sel, hi].mean()), **{nm: _r(fp[sel, i, hi].mean()) for nm, i in cols}, "n": int(sel.sum())}

        d = means(ok)
        d["by_era"] = {nm: means(ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))) for nm, lo, hi_ in eras
                       if (ok & (P["date"] >= np.datetime64(lo)) & (P["date"] <= np.datetime64(hi_))).any()}
        res[str(h)] = d
    return res


# ---------------------------------------------------------------- 5) 점수
COMPARES = (("vs_clim", I_V78, I_CLIM), ("vs_v1", I_V78, I_ENS1), ("vs_v10", I_V78, I_V10), ("vs_v6", I_V78, I_V6), ("vs_bar", I_V78, I_BAR10),
            ("vs_reg", I_V78, I_REG78), ("vs_v5", I_V78, I_V5), ("reg_vs_bar", I_REG78, I_BAR10), ("reg_vs_v1", I_REG78, I_ENS1),
            ("v10_vs_v1", I_V10, I_ENS1), ("v6_vs_v1", I_V6, I_ENS1), ("v5_vs_v1", I_V5, I_ENS1), ("v3_vs_v1", I_V3, I_ENS1),
            ("v1_vs_clim", I_ENS1, I_CLIM), ("v6_vs_clim", I_V6, I_CLIM))


def score_layer78(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float) -> dict:
    """칸(기간 × 종류)마다: V78 대 CLIM(표시 등급)·대 ENS1(판정)·대 V10·V6·BAR10·REG78·V5, REG78 대 BAR10·ENS1, V10·V6·V5·V3 대 ENS1, 모형별 기량."""
    cells = {}
    first, last = np.datetime64(eras[0][1]), np.datetime64(eras[-1][2])
    for hi, h in enumerate(HORIZONS):
        for k, kind in enumerate(KINDS):
            L = L2.cell_loss(out, hi, k)
            if not np.isfinite(L[:, I_V78]).any():
                continue
            c = {nm: L2.compare(P, L, m, b, hi, eras, judged_end, alpha_family) for nm, m, b in COMPARES}
            ok = np.isfinite(L).all(axis=1) & (P["END"][:, hi] <= np.datetime64(judged_end)) & (P["date"] >= first) & (P["date"] <= last)
            by = pd.DataFrame(L[ok]).groupby(P["date"][ok]).mean().mean() if ok.any() else None
            c["expert_skill"] = {} if by is None else {MODELS78[e]: V._skill(by[0], by[e]) for e in range(1, M78)}
            cells[f"{h}:{kind}"] = c
    return cells



def desk_cells78(P: dict, out: dict, eras: list, judged_end: str, alpha_family: float, cells: list) -> dict:
    """같은 점·다른 ctx(지금 판단판의 국면 입력)로 낸 extend78 결과 → 칸마다 {"vs_v10": 그 V78(= 판단판) 대 V10 비교} (52판: 같은 실행 안 판단판 비교). 칸을 낼 수 없으면 None."""
    res = {}
    for key in cells:
        h, kind = key.split(":")
        hi, k = HORIZONS.index(int(h)), KINDS.index(kind)
        L = L2.cell_loss(out, hi, k)
        res[key] = {"vs_v10": L2.compare(P, L, I_V78, I_V10, hi, eras, judged_end, alpha_family)} if np.isfinite(L[:, I_V78]).any() else None
    return res


# ---------------------------------------------------------------- 6) 실시간 예측
def reg_live(q6: np.ndarray, p6: np.ndarray, w: float, kt: np.ndarray, down=False, rel: float = 1.0, mu: Optional[np.ndarray] = None, hv: float = 1.0, cs: float = np.nan, pw: float = CS_POW, wreg: float = W_REG) -> tuple:
    """자산 하나의 6판 분위수 [기간, 분위수]·확률 [기간, 사건], 그날 w, 시장 k̃ [기간], down(종목 = True), mu(이론값 표류 [기간], 39판 업종은 그 점의 drift_spread(λ = IND_LAM) 값, 종목은 없음 = 자기 μ), hv(그 점의 ρ_v, 39판), cs(그날 c̃, 40판, 모르면 nan), pw(신용 배율 지수 — 44판 두 층 1), wreg(로짓 평균의 REG 무게 — 44판 업종 W_REG_IND·종목 W_REG_STK) → (REG78 낙폭 [기간], V78 확률 [기간, 사건]).
    입력을 모르면 10판과 같다."""
    q6 = np.asarray(q6, float)
    p78 = np.asarray(p6, float).copy()
    pbar = L10.barrier_dd(q6)
    sr = regime_sigma(anchor34(q6[None], down, np.array([rel], float)) * float(hv), np.array([w], float), credit_kappa(fill_kappa(np.asarray(kt, float)[None, :]), np.array([cs], float), pw))[0]
    pr = mix_dd(q6[:, 2] if mu is None else np.asarray(mu, float), sr)          # 36·37판: mu = 이론값 표류 [기간](없으면 자기 μ)
    pr = np.where(np.isfinite(pr), pr, pbar)
    pr = np.where(np.isfinite(p78[:, I_DD]), pr, np.nan)
    p78[:, I_DD] = pool_dd(p78[:, I_DD], pr, np.isfinite(sr), wreg)
    return pr, p78
