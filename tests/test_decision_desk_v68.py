"""판단판 68판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v68), lab_version 으로 엔진 고르기, 확률은 65판 그대로(같은 c̃_eff), 업종·종목 분위수 폭만 국면 배율 s = √(w·κ² + 1 − w) ** 0.5(model.json q_rule.pow) — 연구 q_ratio·regime_quantiles, 화면 설명."""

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


def test_setting_is_v68():
    assert dd.MODEL_STUDY in ("desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2027-01-02 판단판은 77판(tests/test_decision_desk_v77.py)
    v68 = {"lab_version": "desk-engine-lab/v68"}
    assert dd.engine_of(v68)[1] is dd._predict_v68
    assert dd.side_by_side(v68) and dd.uses_regime(v68) and dd.uses_credit(v68) and dd.uses_term(v68) and dd.uses_ip(v68)
    assert dd._regime_lab(v68) is dd.lab68() and dd.lab68().QW_POW == 0.5 and (dd.lab68().W_REG_IND, dd.lab68().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v68) == {"industry": (756, 600), "stock": (252, 200)} and dd.term_rule53(v68) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.ip_rule56(v68) == {"industry": 1.0, "stock": 1.2} and dd.trend_rule59(v68) == (200, 200, 10) and dd.calm_rule65(v68) == {"industry": 1.0 / 1.1, "stock": 1.0 / 1.1}


def test_model_has_q_rule(world68):
    assert world68["model"]["lab_version"] == "desk-engine-lab/v68" and world68["model"]["q_rule"]["pow"] == 0.5


def test_prediction_keeps_v65_probabilities_and_scales_quantiles(world68):
    model = {**world68["model"], "lvix": world68["lvix"]}
    mlp = world68["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world68["lvix"]), credit48={"industry": 1.4, "stock": 1.6})
    m = dd.lab68()
    seen = 0
    for layer, s in (("stock", world68["prices"]["T0"]), ("industry", world68["prices"]["T1"])):
        if layer not in model["layers"]:                                                             # 작은 가짜 모형에 없는 층은 건너뛴다
            continue
        f68 = dd._predict_v68(model, layer, s, mlp, "X")
        f65 = dd._predict_v65(model, layer, s, mlp, "X")
        assert np.allclose(f68["p"], f65["p"], equal_nan=True)                                       # 확률은 65판 그대로
        q5, q8 = np.asarray(f65["q"], float), np.asarray(f68["q"], float)
        assert np.allclose(q8[:, 2], q5[:, 2]) and (np.diff(q8, axis=-1) >= -1e-9).all()             # 중앙값 그대로, 순서 유지
        ratio = (q8[:, -1] - q8[:, 0]) / (q5[:, -1] - q5[:, 0])
        assert (ratio > 1.0 - 1e-9).all() and (ratio > 1.0).any()                                     # c̃ 가 넓으면 폭이 넓어진다
        f0 = dd._predict_v68({**model, "q_rule": {"pow": 0.0}}, layer, s, mlp, "X")
        assert np.allclose(f0["q"], q5)                                                               # 지수 0 이면 65판 분위수
        seen += 1
    assert seen >= 1


def test_page_explains_v68():
    assert desk_page.HOW_TO_BY_LAB["desk-engine-lab/v68"][0][0] == "68판 모형으로 읽는 중" and "수익 범위" in desk_page.HOW_TO_BY_LAB["desk-engine-lab/v68"][0][1]
