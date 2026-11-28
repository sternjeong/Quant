"""frontier-krw-risk-v1 — 낙폭을 원화로 재면 2배 다리 비중의 상한이 달라지나 (사전 등록 2026-11-29).

이 저장소의 모든 낙폭 관문은 **환율이 없는 달러 기준**으로 재어 왔다(lev-weight-frontier-v1 ·
frontier-lev-rebal-v1 · l15f-robust-v1). 그런데 사용자가 실제로 겪는 낙폭은 **원화**다.

frontier-stepup-fx-v1 의 보고 칸에 다음이 숨어 있었다(판정과 무관한 진단 열):
  fx_b(2003-01~2024-09, 자유변동 체제) 시장만 보유 — 원화 기준 계좌 낙폭 중앙 **-26.1%** 대
  환율 고정 **-36.3%** (10.2%p 얕다). 시장·환율 일 변화 상관 **-0.162** — 위기에 원화가 약해져 상쇄한다.
  fx_a(1981-04~2002-12) 에서는 반대로 1.6%p 깊다(상관 -0.02).

지금 프런티어에서 모든 관문을 통과한 유일한 수익 후보는 '시장 + 2배 다리'이고, 그 비중의 상한을
**20%** 로 묶은 것은 수익이 아니라 **낙폭 관문** 하나다(lev-weight-frontier-v1: w25·w30·w40 은 낙폭으로 탈락).
수익은 비중에 거의 선형이므로(+0.23 -> +0.61%p) 상한이 한 칸 올라가면 세후 초과가 약 +0.15~0.2%p 늘어난다.

그래서 이 연구가 묻는 것(판정 4개):
  K_W15 / K_W20 / K_W25 / K_W30 — 2배 다리 비중 15·20·25·30% 를 **원화 기준**(환헤지 없는 달러 자산 +
  실제 원/달러)으로 다시 재면 lev-weight-frontier-v1 의 관문(WEIGHT_OK)을 통과하나. 그 관문 네 개는
  **한 글자도 바꾸지 않는다**(이긴 경로 >= 60% · 세후 IRR 차이 중앙 >= +0.3%p · 10분위 >= -1.5%p ·
  계좌 낙폭 중앙이 시장보다 10%p 넘게 나쁘지 않음). 전이 검사이기 때문이다.

함께(보고만) 같은 시대·같은 가격 경로에서 **환율 고정** 팔을 나란히 돌린다 — 상한의 차이가
'시대' 때문인지 '환율' 때문인지를 시대 안에서 분리하기 위해서다.

가격 신호(이동평균·손절·필터·상위 N)는 한 줄도 쓰지 않는다. 새 자료는 원/달러 일별을 시장·금리와
**같은 날짜 덩어리**로 넣은 **위험 측정**이고, 새 메커니즘은 **원화 약세의 위기 상관**이다.

공시(사람 메모 2026-11-12 와의 관계): 그 메모는 '전진 원장에 올린 후보(L20A·L20Y·L20F)를 다시 과거
자료로 재는 연구를 만들지 말 것'이라고 했다. 이 연구는 후보의 성적을 다시 재는 것이 아니라 **위험 관문의
측정 단위**를 고치는 것이고, w20(=L20A)은 비교의 눈금으로 들어간다. 상한이 올라가도 그것은
'사용자 확인이 필요한 제안'일 뿐이고 엔진·원장은 바뀌지 않는다.

계좌 모델(달러 자산·원화 이동평균 취득가액·원화 차익 과세·12월 공제 한도 안 되돌림)과 가상 역사
기계(시장·금리·환율을 같은 날짜 덩어리로 블록 부트스트랩)는 frontier-stepup-fx-v1 의 코드를
**그대로 불러 쓴다**(복사하지 않는다). 판정 문턱·구간·시나리오는 아래 상수와 SPEC.md 에 결과를 보기 전에
고정했고 이후 바꾸지 않는다.
"""

from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np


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


# 부모 연구의 계좌·환율·부트스트랩 기계를 그대로 쓴다(FX.L 이 공용 실험실 lab.py 다).
FX = _load("frontier_stepup_fx_v1", "research/jobs/frontier-stepup-fx-v1/run.py")
L = FX.L
from core import research_power as rp  # noqa: E402

