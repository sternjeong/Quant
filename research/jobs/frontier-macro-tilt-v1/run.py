"""frontier-macro-tilt-v1 — 거시 국면으로 고른 팩터 기울이기 (사전 등록 2026-12-02, 가설 H-005).

`profit-tilt-v1`(2026-11-11)은 **고정** 기울이기 네 개(대형 고수익성·대형 보수적 투자·싸고 돈 잘 버는 회사·가치+수익성)를
팔지 않는 적립 계좌로 재서 **0/4 FAIL** 이었다. 그 연구의 표에서 반복된 무늬는 '없다'가 아니라 **'자리를 바꾼다'** 였다 —
반쪽마다 부호가 뒤집힌다. 이 저장소의 실패 무늬는 거의 전부 이것(2008 전후 소멸·반쪽마다 부호 변경)이다.

그래서 남은 질문 하나: **바뀌는 시점을 그때 공개된 거시 정보로 미리 알 수 있나.**
가격에서 뽑은 국면(추세·변동성·상관·대형주 쏠림)은 이미 다 실패했다(regime-playbook-v1~v4 · combo-regime-switch-v1 ·
momentum-decay-regime-v1). 아직 묻지 않은 것은 **가격이 아닌 정보**다: 장단기 금리차와 인플레 추세.
둘 다 1920~40년대부터 있고 개정이 거의 없어 '그 시점 판정'이 가능하다(발표 지연을 넣는다).

왜 이 설계가 플레이북 계열과 다른가(중요):
  플레이북(regime-playbook-v1)의 세전 +4.1%p 중 약 3%p 가 **국면이 바뀔 때 파는 양도세**로 샜다.
  이 연구는 **팔지 않는 적립 계좌**다 — 국면이 바뀌면 **새로 들어오는 돈의 방향만** 바뀌고 이미 산 것은 끝까지 들고 간다.
  그래서 교체 세금·교체 비용이 **구조적으로 0** 이다. 플레이북을 죽인 누수가 없는 유일한 국면 설계다.

묻는 것(판정 3개):
  R_TERM   — 장단기차(Moody's AAA − 단기금리) 국면 2개마다 메뉴 5개 중 선택 반쪽 승자를 들고 간다
  R_INFL   — 인플레(CPI 전년비) 국면 2개마다 같은 방식
  R_BOTH   — 두 변수 교차 4국면마다 같은 방식
국면→메뉴 지도는 **선택 반쪽(1963-07~1994-06)에서만** 배우고 **얼려서** 확인 반쪽(1994-07~2024-09)에서 판정한다.
함께(보고만) FIX(선택 반쪽의 고정 최고 메뉴)·CEIL(확인 반쪽 자체에서 고른 사후 천장)·시장을 돌린다.

관문 다섯 개와 위약 검정은 결과를 보기 전에 아래 상수와 SPEC.md 에 고정했고 이후 바꾸지 않는다.
자료·계좌·구간은 `research/jobs/profit-tilt-v1/run.py` 를 **그대로 불러 쓴다**(복사하지 않는다) — 가격 쪽에서
달라지는 것이 하나도 없게 해서, 이 연구와 부모 연구의 차이가 **국면 정보 하나**에서만 나오게 하기 위해서다.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _find_root(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / "core" / "tax_fx.py").exists() and (p / "research" / "jobs").is_dir():
            return p
    raise RuntimeError("저장소 루트를 찾지 못했다")


PROJECT_ROOT = _find_root(Path(__file__).resolve())
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    path = PROJECT_ROOT / rel
    if not path.exists():
        raise RuntimeError(f"필요한 모듈이 없다: {rel}")
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# 부모 연구(가격·계좌·구간)와 공용 실험실을 그대로 불러 쓴다.
PT = _load("profit_tilt_v1", "research/jobs/profit-tilt-v1/run.py")
L = PT.L
from core import research_power as rp  # noqa: E402

# =================================================================================================
# 사전 등록 상수 (결과를 보기 전에 고정 — 이후 바꾸지 않는다)
# =================================================================================================
JOB_ID = "frontier-macro-tilt-v1"
RULES_VERSION = "frontier-macro-tilt-v1/2026-12-02"

MONTHLY_KRW = PT.MONTHLY_KRW          # 매달 10만 원, 팔지 않음 (부모 연구와 같은 계좌)
TILT_FEE = PT.TILT_FEE                # 기울이기 팔은 연 0.25% 보수를 매일 뗀다(시장은 없음)
FIRST_START = PT.FIRST_START          # 1963-07-01 (Ken French OP·INV 자료 시작)
H1_END, H2_START, H2_END = PT.H1_END, PT.H2_START, PT.H2_END   # 1994-06-30 / 1994-07-01 / 2024-09-30
HORIZONS = PT.HORIZONS                # 10·20년, 매달 시작

# 메뉴(결과를 보기 전에 고정, 부모 연구의 자산 그대로 + '시장'). 'M' 이 맨 앞 = 동점이면 시장(보수적).
MENU = ("M", "BV", "BHOP", "BLINV", "VQ")
COL_OF = {c: PT.COLS.index(c) for c in MENU}
LABELS = {"M": "시장", **PT.LABELS}

# 거시 국면 — 그 시점까지 공개된 값만, 확장 중앙값으로 둘로 가른다.
LAG_TERM, LAG_INFL = 1, 2             # 발표 지연(달): 금리·사채 수익률 1, CPI 2
MIN_HIST_MONTHS = 120                 # 중앙값을 말하려면 그 변수의 과거가 10년 이상 있어야 한다
MIN_STATE_DAYS = 252                  # 선택 반쪽에서 한 국면의 날이 1년 미만이면 그 칸은 '시장'
REGIME_ARMS = ("R_TERM", "R_INFL", "R_BOTH")
REPORT_ARMS = ("FIX", "CEIL")
JUDGED = REGIME_ARMS

# 관문 — ①~④ 는 profit-tilt-v1 의 것을 그대로 썼다(부모 연구와 같은 눈금으로 읽기 위해).
WIN_SHARE_MIN, MEDIAN_IRR_MIN, P10_IRR_MIN, MDD_TOL = PT.WIN_SHARE_MIN, PT.MEDIAN_IRR_MIN, PT.P10_IRR_MIN, PT.MDD_TOL
VS_FIX_MIN = 0.003                    # ⑤ 고정 기울이기 대비 세후 IRR 차이 중앙값 ≥ +0.3%p (국면이 보태는 몫)
PLACEBO_P_MAX = 0.05 / len(JUDGED)    # ⑥ 위약 단측 p ≤ 0.0167 (판정 팔 3개 본페로니)
N_PLACEBO, PLACEBO_MIN_SHIFT = 200, 60
SEED = 20261202
JUDGE_CELLS = tuple(f"{h}y|second" for h in HORIZONS)   # 확인 반쪽 10년·20년 두 칸 모두 통과해야 한다
PLACEBO_CELL = f"{HORIZONS[0]}y|second"                 # 위약은 10년 확인 칸에서만 잰다(계산량)
PASS = "MACRO_REGIME_HELPS"

STATE_LABEL = {
    "R_TERM": {0: "장단기차 낮음", 1: "장단기차 높음"},
    "R_INFL": {0: "인플레 낮음", 1: "인플레 높음"},
    "R_BOTH": {0: "장단기차 낮음·인플레 낮음", 1: "장단기차 낮음·인플레 높음",
               2: "장단기차 높음·인플레 낮음", 3: "장단기차 높음·인플레 높음"},
}


# =================================================================================================
# 자료
# =================================================================================================

def mkey(index: pd.DatetimeIndex) -> np.ndarray:
    """날짜 → 달 번호(연 × 12 + 월)."""
    idx = pd.DatetimeIndex(index)
    return np.asarray(idx.year, dtype=np.int64) * 12 + np.asarray(idx.month, dtype=np.int64)


def _by_month(values: np.ndarray, keys: np.ndarray) -> pd.Series:
    s = pd.Series(np.asarray(values, dtype=float), index=np.asarray(keys, dtype=np.int64))
    return s[~s.index.duplicated(keep="last")].sort_index().dropna()


def macro_real() -> dict[str, Any]:
    """장단기차(Moody's AAA − 단기금리, 연율)와 인플레(CPI 전년비). 둘 다 달 단위 원값(발표 지연은 뒤에서 넣는다)."""
    from core import french_factors as ff

    ff3 = ff.load("ff3_daily")
    if ff3 is None or "RF" not in ff3:
        raise RuntimeError("Ken French FF3 일별 자료(RF)를 받지 못함")
    rf_d = ff3["RF"].astype(float).dropna()
    frame = pd.DataFrame({"k": mkey(rf_d.index), "r": rf_d.to_numpy()})
    short = frame.groupby("k")["r"].apply(lambda s: float(np.prod(1.0 + s.to_numpy()) - 1.0)) * 12.0

    md_path = PROJECT_ROOT / "research" / "jobs" / "crash-cycle-lab" / "data" / "moodys_monthly.csv"
    if not md_path.exists():
        raise RuntimeError(f"무디스 월별 스냅숏이 없다: {md_path}")
    md = pd.read_csv(md_path)
    ms = md["month"].astype(str)
    aaa = _by_month(pd.to_numeric(md["AAA"], errors="coerce").to_numpy(dtype=float) / 100.0,
                    ms.str.slice(0, 4).astype(int).to_numpy() * 12 + ms.str.slice(5, 7).astype(int).to_numpy())

    cpi = None
    try:
        from core import fred_data as fd

        got = fd.get_series("CPIAUCSL")
        if got is not None and len(got.dropna()) > 240:
            cpi = got
    except Exception:  # noqa: BLE001 — 캐시 직접 읽기로 내려간다
        cpi = None
    if cpi is None:
        cpath = PROJECT_ROOT / "data" / "cache" / "fred_CPIAUCSL.csv"
        if not cpath.exists():
            raise RuntimeError(f"CPI 자료가 없다: {cpath}")
        cpi = pd.read_csv(cpath, index_col=0, parse_dates=True).iloc[:, 0]
    cpi = pd.to_numeric(cpi, errors="coerce").dropna().sort_index()
    yoy = (cpi / cpi.shift(12) - 1.0).dropna()

    term = (aaa - _by_month(short.to_numpy(), np.asarray(short.index))).dropna()
    infl = _by_month(yoy.to_numpy(), mkey(yoy.index))
    if len(term) < MIN_HIST_MONTHS + 60 or len(infl) < MIN_HIST_MONTHS + 60:
        raise RuntimeError("거시 자료가 너무 짧다")
    return {"TERM": term, "INFL": infl,
            "source": "Moody's AAA 월별 스냅숏(research/jobs/crash-cycle-lab/data) − Ken French 월 RF 연율 · "
                      "FRED CPIAUCSL 전년비(data/cache)"}


def macro_synthetic(last_key: int, seed: int = 5) -> dict[str, Any]:
    """스모크용 가짜 거시(네트워크·파일 없음). 1926-07 부터라 확장 중앙값의 과거가 넉넉하다."""
    keys = np.arange(1926 * 12 + 7, int(last_key) + 1, dtype=np.int64)
    rng = np.random.default_rng(seed)
    out: dict[str, Any] = {}
    for i, name in enumerate(("TERM", "INFL")):
        x = np.zeros(len(keys))
        v = 0.0
        for j in range(len(keys)):
            v = 0.97 * v + float(rng.normal(0.0, 0.3))
            x[j] = v
        out[name] = pd.Series(x * 0.01 + (0.01 if i == 0 else 0.03), index=keys)
    out["source"] = "synthetic macro (smoke)"
    return out


def avail_states(raw: pd.Series, lag: int) -> pd.Series:
    """발표 지연을 넣고(값은 lag 달 뒤부터 쓸 수 있다) 확장 중앙값으로 0/1 국면을 만든다.
    달 M 의 국면은 M 에서 쓸 수 있는 값이 그 전까지 쓸 수 있던 값들의 중앙값보다 큰지로 정한다(미래 정보 없음)."""
    s = pd.Series(raw.to_numpy(dtype=float), index=np.asarray(raw.index, dtype=np.int64) + int(lag)).dropna()
    s = s[~s.index.duplicated(keep="last")].sort_index()
    keys, vals = np.asarray(s.index), s.to_numpy(dtype=float)
    out_k, out_s = [], []
    for i in range(MIN_HIST_MONTHS, len(vals)):
        out_k.append(int(keys[i]))
        out_s.append(1 if vals[i] > float(np.median(vals[:i])) else 0)
    return pd.Series(np.asarray(out_s, dtype=np.int64), index=np.asarray(out_k, dtype=np.int64))


def day_states(month_keys: np.ndarray, values: np.ndarray, day_keys: np.ndarray) -> np.ndarray:
    """달 국면 → 날짜별 국면(없는 달은 −1)."""
    s = pd.Series(np.asarray(values, dtype=float), index=np.asarray(month_keys, dtype=np.int64))
    v = s.reindex(day_keys).to_numpy(dtype=float)
    return np.where(np.isfinite(v), v, -1.0).astype(np.int64)


# =================================================================================================
# 국면 → 메뉴 지도
# =================================================================================================

def learn_map(ex: np.ndarray, states: np.ndarray, mask: np.ndarray) -> dict[int, str]:
    """mask 안에서 국면별로 '시장 대비 일 평균 초과'가 가장 큰 메뉴를 고른다(동점이면 MENU 순서 = 시장 우선)."""
    out: dict[int, str] = {}
    for s in sorted({int(x) for x in np.unique(states[mask]) if int(x) >= 0}):
        m = mask & (states == s)
        if int(m.sum()) < MIN_STATE_DAYS:
            out[s] = MENU[0]
            continue
        sc = np.nanmean(ex[m], axis=0)
        sc = np.where(np.isfinite(sc), sc, -np.inf)
        out[s] = MENU[int(np.argmax(sc))]
    return out


def map_scores(ex: np.ndarray, states: np.ndarray, mask: np.ndarray) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for s in sorted({int(x) for x in np.unique(states[mask]) if int(x) >= 0}):
        m = mask & (states == s)
        sc = np.nanmean(ex[m], axis=0) if int(m.sum()) > 0 else np.full(len(MENU), np.nan)
        out[str(s)] = {"days": int(m.sum()),
                       "ann_excess": {c: (float(sc[i]) * 252.0 if np.isfinite(sc[i]) else None)
                                      for i, c in enumerate(MENU)}}
    return out


def day_cols(states: np.ndarray, mapping: dict[int, str]) -> np.ndarray:
    """날짜별로 그날 들어온 돈이 사는 열(국면을 모르면 시장)."""
    return np.array([COL_OF[mapping.get(int(s), MENU[0])] if int(s) >= 0 else 0 for s in states], dtype=np.int64)


# =================================================================================================
# 계좌 평가
# =================================================================================================

def make_wfn(cols: np.ndarray):
    def wfn(r: int):
        return [(int(cols[int(r)]), 1.0)]
    return wfn


def eval_set(px, cg, days, wins, arm_cols: dict[str, np.ndarray], run=None) -> dict[str, Any]:
    """구간 묶음 하나에서 시장 기준선과 각 팔을 돌리고 관문을 센다."""
    if not wins:
        return {"n_windows": 0}
    if run is not None:
        run.check_time()
    base = [L.weighted_window(px, cg, days, s, e, MONTHLY_KRW, lambda r: [(0, 1.0)]) for s, e in wins]
    res: dict[str, list] = {}
    for arm, cols in arm_cols.items():
        if run is not None:
            run.check_time()
        wfn = make_wfn(cols)
        res[arm] = [L.weighted_window(px, cg, days, s, e, MONTHLY_KRW, wfn) for s, e in wins]
    out: dict[str, Any] = {"n_windows": len(wins),
                           "MKT_irr_median": float(np.nanmedian([x["irr"] for x in base])),
                           "MKT_mdd_median": float(np.nanmedian([x["mdd"] for x in base])),
                           "first_start": str(wins[0][0].date()), "last_end": str(wins[-1][1].date())}
    fix = res.get("FIX")
    for arm, rs in res.items():
        rows = [L.pair_summary(a, b) for a, b in zip(rs, base)]
        v = L.kpi_pairs_verdict(rows, WIN_SHARE_MIN, MEDIAN_IRR_MIN, P10_IRR_MIN)
        v["median_mdd_gap"] = float(np.nanmedian([r["mdd_gap"] for r in rows]))
        v["median_ratio"] = float(np.nanmedian([r["ratio"] for r in rows]))
        v["irr_median"] = float(np.nanmedian([x["irr"] for x in rs]))
        v["checks"]["mdd"] = bool(v["median_mdd_gap"] >= -MDD_TOL)
        if fix is not None and arm != "FIX":
            d = np.array([a["irr"] - f["irr"] for a, f in zip(rs, fix)], dtype=float)
            v["median_diff_irr_vs_fix"] = float(np.nanmedian(d))
            v["share_win_vs_fix"] = float(np.mean([a["terminal"] > f["terminal"] for a, f in zip(rs, fix)]))
            if arm in JUDGED:
                v["checks"]["vs_fix"] = bool(v["median_diff_irr_vs_fix"] >= VS_FIX_MIN)
        v["pass"] = bool(all(v["checks"].values()))
        out[arm] = v
    return out


def median_ratio(res: list[dict], base: list[dict]) -> float:
    r = [a["terminal"] / b["terminal"] for a, b in zip(res, base) if b["terminal"] > 0]
    return float(np.nanmedian(r)) if r else float("nan")


# =================================================================================================
# 본문
# =================================================================================================

def body(run):
    smoke = run.smoke
    n_plac = 5 if smoke else N_PLACEBO

    def get_inputs():
        data = PT.load_synthetic() if smoke else PT.load_real()
        rets, rf = data["rets"], data["rf"].fillna(0.0)
        dk_all = mkey(rets.index)
        mac = macro_synthetic(int(dk_all.max())) if smoke else macro_real()
        st_term = avail_states(mac["TERM"], LAG_TERM)
        st_infl = avail_states(mac["INFL"], LAG_INFL)
        keys = np.intersect1d(np.asarray(st_term.index), np.asarray(st_infl.index))
        if len(keys) < 240:
            raise RuntimeError("거시 국면이 겹치는 달이 너무 적다")
        keep = np.isin(dk_all, keys)
        if not bool(keep.any()):
            raise RuntimeError("거시 국면이 있는 거래일이 없다")
        rets, rf = rets[keep], rf[keep]
        dk = mkey(rets.index)
        t = st_term.reindex(keys).to_numpy(dtype=np.int64)
        f = st_infl.reindex(keys).to_numpy(dtype=np.int64)
        month = {"R_TERM": t, "R_INFL": f, "R_BOTH": 2 * t + f}
        return {"rets": rets, "rf": rf, "keys": keys, "month": month, "day_keys": dk,
                "source": data["source"], "macro_source": mac["source"]}

    inp = run.stage("inputs", get_inputs)
    rets, rf, keys, month = inp["rets"], inp["rf"], inp["keys"], inp["month"]
    days, dk = rets.index, inp["day_keys"]

    adj = rets.copy()
    for c in PT.COLS[1:]:
        adj[c] = adj[c] - TILT_FEE / 252.0
    px = np.column_stack([L.level(adj[c]).to_numpy() for c in PT.COLS])
    cg = np.cumprod(1.0 + rf.to_numpy() * (1.0 - L.INTEREST_TAX))
    m_ret = np.nan_to_num(adj["M"].to_numpy(dtype=float), nan=0.0)
    ex = np.column_stack([np.nan_to_num(adj[c].to_numpy(dtype=float), nan=0.0) - m_ret for c in MENU])

    sel_mask = days <= pd.Timestamp(H1_END)
    conf_mask = (days >= pd.Timestamp(H2_START)) & (days <= pd.Timestamp(H2_END))
    sel_mask, conf_mask = np.asarray(sel_mask), np.asarray(conf_mask)

    st = {a: day_states(keys, month[a], dk) for a in REGIME_ARMS}
    maps = {a: learn_map(ex, st[a], sel_mask) for a in REGIME_ARMS}
    scores = {a: map_scores(ex, st[a], sel_mask) for a in REGIME_ARMS}
    # 고정 비교군(FIX): 국면을 쓰지 않고 선택 반쪽 전체에서 가장 좋았던 메뉴 하나
    sc_fix = np.nanmean(ex[sel_mask], axis=0)
    fix_choice = MENU[int(np.argmax(np.where(np.isfinite(sc_fix), sc_fix, -np.inf)))]
    # 사후 천장(보고만): 확인 반쪽 자체에서 4국면 승자를 알았다면
    ceil_map = learn_map(ex, st["R_BOTH"], conf_mask)

    arm_cols: dict[str, np.ndarray] = {a: day_cols(st[a], maps[a]) for a in REGIME_ARMS}
    arm_cols["FIX"] = np.full(len(days), COL_OF[fix_choice], dtype=np.int64)
    arm_cols["CEIL"] = day_cols(st["R_BOTH"], ceil_map)

    cells: dict[str, Any] = {}
    for h in HORIZONS:
        for name, wins in PT.window_sets(days, h, smoke).items():
            cells[f"{h}y|{name}"] = run.stage(
                f"cell_{h}y_{name}", lambda w=wins: eval_set(px, cg, days, w, arm_cols, run))

    # 활성 수익(진단 + 무효 실행 가드 + FAIL 분류용): 그날 국면이 고른 메뉴를 들고 있었다면의 일 수익
    act: dict[str, Any] = {}
    for a in REGIME_ARMS:
        cols = arm_cols[a]
        chosen = np.take_along_axis(np.column_stack([np.nan_to_num(adj[c].to_numpy(dtype=float), nan=0.0)
                                                     for c in PT.COLS]), cols[:, None], axis=1).ravel()
        d = (chosen - m_ret)[conf_mask]
        sd = float(np.std(d))
        act[a] = {"n_days": int(len(d)), "mean_ann": float(np.mean(d)) * 252.0,
                  "ir": float(np.mean(d) / sd * math.sqrt(252.0)) if sd > 0 else None,
                  "noop": rp.noop_guard(d.tolist())}

    # 위약: 국면 이름을 무작위로 돌려(달 단위 원형 회전) 같은 과정을 되풀이한다 — 배우기·평가 모두 돌린 이름으로.
    wins_p = PT.window_sets(days, HORIZONS[0], smoke)["second"]
    pool = np.arange(PLACEBO_MIN_SHIFT, max(PLACEBO_MIN_SHIFT + 1, len(keys) - PLACEBO_MIN_SHIFT))
    rng = np.random.default_rng(SEED)
    shifts = rng.choice(pool, size=int(min(n_plac, len(pool))), replace=False)

    def do_placebo(arm: str):
        if not wins_p:
            return {"p": None, "n": 0, "note": "구간 없음"}
        base = [L.weighted_window(px, cg, days, s, e, MONTHLY_KRW, lambda r: [(0, 1.0)]) for s, e in wins_p]
        obs = median_ratio([L.weighted_window(px, cg, days, s, e, MONTHLY_KRW, make_wfn(arm_cols[arm]))
                            for s, e in wins_p], base)
        draws = []
        for k in shifts:
            run.check_time()
            s_day = day_states(keys, np.roll(month[arm], int(k)), dk)
            cols = day_cols(s_day, learn_map(ex, s_day, sel_mask))
            draws.append(median_ratio([L.weighted_window(px, cg, days, s, e, MONTHLY_KRW, make_wfn(cols))
                                       for s, e in wins_p], base))
        dr = np.array(draws, dtype=float)
        ok = dr[np.isfinite(dr)]
        p = float((1.0 + float(np.sum(ok >= obs))) / (1.0 + len(ok))) if len(ok) else None
        return {"p": p, "n": int(len(ok)), "observed_median_ratio": obs,
                "placebo_median": float(np.median(ok)) if len(ok) else None,
                "placebo_p90": float(np.percentile(ok, 90)) if len(ok) else None,
                "placebo_max": float(np.max(ok)) if len(ok) else None}

    placebo = {a: run.stage(f"placebo_{a}", lambda a=a: do_placebo(a)) for a in JUDGED}

    years = (pd.Timestamp(H2_END) - pd.Timestamp(H2_START)).days / 365.25
    power = rp.power_report(round(years, 2), len(JUDGED))
    verdicts: dict[str, str] = {}
    for a in JUDGED:
        if act[a]["noop"] is not None:
            verdicts[a] = "NOT_EVALUABLE"
            continue
        gates = all(cells.get(c, {}).get(a, {}).get("pass") is True for c in JUDGE_CELLS)
        pv = placebo[a].get("p")
        if gates and pv is not None and pv <= PLACEBO_P_MAX:
            verdicts[a] = PASS
            continue
        verdicts[a] = rp.classify_fail(act[a]["ir"], power)
    verdicts["passed"] = f"{sum(v == PASS for v in verdicts.values())}/{len(JUDGED)}"
    verdicts["fix_choice"] = f"{fix_choice} ({LABELS[fix_choice]})"
    verdicts["map_R_BOTH"] = " · ".join(f"{STATE_LABEL['R_BOTH'][s]} → {maps['R_BOTH'][s]}"
                                        for s in sorted(maps["R_BOTH"]))
    verdicts["ceiling_report"] = " · ".join(f"{STATE_LABEL['R_BOTH'][s]} → {ceil_map[s]}" for s in sorted(ceil_map))
    cc = cells.get(JUDGE_CELLS[0], {})
    verdicts["ceiling_vs_market_report"] = L.pct(cc.get("CEIL", {}).get("median_diff_irr"), True, 2) + "p (10년 확인 칸)"

    result = {"id": JOB_ID, "rules_version": RULES_VERSION, "smoke": smoke,
              "source": inp["source"], "macro_source": inp["macro_source"],
              "scenario": {"monthly_krw": MONTHLY_KRW, "tilt_fee": TILT_FEE, "menu": list(MENU),
                           "halves": [FIRST_START, H1_END, H2_START, H2_END], "horizons": list(HORIZONS),
                           "judge_cells": list(JUDGE_CELLS), "lags": {"TERM": LAG_TERM, "INFL": LAG_INFL},
                           "min_hist_months": MIN_HIST_MONTHS, "min_state_days": MIN_STATE_DAYS,
                           "n_placebo": int(len(shifts)), "n_macro_months": int(len(keys)),
                           "data_range": [str(days[0].date()), str(days[-1].date())]},
              "thresholds": {"win_share_min": WIN_SHARE_MIN, "median_irr_min": MEDIAN_IRR_MIN,
                             "p10_irr_min": P10_IRR_MIN, "mdd_tol": MDD_TOL, "vs_fix_min": VS_FIX_MIN,
                             "placebo_p_max": PLACEBO_P_MAX},
              "power": power, "maps": {a: {str(k): v for k, v in maps[a].items()} for a in REGIME_ARMS},
              "map_scores": scores, "fix_choice": fix_choice,
              "ceiling_map": {str(k): v for k, v in ceil_map.items()},
              "state_share_conf": {a: {str(s): float(np.mean(st[a][conf_mask] == s))
                                       for s in sorted({int(x) for x in np.unique(st[a]) if int(x) >= 0})}
                                   for a in REGIME_ARMS},
              "active": act, "placebo": placebo, "cells": cells, "verdicts": verdicts}
    if smoke:
        assert all(cells.get(c, {}).get("n_windows", 0) > 0 for c in JUDGE_CELLS), "판정 칸이 비었다"
        assert all(len(maps[a]) >= 2 for a in REGIME_ARMS), "국면이 둘로 갈리지 않았다"
        assert all(a in cells[JUDGE_CELLS[0]] for a in (*REGIME_ARMS, *REPORT_ARMS)), "팔이 빠졌다"
        assert all((placebo[a].get("p") or 0) > 0 for a in JUDGED), "위약 p 가 비었다"
        result["verdicts"] = {k: (f"SMOKE_ONLY({v})" if isinstance(v, str) else v)
                              for k, v in result["verdicts"].items()}
    return L.rnd(result), report(L.rnd(result))


# =================================================================================================
# 보고서
# =================================================================================================

def num(x, nd: int = 2) -> str:
    if x is None or not (isinstance(x, (int, float)) and math.isfinite(float(x))):
        return "—"
    return f"{float(x):.{nd}f}"


def report(r: dict) -> str:
    P, v, sc = L.pct, r["verdicts"], r["scenario"]
    out = [f"# 거시 국면으로 고른 팩터 기울이기 ({r['rules_version']})" + ("  — 스모크(가짜 자료)" if r["smoke"] else ""), "",
           "`profit-tilt-v1` 에서 고정 기울이기는 0/4 였고, 표에서 반복된 것은 '없다'가 아니라 **반쪽마다 자리를 바꾼다**였다.",
           "그래서 묻는다: 바뀌는 시점을 **그때 공개된 거시 정보**(장단기 금리차·인플레 추세)로 미리 알 수 있나.",
           "팔지 않는 적립 계좌라 국면이 바뀌면 **새 돈의 방향만** 바뀐다 — 플레이북 계열을 죽인 **교체 세금이 구조적으로 0** 이다.", "",
           f"**종합: {v.get('passed')} 통과** — " + " · ".join(f"{a} **{v.get(a)}**" for a in JUDGED), "",
           f"- 선택 반쪽에서 배운 4국면 지도: {v.get('map_R_BOTH')}",
           f"- 고정 비교군(FIX, 국면 없이 선택 반쪽 최고): {v.get('fix_choice')}",
           f"- 사후 천장(보고만, 확인 반쪽을 미리 알았다면): {v.get('ceiling_report')} → 시장 대비 {v.get('ceiling_vs_market_report')}", "",
           "통과는 '전진 원장에 올릴 후보'일 뿐 엔진 채택이 아니다. 엔진은 바뀌지 않는다.", "",
           "## 규칙 (결과를 보기 전에 고정)", "",
           f"- 계좌: 매달 {MONTHLY_KRW:,.0f}원, **팔지 않는다**. 매수 수수료 0.1% + 환전 0.05%, 환율 1,300원 고정 근사, "
           f"기울이기 팔은 연 {TILT_FEE * 100:.2f}% 보수(시장은 없음), 구간 끝에 양도세 22% × (이익 − 250만 원).",
           f"- 메뉴 {len(MENU)}개: " + " · ".join(f"{c}({LABELS[c]})" for c in MENU) + " — 동점이면 시장.",
           f"- 국면: 장단기차(Moody's AAA − 단기금리 연율, 발표 지연 {LAG_TERM}달)·인플레(CPI 전년비, 지연 {LAG_INFL}달)를 "
           f"각각 **그 변수의 과거 확장 중앙값**(최소 {MIN_HIST_MONTHS}달)으로 둘로 가른다. **미래 정보를 쓰지 않는다.**",
           f"- 지도: 선택 반쪽({sc['halves'][0]}~{sc['halves'][1]})에서 국면별 '시장 대비 일 평균 초과'가 가장 큰 메뉴를 고르고 "
           f"**얼린다**(그 국면의 날이 {MIN_STATE_DAYS}일 미만이면 시장). 확인 반쪽({sc['halves'][2]}~{sc['halves'][3]})에서 판정한다.",
           f"- 판정 팔 3개: " + " · ".join(REGIME_ARMS) + f". 보고만: {' · '.join(REPORT_ARMS)} + 시장.",
           f"- **{PASS}** ⇔ 확인 반쪽 {' · '.join(JUDGE_CELLS)} 두 칸 모두 ① 시장보다 많이 남은 구간 ≥ {WIN_SHARE_MIN:.0%} "
           f"② 세후 IRR 차이 중앙값 ≥ +{MEDIAN_IRR_MIN * 100:.1f}%p ③ 10분위 ≥ {P10_IRR_MIN * 100:.1f}%p "
           f"④ 계좌 낙폭 중앙값이 시장보다 {MDD_TOL * 100:.0f}%p 넘게 나쁘지 않음 ⑤ **고정 기울이기(FIX) 대비 IRR 차이 중앙값 "
           f"≥ +{VS_FIX_MIN * 100:.1f}%p** — 그리고 ⑥ **위약 단측 p ≤ {PLACEBO_P_MAX:.4f}**.",
           f"  ①~④ 는 profit-tilt-v1 의 문턱 그대로다. ⑤ 는 '국면이 보태는 몫'을, ⑥ 은 '아무 이름표나 같은 성과를 내지 않는지'를 본다.",
           f"- 위약: 국면 이름을 달 단위로 무작위 회전({sc['n_placebo']}회, 최소 {PLACEBO_MIN_SHIFT}달)하고 **배우기·평가를 똑같이** 되풀이해 "
           f"'시장 대비 중앙 종결금액 비율'의 분포를 만든다. 같은 머무름 구조를 가진 가짜 국면이 관측값 이상을 내는 비율이 p 다.",
           "- 그 밖은 FAIL(관측 IR 이 최소 검출 효과보다 작으면 FAIL_UNDERPOWERED), 활성 수익이 전부 0 이면 NOT_EVALUABLE.", "",
           "- " + rp.power_line(r["power"]),
           "  (주의: 판정 구간이 확인 반쪽 **한 시대**다 — 선택 반쪽은 지도를 배우는 데 썼다. 그래서 ⑤·⑥ 을 더 두었다.)", "",
           f"자료: {r['source']}", f"거시 자료: {r['macro_source']}",
           f"판정에 쓴 거래일: {sc['data_range'][0]}~{sc['data_range'][1]}, 거시 국면이 있는 달 {sc['n_macro_months']}개", ""]

    out += ["## 선택 반쪽에서 배운 국면 지도 (얼림)", ""]
    for a in REGIME_ARMS:
        out += [f"### {a}", "", "| 국면 | 선택 반쪽 날수 | " + " | ".join(LABELS[c] for c in MENU) + " | 고른 것 |",
                "|---|---|" + "---|" * (len(MENU) + 1)]
        for s in sorted(r["maps"][a], key=lambda x: int(x)):
            row = r["map_scores"][a].get(s, {})
            ann = row.get("ann_excess", {})
            out.append(f"| {STATE_LABEL[a].get(int(s), s)} | {row.get('days', 0)} | "
                       + " | ".join(P(ann.get(c), True, 2) for c in MENU)
                       + f" | **{r['maps'][a][s]}** |")
        shares = r["state_share_conf"].get(a, {})
        out += ["", "확인 반쪽 국면 비중: " + " · ".join(f"{STATE_LABEL[a].get(int(s), s)} {P(x, nd=0)}"
                                                   for s, x in sorted(shares.items(), key=lambda kv: int(kv[0]))), ""]
    out += ["위 표의 숫자는 **선택 반쪽(표본 안)** 연율 초과다 — 지도를 고른 근거이고 증거가 아니다.", ""]

    out += [f"## 위약 검정 ({PLACEBO_CELL} 칸)", "",
            "| 팔 | 관측 중앙 비율 | 위약 중앙 | 위약 90분위 | 위약 최대 | 횟수 | p |", "|---|---|---|---|---|---|---|"]
    for a in JUDGED:
        p = r["placebo"].get(a, {})
        out.append(f"| {a} | {num(p.get('observed_median_ratio'), 4)} | {num(p.get('placebo_median'), 4)} | "
                   f"{num(p.get('placebo_p90'), 4)} | {num(p.get('placebo_max'), 4)} | {p.get('n', 0)} | "
                   f"{num(p.get('p'), 4)} |")
    out += ["", "## 활성 수익 진단 (확인 반쪽, 들고 있었다면의 일 수익 − 시장)", "",
            "| 팔 | 날수 | 연 평균 초과 | 연 IR |", "|---|---|---|---|"]
    for a in REGIME_ARMS:
        x = r["active"].get(a, {})
        out.append(f"| {a} | {x.get('n_days', 0)} | {P(x.get('mean_ann'), True, 2)} | {num(x.get('ir'))} |")

    names = {"first": "선택 반쪽 (표본 안 · 보고만)", "second": "확인 반쪽 (**판정**)",
             "since2008": "2008 이후 시작 (보고만)", "unseen": "2024-10 이후 끝 (보고만 · 소진 구간)"}
    for key in r["cells"]:
        c = r["cells"][key]
        h, sn = key.split("|")
        if not c.get("n_windows"):
            continue
        out += ["", f"## {h} — {names.get(sn, sn)}", "",
                f"구간 {c['n_windows']}개({c.get('first_start')}~{c.get('last_end')}) · "
                f"시장 IRR 중앙값 {P(c.get('MKT_irr_median'), nd=2)} · 시장 낙폭 중앙값 {P(c.get('MKT_mdd_median'), True)}", "",
                "| 팔 | 이긴 비율 | IRR 차이 중앙/10분위 | 팔 IRR 중앙 | 낙폭 차이 | FIX 대비 중앙 | 미달 관문 |",
                "|---|---|---|---|---|---|---|"]
        for a in (*REGIME_ARMS, *REPORT_ARMS):
            s = c.get(a)
            if not s or not s.get("n"):
                continue
            miss = ",".join(k for k, z in (s.get("checks") or {}).items() if not z) or "모두 충족"
            out.append(f"| {a} | {P(s.get('share_win'), nd=0)} | {P(s.get('median_diff_irr'), True, 2)}p / "
                       f"{P(s.get('p10_diff_irr'), True, 2)}p | {P(s.get('irr_median'), nd=2)} | "
                       f"{P(s.get('median_mdd_gap'), True)} | {P(s.get('median_diff_irr_vs_fix'), True, 2)}p | {miss} |")

    out += ["", "## 주의", "",
            "- **판정 구간이 한 시대(1994-07~2024-09)다.** 지도를 배우는 데 선택 반쪽을 썼으므로 두 반쪽 모두에서 판정할 수 없다. "
            "그래서 고정 기울이기 대비 관문(⑤)과 위약 검정(⑥)을 더 두었지만, 두 반쪽 판정만큼 강한 증거는 아니다.",
            "- Ken French 포트폴리오는 매년 6월 다시 구성하는 '종이 포트폴리오'다. 같은 규칙의 실제 ETF 는 2013년 이후에야 생겼고 구성도 다르다.",
            "- 수익성·투자 팩터는 2013~2015년에 공개됐다 — 확인 반쪽의 대부분이 공개 전이라 공개 뒤 효과가 줄었을 수 있다(2008 이후 칸을 함께 볼 것).",
            "- CPI(CPIAUCSL)는 계절조정 때문에 해마다 과거 값이 조금 개정된다. 전년비 + 2달 지연으로 영향을 줄였지만 완전한 시점 자료는 아니다. "
            "Moody's AAA·French RF 는 개정이 없다.",
            "- 국면을 '그 변수의 과거 중앙값'으로 가른 것은 regime-playbook-v1 과 같은 방식이다. 둘로 가르는 문턱·발표 지연·메뉴는 "
            "결과를 보기 전에 고정했고 격자 탐색을 하지 않았다(판정 팔 3개).",
            "- 구간이 크게 겹친다(매달 시작하는 10·20년). 배당 원천징수·금융소득종합과세·건강보험료 미반영. 투자 조언이 아니다.",
            "- 통과해도 **전진 원장 후보**까지다. 늘어나는 수익이 베타 때문인지는 팩터 노출로 따로 봐야 한다(이 연구는 롱온리 100% 투입이라 "
            "메뉴 사이의 베타 차이가 섞여 있다 — 메뉴별 연율 초과 표를 함께 읽을 것)."]
    if r["smoke"]:
        out += ["", "스모크 실행: 가짜 자료라 숫자에 의미가 없다."]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    return L.Runner(RULES_VERSION, argv).run(body)


if __name__ == "__main__":
    raise SystemExit(main())
