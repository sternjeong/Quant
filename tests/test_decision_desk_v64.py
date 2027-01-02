"""판단판 64판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v64), lab_version 으로 엔진 고르기, 시장 평온 배율(model.json regime_rule.industrial_rule.market_calm_industry·market_calm_stock),
업종·종목 층 c̃ 에 SPY 로그 종가 ≥ 직전 200 거래일 평균인 날 q(연구 calm_mult — 꺾였거나 모르면 1), 종목 h 는 59판처럼 추세가 꺾인 날만, V64 확률 = 연구 실시간 경로, 화면 설명."""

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


t64 = _mod("desk_engine_v64_tests", "tests/test_desk_engine_v64.py")     # 작은 가짜 64판 모형(전 경로)을 빌려 쓴다
small = t64.small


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
def world64(small):
    d = small[0]
    m, assets = t64.t6._panel()
    lv = t64.t6._lvix(m)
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


def test_setting_is_v64():
    assert dd.MODEL_STUDY in ("desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2027-01-01 판단판은 77판(tests/test_decision_desk_v77.py)
    v64 = {"lab_version": "desk-engine-lab/v64"}
    assert dd.engine_of(v64)[1] is dd._predict_v64
    assert dd.side_by_side(v64) and dd.uses_regime(v64) and dd.uses_credit(v64) and dd.uses_term(v64) and dd.uses_ip(v64)
    assert dd._regime_lab(v64) is dd.lab64() and (dd.lab64().W_REG_IND, dd.lab64().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v64) == {"industry": (756, 600), "stock": (252, 200)} and dd.term_rule53(v64) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.ip_rule56(v64) == {"industry": 1.0, "stock": 1.2} and dd.trend_rule59(v64) == (200, 200, 10)
    assert dd.calm_rule64(v64) == {"industry": 1.0 / 1.05, "stock": 1.0 / 1.05}
    assert dd.calm_rule64({"regime_rule": {"industrial_rule": {"market_calm_industry": 0.9, "market_calm_stock": 0.8}}}) == {"industry": 0.9, "stock": 0.8}
    assert dd.calm_rule63(v64) == {"industry": 1.0, "stock": 1.0 / 1.05}                              # 63판 규칙은 그대로


def test_model_has_calm_rule(world64):
    assert world64["model"]["lab_version"] == "desk-engine-lab/v64"
    c = dd.calm_rule64(world64["model"])
    assert c["industry"] == pytest.approx(1.0 / 1.05, abs=1e-6) and c["stock"] == pytest.approx(1.0 / 1.05, abs=1e-6) and dd.trend_rule59(world64["model"]) == (200, 200, 10)


def test_prediction_uses_layer_credit(world64):
    model = {**world64["model"], "lvix": world64["lvix"]}
    mlp = world64["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world64["lvix"]), credit48={"industry": 1.1 / 1.05, "stock": 1.3 / 1.05})
    for layer, s in (("stock", world64["prices"]["T0"]), ("industry", world64["prices"]["T1"])):
        if layer not in model["layers"]:                                                             # 작은 가짜 모형에 없는 층은 건너뛴다
            continue
        f64 = dd._predict_v64(model, layer, s, mlp, "X")
        f63 = dd._predict_v63(model, layer, s, mlp, "X")
        assert np.allclose(f64["p"], f63["p"], equal_nan=True) and np.allclose(f64["q"], f63["q"])   # 같은 c̃_eff 면 63판 계산과 같다


def test_snapshot_calm_on_both_layers_only_when_market_is_up(world64):
    m = world64["prices"]["SPY"]
    c = _credit(m.index, 1.3)
    dn, up = _mlp_trend(m, True), _mlp_trend(m, False)
    calm = _snap_m(world64, up, c)
    assert calm["status"] == "ok" and calm["model"]["lab_version"] == "desk-engine-lab/v64"
    q = calm["model"]["industrial"]["calm"]
    assert q["industry"] == pytest.approx(1.0 / 1.05, abs=1e-6) and q["stock"] == pytest.approx(1.0 / 1.05, abs=1e-6)
    assert calm["model"]["industrial"]["trend_down"] == 0.0 and calm["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.0}   # 시장이 위면 h 는 1(59판)
    down = _snap_m(world64, dn, c)
    assert down["model"]["industrial"]["calm"] == {"industry": 1.0, "stock": 1.0} and down["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.2}
    assert "credit48" not in world64["model"] and "regime35" not in world64["model"]                  # 받은 모형을 바꾸지 않는다
    m63 = {**world64["model"], "lab_version": "desk-engine-lab/v63"}
    w63 = {**world64, "model": m63}
    s63 = _snap_m(w63, up, c)
    assert s63["model"]["industrial"]["calm"]["industry"] == 1.0                                       # 63판은 업종에 곱하지 않는다
    assert _dd63(calm) == pytest.approx(_dd63(s63))                                                    # 종목(보유 종목)은 63판 그대로
    assert _dd63(down) == pytest.approx(_dd63(_snap_m(w63, dn, c)))                                   # 꺾인 날도 63판 그대로
    html = desk_page.render_body({"snap": calm})
    assert "64판 모형으로 읽는 중" in html and "63판 모형으로 읽는 중" not in html