# =================================================================================================
# 사전 등록 상수 (결과를 보기 전에 고정 — 이후 바꾸지 않는다)
# =================================================================================================
JOB_ID = "frontier-krw-risk-v1"
RULES_VERSION = "frontier-krw-risk-v1/2026-11-29"

WEIGHTS = (0.15, 0.20, 0.25, 0.30)      # 결과를 보기 전에 고정(격자 탐색 아님). 10%·40% 는 lev-weight-frontier-v1 에서 이미 탈락
JUDGE_SCENARIO = FX.JUDGE_SCENARIO      # "S1" = 처음 1,000만 원 + 매달 15만 원
SCENARIOS = FX.SCENARIOS                # S2·S3 는 보고만
ERAS = FX.ERAS                          # fx_a(1981-04~2002-12) · fx_b(2003-01~2024-09) — 두 시대 모두 통과해야 한다
REPORT_ERAS = FX.REPORT_ERAS            # fx_full — 보고만
HORIZON_MONTHS = FX.HORIZON_MONTHS      # 360달 = '끝없음' 대리
BLOCK_DAYS = FX.BLOCK_DAYS
N_PATHS, SEED = 2000, 20261129

# 관문 — lev-weight-frontier-v1(2026-11-12)의 것을 한 글자도 바꾸지 않았다. 비교 대상은 '같은 환율로 시장만 보유'.
WIN_MIN, MED_MIN, P10_MIN, MDD_GAP_MAX = 0.60, 0.003, -0.015, 0.10
# 보조(사전 등록): frontier-lev-rebal-v1 이 드리프트를 낙폭 탈락 원인으로 지목했으므로
# '말기 다리 비중 중앙 <= 30%' 를 더한 엄격 판 상한도 함께 보고한다(주 판정은 위 네 관문뿐이다).
LEG_W_MAX = 0.30
MDD_SHALLOW_MIN = 0.02                  # 환율이 낙폭을 '얕게/깊게 한다'고 말할 최소 차이(2%p)
EVAL_TOL_KRW = 1.0                      # 세후 청산액이 기준선과 1원 넘게 다른 경로가 없으면 판정 불가

ARMS_REAL = ["K_MKT", "K_W15", "K_W20", "K_W25", "K_W30"]
ARMS_FIX = ["K_MKTF", "K_W15F", "K_W20F", "K_W25F", "K_W30F"]
ARMS = ARMS_REAL + ARMS_FIX
JUDGED = ["K_W15", "K_W20", "K_W25", "K_W30"]
BASE = {a: ("K_MKTF" if a.endswith("F") else "K_MKT") for a in ARMS}
ARM_W = {"K_W15": 0.15, "K_W20": 0.20, "K_W25": 0.25, "K_W30": 0.30,
         "K_W15F": 0.15, "K_W20F": 0.20, "K_W25F": 0.25, "K_W30F": 0.30}
WEIGHT_ARM = {0.15: "K_W15", 0.20: "K_W20", 0.25: "K_W25", 0.30: "K_W30"}
WEIGHT_ARM_FIX = {0.15: "K_W15F", 0.20: "K_W20F", 0.25: "K_W25F", 0.30: "K_W30F"}

ARM_NOTE = {
    "K_MKT": "실제 환율 · 시장만 보유(판정 기준선)",
    "K_MKTF": "환율 고정 1,300원 · 시장만 보유(보고 기준선 — '환율이 없는 세계')",
}
for _w, _a in WEIGHT_ARM.items():
    ARM_NOTE[_a] = f"실제 환율 · 시장 {1 - _w:.0%} + 2배 다리 {_w:.0%}, 12월 공제 한도 안 되돌림"
    ARM_NOTE[WEIGHT_ARM_FIX[_w]] = f"환율 고정 · 시장 {1 - _w:.0%} + 2배 다리 {_w:.0%}(보고만)"

# 부모 연구의 팔 설정표에 이 연구의 팔을 등록한다(leg=2배 다리 · rebal=12월 공제 한도 안 되돌림 · stepup 없음).
for _a in ARMS:
    FX.ARM_CFG[_a] = {"leg": _a in ARM_W, "rebal": _a in ARM_W, "stepup": None,
                      "fx": "fix" if _a.endswith("F") else "real"}


# =================================================================================================
# 계산
# =================================================================================================

