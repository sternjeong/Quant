"""판단판 76판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v76), lab_version 으로 엔진 고르기, 확률은 74판 그대로, 분위수 폭은 74판 s 에 종목 위쪽만 좁히지 않음(model.json q_rule.hi_frac), 화면 설명."""

from __future__ import annotations

import importlib.util
import math
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from core import decision_desk as dd
from hub import desk_page


def _mod(name, rel):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, dd.PROJECT_ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


t68 = _mod("desk_engine_v68_tests", "tests/test_desk_engine_v68.py")     # 작은 가짜 68판 모형(전 경로)을 빌려 쓴다
small = t68.small


def _ip_down(asof) -> pd.Series:
    """기준일에 아는 가장 최근 달(기준일 달 − 2)의 산업 생산이 1년 전보다 낮은 월 시계열."""
    last = pd.Timestamp(asof).to_period("M") - 2
    idx = pd.period_range(end=last, periods=24, freq="M").to_timestamp(how="start")
    v = pd.Series(100.0, index=idx)
    v.iloc[-1] = 95.0
    return v


def _credit(idx, last: float) -> pd.Series:
    """평소 1%p, 마지막 날만 last — 종목 c̃(252일 바탕) = last."""
    c = pd.Series(1.0, index=idx)
    c.iloc[-1] = last
    return c


@pytest.fixture(scope="module")
def world68(small):
    d = small[0]
    m, assets = t68.t6._panel()
    lv = t68.t6._lvix(m)
    prices = {"SPY": m, **{f"T{k}": lp for k, lp in enumerate(assets.values())}}
    closes = {t: float(math.exp(s.iloc[-1])) for t, s in prices.items()}
    return {"dir": d / "o", "prices": prices, "closes": closes, "lvix": lv, "term": pd.Series(1.0, index=m.index),   # 역전 없음 — g = 1
            "ip": _ip_down(m.index[-1]), "model": dd.load_model(d / "o")}


def _snap(w, credit, ip="same"):
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], w["prices"], w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 31, tzinfo=timezone.utc), lvix=w["lvix"], credit=credit, term=w["term"],
                             ip=w["ip"] if ip == "same" else ip)


def _dd63(snap) -> float:
    return next(r for r in snap["positions"][0]["horizons"] if r["h"] == 63)["p"]["dd15"]


def _mlp_trend(m: pd.Series, down: bool) -> pd.Series:
    """마지막 날 값만 바꿔 200일 평균보다 확실히 낮게(down) 또는 높게 만든 SPY 로그 종가."""
    x = m.copy()
    avg = x.iloc[-200:].mean()
    x.iloc[-1] = avg - 0.5 if down else avg + 0.5
    return x


def _snap_m(w, mlp, credit, ip="same"):
    prices = {**w["prices"], "SPY": mlp}
    holdings = [{"ticker": "T0", "quantity": 10, "purchase_price": 0.5}]
    return dd.build_snapshot(w["model"], prices, w["closes"], holdings, ["T1"], cash=5.0, crash_lines=[],
                             now=datetime(2026, 12, 31, tzinfo=timezone.utc), lvix=w["lvix"], credit=credit, term=w["term"],
                             ip=w["ip"] if ip == "same" else ip)


def test_setting_is_v76():
    assert dd.MODEL_STUDY in ("desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2027-01-02 판단판은 77판(tests/test_decision_desk_v77.py)
    v76 = {"lab_version": "desk-engine-lab/v76"}
    assert dd.engine_of(v76)[1] is dd._predict_v76
    assert dd.side_by_side(v76) and dd.uses_regime(v76) and dd.uses_credit(v76) and dd.uses_term(v76) and dd.uses_ip(v76)
    m = dd.lab76()
    assert dd._regime_lab(v76) is m and (m.QW_POW_IND_NARROW, m.QW_POW_STK, m.QW_HI_FRAC_STK) == (1.5, 1.0, 0.0)
    assert dd.credit_windows48(v76) == {"industry": (756, 600), "stock": (252, 200)} and dd.term_rule53(v76) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.ip_rule56(v76) == {"industry": 1.0, "stock": 1.2} and dd.trend_rule59(v76) == (200, 200, 10) and dd.calm_rule65(v76) == {"industry": 1.0 / 1.1, "stock": 1.0 / 1.1}


def test_q_rule76_reads_hi_frac():
    m = dd.lab76()
    model = {"q_rule": {"pow": {"industry": 1.5, "stock": 1.0}, "cap": {"industry": 1.0, "stock": 1.0}, "hi_frac": {"industry": None, "stock": 0.0}}}
    assert dd.q_rule76(model, "industry", m) == (1.5, 1.0, None) and dd.q_rule76(model, "stock", m) == (1.0, 1.0, 0.0)
    assert dd.q_rule76({}, "industry", m) == (1.5, 1.0, None) and dd.q_rule76({}, "stock", m) == (1.0, 1.0, 0.0)   # 없으면 연구 상수


def test_prediction_keeps_stock_upper_side(world68):
    qr = {"pow": {"industry": 1.5, "stock": 1.0}, "cap": {"industry": 1.0, "stock": 1.0}}
    model = {**world68["model"], "lvix": world68["lvix"], "lab_version": "desk-engine-lab/v76", "q_rule": {**qr, "hi_frac": {"industry": None, "stock": 0.0}}}
    mlp = world68["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world68["lvix"]), credit48={"industry": 0.6, "stock": 0.6})   # c̃ 가 낮으면(평온) 좁힌다
    seen = 0
    for layer, s in (("stock", world68["prices"]["T0"]), ("industry", world68["prices"]["T1"])):
        if layer not in model["layers"]:                                                             # 작은 가짜 모형에 없는 층은 건너뛴다
            continue
        f76 = dd._predict_v76(model, layer, s, mlp, "X")
        f74 = dd._predict_v74({**model, "q_rule": qr}, layer, s, mlp, "X")
        f6 = dd._predict_v68({**model, "q_rule": {"pow": 0.0}}, layer, s, mlp, "X")
        assert np.allclose(f76["p"], f74["p"], equal_nan=True)                                       # 확률은 74판 그대로
        q6_, q4, q6 = np.asarray(f76["q"], float), np.asarray(f74["q"], float), np.asarray(f6["q"], float)
        if layer == "industry":
            assert np.allclose(q6_, q4)                                                              # 업종은 74판과 같다
        else:
            assert np.allclose(q6_[:, :3], q4[:, :3]) and np.allclose(q6_[:, 3:], q6[:, 3:])          # 아래쪽·중앙값은 74판, 위쪽은 6판 그대로
        seen += 1
    assert seen >= 1


def test_page_explains_v76():
    assert desk_page.HOW_TO_BY_LAB["desk-engine-lab/v76"][0][0] == "76판 모형으로 읽는 중" and "위쪽" in desk_page.HOW_TO_BY_LAB["desk-engine-lab/v76"][0][1]
