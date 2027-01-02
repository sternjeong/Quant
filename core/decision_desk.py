"""판단판 — 시장·내 포트폴리오·보유·관심 종목의 '앞으로 1·3·6·12개월' 수익 분포와 사건 확률을 한 장으로 만든다.

매수·매도를 정해 주지 않는다. 사용자가 스스로 판단할 때 볼 숫자(분포, 오를 확률, 15% 이상 빠질 확률, 시장을 이길 확률)와
그 숫자가 과거에 얼마나 맞았는지(근거 등급)를 낸다. 예측은 검증 연구가 만든 모형
(data/research_results/<MODEL_STUDY>/model.json + library_*.csv)을 그 모형의 lab_version 에 맞는 연구 공용 코드로 읽어 계산한다.
어느 모형을 읽을지는 MODEL_STUDY 한 곳에서 정한다(desk-engine-v77 — 2027-01-02. 사용자 지시(2026-12-28)로, 새 판이 미리 고정한
교체·권함 기준을 채우고 지금 판보다 나으면 연구 세션이 이 줄을 바꾸고 병합한다):
  desk-engine-lab/v1  → research/jobs/desk-engine-lab/lab.py (1판 앙상블 ENS)
  desk-engine-lab/v3  → research/jobs/desk-engine-lab-v3/lab.py (3판 V3, 같은 자리에서 1판 앙상블 ENS1 도 함께 계산·기록)
  desk-engine-lab/v10 → research/jobs/desk-engine-lab-v10/lab.py (10판 V10 = 6판 분위수·확률 + 낙폭 확률만 6판과 이론 낙폭 확률 반반,
                         같은 자리에서 ENS1 도 함께 계산·기록. 시장 층은 VIX 를 쓴다 — 못 받으면 '모름'으로 둔다)
  desk-engine-lab/v35 → research/jobs/desk-engine-lab-v35/lab.py (35판 V35 = 10판에서 업종·종목 낙폭 확률만 6판과 국면 이론값(REG35)의
                         로짓 평균. REG35 폭 = 63일 바탕 × √(h/63) × √(w·κ² + 1 − w), w = 252일 SPY 결정 계수, κ = 시장 k̃·k̃*
                         (SPY 의 지금과 직전 60개 기준일 시장 층 6판·V10 으로 계산, market_regime35). 시장 층은 V35 = V10.
                         업종 ρ_rel 은 같은 날 49 업종 단면이 없어 1 로 둔다(연구 효과 +0.00001))
  desk-engine-lab/v40 → research/jobs/desk-engine-lab-v40/lab.py (40판 V40 = 35판 + 국면 배율 κ 에 신용 스프레드 배율 c̃^0.5,
                         c̃ = clip(BAA10Y / 직전 252일 중앙값, 0.5, 2)(FRED, 10일 넘게 묵었거나 못 받으면 κ 그대로). 업종 표류는
                         같은 날 49 업종 단면이 없어 자기 μ(연구도 그날 아는 업종이 5개 미만이면 자기 μ))
  desk-engine-lab/v41 → research/jobs/desk-engine-lab-v41/lab.py (41판 V41 = 40판과 같고 신용 스프레드 배율의 지수만 0.5 → 1, κ_41 = clip(κ·c̃, 0.5, 2))
  desk-engine-lab/v44 → research/jobs/desk-engine-lab-v44/lab.py (44판 V44 = 41판과 같고 낙폭 로짓 평균의 무게만 층마다 이론값 쪽으로:
                         σ((1 − w_r)·logit 6판 + w_r·logit REG), w_r = 업종 0.65·종목 0.9(model.json dd_rule.reg_weight))
  desk-engine-lab/v48 → research/jobs/desk-engine-lab-v48/lab.py (48판 V48 = 44판과 같고 신용 스프레드 배율 c̃ 의 바탕 창만 층마다:
                         업종 직전 756일(최소 600일)·종목 직전 252일(최소 200일) 중앙값(model.json regime_rule.credit_window))
  desk-engine-lab/v53 → research/jobs/desk-engine-lab-v53/lab.py (53판 V53 = 48판과 같고 종목 층 c̃ 에만 장단기 금리차 배율 g 를 곱함:
                         g = 1.2 — T10Y3M 이 직전 252일 안에 0 아래였고 그날(10일 안 가장 최근 값) 0 이상이면(역전 뒤 다시 가팔라짐), 아니면 1,
                         10일 넘게 묵었거나 못 받으면 1; 업종 g = 1 (model.json regime_rule.term_rule — mult·steep))
  desk-engine-lab/v56 → research/jobs/desk-engine-lab-v56/lab.py (56판 V56 = 53판과 같고 종목 층 c̃·g 에 산업 생산 배율 h 를 곱함:
                         h = 1.2 — 그날 아는 가장 최근 달(m 월은 m+2 월 1일부터, 62일 안)의 INDPRO 12개월 로그 변화 < 0 이면, 아니면 1,
                         h > 1 이면 c̃ 를 모르는 날도 1·h, 못 받거나 묵었으면 1; 업종 h = 1 (model.json regime_rule.industrial_rule — mult))
  desk-engine-lab/v58 → research/jobs/desk-engine-lab-v58/lab.py (58판 V58 = 56판과 같고 종목 층 h 를 그날 신용 스프레드 비율 c̃(g 를 곱하기 전)가
                         confirm_cs(1.0) 이상인 날만 건다 — 스프레드가 직전 중앙값보다 넓어 신용이 확인할 때만, c̃ 를 모르면 1
                         (model.json regime_rule.industrial_rule — mult·confirm_cs))
  desk-engine-lab/v59 → research/jobs/desk-engine-lab-v59/lab.py (59판 V59 = 58판과 같고 종목 층 h 를 신용 대신 시장 추세로 확인한다 — 그날(10일 안 가장 최근 값)
                         SPY 로그 종가가 직전 200 거래일(최소 200) 평균보다 낮은 날만, 추세를 모르면 1
                         (model.json regime_rule.industrial_rule — mult·trend_win·trend_asof))
  desk-engine-lab/v63 → research/jobs/desk-engine-lab-v63/lab.py (63판 V63 = 59판과 같고 종목 층 c̃·g·h 에 시장 평온 배율 q 를 곱한다 — 그날 SPY 로그 종가가
                         직전 200 거래일 평균 이상이면 q = 1/1.05, 꺾였거나 모르면 1; 업종은 곱하지 않음
                         (model.json regime_rule.industrial_rule — market_calm_stock·trend_win·trend_asof))
  desk-engine-lab/v64 → research/jobs/desk-engine-lab-v64/lab.py (64판 V64 = 63판과 같고 시장 평온 배율 q = 1/1.05 를 업종 층 c̃ 에도 곱한다 — 그날 SPY 로그 종가가
                         직전 200 거래일 평균 이상이면 q, 꺾였거나 모르면 1
                         (model.json regime_rule.industrial_rule — market_calm_stock·market_calm_industry·trend_win·trend_asof))
  desk-engine-lab/v65 → research/jobs/desk-engine-lab-v65/lab.py (65판 V65 = 64판과 같고 시장 평온 배율 q 를 업종·종목 모두 1/1.1 로 두 배 세게 곱한다
                         (model.json regime_rule.industrial_rule — market_calm_stock·market_calm_industry·trend_win·trend_asof))
  desk-engine-lab/v68 → research/jobs/desk-engine-lab-v68/lab.py (68판 V68 = 65판 확률 그대로, 업종·종목 수익 분포 분위수의 폭만 중앙값 둘레로 s = √(w·κ_68² + 1 − w) ** 0.5 배
                         (model.json q_rule.pow — 낙폭 이론값과 같은 w·κ_68, 배우는 값 없음))
  desk-engine-lab/v70 → research/jobs/desk-engine-lab-v70/lab.py (70판 V70 = 68판과 같고 업종 분위수 폭은 좁히기만 s = min(√(w·κ² + 1 − w), 1), 종목은 68판 그대로
                         (model.json q_rule.pow·cap 층별 — 배우는 값 없음))
  desk-engine-lab/v72 → research/jobs/desk-engine-lab-v72/lab.py (72판 V72 = 70판과 같고 종목 분위수 폭도 좁히기만 s = min(√(w·κ² + 1 − w), 1)
                         (model.json q_rule.pow·cap 층별 — 배우는 값 없음))
  desk-engine-lab/v73 → research/jobs/desk-engine-lab-v73/lab.py (73판 V73 = 72판과 같고 종목 좁히기 세기도 업종과 같게 — 두 층 s = min(√(w·κ² + 1 − w), 1)
                         (model.json q_rule.pow·cap 층별 — 배우는 값 없음))
  desk-engine-lab/v74 → research/jobs/desk-engine-lab-v74/lab.py (74판 V74 = 73판과 같고 업종 좁히기 세기만 1.5 — 업종 s = min(r ** 1.5, 1), 종목 min(r, 1)
                         (model.json q_rule.pow·cap 층별 — 배우는 값 없음))
  desk-engine-lab/v76 → research/jobs/desk-engine-lab-v76/lab.py (76판 V76 = 74판과 같고 종목 분위수 위쪽(q0.75·q0.9)은 좁히지 않음 — 아래쪽만 s, 업종은 대칭
                         (model.json q_rule.pow·cap·hi_frac 층별 — 배우는 값 없음))
  desk-engine-lab/v77 → research/jobs/desk-engine-lab-v77/lab.py (77판 V77 = 76판과 같고 종목 아래쪽 좁히기 세기 1.5 — 종목 아래쪽 min(r ** 1.5, 1), 위쪽 1
                         (model.json q_rule.pow·cap·hi_frac 층별 — 배우는 값 없음))
주문·챔피언 전략·아침 메시지와 연결되어 있지 않다. 이 모듈은 받은 가격으로 계산만 한다(가격 받기·DB 읽기는 scripts/decision_desk.py).
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# 판단판이 읽는 모형 — 이 한 줄이 설정이다(2026-12-03: 1판 → 10판, 2026-12-28: 10판 → 35판 → 40판 → 41판, 2026-12-29: 41판 → 44판 → 48판, 2026-12-30: 48판 → 53판 → 56판, 2026-12-31: 56판 → 58판 → 59판 → 63판, 2027-01-01: 64판 → 65판, 2027-01-01: 65판 → 68판, 2027-01-02: 68판 → 70판, 2027-01-02: 70판 → 72판, 2027-01-02: 72판 → 73판, 2027-01-02: 73판 → 74판, 2027-01-02: 74판 → 76판, 2027-01-02: 76판 → 77판).
# 사용자 지시(2026-12-28): 새 판이 미리 고정한 교체·권함 기준을 채우고 지금 판보다 나으면 연구 세션이 별도 PR 로 바꾸고 병합한다.
MODEL_STUDY = "desk-engine-v77"
MODEL_DIR = PROJECT_ROOT / "data" / "research_results" / MODEL_STUDY
OUT_DIR = PROJECT_ROOT / "data" / "decision_desk"
SNAPSHOT_NAME = "latest.json"
HISTORY_NAME = "history.jsonl"
MARKET_TICKER = "SPY"
MARKET_LIKE = frozenset({"SPY", "VOO", "IVV", "SPLG", "VTI", "ITOT"})
ETF_LIKE = frozenset({
    "QQQ", "QQQM", "DIA", "IWM", "IJH", "IJR", "MDY", "RSP", "VUG", "VTV", "SCHD", "VIG", "MTUM", "QUAL", "USMV", "SPLV",
    "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY", "SMH", "SOXX", "XBI", "IBB", "KRE", "XHB", "ITB",
    "VEA", "VWO", "EFA", "EEM", "VXUS", "ACWI", "EWJ", "EWY", "FXI", "INDA", "VNQ"})
PORTFOLIO_KEY = "내 포트폴리오"
MIN_PORTFOLIO_DAYS = 300
STALE_DAYS = 7
NOTE = "설명용 숫자입니다. 매수·매도 추천이 아니며 주문과 연결되어 있지 않습니다."
EVENT_LABELS = {"up": "오를 확률", "dd15": "15% 이상 빠질 확률", "beat": "시장(SPY)을 이길 확률"}
LAYER_LABELS = {"market": "시장 모형", "industry": "업종·분산 묶음 모형", "stock": "개별 종목 모형"}


def lab():
    """연구 공용 모듈을 불러온다(폴더 이름에 '-' 가 있어 import 문을 못 쓴다)."""
    name = "desk_engine_lab"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab3():
    """3판 연구 공용 모듈(1판·2판 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v3"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v3" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab10():
    """10판 연구 공용 모듈(6판·3판·2판·1판 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v10"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v10" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab35():
    """35판 연구 공용 모듈(10판·6판·…·1판 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v35"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v35" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab40():
    """40판 연구 공용 모듈(35판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v40"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v40" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab41():
    """41판 연구 공용 모듈(40판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v41"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v41" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab44():
    """44판 연구 공용 모듈(43판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v44"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v44" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab48():
    """48판 연구 공용 모듈(47판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v48"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v48" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab53():
    """53판 연구 공용 모듈(52판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v53"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v53" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab56():
    """56판 연구 공용 모듈(55판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v56"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v56" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab58():
    """58판 연구 공용 모듈(57판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v58"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v58" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab77():
    """77판 연구 공용 모듈(76판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v77"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v77" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab76():
    """76판 연구 공용 모듈(74판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v76"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v76" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab74():
    """74판 연구 공용 모듈(73판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v74"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v74" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab73():
    """73판 연구 공용 모듈(72판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v73"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v73" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab72():
    """72판 연구 공용 모듈(70판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v72"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v72" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab70():
    """70판 연구 공용 모듈(68판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v70"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v70" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab68():
    """68판 연구 공용 모듈(65판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v68"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v68" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab65():
    """65판 연구 공용 모듈(64판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v65"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v65" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab64():
    """64판 연구 공용 모듈(63판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v64"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v64" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab63():
    """63판 연구 공용 모듈(62판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v63"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v63" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def lab59():
    """59판 연구 공용 모듈(58판까지의 모듈을 같은 이름으로 불러 쓴다)."""
    name = "desk_engine_lab_v59"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / "research" / "jobs" / "desk-engine-lab-v59" / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def uses_vix(model: Optional[dict]) -> bool:
    """어느 층이든 VIX 입력(vgap)을 쓰는 모형인가(10판 시장 층)."""
    return bool(model) and any("vgap" in ((layer.get("short") or {}).get("hx") or []) for layer in model.get("layers", {}).values())


def vix_log(close: Optional[pd.Series]) -> Optional[pd.Series]:
    """VIX 종가(날짜 색인) → 6판이 쓰는 ln 일 단위 변동성. 비었으면 None."""
    if close is None or close.dropna().empty:
        return None
    v = lab10().L6.vix_log_daily(close)
    return v if len(v) else None


# ---------------------------------------------------------------- 재무(3판 종목 층의 FUND 전문가)
FX_LEN = 4                    # 3판 lab.FX = (gp_assets, rev_yoy, rev_acc, ni_yoy)
FUND_LAG_DAYS = 1             # 기준일 전날까지 공시된 것만(research/jobs/desk-engine-v3/run.py 와 같다)


def fund_values(v: Optional[dict]) -> list:
    """재무 view → 3판 FX 순서의 값(모르면 NaN). desk-engine-v3/run.py 의 fund_values 와 같은 계산."""
    if not v:
        return [math.nan] * FX_LEN
    g = lambda k: float(v[k]) if v.get(k) is not None and math.isfinite(float(v[k])) else math.nan  # noqa: E731
    return [g("gp_assets"), g("rev_yoy"), g("rev_yoy") - g("rev_yoy_prev"), g("ni_yoy")]


class DiskFundamentals:
    """core/fundamentals_pit 저장소에서 디스크에 있는 기록만 읽는다(Store(fetch=False) — 네트워크로 받지 않는다).

    values(티커, 기준일) = 기준일 전날까지 공시된 재무 값 4개. 저장소·티커를 못 읽으면 모두 NaN(→ FUND 전문가 = HAR)."""

    def __init__(self, store_dir: Optional[Path] = None):
        self.store, self.fp, self.first = None, None, {}
        try:
            from core import fundamentals_pit as fp

            self.fp, self.store = fp, fp.Store(store_dir, fetch=False)
        except Exception:  # noqa: BLE001 — 저장소가 없어도 판단판은 만든다
            self.store = None

    def view(self, ticker: str, day) -> Optional[dict]:
        if self.store is None:
            return None
        try:
            rec = self.store.ensure(ticker)
            if not rec or rec.get("missing"):
                return None
            if ticker not in self.first:
                self.first[ticker] = min((str(r[3])[:10] for rows in (rec.get("facts") or {}).values() for r in rows), default=None)
            if self.first[ticker] is None or day.isoformat() < self.first[ticker]:
                return None
            return self.fp.view_from_record(rec, day)
        except Exception:  # noqa: BLE001 — 깨진 기록은 '모름'
            return None

    def values(self, ticker: str, asof) -> list:
        return fund_values(self.view(ticker, pd.Timestamp(asof).date() - timedelta(days=FUND_LAG_DAYS)))


# ---------------------------------------------------------------- 엔진(모형의 lab_version 으로 고른다)
def _predict_v1(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """1판: 분위수·확률 = ENS, 바탕 = CLIM."""
    m = lab()
    feats = model["layers"][layer]["feats"]
    st = m.latest_state(s, mlp if len(feats) > len(m.OWN) else None)
    if st is None:
        return None
    f = m.forecast_live(model["libs"][layer], np.asarray(model["layers"][layer]["weights"], float), st["x"], st["s"])
    return {"n": f["n"], "q": f["q"]["ENS"], "q_base": f["q"]["CLIM"], "p": f["p"]["ENS"], "p_base": f["p"]["CLIM"]}


def _predict_v3(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """3판: 분위수·확률 = V3, 바탕 = CLIM, 비교 = ENS1(1판 앙상블, 같은 서고·같은 자리에서 다시 계산). 재무는 종목 층만."""
    m = lab3()
    L = model["layers"][layer]
    st = m.L2.latest_state2(s, mlp if len(L["feats"]) > len(m.V.OWN) else None)
    if st is None:
        return None
    if L.get("fx_grid") is not None:
        fund = model.get("fund")
        st["fx"] = fund.values(ticker, st["date"]) if fund is not None else [math.nan] * FX_LEN
    f = m.forecast_live3(model["libs"][layer], L, st, model["libs"].get(L.get("borrow_library_layer") or ""))
    return {"n": f["n"], "q": f["q"]["V3"], "q_base": f["q"]["CLIM"], "p": f["p"]["V3"], "p_base": f["p"]["CLIM"],
            "q_v1": f["q"]["ENS1"], "p_v1": f["p"]["ENS1"], "fx_known": int(np.isfinite(st.get("fx") or [math.nan]).sum())}


def _predict_v10(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """10판: 분위수 = 6판, 확률 = V10(낙폭만 6판과 이론 낙폭 확률 반반), 바탕 = CLIM, 비교 = ENS1. 시장 층은 model['lvix'](없으면 모름)."""
    m = lab10()
    L = model["layers"][layer]
    st = m.L6.latest_state6(s, mlp if len(L["short"]["feats"]) > len(m.V.OWN) else None, model.get("lvix"))
    if st is None:
        return None
    blibs = model["libs"].get(L.get("borrow_library_layer") or "")
    f = m.L6.forecast_live6(model["libs"][layer], L, st, blibs)
    _, p10 = m.v10_live(f["q"]["V6"], f["p"]["V6"])
    return {"n": f["n"], "q": f["q"]["V6"], "q_base": f["q"]["CLIM"], "p": p10, "p_base": f["p"]["CLIM"],
            "q_v1": f["q"]["ENS1"], "p_v1": f["p"]["ENS1"]}


REGIME_STEP = 21          # 35판 국면 배율: 시장 기준일 간격(거래일, 연구와 같다)
REGIME_ORIGINS = 61       # 그날 + 직전 60개(연구 k̃ 정규화 창 NORM_WIN, 최소 NORM_MIN 개)


def market_regime35(model: dict, mlp: Optional[pd.Series], lvix: Optional[pd.Series] = None) -> Optional[dict]:
    """35판 국면 입력: SPY 의 마지막 날과 그 앞 21거래일 간격 기준일 60개에서 시장 층 6판 분위수·V10 낙폭 확률을 내고,
    연구와 같은 식(market_ratio·market_tail_ratio)으로 마지막 날의 k̃·k̃*(기간마다)를 낸다. 시장 층·SPY 가 없으면 None.
    지난 기준일도 지금 서고로 계산한다(연구는 그때까지의 서고) — 정규화가 같은 서고 안의 비라 차이는 작다."""
    m = _regime_lab(model)
    L, libs = model["layers"].get("market"), model["libs"].get("market")
    if L is None or libs is None or mlp is None:
        return None
    s = mlp.dropna()
    if s.empty:
        return None
    blibs = model["libs"].get(L.get("borrow_library_layer") or "")
    uses_m = len(L["short"]["feats"]) > len(m.V.OWN)
    dates, qs, ps = [], [], []
    for end in range(len(s) - 1, -1, -REGIME_STEP)[:REGIME_ORIGINS]:
        lp = s.iloc[:end + 1]
        st = m.L6.latest_state6(lp, lp if uses_m else None, lvix)
        if st is None:
            break
        f = m.L6.forecast_live6(libs, L, st, blibs)
        _, p10 = m.L10.v10_live(f["q"]["V6"], f["p"]["V6"])
        dates.append(np.datetime64(pd.Timestamp(lp.index[-1]), "ns"))
        qs.append(np.asarray(f["q"]["V6"], float))
        ps.append(np.asarray(p10[:, m.I_DD], float))
    if not dates:
        return None
    md = np.array(dates[::-1])
    mq, mp = np.stack(qs[::-1]), np.stack(ps[::-1])
    md1, kt = m.market_ratio(md, mq, s)
    _, ks = m.market_tail_ratio(md, mq, mp)
    return {"date": str(pd.Timestamp(md1[-1]).date()), "n_origins": int(len(md)), "kr": kt[-1], "ks": ks[-1]}


def _predict_regime(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], m, cs: Optional[float], wreg: Optional[float] = None, qpow: Optional[float] = None, qcap: Optional[float] = None, qlo: Optional[float] = None, qhi: Optional[float] = None) -> Optional[dict]:
    """35·40·41·44판 공통: 10판과 같고, 업종·종목 층의 15% 낙폭 확률만 V = 누적 최댓값(σ((1 − w_r)·logit 6판 + w_r·logit REG))(연구 reg_live, w_r 없으면 0.5 — 44판은 층마다).
    w = 그날까지 252일 SPY 결정 계수, κ = clip(k̃·k̃*, 0.5, 2)(model['regime35'], 모르면 1), 업종 바탕은 대칭 폭(ρ_rel = 1), 종목은 아래쪽 반폭.
    cs = 그날 신용 스프레드 배율 c̃(40판, 모르면 nan → κ 그대로; 35판은 None).
    qpow(68판): 업종·종목 분위수 폭을 중앙값 둘레로 s = √(w·κ_68² + 1 − w) ** qpow 배(연구 q_ratio·regime_quantiles, κ_68 = 낙폭과 같은 신용 배율 κ), 없으면 6판 분위수."""
    L = model["layers"][layer]
    st = m.L6.latest_state6(s, mlp if len(L["short"]["feats"]) > len(m.V.OWN) else None, model.get("lvix"))
    if st is None:
        return None
    blibs = model["libs"].get(L.get("borrow_library_layer") or "")
    f = m.L6.forecast_live6(model["libs"][layer], L, st, blibs)
    _, p = m.L10.v10_live(f["q"]["V6"], f["p"]["V6"])
    q = f["q"]["V6"]
    if layer != "market" and mlp is not None:
        reg = model.get("regime35")
        kt = np.full(m.H, np.nan) if reg is None else m.combine_ratio(np.asarray(reg["kr"], float)[None, :], np.asarray(reg["ks"], float)[None, :])[0]
        ret = pd.DataFrame({"a": np.expm1(s.diff())})
        w = float(m.share_inputs(ret, mlp, ["a"], np.array([0]), np.array([np.datetime64(pd.Timestamp(s.index[-1]), "ns")]))[0])
        extra = ({} if cs is None else {"cs": float(cs)}) | ({} if wreg is None else {"wreg": float(wreg)})
        _, p = m.reg_live(f["q"]["V6"], f["p"]["V6"], w, kt, down="rel" if layer == "industry" else True, rel=1.0, **extra)
        if qpow is not None:                                                  # 68판: 분위수 폭에 낙폭 이론값과 같은 국면 배율(반만)
            kap = m.credit_kappa(m.fill_kappa(np.asarray(kt, float)[None, :]), np.array([math.nan if cs is None else float(cs)]), m.CS_POW)[0]
            sc = m.q_ratio(np.array([w]), kap[None, :])[0] ** float(qpow)
            if qcap is not None:                                              # 70판: 폭 배율 상한(업종 1 — 좁히기만)
                sc = np.minimum(sc, float(qcap))
            if qlo is not None or qhi is not None:                            # 76판: 아래·위 따로 — 아래쪽 s ** qlo, 위쪽 s ** qhi(없으면 1; 종목 qhi 0 = 위쪽 좁히지 않음)
                q = m.regime_quantiles_asym(np.asarray(q, float), sc ** (1.0 if qhi is None else float(qhi)), sc ** (1.0 if qlo is None else float(qlo)))
            else:
                q = m.regime_quantiles(np.asarray(q, float), sc)
    return {"n": f["n"], "q": q, "q_base": f["q"]["CLIM"], "p": p, "p_base": f["p"]["CLIM"],
            "q_v1": f["q"]["ENS1"], "p_v1": f["p"]["ENS1"]}


def _predict_v35(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """35판: _predict_regime(신용 배율 없음)."""
    return _predict_regime(model, layer, s, mlp, lab35(), None)


def _predict_v40(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """40판: 35판 + κ 에 신용 스프레드 배율 c̃^0.5(model['credit40'] = 그날 c̃, 모르면 κ 그대로). 표류는 자기 μ(단면 없음 — 연구의 5개 미만 규칙)."""
    return _predict_regime(model, layer, s, mlp, lab40(), model.get("credit40", math.nan))


def _predict_v41(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """41판: 40판과 같고 κ 에 곱하는 신용 스프레드 배율의 지수만 1(model['credit40'] = 그날 c̃ — 40판과 같은 식)."""
    return _predict_regime(model, layer, s, mlp, lab41(), model.get("credit40", math.nan))


def _predict_v44(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """44판: 41판과 같고 낙폭 로짓 평균의 이론값 무게만 층마다(model.json dd_rule.reg_weight, 없으면 연구 상수 업종 0.65·종목 0.9)."""
    m = lab44()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    return _predict_regime(model, layer, s, mlp, m, model.get("credit40", math.nan), rw.get(layer, m.W_REG))


def _predict_v48(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """48판: 44판과 같고 신용 스프레드 배율 c̃ 만 층마다의 창으로 낸 값(model['credit48'][층], 없으면 model['credit40'] — 252일)."""
    m = lab48()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def credit_windows48(model: dict) -> dict:
    """48판 층마다 c̃ 바탕 창 {층: (창, 최소)} — model.json regime_rule.credit_window, 없으면 연구 상수(업종 756·600, 종목 252·200)."""
    m = lab48()
    cw = (model.get("regime_rule") or {}).get("credit_window") or {}
    if not isinstance(cw, dict):
        cw = {}
    return {"industry": tuple(cw.get("industry") or (m.CS_WIN, m.CS_MIN)), "stock": tuple(cw.get("stock") or (m.CS_WIN_STK, m.CS_MIN_STK))}


def _predict_v53(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """53판: 48판과 같고 층마다의 c̃ 에 금리차 배율 g 를 곱한 값(model['credit48'][층] = c̃·g — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab53()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def _predict_v56(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """56판: 53판과 같고 종목 층 c̃·g 에 산업 생산 배율 h 를 곱한 값(model['credit48'][층] = c̃·g·h — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab56()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def _predict_v58(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """58판: 56판과 같고 종목 층 h 를 c̃(g 전) ≥ confirm_cs 인 날만 건 값(model['credit48'][층] — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab58()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def confirm_rule58(model: dict) -> float:
    """58판 신용 확인 문턱 — model.json regime_rule.industrial_rule.confirm_cs, 없으면 연구 상수(1.0)."""
    ir = (model.get("regime_rule") or {}).get("industrial_rule") or {}
    v = ir.get("confirm_cs") if isinstance(ir, dict) else None
    return float(v) if v is not None else float(lab58().IP_CONFIRM_CS)


def _predict_v59(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """59판: 58판과 같고 종목 층 h 를 SPY 추세가 꺾인 날만 건 값(model['credit48'][층] — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab59()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def _predict_v63(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """63판: 59판과 같고 종목 층 c̃·g·h 에 시장 평온 배율 q 를 곱한 값(model['credit48'][층] — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab63()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def calm_rule63(model: dict) -> dict:
    """63판 시장 평온 배율 → 층마다 q — model.json regime_rule.industrial_rule.market_calm_stock(종목), 없으면 연구 상수(1/1.05). 업종은 1."""
    ir = (model.get("regime_rule") or {}).get("industrial_rule") or {}
    v = ir.get("market_calm_stock") if isinstance(ir, dict) else None
    return {"industry": 1.0, "stock": float(v) if v is not None else float(lab63().MKT_CALM_STK)}


def _predict_v64(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """64판: 63판과 같고 업종 층 c̃ 에도 시장 평온 배율 q 를 곱한 값(model['credit48'][층] — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab64()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def _predict_v65(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """65판: 64판과 같고 시장 평온 배율이 1/1.1 인 값(model['credit48'][층] — build_snapshot 이 넣음, 없으면 model['credit40'])."""
    m = lab65()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG))


def _predict_v68(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """68판: 65판과 같은 확률, 업종·종목 분위수 폭만 국면 배율 s 배(model.json q_rule.pow, 없으면 연구 상수 0.5)."""
    m = lab68()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp = (model.get("q_rule") or {}).get("pow", m.QW_POW)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), float(qp))


def q_rule70(model: dict, layer: str, m) -> tuple:
    """70판 층별 분위수 폭 (지수, 상한) — model.json q_rule.pow·cap(층별 사전 또는 숫자), 없으면 연구 상수(업종 1.0·1, 종목 0.5·없음)."""
    qr = model.get("q_rule") or {}
    pw, cp = qr.get("pow"), qr.get("cap")
    dpw = {"industry": m.QW_POW_IND, "stock": m.QW_POW}
    dcp = {"industry": m.QW_CAP_IND, "stock": None}
    p = pw.get(layer, dpw.get(layer, m.QW_POW)) if isinstance(pw, dict) else (dpw.get(layer, m.QW_POW) if pw is None else pw)
    c = cp.get(layer) if isinstance(cp, dict) else (dcp.get(layer) if cp is None and not isinstance(pw, (int, float)) else cp)
    return float(p), (None if c is None else float(c))


def q_rule77(model: dict, layer: str, m) -> tuple:
    """77판 층별 분위수 폭 (지수, 상한, 위쪽 지수 비율) — q_rule76 과 같고, q_rule 에 cap 이 없으면 연구 상수(업종 1.5·1·없음, 종목 1.5·1·0)."""
    if (model.get("q_rule") or {}).get("cap") is None:
        return (float(m.QW_POW_IND_NARROW), float(m.QW_CAP_IND), None) if layer == "industry" else (float(m.QW_POW_STK_LO), float(m.QW_CAP_STK), float(m.QW_HI_FRAC_STK))
    return q_rule76(model, layer, m)


def _predict_v77(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """77판: 76판과 같고 종목 아래쪽 좁히기 세기 1.5 — q_rule77."""
    m = lab77()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp, qc, qh = q_rule77(model, layer, m)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), qp, qc, None, qh)


def q_rule76(model: dict, layer: str, m) -> tuple:
    """76판 층별 분위수 폭 (지수, 상한, 위쪽 지수 비율) — q_rule74 에 model.json q_rule.hi_frac(층별 사전), 없으면 연구 상수(업종 없음, 종목 0)."""
    p, c = q_rule74(model, layer, m)
    hf = (model.get("q_rule") or {}).get("hi_frac")
    hi = hf.get(layer) if isinstance(hf, dict) else ({"industry": None, "stock": m.QW_HI_FRAC_STK}.get(layer) if hf is None else hf)
    return p, c, (None if hi is None else float(hi))


def _predict_v76(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """76판: 74판과 같고 종목 분위수 위쪽은 좁히지 않음(아래쪽만 s) — q_rule76."""
    m = lab76()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp, qc, qh = q_rule76(model, layer, m)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), qp, qc, None, qh)


def q_rule74(model: dict, layer: str, m) -> tuple:
    """74판 층별 분위수 폭 (지수, 상한) — model.json q_rule.pow·cap(q_rule70 이 읽음), q_rule 에 cap 이 없으면 연구 상수(업종 1.5·1, 종목 1.0·1)."""
    if (model.get("q_rule") or {}).get("cap") is None:
        return (float(m.QW_POW_IND_NARROW), float(m.QW_CAP_IND)) if layer == "industry" else (float(m.QW_POW_STK), float(m.QW_CAP_STK))
    return q_rule70(model, layer, m)


def _predict_v74(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """74판: 73판과 같고 업종 좁히기 세기만 1.5 — 업종 min(r ** 1.5, 1), 종목 min(r, 1)(q_rule74)."""
    m = lab74()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp, qc = q_rule74(model, layer, m)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), qp, qc)


def q_rule73(model: dict, layer: str, m) -> tuple:
    """73판 층별 분위수 폭 (지수, 상한) — model.json q_rule.pow·cap(q_rule70 이 읽음), q_rule 에 cap 이 없으면 연구 상수(두 층 1.0·1)."""
    if (model.get("q_rule") or {}).get("cap") is None:
        return (float(m.QW_POW_IND), float(m.QW_CAP_IND)) if layer == "industry" else (float(m.QW_POW_STK), float(m.QW_CAP_STK))
    return q_rule70(model, layer, m)


def _predict_v73(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """73판: 72판과 같고 종목 좁히기 세기도 업종과 같게 — 두 층 min(r, 1)(q_rule73)."""
    m = lab73()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp, qc = q_rule73(model, layer, m)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), qp, qc)


def q_rule72(model: dict, layer: str, m) -> tuple:
    """72판 층별 분위수 폭 (지수, 상한) — model.json q_rule.pow·cap(q_rule70 이 읽음), q_rule 에 cap 이 없으면 연구 상수(업종 1.0·1, 종목 0.5·1)."""
    if (model.get("q_rule") or {}).get("cap") is None:
        return (float(m.QW_POW_IND), float(m.QW_CAP_IND)) if layer == "industry" else (float(m.QW_POW), float(m.QW_CAP_STK))
    return q_rule70(model, layer, m)


def _predict_v72(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """72판: 70판과 같고 종목 분위수 폭도 좁히기만 — 업종 min(r, 1), 종목 min(√r, 1)(q_rule72)."""
    m = lab72()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp, qc = q_rule72(model, layer, m)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), qp, qc)


def _predict_v70(model: dict, layer: str, s: pd.Series, mlp: Optional[pd.Series], ticker: str) -> Optional[dict]:
    """70판: 68판과 같은 확률, 분위수 폭은 층별 — 업종 s = min(r ** 1.0, 1)(좁히기만), 종목 s = r ** 0.5(q_rule70)."""
    m = lab70()
    rw = (model.get("dd_rule") or {}).get("reg_weight") or {"industry": m.W_REG_IND, "stock": m.W_REG_STK}
    cs = (model.get("credit48") or {}).get(layer, model.get("credit40", math.nan))
    qp, qc = q_rule70(model, layer, m)
    return _predict_regime(model, layer, s, mlp, m, cs, rw.get(layer, m.W_REG), qp, qc)


def calm_rule65(model: dict) -> dict:
    """65판 시장 평온 배율 → 층마다 q — model.json regime_rule.industrial_rule.market_calm_industry·market_calm_stock, 없으면 연구 상수(둘 다 1/1.1)."""
    ir = (model.get("regime_rule") or {}).get("industrial_rule") or {}
    ir = ir if isinstance(ir, dict) else {}
    vi, vs = ir.get("market_calm_industry"), ir.get("market_calm_stock")
    return {"industry": float(vi) if vi is not None else float(lab65().MKT_CALM_IND),
            "stock": float(vs) if vs is not None else float(lab65().MKT_CALM_STK)}


def calm_rule64(model: dict) -> dict:
    """64판 시장 평온 배율 → 층마다 q — model.json regime_rule.industrial_rule.market_calm_industry·market_calm_stock, 없으면 연구 상수(둘 다 1/1.05)."""
    ir = (model.get("regime_rule") or {}).get("industrial_rule") or {}
    ir = ir if isinstance(ir, dict) else {}
    vi, vs = ir.get("market_calm_industry"), ir.get("market_calm_stock")
    return {"industry": float(vi) if vi is not None else float(lab64().MKT_CALM_IND),
            "stock": float(vs) if vs is not None else float(lab64().MKT_CALM_STK)}


def trend_rule59(model: dict) -> tuple:
    """59판 시장 추세 규칙 → (창, 최소, 묵음 일수) — model.json regime_rule.industrial_rule.trend_win·trend_asof, 없으면 연구 상수(200·200·10)."""
    m = lab59()
    ir = (model.get("regime_rule") or {}).get("industrial_rule") or {}
    tw = ir.get("trend_win") if isinstance(ir, dict) else None
    ta = ir.get("trend_asof") if isinstance(ir, dict) else None
    win, mn = (int(tw[0]), int(tw[1])) if isinstance(tw, (list, tuple)) and len(tw) == 2 else (m.TREND_WIN, m.TREND_MIN)
    return win, mn, int(ta) if ta is not None else m.TREND_ASOF


def trend_down_now(mlp: Optional[pd.Series], asof, win: int, min_n: int, max_days: int) -> float:
    """그날 시장 추세(연구 trend_down — 그날 아는 SPY 로그 종가 < 직전 win 거래일 평균이면 1, 아니면 0). 모르면 nan."""
    return float(lab59().trend_down(mlp, np.array([np.datetime64(pd.Timestamp(asof), "ns")]), win, min_n, max_days)[0])


def ip_rule56(model: dict) -> dict:
    """56판 산업 생산 규칙 → {층: 배율} — model.json regime_rule.industrial_rule.mult, 없으면 연구 상수(업종 1·종목 1.2)."""
    m = lab56()
    ir = (model.get("regime_rule") or {}).get("industrial_rule") or {}
    mu = ir.get("mult") if isinstance(ir, dict) and isinstance(ir.get("mult"), dict) else {}
    return {"industry": float(mu.get("industry", m.IP_MULT_IND)), "stock": float(mu.get("stock", m.IP_MULT_STK))}


def ip_mult_now(ip: Optional[pd.Series], asof, mult: float) -> float:
    """그날 산업 생산 배율 h(연구 ip_mult — 그날 아는 가장 최근 달의 INDPRO 12개월 로그 변화 < 0 이면 mult, 아니면 1). 모르면 1."""
    return float(lab56().ip_mult(ip, np.array([np.datetime64(pd.Timestamp(asof), "ns")]), mult)[0])


def term_rule53(model: dict) -> tuple:
    """53판 금리차 규칙 → ({층: 배율}, (창, 최소)) — model.json regime_rule.term_rule, 없으면 연구 상수(업종 1·종목 1.2, 252·200)."""
    m = lab53()
    tr = (model.get("regime_rule") or {}).get("term_rule") or {}
    if not isinstance(tr, dict):
        tr = {}
    mu = tr.get("mult") if isinstance(tr.get("mult"), dict) else {}
    return ({"industry": float(mu.get("industry", m.TS_MULT_IND)), "stock": float(mu.get("stock", m.TS_MULT_STK))}, tuple(tr.get("win") or (m.TS_WIN, m.TS_MIN)))


def term_steep53(model: dict) -> bool:
    """53판 금리차 규칙의 steep(역전 뒤 다시 가팔라진 때만) — model.json regime_rule.term_rule.steep, 없으면 연구 상수(True)."""
    tr = (model.get("regime_rule") or {}).get("term_rule") or {}
    return bool(tr.get("steep", lab53().TS_STEEP)) if isinstance(tr, dict) else bool(lab53().TS_STEEP)


def term_mult_now(term: Optional[pd.Series], asof, mult: float, win: Optional[int] = None, min_n: Optional[int] = None, steep: Optional[bool] = None) -> float:
    """그날 금리차 배율 g(연구 term_mult — 10일 안 가장 최근 날까지 직전 창 안에 T10Y3M < 0 이고, steep 이면 그날 값 ≥ 0 이면 mult, 아니면 1). 모르면 1."""
    return float(lab53().term_mult(term, np.array([np.datetime64(pd.Timestamp(asof), "ns")]), win, min_n, mult, steep)[0])


def _libs_v35(df: pd.DataFrame, layer: dict) -> dict:
    """35판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab35().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v40(df: pd.DataFrame, layer: dict) -> dict:
    """40판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab40().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v41(df: pd.DataFrame, layer: dict) -> dict:
    """41판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab41().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v44(df: pd.DataFrame, layer: dict) -> dict:
    """44판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab44().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v48(df: pd.DataFrame, layer: dict) -> dict:
    """48판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab48().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v53(df: pd.DataFrame, layer: dict) -> dict:
    """53판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab53().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v56(df: pd.DataFrame, layer: dict) -> dict:
    """56판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab56().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v58(df: pd.DataFrame, layer: dict) -> dict:
    """58판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab58().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v59(df: pd.DataFrame, layer: dict) -> dict:
    """59판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab59().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v63(df: pd.DataFrame, layer: dict) -> dict:
    """63판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab63().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v64(df: pd.DataFrame, layer: dict) -> dict:
    """64판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab64().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v65(df: pd.DataFrame, layer: dict) -> dict:
    """65판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab65().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v68(df: pd.DataFrame, layer: dict) -> dict:
    """68판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab68().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v77(df: pd.DataFrame, layer: dict) -> dict:
    """77판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab77().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v76(df: pd.DataFrame, layer: dict) -> dict:
    """76판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab76().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v74(df: pd.DataFrame, layer: dict) -> dict:
    """74판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab74().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v73(df: pd.DataFrame, layer: dict) -> dict:
    """73판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab73().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v72(df: pd.DataFrame, layer: dict) -> dict:
    """72판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab72().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def _libs_v70(df: pd.DataFrame, layer: dict) -> dict:
    """70판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab70().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


def uses_regime(model: Optional[dict]) -> bool:
    """시장 국면 배율(k̃·k̃*)을 미리 계산해야 하는 모형인가(35·40·41·44·48·53·56·58·59·63·64·65·68·70·72·73·74·76·77판)."""
    return bool(model) and model.get("lab_version") in ("desk-engine-lab/v35", "desk-engine-lab/v40", "desk-engine-lab/v41", "desk-engine-lab/v44", "desk-engine-lab/v48", "desk-engine-lab/v53", "desk-engine-lab/v56", "desk-engine-lab/v58", "desk-engine-lab/v59", "desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77")


def uses_credit(model: Optional[dict]) -> bool:
    """신용 스프레드(BAA10Y)를 받아야 하는 모형인가(40·41·44·48·53·56·58·59·63·64·65·68·70·72·73·74·76·77판)."""
    return bool(model) and model.get("lab_version") in ("desk-engine-lab/v40", "desk-engine-lab/v41", "desk-engine-lab/v44", "desk-engine-lab/v48", "desk-engine-lab/v53", "desk-engine-lab/v56", "desk-engine-lab/v58", "desk-engine-lab/v59", "desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77")


def uses_term(model: Optional[dict]) -> bool:
    """장단기 금리차(T10Y3M)를 받아야 하는 모형인가(53·56·58·59·63·64·65·68·70·72·73·74·76·77판)."""
    return bool(model) and model.get("lab_version") in ("desk-engine-lab/v53", "desk-engine-lab/v56", "desk-engine-lab/v58", "desk-engine-lab/v59", "desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77")


def uses_ip(model: Optional[dict]) -> bool:
    """산업 생산(INDPRO)을 받아야 하는 모형인가(56·58·59·63·64·65·68·70·72·73·74·76·77판)."""
    return bool(model) and model.get("lab_version") in ("desk-engine-lab/v56", "desk-engine-lab/v58", "desk-engine-lab/v59", "desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77")


def _regime_lab(model: dict):
    v = model.get("lab_version")
    return lab77() if v == "desk-engine-lab/v77" else lab76() if v == "desk-engine-lab/v76" else lab74() if v == "desk-engine-lab/v74" else lab73() if v == "desk-engine-lab/v73" else lab72() if v == "desk-engine-lab/v72" else lab70() if v == "desk-engine-lab/v70" else lab68() if v == "desk-engine-lab/v68" else lab65() if v == "desk-engine-lab/v65" else lab64() if v == "desk-engine-lab/v64" else lab63() if v == "desk-engine-lab/v63" else lab59() if v == "desk-engine-lab/v59" else lab58() if v == "desk-engine-lab/v58" else lab56() if v == "desk-engine-lab/v56" else lab53() if v == "desk-engine-lab/v53" else lab48() if v == "desk-engine-lab/v48" else lab44() if v == "desk-engine-lab/v44" else lab41() if v == "desk-engine-lab/v41" else lab40() if v == "desk-engine-lab/v40" else lab35()


def credit_ratio_now(credit: Optional[pd.Series], asof, win: Optional[int] = None, min_n: Optional[int] = None) -> float:
    """그날 신용 스프레드 배율 c̃(연구 credit_ratio — 10일 안 가장 최근 값 / 직전 252일 중앙값, 0.5~2). 모르면 nan.
    win·min_n 을 주면 48판 연구 credit_ratio 의 그 창(업종 756·600 등)."""
    d = np.array([np.datetime64(pd.Timestamp(asof), "ns")])
    return float((lab40().credit_ratio(credit, d) if win is None else lab48().credit_ratio(credit, d, win, min_n))[0])


def _libs_v10(df: pd.DataFrame, layer: dict) -> dict:
    """10판(6판) 서고 표 → 묶음(짧은·긴)마다의 서고."""
    return {t: lab10().L6.library_from_frame6(df, list(layer[t]["hx"])) for t in ("short", "long")}


# lab_version → (서고 읽기(표, 층 설정), 자산 하나 예측). 새 판을 붙일 때는 여기에 한 줄 더한다.
ENGINES = {
    "desk-engine-lab/v1": (lambda df, layer: lab().library_from_frame(df), _predict_v1),
    "desk-engine-lab/v3": (lambda df, layer: lab3().library_from_frame3(df), _predict_v3),
    "desk-engine-lab/v10": (_libs_v10, _predict_v10),
    "desk-engine-lab/v35": (_libs_v35, _predict_v35),
    "desk-engine-lab/v40": (_libs_v40, _predict_v40),
    "desk-engine-lab/v41": (_libs_v41, _predict_v41),
    "desk-engine-lab/v44": (_libs_v44, _predict_v44),
    "desk-engine-lab/v48": (_libs_v48, _predict_v48),
    "desk-engine-lab/v53": (_libs_v53, _predict_v53),
    "desk-engine-lab/v56": (_libs_v56, _predict_v56),
    "desk-engine-lab/v58": (_libs_v58, _predict_v58),
    "desk-engine-lab/v59": (_libs_v59, _predict_v59),
    "desk-engine-lab/v63": (_libs_v63, _predict_v63),
    "desk-engine-lab/v64": (_libs_v64, _predict_v64),
    "desk-engine-lab/v65": (_libs_v65, _predict_v65),
    "desk-engine-lab/v68": (_libs_v68, _predict_v68),
    "desk-engine-lab/v70": (_libs_v70, _predict_v70),
    "desk-engine-lab/v72": (_libs_v72, _predict_v72),
    "desk-engine-lab/v73": (_libs_v73, _predict_v73),
    "desk-engine-lab/v74": (_libs_v74, _predict_v74),
    "desk-engine-lab/v76": (_libs_v76, _predict_v76),
    "desk-engine-lab/v77": (_libs_v77, _predict_v77),
}
DEFAULT_LAB_VERSION = "desk-engine-lab/v1"     # lab_version 이 없는 옛 모형


def engine_of(model: dict) -> Optional[tuple]:
    return ENGINES.get(model.get("lab_version") or DEFAULT_LAB_VERSION)


def side_by_side(model: Optional[dict]) -> bool:
    """1판 앙상블을 함께 계산·기록하는 엔진인가(3판 이상)."""
    return bool(model) and (model.get("lab_version") or DEFAULT_LAB_VERSION) != DEFAULT_LAB_VERSION


# ---------------------------------------------------------------- 모형
def load_model(model_dir: Path = MODEL_DIR, fund_store_dir: Optional[Path] = None) -> Optional[dict]:
    """모형(가중·등급)과 층별 서고. 파일이 없거나 깨졌거나 모르는 lab_version 이면 None."""
    try:
        model = json.loads((Path(model_dir) / "model.json").read_text(encoding="utf-8"))
        eng = engine_of(model)
        if eng is None:
            return None
        libs = {}
        for name, layer in model["layers"].items():
            df = pd.read_csv(Path(model_dir) / layer["library"])
            if len(df) >= lab().MIN_LIB:
                libs[name] = eng[0](df, layer)
    except (OSError, ValueError, KeyError):
        return None
    if not libs:
        return None
    model["libs"] = libs
    if side_by_side(model):
        for layer in model["layers"].values():          # 빌려 오는 서고(시장 층 BORROW → 업종 서고)를 층 이름으로
            bl = layer.get("borrow_library")
            layer["borrow_library_layer"] = next((n for n, x in model["layers"].items() if bl and x.get("library") == bl), None)
        if any(layer.get("fx_grid") is not None for layer in model["layers"].values()):
            model["fund"] = DiskFundamentals(fund_store_dir)
    return model


def layer_for(ticker: str, model: dict) -> str:
    """어느 층의 모형으로 읽을지. 넓은 지수 ETF = 시장, 그 밖의 ETF·포트폴리오 = 업종(분산 묶음), 나머지 = 종목."""
    t = ticker.upper()
    want = "market" if t in MARKET_LIKE else "industry" if (t in ETF_LIKE or ticker == PORTFOLIO_KEY) else "stock"
    for cand in (want, "stock", "industry", "market"):
        if cand in model["libs"]:
            return cand
    return want


# ---------------------------------------------------------------- 한 자산
def describe(lp: pd.Series) -> dict:
    """지금 위치(사실만): 1년 고점 대비, 200일선 대비, 기간 수익, 연 변동성."""
    s = lp.dropna()
    last = float(s.iloc[-1])

    def back(n: int) -> Optional[float]:
        return None if len(s) <= n else float(math.expm1(last - float(s.iloc[-1 - n])))

    r = s.diff().dropna()
    return {"dd_252": float(math.expm1(last - float(s.iloc[-252:].max()))),
            "vs_200ma": None if len(s) < 200 else float(math.exp(last) / float(np.exp(s.iloc[-200:]).mean()) - 1),
            "ret": {str(n): back(n) for n in (21, 63, 126, 252)},
            "vol_ann": None if len(r) < 60 else float(r.iloc[-63:].std() * math.sqrt(252))}


def _num(v: Any) -> Optional[float]:
    v = float(v)
    return v if math.isfinite(v) else None


def sheet(model: dict, ticker: str, lp: pd.Series, mlp: Optional[pd.Series]) -> dict:
    """자산 하나의 판단표. lp·mlp = 로그 수정 종가(날짜 색인)."""
    m = lab()
    layer = layer_for(ticker, model)
    out: dict = {"ticker": ticker, "layer": layer, "foreign": ticker.upper().endswith((".KS", ".KQ", ".T", ".HK")), "flags": []}
    s = lp.dropna()
    if len(s) < 2:
        return out | {"error": "가격 이력 없음"}
    out["asof"] = str(pd.Timestamp(s.index[-1]).date())
    out["stats"] = describe(s)
    f = engine_of(model)[1](model, layer, s, mlp, ticker)
    if f is None:
        return out | {"error": "가격 이력이 1년 남짓보다 짧아 예측하지 않음"}
    cells = model["layers"][layer]["cells"]
    both = "q_v1" in f
    if both and model["layers"][layer].get("fx_grid") is not None:
        out["fx_known"] = f["fx_known"]
    rows = []
    for hi, h in enumerate(m.HORIZONS):
        if not np.isfinite(f["q"][hi]).all():
            continue
        row = {"h": h, "n": int(f["n"][hi]),
               "q": [float(math.expm1(v)) for v in f["q"][hi]], "q_base": [float(math.expm1(v)) for v in f["q_base"][hi]],
               "p": {}, "p_base": {}, "grade": {"q": (cells.get(f"{h}:q") or {}).get("grade", "없음")}}
        if both:
            row["v1"] = {"q": [float(math.expm1(v)) for v in f["q_v1"][hi]] if np.isfinite(f["q_v1"][hi]).all() else None, "p": {}}
            row["grade_vs_v1"] = {"q": (cells.get(f"{h}:q") or {}).get("grade_vs_v1", "없음")}
        for k, ev in enumerate(m.EVENTS):
            p = _num(f["p"][hi][k])
            if p is None or (ev == "beat" and (out["foreign"] or layer == "market")):
                continue
            row["p"][ev], row["p_base"][ev] = p, _num(f["p_base"][hi][k])
            row["grade"][ev] = (cells.get(f"{h}:{ev}") or {}).get("grade", "없음")
            if both:
                p1 = _num(f["p_v1"][hi][k])
                if p1 is not None:
                    row["v1"]["p"][ev] = p1
                row["grade_vs_v1"][ev] = (cells.get(f"{h}:{ev}") or {}).get("grade_vs_v1", "없음")
        rows.append(row)
    out["horizons"] = rows
    out["flags"] = flags_of(out)
    return out


def flags_of(sh: dict) -> list:
    """눈에 띄는 사실(판단 아님)."""
    fl = []
    st = sh.get("stats") or {}
    if st.get("dd_252") is not None and st["dd_252"] <= -0.20:
        fl.append(f"1년 고점 대비 {st['dd_252']:+.0%}")
    if st.get("vs_200ma") is not None and st["vs_200ma"] < 0:
        fl.append("200일 평균 아래")
    r63 = next((r for r in sh.get("horizons", []) if r["h"] == 63), None)
    if r63 and r63["p"].get("dd15") is not None and r63["p_base"].get("dd15"):
        if r63["p"]["dd15"] >= 2 * r63["p_base"]["dd15"] and r63["p"]["dd15"] >= 0.10:
            fl.append("3개월 낙폭 위험이 과거 평균의 2배 이상")
    if sh.get("foreign"):
        fl.append("미국 대형주로 만든 모형을 적용(참고만)")
    return fl


# ---------------------------------------------------------------- 포트폴리오
def aggregate_holdings(holdings: list, closes: dict) -> list:
    """매입 기록을 티커별로 합친다: 수량, 평균 매입가, 평가액, 손익률, 비중."""
    by: dict = {}
    for h in holdings:
        t = str(h.get("ticker") or "").upper().strip()
        q = float(h.get("quantity") or 0)
        if not t or q <= 0:
            continue
        a = by.setdefault(t, {"ticker": t, "quantity": 0.0, "cost": 0.0})
        a["quantity"] += q
        a["cost"] += q * float(h.get("purchase_price") or 0)
    rows = []
    for t, a in by.items():
        price = closes.get(t)
        value = None if price is None else a["quantity"] * float(price)
        rows.append({"ticker": t, "quantity": a["quantity"], "avg_cost": a["cost"] / a["quantity"], "price": price, "value": value,
                     "pnl_pct": None if value is None or a["cost"] <= 0 else value / a["cost"] - 1})
    total = sum(r["value"] for r in rows if r["value"] is not None)
    for r in rows:
        r["weight"] = None if not total or r["value"] is None else r["value"] / total
    return sorted(rows, key=lambda r: -(r["value"] or 0))


def portfolio_series(positions: list, prices: dict) -> tuple:
    """지금 비중을 계속 유지했다고 놓은 포트폴리오의 로그 가격과 빠진 종목. 이력이 짧은 종목은 빼고 비중을 다시 맞춘다."""
    use, dropped = {}, []
    for p in positions:
        s = prices.get(p["ticker"])
        if p.get("weight") and s is not None and s.dropna().shape[0] >= MIN_PORTFOLIO_DAYS:
            use[p["ticker"]] = (float(p["weight"]), s.dropna())
        elif p.get("weight"):
            dropped.append(p["ticker"])
    if not use:
        return None, dropped
    rets = pd.concat({t: np.expm1(s.diff()) for t, (_, s) in use.items()}, axis=1).dropna()
    if len(rets) < MIN_PORTFOLIO_DAYS:
        return None, dropped
    w = np.array([use[t][0] for t in rets.columns])
    port = (rets.to_numpy() * (w / w.sum())).sum(axis=1)
    return pd.Series(np.log1p(port).cumsum(), index=rets.index), dropped


def build_snapshot(model: Optional[dict], prices: dict, closes: dict, holdings: list, watch: list, cash: float = 0.0,
                   crash_lines: Optional[list] = None, now: Optional[datetime] = None, lvix: Optional[pd.Series] = None,
                   credit: Optional[pd.Series] = None, term: Optional[pd.Series] = None, ip: Optional[pd.Series] = None) -> dict:
    """판단판 한 장. prices = {티커: 로그 수정 종가}, closes = {티커: 마지막 종가}, lvix = ln 일 단위 VIX(VIX 를 쓰는 모형만),
    credit = 신용 스프레드 BAA10Y(%p, 40판부터), term = 장단기 금리차 T10Y3M(%p, 53판부터), ip = 산업 생산 INDPRO(월, 56판)."""
    now = now or datetime.now(timezone.utc)
    snap: dict = {"generated_at": now.isoformat(timespec="seconds"), "note": NOTE, "crash": crash_lines or [], "market": None,
                  "portfolio": None, "positions": [], "watch": [], "model": None}
    if model is None:
        return snap | {"status": "no_model", "message": f"예측 모형이 아직 없습니다(검증 연구 {MODEL_STUDY} 결과 대기)."}
    mlp = prices.get(MARKET_TICKER)
    if mlp is None or mlp.dropna().empty:
        return snap | {"status": "no_market", "message": "시장(SPY) 가격을 읽지 못했습니다."}
    snap["model"] = {"study": model.get("study"), "data_end": model.get("data_end"), "lab_version": model.get("lab_version"),
                     "smoke": bool(model.get("smoke")),
                     "grades": {name: {k: c.get("grade") for k, c in layer["cells"].items()} for name, layer in model["layers"].items()}}
    if uses_vix(model):
        model = {**model, "lvix": lvix}
        snap["model"]["vix_known"] = lvix is not None
    if uses_regime(model):
        reg = market_regime35(model, mlp, model.get("lvix"))
        model = {**model, "regime35": reg}
        if uses_credit(model):
            cs = credit_ratio_now(credit, mlp.dropna().index[-1])
            model["credit40"] = cs
            snap["model"]["credit"] = {"ratio": _num(cs), "last": None if credit is None or credit.dropna().empty else str(pd.Timestamp(credit.dropna().index[-1]).date())}
            if model.get("lab_version") in ("desk-engine-lab/v48", "desk-engine-lab/v53", "desk-engine-lab/v56", "desk-engine-lab/v58", "desk-engine-lab/v59", "desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77"):   # 48판: 층마다 바탕 창(업종 756일·종목 252일)
                model["credit48"] = {k: credit_ratio_now(credit, mlp.dropna().index[-1], *w) for k, w in credit_windows48(model).items()}
                snap["model"]["credit"]["by_layer"] = {k: _num(v) for k, v in model["credit48"].items()}
            c0 = dict(model.get("credit48") or {})                                     # 58판: g 를 곱하기 전 c̃(신용 확인용)
            if uses_term(model):                                                       # 53판: 층마다 c̃ 에 금리차 배율 g(역전 뒤 다시 가팔라진 때만; c̃ 를 모르면 그대로 모름)
                mult, (tw, tm) = term_rule53(model)
                st = term_steep53(model)
                g = {k: term_mult_now(term, mlp.dropna().index[-1], mu, tw, tm, st) for k, mu in mult.items()}
                model["credit48"] = {k: v * g.get(k, 1.0) for k, v in model["credit48"].items()}
                snap["model"]["term"] = {"mult": {k: _num(v) for k, v in g.items()}, "steep": st,
                                         "last": None if term is None or term.dropna().empty else str(pd.Timestamp(term.dropna().index[-1]).date())}
            if uses_ip(model):                                                         # 56판: 층마다 c̃·g 에 산업 생산 배율 h(h > 1 이면 c̃ 를 모르는 날도 1·h)
                h = {k: ip_mult_now(ip, mlp.dropna().index[-1], mu) for k, mu in ip_rule56(model).items()}
                if model.get("lab_version") == "desk-engine-lab/v58":                   # 58판: c̃(g 전) ≥ confirm_cs 인 날만 h(c̃ 를 모르면 1)
                    cut = confirm_rule58(model)
                    h = {k: float(lab58().confirm_mult(np.array([v]), np.array([c0.get(k, math.nan)], float), cut)[0]) for k, v in h.items()}
                td = None
                if model.get("lab_version") in ("desk-engine-lab/v59", "desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77"):   # 59판(63·64·65판도): SPY 로그 종가 < 직전 200일 평균인 날만 h(추세를 모르면 1)
                    td = trend_down_now(mlp, mlp.dropna().index[-1], *trend_rule59(model))
                    h = {k: float(lab59().trend_confirm(np.array([v]), np.array([td]))[0]) for k, v in h.items()}
                model["credit48"] = {k: float(lab56().ip_cs(np.array([v], float), np.array([h.get(k, 1.0)]))[0]) for k, v in model["credit48"].items()}
                calm = None
                if model.get("lab_version") in ("desk-engine-lab/v63", "desk-engine-lab/v64", "desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77"):   # 63판: SPY 가 200일 평균 이상인 날 종목 c̃·g·h 에 q(꺾였거나 모르면 1; c̃ 를 모르면 1·q), 64판은 업종 c̃ 에도
                    v = model.get("lab_version")
                    rule = calm_rule65(model) if v in ("desk-engine-lab/v65", "desk-engine-lab/v68", "desk-engine-lab/v70", "desk-engine-lab/v72", "desk-engine-lab/v73", "desk-engine-lab/v74", "desk-engine-lab/v76", "desk-engine-lab/v77") else calm_rule64(model) if v == "desk-engine-lab/v64" else calm_rule63(model)   # 65판은 q 1/1.1
                    calm = {k: float(lab63().calm_mult(np.array([td]), q)[0]) for k, q in rule.items()}
                    model["credit48"] = {k: float(lab63().ip_cs(np.array([v], float), np.array([calm.get(k, 1.0)]))[0]) for k, v in model["credit48"].items()}
                snap["model"]["industrial"] = {"mult": {k: _num(v) for k, v in h.items()},
                                               "last": None if ip is None or ip.dropna().empty else str(pd.Timestamp(ip.dropna().index[-1]).date())}
                if td is not None:                                                     # 59판: 그날 SPY 추세(1 = 200일 평균 아래, 0 = 위, None = 모름)
                    snap["model"]["industrial"]["trend_down"] = _num(td)
                if calm is not None:                                                   # 63판: 그날 층마다 시장 평온 배율
                    snap["model"]["industrial"]["calm"] = {k: _num(v) for k, v in calm.items()}
        k = lab35().HORIZONS.index(63)
        snap["model"]["regime"] = None if reg is None else {"date": reg["date"], "n_origins": reg["n_origins"],
                                                            "kr_63": _num(reg["kr"][k]), "ks_63": _num(reg["ks"][k])}
    if side_by_side(model):
        snap["model"]["compare"] = "ENS1"
        snap["model"]["grades_vs_v1"] = {name: {k: c.get("grade_vs_v1") for k, c in layer["cells"].items()}
                                         for name, layer in model["layers"].items()}
    snap["market"] = sheet(model, MARKET_TICKER, mlp, None)
    snap["asof"] = snap["market"].get("asof")
    positions = aggregate_holdings(holdings, closes)
    held = {p["ticker"] for p in positions}
    total = sum(p["value"] for p in positions if p["value"] is not None)
    for p in positions:
        s = prices.get(p["ticker"])
        sh = {"ticker": p["ticker"], "error": "가격을 읽지 못함", "flags": []} if s is None else sheet(model, p["ticker"], s, mlp)
        sh["position"] = p
        r63 = next((r for r in sh.get("horizons", []) if r["h"] == 63), None)
        if r63 and p["value"] is not None:
            sh["position"] = p | {"bad_case_63": p["value"] * r63["q"][0]}
        if p.get("weight") and p["weight"] >= 0.25:
            sh["flags"] = sh.get("flags", []) + [f"비중 {p['weight']:.0%}"]
        _stale(sh, snap["asof"])
        snap["positions"].append(sh)
    for t in watch:
        t = str(t).upper().strip()
        if not t or t in held or t == MARKET_TICKER:
            continue
        s = prices.get(t)
        sh = {"ticker": t, "error": "가격을 읽지 못함", "flags": []} if s is None else sheet(model, t, s, mlp)
        _stale(sh, snap["asof"])
        snap["watch"].append(sh)
    if positions and total:
        plp, dropped = portfolio_series(positions, prices)
        if plp is not None:
            ps = sheet(model, PORTFOLIO_KEY, plp, mlp)
            ps["value"], ps["cash"], ps["dropped"] = total, float(cash or 0), dropped
            r63 = next((r for r in ps.get("horizons", []) if r["h"] == 63), None)
            if r63:
                ps["bad_case_63"] = total * r63["q"][0]
            snap["portfolio"] = ps
        else:
            snap["portfolio"] = {"ticker": PORTFOLIO_KEY, "error": "보유 종목의 가격 이력이 짧아 포트폴리오 예측을 만들지 못함",
                                 "value": total, "cash": float(cash or 0), "dropped": dropped, "flags": []}
    return snap | {"status": "ok"}


def _stale(sh: dict, asof: Optional[str]) -> None:
    if asof and sh.get("asof") and (pd.Timestamp(asof) - pd.Timestamp(sh["asof"])).days > STALE_DAYS:
        sh["flags"] = sh.get("flags", []) + [f"가격이 {sh['asof']} 에서 멈춤"]


# ---------------------------------------------------------------- 저장
def history_rows(snap: dict) -> list:
    """나중에 실제 결과와 맞춰 볼 수 있게 남기는 예측 기록(자산·기준일마다 한 줄)."""
    rows = []
    for sh in [snap.get("market"), snap.get("portfolio")] + list(snap.get("positions", [])) + list(snap.get("watch", [])):
        if not sh or not sh.get("horizons"):
            continue
        row = {"asof": sh["asof"], "ticker": sh["ticker"], "layer": sh["layer"], "model": (snap.get("model") or {}).get("study"),
               "horizons": [_hist_h(r) for r in sh["horizons"]]}
        if any("v1" in r for r in sh["horizons"]):         # 3판 이상: 어떤 엔진의 기록인지와 같은 자리의 1판 앙상블(비교 기록)
            row["lab_version"] = (snap.get("model") or {}).get("lab_version")
        rows.append(row)
    return rows


def _hist_h(r: dict) -> dict:
    out = {"h": r["h"], "q": [round(v, 5) for v in r["q"]], "p": {k: round(v, 4) for k, v in r["p"].items()}}
    if "v1" in r:
        out["v1"] = {"q": None if r["v1"]["q"] is None else [round(v, 5) for v in r["v1"]["q"]],
                     "p": {k: round(v, 4) for k, v in r["v1"]["p"].items()}}
    return out


def write_snapshot(snap: dict, out_dir: Path = OUT_DIR) -> int:
    """latest.json 을 바꿔 쓰고, 아직 없는 (기준일, 자산) 예측을 history.jsonl 에 덧붙인다. 덧붙인 줄 수를 돌려준다."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / (SNAPSHOT_NAME + ".tmp")
    tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(out_dir / SNAPSHOT_NAME)
    hist = out_dir / HISTORY_NAME
    seen = set()
    try:
        for line in hist.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                seen.add((r["asof"], r["ticker"]))
            except (ValueError, KeyError):
                continue
    except OSError:
        pass
    new = [r for r in history_rows(snap) if (r["asof"], r["ticker"]) not in seen]
    if new:
        with hist.open("a", encoding="utf-8") as f:
            for r in new:
                f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return len(new)


def read_history(out_dir: Path = OUT_DIR) -> list:
    rows = []
    try:
        lines = (Path(out_dir) / HISTORY_NAME).read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def score_history(rows: list, prices: dict) -> dict:
    """실전 기록 채점: 기간이 다 지난 예측을 실제 결과와 맞춘다(기간별 건수, 10~90% 범위 적중률, 사건 확률의 브라이어 점수와 실제 빈도).

    포트폴리오 전체 줄은 그때의 비중을 다시 만들 수 없어 채점하지 않는다. 겹치는 날짜의 예측은 독립이 아니라 건수만큼의 근거는 아니다."""
    m = lab()
    mlp = prices.get(MARKET_TICKER)
    acc: dict = {}
    pending = 0
    for row in rows:
        s = prices.get(row.get("ticker"))
        if s is None or row.get("ticker") == PORTFOLIO_KEY:
            continue
        s = s.dropna()
        pos = int(s.index.searchsorted(pd.Timestamp(row["asof"]), side="right")) - 1
        if pos < 0 or str(pd.Timestamp(s.index[pos]).date()) != row["asof"]:
            continue
        for r in row.get("horizons", []):
            h = int(r["h"])
            if pos + h >= len(s):
                pending += 1
                continue
            ret = float(s.iloc[pos + h] - s.iloc[pos])
            mn = float(s.iloc[pos + 1:pos + h + 1].min() - s.iloc[pos])
            truth = {"up": ret > 0, "dd15": mn <= m.DD_LOG}
            if mlp is not None and "beat" in r.get("p", {}):
                mm = mlp.dropna().reindex(s.index).ffill()
                if math.isfinite(mm.iloc[pos + h]) and math.isfinite(mm.iloc[pos]):
                    truth["beat"] = ret > float(mm.iloc[pos + h] - mm.iloc[pos])
            a = acc.setdefault(h, {"n": 0, "inside": 0, "events": {}})
            a["n"] += 1
            a["inside"] += int(r["q"][0] <= math.expm1(ret) <= r["q"][4])
            for ev, p in r.get("p", {}).items():
                if ev in truth:
                    e = a["events"].setdefault(ev, {"n": 0, "brier": 0.0, "hits": 0, "p_sum": 0.0})
                    e["n"] += 1
                    e["brier"] += (p - float(truth[ev])) ** 2
                    e["hits"] += int(truth[ev])
                    e["p_sum"] += p
            v1 = r.get("v1")
            if v1:                                              # 같은 자리의 1판 앙상블과 짝지어 비교(3판 이상 기록만)
                c = a.setdefault("vs_v1", {"n": 0, "pinball": 0.0, "pinball_v1": 0.0, "events": {}})
                y = math.expm1(ret)
                if v1.get("q"):
                    c["n"] += 1
                    c["pinball"] += _pinball(y, r["q"])
                    c["pinball_v1"] += _pinball(y, v1["q"])
                for ev, p1 in (v1.get("p") or {}).items():
                    if ev in truth and ev in r.get("p", {}):
                        e = c["events"].setdefault(ev, {"n": 0, "brier": 0.0, "brier_v1": 0.0})
                        e["n"] += 1
                        e["brier"] += (r["p"][ev] - float(truth[ev])) ** 2
                        e["brier_v1"] += (p1 - float(truth[ev])) ** 2
    out = {"pending": pending, "horizons": []}
    for h in sorted(acc):
        a = acc[h]
        row = {"h": h, "n": a["n"], "coverage80": a["inside"] / a["n"],
               "events": {ev: {"n": e["n"], "brier": e["brier"] / e["n"], "freq": e["hits"] / e["n"], "mean_p": e["p_sum"] / e["n"]}
                          for ev, e in a["events"].items()}}
        c = a.get("vs_v1")
        if c:
            row["vs_v1"] = {"n": c["n"], "pinball": c["pinball"] / c["n"] if c["n"] else None,
                            "pinball_v1": c["pinball_v1"] / c["n"] if c["n"] else None,
                            "events": {ev: {"n": e["n"], "brier": e["brier"] / e["n"], "brier_v1": e["brier_v1"] / e["n"]}
                                       for ev, e in c["events"].items()}}
        out["horizons"].append(row)
    return out


def _pinball(y: float, q: list) -> float:
    """분위수 5개(10·25·50·75·90%)의 평균 핀볼 손실(단순 수익 기준)."""
    return sum(max(t * (y - v), (t - 1) * (y - v)) for t, v in zip((0.1, 0.25, 0.5, 0.75, 0.9), q)) / len(q)


def read_snapshot(out_dir: Path = OUT_DIR) -> Optional[dict]:
    try:
        return json.loads((Path(out_dir) / SNAPSHOT_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