def fx_levels(ff: np.ndarray, mode: str) -> np.ndarray:
    """월 환율 성장배수 -> 환율 수준 (경로, 달+1). 모든 팔이 1,300원에서 출발한다(수준이 아니라 변화만 쓴다)."""
    p, m = ff.shape
    if mode == "fix":
        return np.full((p, m + 1), FX.FX0)
    out = np.empty((p, m + 1))
    out[:, 0] = FX.FX0
    out[:, 1:] = FX.FX0 * np.cumprod(ff, axis=1)
    return out


def sim(fm, fl, fxl, arm: str, cal, lump: float, monthly: float, **kw) -> dict[str, Any]:
    """부모 연구의 simulate 는 모듈 상수 TARGET_W 를 읽는다 — 비중마다 바꿔 부르고 반드시 되돌린다."""
    old = FX.TARGET_W
    try:
        FX.TARGET_W = ARM_W.get(arm, 0.0)
        return FX.simulate(fm, fl, fxl, arm, cal, lump, monthly, **kw)
    finally:
        FX.TARGET_W = old


def gate(r: dict, base: dict) -> dict[str, Any]:
    """lev-weight-frontier-v1 의 WEIGHT_OK 관문 네 개(그대로) + 엄격 판의 드리프트 검사(보조)."""
    k = L.kpi_pairs_verdict(FX.compare(r, base), WIN_MIN, MED_MIN, P10_MIN)
    gap = float(np.median(r["mdd"])) - float(np.median(base["mdd"]))
    k["checks"]["mdd_within"] = bool(gap >= -MDD_GAP_MAX)
    k["pass"] = bool(all(k["checks"].values()))
    k["mdd_gap"] = gap
    k["median_w_end"] = float(np.median(r["w_end"]))
    k["pass_strict"] = bool(k["pass"] and k["median_w_end"] <= LEG_W_MAX)
    return k


