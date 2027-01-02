"""판단판 58판 모형 읽기 — 설정(MODEL_STUDY = desk-engine-v58), lab_version 으로 엔진 고르기, 신용 확인 문턱(model.json regime_rule.industrial_rule.confirm_cs),
종목 층 h 는 그날 c̃(g 를 곱하기 전) ≥ 문턱인 날만(연구 confirm_mult — c̃ 를 모르면 1, 56판과 다름), V58 확률 = 연구 실시간 경로(층마다 c̃·g·h), 화면 설명."""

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


t58 = _mod("desk_engine_v58_tests", "tests/test_desk_engine_v58.py")     # 작은 가짜 58판 모형(전 경로)을 빌려 쓴다
small = t58.small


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
def world58(small):
    d = small[0]
    m, assets = t58.t6._panel()
    lv = t58.t6._lvix(m)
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


def test_setting_is_v58():
    assert dd.MODEL_STUDY in ("desk-engine-v58", "desk-engine-v59", "desk-engine-v63", "desk-engine-v64", "desk-engine-v65", "desk-engine-v68", "desk-engine-v70", "desk-engine-v72", "desk-engine-v73", "desk-engine-v74", "desk-engine-v76", "desk-engine-v77") and dd.MODEL_DIR.name == dd.MODEL_STUDY   # 2026-12-31 판단판은 77판(tests/test_decision_desk_v77.py)
    v58 = {"lab_version": "desk-engine-lab/v58"}
    assert dd.engine_of(v58)[1] is dd._predict_v58
    assert dd.side_by_side(v58) and dd.uses_regime(v58) and dd.uses_credit(v58) and dd.uses_term(v58) and dd.uses_ip(v58)
    assert dd._regime_lab(v58) is dd.lab58() and (dd.lab58().W_REG_IND, dd.lab58().W_REG_STK) == (0.65, 0.9)
    assert dd.credit_windows48(v58) == {"industry": (756, 600), "stock": (252, 200)} and dd.term_rule53(v58) == ({"industry": 1.0, "stock": 1.2}, (252, 200))
    assert dd.ip_rule56(v58) == {"industry": 1.0, "stock": 1.2} and dd.confirm_rule58(v58) == 1.0 == dd.lab58().IP_CONFIRM_CS
    assert dd.confirm_rule58({"regime_rule": {"industrial_rule": {"confirm_cs": 1.1}}}) == 1.1


def test_model_has_confirm_rule(world58):
    assert world58["model"]["lab_version"] == "desk-engine-lab/v58"
    assert dd.ip_rule56(world58["model"]) == {"industry": 1.0, "stock": 1.2} and dd.confirm_rule58(world58["model"]) == 1.0


def test_prediction_uses_layer_credit(world58):
    model = {**world58["model"], "lvix": world58["lvix"]}
    mlp = world58["prices"]["SPY"]
    model.update(regime35=dd.market_regime35(model, mlp, world58["lvix"]), credit48={"industry": 1.1, "stock": 1.3 * 1.2})
    s = world58["prices"]["T0"]
    seen, real = {}, dd._predict_regime
    dd._predict_regime = lambda model_, layer_, s_, mlp_, m_, cs_, wreg_=None: seen.setdefault(layer_, (cs_, wreg_, m_))
    try:
        dd._predict_v58(model, "industry", s, mlp, "X"), dd._predict_v58(model, "stock", s, mlp, "X")
    finally:
        dd._predict_regime = real
    assert seen["industry"][:2] == (1.1, 0.65) and seen["stock"][:2] == (1.3 * 1.2, 0.9) and seen["stock"][2] is dd.lab58()
    f58 = dd._predict_v58(model, "stock", s, mlp, "X")
    f56 = dd._predict_v56(model, "stock", s, mlp, "X")
    assert np.allclose(f58["p"], f56["p"], equal_nan=True) and np.allclose(f58["q"], f56["q"])       # 같은 c̃·g·h 면 56판 계산과 같다


def test_snapshot_ip_only_when_credit_confirms(world58):
    idx = world58["prices"]["SPY"].index
    wide, tight = _credit(idx, 1.5), _credit(idx, 0.8)
    on = _snap(world58, wide)
    assert on["status"] == "ok" and on["model"]["lab_version"] == "desk-engine-lab/v58"
    assert on["model"]["credit"]["by_layer"]["stock"] == pytest.approx(1.5)
    assert on["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.2}                      # 스프레드가 넓음 — 신용이 확인
    off = _snap(world58, tight)
    assert off["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.0}                     # 스프레드가 좁음 — h 를 걸지 않음
    nc = _snap(world58, None)
    assert nc["model"]["industrial"]["mult"] == {"industry": 1.0, "stock": 1.0}                      # c̃ 를 모르면 1(56판은 1·h)
    assert "credit48" not in world58["model"] and "regime35" not in world58["model"]                  # 받은 모형을 바꾸지 않는다
    assert _dd63(on) > _dd63(_snap(world58, wide, ip=None))                                            # 확인된 날 산업 생산이 줄면 종목 낙폭 확률이 오른다
    assert _dd63(off) == pytest.approx(_dd63(_snap(world58, tight, ip=None)))                         # 확인되지 않으면 산업 생산과 무관
    assert _dd63(nc) == pytest.approx(_dd63(_snap(world58, None, ip=None)))


def test_confirm_matches_research(world58):
    h, c = np.array([1.2, 1.2, 1.2, 1.0]), np.array([1.0, 0.99, np.nan, 1.5])
    assert dd.lab58().confirm_mult(h, c, 1.0).tolist() == [1.2, 1.0, 1.0, 1.0]


def test_how_to_mentions_v58(world58):
    html = desk_page.render_body({"snap": _snap(world58, _credit(world58["prices"]["SPY"].index, 1.5))})
    assert "58판 모형으로 읽는 중" in html and "56판 모형으로 읽는 중" not in html