def era_block(res: dict[str, dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for arm in ARMS:
        r = res[arm]
        blk = {"base": BASE[arm],
               "median_irr": float(np.nanmedian(r["irr"])), "median_mdd": float(np.median(r["mdd"])),
               "p10_mdd": float(np.percentile(r["mdd"], 10)),
               "median_w_end": float(np.median(r["w_end"])), "median_exposure": float(np.median(r["exposure"])),
               "median_tax_krw": float(np.median(r["tax"])), "median_terminal_krw": float(np.median(r["terminal"])),
               "median_fx_end": float(np.median(r["fx_end"]))}
        if arm != BASE[arm]:
            blk["vs_base"] = gate(r, res[BASE[arm]])
            blk["terminal_diff_maxabs_krw"] = float(np.max(np.abs(r["terminal"] - res[BASE[arm]]["terminal"])))
        out[arm] = blk
    # 환율의 몫(사전 등록 진단): 같은 시대·같은 가격 경로에서 실제 환율 − 환율 고정
    out["fx_diag"] = {
        "mkt_mdd_real_minus_fix": out["K_MKT"]["median_mdd"] - out["K_MKTF"]["median_mdd"],
        "mkt_irr_real_minus_fix": out["K_MKT"]["median_irr"] - out["K_MKTF"]["median_irr"],
        **{f"gap_real_minus_fix_w{int(round(w * 100))}":
           (out[WEIGHT_ARM[w]].get("vs_base", {}).get("mdd_gap", float("nan"))
            - out[WEIGHT_ARM_FIX[w]].get("vs_base", {}).get("mdd_gap", float("nan")))
           for w in WEIGHTS},
    }
    return out


def chain_max(eras: dict, arm_of: dict, key: str = "pass") -> str:
    """10% 가 아니라 15% 부터 차례로 올라가며 끊기지 않고 통과한 가장 큰 비중(없으면 NONE)."""
    best, chain = "NONE", True
    for w in WEIGHTS:
        ok = all((eras[e].get(JUDGE_SCENARIO, {}).get(arm_of[w], {}).get("vs_base", {}) or {}).get(key) is True
                 for e in ERAS)
        chain = chain and ok
        if chain:
            best = f"w{int(round(w * 100))}"
    return best


def wording(diffs: list[float], lo: float) -> str:
    if all(isinstance(d, float) and math.isfinite(d) for d in diffs):
        if min(diffs) > lo:
            return "얕게 한다"
        if max(diffs) < -lo:
            return "깊게 한다"
        return "시대마다 반대로 바꾼다"
    return "측정 불가"


# =================================================================================================
# 본문
# =================================================================================================

def body(run):
    smoke = run.smoke
    months = 60 if smoke else HORIZON_MONTHS
    n_paths = 60 if smoke else N_PATHS
    block = 21 if smoke else BLOCK_DAYS

    def get_data():
        data = L.load_long_synthetic() if smoke else L.load_long_real()
        mkt = data["mkt"]
        rf = data["rf"].reindex(mkt.index).fillna(0.0)
        fx = FX.load_fx_synthetic(mkt.index, mkt) if smoke else FX.load_fx_real()
        fxr = FX.fx_daily_return(mkt.index, fx)
        src = data["source"] + (" + 가짜 환율(스모크)" if smoke else
                                " + 원/달러 일별(FRED DEXKOUS, core.tax_fx.usdkrw_series)")
        return {"mkt": mkt, "rf": rf, "fxr": fxr, "source": src}

    data = run.stage("data", get_data)
    mkt, rf, fxr, source = data["mkt"], data["rf"], data["fxr"], data["source"]
    cal = np.arange(months) % 12          # 가상 역사: 첫 달을 1월로 본다(12월에 되돌림)

    def do_era(lo: str, hi: str, seed_add: int, judged: bool):
        m, r, f, idx = FX.era_arrays(mkt, rf, fxr, lo, hi)
        if len(m) < block * 4:
            return {"n_days": int(len(m)), "skipped": True}
        fm, fl, ff = FX.bootstrap_monthly(m, r, f, months, n_paths, SEED + seed_add, block)
        fxl = {"real": fx_levels(ff, "real"), "fix": fx_levels(ff, "fix")}
        blk: dict[str, Any] = {
            "n_days": int(len(m)), "n_paths": int(n_paths), "months": int(months),
            "first_day": str(idx[0].date()), "last_day": str(idx[-1].date()),
            "fx_total_change": float(np.prod(1.0 + f) - 1.0),
            "fx_ann_change": float((np.prod(1.0 + f)) ** (252.0 / max(len(f), 1)) - 1.0),
            "corr_mkt_fx": float(np.corrcoef(m, f)[0, 1]) if len(m) > 3 else None,
        }
        for sc in (SCENARIOS if judged else {JUDGE_SCENARIO: SCENARIOS[JUDGE_SCENARIO]}):
            lump, monthly = SCENARIOS[sc]
            res = {}
            for arm in ARMS:
                run.check_time()
                res[arm] = sim(fm, fl, fxl[FX.ARM_CFG[arm]["fx"]], arm, cal, lump, monthly)
            blk[sc] = era_block(res)
        return blk

    eras: dict[str, Any] = {}
    for i, (name, (lo, hi)) in enumerate([*ERAS.items(), *REPORT_ERAS.items()]):
        eras[name] = run.stage(
            f"era_{name}", lambda lo=lo, hi=hi, i=i, j=name in ERAS: do_era(lo, hi, 131 * (i + 1), j))

    # 실제 역사(겹치지 않는 30년 구간 + 전체 한 경로, 판정 시나리오만) — 보고만
    def do_real():
        m, r, f, idx = FX.era_arrays(mkt, rf, fxr, "1981-04-13", "2100-01-01")
        fm, fl, ff, per = FX.real_monthly(m, r, f, idx)
        lump, monthly = SCENARIOS[JUDGE_SCENARIO]
        cm = np.array([p.month - 1 for p in per])

        def one(sl: slice, **kw):
            sub = {k: fx_levels(ff[None, sl], k) for k in ("real", "fix")}
            return {a: sim(fm[None, sl], fl[None, sl], sub[FX.ARM_CFG[a]["fx"]], a, cm[sl], lump, monthly, **kw)
                    for a in ARMS}

        rows = []
        for s in range(0, len(fm) - months + 1, months):
            rr = one(slice(s, s + months))
            rows.append({"start": str(per[s]), "end": str(per[s + months - 1]),
                         **{a: {"irr": float(rr[a]["irr"][0]), "mdd": float(rr[a]["mdd"][0])} for a in ARMS}})
            if len(rows) >= (2 if smoke else 99):
                break
        n = len(fm)
        fr = one(slice(0, n), want_twr=True)
        full = {"start": str(per[0]), "end": str(per[-1]), "months": int(n),
                "fx_end": float(fr["K_MKT"]["fx_end"][0]),
                **{a: {"irr": float(fr[a]["irr"][0]), "mdd": float(fr[a]["mdd"][0]),
                       "w_end": float(fr[a]["w_end"][0])} for a in ARMS}}
        act = {a: (fr[a]["twr"][0] - fr[BASE[a]]["twr"][0]).tolist() for a in JUDGED}
        return {"windows": rows, "full": full, "active": act}

    real = run.stage("real", do_real)

    # 판정 — 판정 시나리오(S1)에서 두 시대(fx_a·fx_b) 모두 관문 네 개를 통과해야 한다
    power = rp.power_report(months / 12.0, len(JUDGED))
    verdicts: dict[str, str] = {}
    for arm in JUDGED:
        moved = [eras[e].get(JUDGE_SCENARIO, {}).get(arm, {}).get("terminal_diff_maxabs_krw") for e in ERAS]
        if not all(isinstance(x, (int, float)) and x > EVAL_TOL_KRW for x in moved):
            verdicts[arm] = "NOT_EVALUABLE"
            continue
        ok = [(eras[e].get(JUDGE_SCENARIO, {}).get(arm, {}).get("vs_base", {}) or {}).get("pass") for e in ERAS]
        if all(bool(x) for x in ok):
            verdicts[arm] = "WEIGHT_OK_KRW"
            continue
        a = np.array(real["active"].get(arm, []), dtype=float)
        ir = float(np.nanmean(a) / np.nanstd(a) * math.sqrt(12)) if len(a) > 2 and np.nanstd(a) > 0 else None
        verdicts[arm] = rp.classify_fail(ir, power)

    verdicts["max_ok_weight_krw"] = chain_max(eras, WEIGHT_ARM)
    verdicts["max_ok_weight_krw_strict"] = chain_max(eras, WEIGHT_ARM, "pass_strict")
    verdicts["max_ok_weight_fixfx_report"] = chain_max(eras, WEIGHT_ARM_FIX)

    def dg(e: str, key: str):
        v = (eras[e].get(JUDGE_SCENARIO, {}).get("fx_diag", {}) or {}).get(key)
        return float(v) if isinstance(v, (int, float)) and math.isfinite(float(v)) else float("nan")

    def pp(v) -> str:
        return "—" if not (isinstance(v, float) and math.isfinite(v)) else f"{v * 100:+.2f}%p"

    mk = [dg(e, "mkt_mdd_real_minus_fix") for e in ERAS]
    g20 = [dg(e, "gap_real_minus_fix_w20") for e in ERAS]
    verdicts["fx_effect_on_market_mdd"] = ("환율이 원화 낙폭을 " + wording(mk, MDD_SHALLOW_MIN) +
                                           " (" + " / ".join(pp(x) for x in mk) + ", 실제 − 고정, fx_a/fx_b)")
    verdicts["fx_effect_on_mdd_gap_w20"] = ("w20 의 시장 대비 낙폭 차이: " +
                                            " / ".join(pp(x) for x in g20) + " (실제 − 고정)")
    verdicts["usd_based_max_ok_weight"] = "w20 (lev-weight-frontier-v1, 1927~2007 · 환율 없음)"

    result = {"id": JOB_ID, "rules_version": RULES_VERSION, "smoke": smoke, "source": source,
              "scenario": {"scenarios": {k: list(v) for k, v in SCENARIOS.items()},
                           "judge_scenario": JUDGE_SCENARIO, "months": months, "n_paths": n_paths,
                           "block_days": block, "weights": list(WEIGHTS), "fx_start": FX.FX0,
                           "harvest_month": FX.HARVEST_MONTH + 1},
              "thresholds": {"win_min": WIN_MIN, "median_irr_min": MED_MIN, "p10_irr_min": P10_MIN,
                             "mdd_gap_max": MDD_GAP_MAX, "leg_w_max_strict": LEG_W_MAX,
                             "mdd_shallow_min": MDD_SHALLOW_MIN, "eval_tol_krw": EVAL_TOL_KRW},
              "power": power, "eras": L.rnd(eras), "real_history": L.rnd(real["windows"]),
              "real_full": L.rnd(real["full"]), "verdicts": verdicts}
    if smoke:
        e = eras["fx_a"][JUDGE_SCENARIO]
        assert all(a in e for a in ARMS), "팔이 빠졌다"
        assert e["K_W30"]["median_exposure"] > e["K_W15"]["median_exposure"], "비중이 노출에 반영되지 않음"
        assert abs(e["K_MKTF"]["median_fx_end"] - FX.FX0) < 1e-6, "환율 고정 팔의 말기 환율이 1,300원이 아니다"
        assert e["K_W20"]["terminal_diff_maxabs_krw"] > EVAL_TOL_KRW, "다리가 결과를 바꾸지 않음"
        result["verdicts"] = {k: (f"SMOKE_ONLY({v})" if isinstance(v, str) else v)
                              for k, v in result["verdicts"].items()}
    assert FX.TARGET_W == 0.20, "공유 모듈 상수(TARGET_W)가 되돌려지지 않았다"
    return result, report(result)


def num(x, nd: int = 2) -> str:
    if x is None or not (isinstance(x, (int, float)) and math.isfinite(float(x))):
        return "—"
    return f"{float(x):.{nd}f}"


def man(x) -> str:
    if x is None or not (isinstance(x, (int, float)) and math.isfinite(float(x))):
        return "—"
    return f"{float(x) / 1e4:,.0f}만 원"


def report(r: dict) -> str:
    e, sc, v = r["eras"], r["scenario"], r["verdicts"]
    js = sc["judge_scenario"]
    out = [f"# 낙폭을 원화로 재면 2배 다리 비중의 상한이 달라지나 (frontier-krw-risk-v1/{RULES_VERSION.split('/')[-1]})"
           + ("  — 스모크(가짜 자료)" if r["smoke"] else ""), "",
           "이 저장소의 낙폭 관문은 모두 **환율이 없는 달러 기준**으로 재어 왔다. 그런데 사용자가 겪는 낙폭은 **원화**다.",
           "한국 투자자가 환헤지 없이 달러 자산을 들면, 위기에 원화가 약해지는 만큼 원화 계좌의 낙폭이 상쇄될 수 있다.",
           "그래서 `lev-weight-frontier-v1` 의 관문을 **한 글자도 바꾸지 않고** 2배 다리 비중 15·20·25·30% 를 원화로 다시 잰다.", "",
           "**판정:** " + " · ".join(f"{a} **{v.get(a)}**" for a in JUDGED), "",
           f"- **원화 기준 상한: {v.get('max_ok_weight_krw')}** (드리프트까지 보는 엄격 판 {v.get('max_ok_weight_krw_strict')})",
           f"- 달러 기준 상한(기존): {v.get('usd_based_max_ok_weight')}",
           f"- 같은 시대에서 환율을 고정하면: {v.get('max_ok_weight_fixfx_report')} (보고만 — 시대와 환율을 분리하는 대조)",
           f"- {v.get('fx_effect_on_market_mdd')}",
           f"- {v.get('fx_effect_on_mdd_gap_w20')}", "",
           "통과는 '사용자 확인이 필요한 제안'일 뿐이다. 엔진·전진 원장은 바뀌지 않았고, 비중을 올리면 늘어나는 수익은 **거의 전부 베타의 값**이다(알파 아님).", "",
           "## 규칙 (결과를 보기 전에 고정)", "",
           f"- 계좌(판정): {js} = 처음 {SCENARIOS[js][0]:,.0f} 원 + 매달 {SCENARIOS[js][1]:,.0f} 원, {sc['months']}달. 매수·매도 0.15%.",
           "  달러 자산을 들고 취득가액은 **원화 이동평균**, 양도세 22% × max(0, 그해 실현 원화차익 − 250만 원)을 판 즉시 뗀다.",
           f"  환율은 {FX.FX0:,.0f}원에서 출발해 그 구간의 실제 변화를 따라간다(수준이 아니라 변화만 쓴다 — 모든 팔에 같게).",
           f"- 다리: 필터 없는 고정 2배(일일 리셋, 차입 가산 연 1% + 보수 연 0.9%). 적립금은 모자란 쪽부터, 매년 {sc['harvest_month']}월에 "
           "**그해 남은 공제 안에서만** 다리를 팔아 시장을 산다(= L20A 의 A4_ALLOW, 추가 세금 0). **가격 신호는 한 줄도 쓰지 않는다.**",
           "- 팔: " + " · ".join(f"**{a}**={ARM_NOTE[a]}" for a in ARMS),
           "- 비교 대상: 실제 환율 팔은 `K_MKT`(같은 환율로 시장만 보유), 환율 고정 팔은 `K_MKTF` — **같은 환율·같은 가격 경로끼리** 비교한다.",
           f"- 통과(WEIGHT_OK_KRW) ⇔ **두 시대 모두** ① 시장보다 많이 남은 경로 ≥ {WIN_MIN:.0%} ② 세후 IRR 차이 중앙값 ≥ +{MED_MIN * 100:.1f}%p "
           f"③ 10분위 ≥ {P10_MIN * 100:.1f}%p ④ 계좌 최대낙폭 중앙값이 시장보다 {MDD_GAP_MAX * 100:.0f}%p 넘게 나쁘지 않음.",
           "  네 관문은 lev-weight-frontier-v1(2026-11-12)·frontier-lev-rebal-v1 의 것을 **그대로** 썼다 — 전이 검사이기 때문이다.",
           f"- 상한 = 15% 부터 차례로 올라가며 끊기지 않고 통과한 가장 큰 비중. 엄격 판은 거기에 '말기 다리 비중 중앙 ≤ {LEG_W_MAX:.0%}'(드리프트)를 더한 것 — 보조 보고다.",
           f"- 가상 역사: 원형 블록 부트스트랩(블록 {sc['block_days']}거래일), 시대마다 경로 {sc['n_paths']}개.",
           "  시대 = fx_a(1981-04~2002-12) · fx_b(2003-01~2024-09). 한 경로 안에서 **시장·금리·환율이 같은 날짜 덩어리**를 쓴다(위기 때 환율 움직임 보존).",
           "  fx_full·실제 역사·계좌 크기 3종(S2·S3)은 **보고만**. 2024-10 이후는 떼어 둔 소진 구간이라 쓰지 않는다.",
           f"- 판정 팔 {len(JUDGED)}개뿐이고 비중 격자·문턱·구간은 결과를 보기 전에 고정했다.",
           "  겹침 공시: 비중 격자와 1927~2024 가격은 lev-weight-frontier-v1·l15f-robust-v1·frontier-lev-rebal-v1 이 이미 봤다. "
           "**새 것은 자료(원/달러 일별을 시장·금리와 같은 날짜 덩어리로 넣은 위험 측정)와 메커니즘(원화 약세의 위기 상관)이다.**",
           "  사람 메모(2026-11-12)의 '전진 원장 후보를 다시 재지 말 것'과의 관계: 이 연구는 후보의 성적이 아니라 **위험 관문의 측정 단위**를 고치는 것이고, w20(=L20A)은 눈금으로만 들어간다.", "",
           "- " + rp.power_line(r["power"]),
           "  (주의: IR 기반 검정력은 수익 쪽 관문에 대한 것이다. 이 연구의 핵심은 **낙폭 관문**이므로 낙폭 열을 함께 읽어야 한다.)", "",
           f"자료: {r['source']}", ""]

    for name in [*ERAS, *REPORT_ERAS]:
        b = e.get(name, {})
        if not b or b.get("skipped"):
            out += [f"## {name} — 자료 부족으로 건너뜀", ""]
            continue
        tag = " (보고만)" if name in REPORT_ERAS else ""
        out += [f"### {name}{tag} 환율 진단 — {b.get('first_day')}~{b.get('last_day')}, {b.get('n_days')}일: "
                f"기간 전체 원화 변화 {L.pct(b.get('fx_total_change'), True)} · 연 {L.pct(b.get('fx_ann_change'), True, 2)} · "
                f"시장·환율 일 변화 상관 {num(b.get('corr_mkt_fx'), 3)}", ""]
        for scn in SCENARIOS:
            blk = b.get(scn)
            if not blk:
                continue
            mark = "판정" if scn == js and name in ERAS else "보고만"
            lump, monthly = SCENARIOS[scn]
            out += [f"## {name}{tag} · {scn}(목돈 {lump / 1e4:,.0f}만 + 월 {monthly / 1e4:,.0f}만, {mark}) — 가상 역사 {b.get('n_paths')}개, {b.get('months')}달", "",
                    "| 팔 | 기준선 | 이긴 비율 | IRR 차이 중앙/10분위 | 세후 IRR 중앙 | 계좌 낙폭 중앙 (나쁜 10%) | 낙폭 차이 | 말기 다리 비중 | 평균 노출 | 낸 세금 중앙 | 말기 환율 | 미달 관문 |",
                    "|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for a in ARMS:
                x = blk.get(a, {})
                vb = x.get("vs_base") or {}
                ck = "—" if not vb else (",".join(k for k, z in (vb.get("checks") or {}).items() if not z) or "모두 충족")
                out.append(
                    f"| {a} | {x.get('base')} | {L.pct(vb.get('share_win'), nd=0) if vb else '—'} | "
                    f"{L.pct(vb.get('median_diff_irr'), True, 2) if vb else '—'} / {L.pct(vb.get('p10_diff_irr'), True, 2) if vb else '—'} | "
                    f"{L.pct(x.get('median_irr'), nd=2)} | {L.pct(x.get('median_mdd'), True)} ({L.pct(x.get('p10_mdd'), True)}) | "
                    f"{L.pct(vb.get('mdd_gap'), True) if vb else '—'} | {L.pct(x.get('median_w_end'))} | "
                    f"{num(x.get('median_exposure'))} | {man(x.get('median_tax_krw'))} | {num(x.get('median_fx_end'), 0)}원 | {ck} |")
            fd = blk.get("fx_diag") or {}
            out += ["", "환율의 몫(실제 − 고정): 시장만 보유 낙폭 중앙 "
                    f"{L.pct(fd.get('mkt_mdd_real_minus_fix'), True, 2)} · 세후 IRR 중앙 {L.pct(fd.get('mkt_irr_real_minus_fix'), True, 2)} · "
                    + " · ".join(f"w{int(round(w * 100))} 낙폭 차이 {L.pct(fd.get(f'gap_real_minus_fix_w{int(round(w * 100))}'), True, 2)}"
                                 for w in WEIGHTS), ""]

    out += ["## 실제 역사(겹치지 않는 30년 구간 · 보고만)", "",
            "| 구간 | " + " | ".join(ARMS) + " |", "|---|" + "---|" * len(ARMS)]
    for w in r["real_history"]:
        out.append(f"| {w['start']}~{w['end']} | " + " | ".join(L.pct(w[a]["irr"], nd=2) for a in ARMS) + " |")
    f = r["real_full"]
    out += ["", f"전체 한 경로({f['start']}~{f['end']}, {f['months']}달, 말기 환율 {num(f.get('fx_end'), 0)}원): " +
            " · ".join(f"{a} IRR {L.pct(f[a]['irr'], nd=2)}/낙폭 {L.pct(f[a]['mdd'], True)}/말기 다리 {L.pct(f[a]['w_end'])}"
                       for a in ARMS), "",
            "## 주의", "",
            "- **환율 고정 팔은 환헤지 상품이 아니다.** 선물환 비용·금리차 캐리를 넣지 않은 '환율이 없는 세계'다. 헤지 수익률의 대리로 읽으면 안 된다.",
            "- 환율 자료는 1981-04 부터다(고정환율기 제외). 한 시대가 약 21년이라 가상 역사의 원재료가 짧고, 가격 쪽은 여러 연구가 이미 본 구간이다.",
            "- fx_a 는 관리변동환율 + 1997 위기가 섞인 시대다. 한 시대만 통과하면 FAIL 로 본다(결과를 본 뒤 시대를 고르지 않기 위해).",
            "- 계좌 낙폭은 **월말 원화 가치** 기준이라 달 안의 더 깊은 낙폭은 빠지고, 환율 변동이 낙폭에 섞여 있다(모든 팔에 같게 적용).",
            "- 다리는 **합성 2배**다. 실제 상품(SSO)·정밀 세금은 engine-candidate-v1 이 2006~2024 한 역사에서만 확인했다.",
            "- 원화 낙폭이 얕아지는 것은 **환율 위험을 지는 대가**이기도 하다: 원화가 강해지는 시대에는 반대로 작용하고, 수익 쪽에도 환율이 섞여 들어온다.",
            "- 비중을 올려 늘어나는 수익은 **거의 전부 시장 노출(베타)의 값**이다 — 알파가 아니다. 낙폭 열과 함께 읽을 것.",
            "- 금융소득종합과세·건강보험료·배당 원천징수 미반영. wash-sale 규정이 없다는 전제. 투자 조언이 아니다.",
            "- 통과해도 **사용자 확인이 필요한 제안**까지다. 엔진은 바뀌지 않는다."]
    if r["smoke"]:
        out += ["", "스모크 실행: 가짜 자료·짧은 구간이라 숫자에 의미가 없다."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    raise SystemExit(L.Runner(RULES_VERSION).run(body))
