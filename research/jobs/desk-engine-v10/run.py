"""desk-engine-v10 — 판단 엔진 10판: 6판 분위수에서 이론으로 낸 15% 낙폭 확률(표류 있는 브라운 운동의 최솟값 식, 배우는 값 없음)을
6판 낙폭 확률과 고정 비율(반반)로 섞고 기간이 길수록 작아지지 않게 한 것, 대 1판 앙상블.

사전 등록(SPEC.md, research/jobs/desk-engine-lab-v10/SPEC.md): 판정 규칙·상수는 결과를 보기 전에 고정했다. 바꾸려면 새 id.
자료·점 집합·판정 열쇠 8개·유의수준은 1~9판과 같다. 6판 걸어 나가기를 같은 실행 안에서 그대로 다시 돌고(1판 앙상블·3·5·6판 최종도),
그 위에서 낙폭 확률만 바꾼다. 걸음마다·층마다 체크포인트에 저장하고 다시 실행되면 건너뛴다.
"""

from __future__ import annotations

import argparse
import gc
import importlib.util
import json
import math
import sys
import time
from pathlib import Path
from typing import Optional

if __name__ == "__main__" and "--smoke" not in sys.argv[1:]:
    # 코어·수치 계산 스레드 수는 numpy 를 읽기 전에 정해야 듣는다(늘 1개, KST 0~8시 2개까지 — desk-night/night.py)
    _spec = importlib.util.spec_from_file_location("desk_night", Path(__file__).resolve().parents[1] / "desk-night" / "night.py")
    sys.modules["desk_night"] = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(sys.modules["desk_night"])
    sys.modules["desk_night"].setup(time.time())

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# --- 사전 등록 상수 (바꾸지 않는다) ------------------------------------------------------------------
STUDY = "desk-engine-v10"
RULES_VERSION = "desk-engine/v10"
DATA_END = "2026-11-20"
JUDGED_END = "2024-09-30"
LAYERS = ("market", "industry", "stock")
FAMILY = (("MKT_Q63", "market", "63:q"), ("MKT_DD63", "market", "63:dd15"), ("IND_Q63", "industry", "63:q"),
          ("IND_DD63", "industry", "63:dd15"), ("IND_BEAT63", "industry", "63:beat"), ("STK_Q63", "stock", "63:q"),
          ("STK_DD63", "stock", "63:dd15"), ("STK_BEAT63", "stock", "63:beat"))
ALPHA = 0.05 / len(FAMILY)
LABELS = ("BEATS_V1", "FAIL", "NOT_EVALUABLE")
SWITCH_MIN_PASS, SWITCH_WORST = 3, -0.005     # 판단판 교체를 '제안'할 기준(3~8판과 같다, 자동 반영 아님)
PREFER_WORST_VS_V6 = -0.005                   # 6판보다 10판을 권할 기준: 통과 수가 6판 이상, 6판 대비 기량 평균 > 0, 가장 나쁜 열쇠가 이 값 이상
LIMITS = [
    "10판의 설계는 1~9판 결과(같은 자료)를 보고 정했다. 같은 자료를 열 번째 쓴다. 식·섞는 비율은 결과를 보기 전에 정했고 배우는 값이 없지만, "
    "'걸어 나가며 배우는 덧층은 시대가 바뀌면 손해'라는 방향은 7~9판 표에서 읽은 것이다 — 2024-10 이후 보고값과 판단판의 실전 기록이 깨끗한 확인이다.",
    "이론 낙폭 확률은 정규 분포(브라운 운동)를 가정한다. 실제 수익은 꼬리가 두껍고 변동성이 몰려 오므로 짧은 기간의 큰 낙폭은 덜 잡을 수 있다. "
    "폭 σ 는 6판의 10~90% 구간에서 읽으므로 6판 구간이 넓으면(80% 구간 적중 80~87%) σ 도 크게 잡힌다.",
    "분위수·오를 확률·시장 초과 확률은 6판 그대로다. 바뀌는 칸은 15% 낙폭 확률뿐이다.",
    "종목 층은 Yahoo 수정 종가라 상장폐지 종목이 빠져 있다(생존 편향). 하락 위험이 실제보다 낮게 잡힌다.",
    "겹치는 기간의 예측은 독립이 아니다. 달력 구획 검정은 이를 줄일 뿐 없애지 못한다.",
    "분포·확률을 맞히는 것과 돈을 버는 것은 다르다. 이 연구는 수익률 개선을 주장하지 않는다.",
]


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def L10():
    return _load("desk_engine_lab_v10", "research/jobs/desk-engine-lab-v10/lab.py")


def R6():
    """6판 run.py — 자료·점 만들기(VIX 포함)·체크포인트 도구를 그대로 쓴다."""
    return _load("desk_engine_v6", "research/jobs/desk-engine-v6/run.py")


def R1():
    return R6().R1()


def NIGHT():
    """계산 자원·마감 규칙(늘 코어 1개, KST 0~8시 2개까지 — 2026-11-30 사용자 지시) — 판정·계산과 무관."""
    return _load("desk_night", "research/jobs/desk-night/night.py")


WALK_DEFAULT_SECONDS = {"market": 180, "industry": 1800, "stock": 2400}   # 걸음 하나의 예상 시간(기록이 없을 때, 넉넉히)
MERGE_DEFAULT_SECONDS = {"market": 60, "industry": 300, "stock": 600}     # 합치기·낙폭 확률·채점 예상 시간
LOAD_SECONDS = 420                                                        # 자료 읽기·점 만들기 예상 시간
CLOCK = None                                                              # main 이 정한다(None 이면 마감을 보지 않는다)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _fp(*parts, Q: Optional[dict] = None) -> str:
    return R6()._fingerprint(STUDY, RULES_VERSION, L10().LAB_VERSION, *parts, Q=Q)


def _check(need: float, what: str) -> None:
    if CLOCK is not None:
        CLOCK.check(need, what)


def holdout_cells(P: dict, out: dict) -> dict:
    """2024-10 이후 기준일 예측(보고만): V10 의 기량(대 CLIM·대 ENS1·대 V6·대 V5)."""
    lab = L10()
    res = {}
    late = P["date"] > np.datetime64(JUDGED_END)
    for hi, h in enumerate(lab.HORIZONS):
        for k, kind in enumerate(lab.KINDS):
            Lm = lab.L2.cell_loss(out, hi, k)
            ok = late & np.isfinite(Lm).all(axis=1)
            if ok.any():
                m = Lm[ok].mean(axis=0)
                res[f"{h}:{kind}"] = {"n_points": int(ok.sum()), "skill_vs_clim": lab.V._skill(m[0], m[lab.I_V10]),
                                      "skill_vs_v1": lab.V._skill(m[lab.I_ENS1], m[lab.I_V10]), "skill_vs_v6": lab.V._skill(m[lab.I_V6], m[lab.I_V10]),
                                      "skill_vs_v5": lab.V._skill(m[lab.I_V5], m[lab.I_V10]),
                                      "bar_vs_v6": lab.V._skill(m[lab.I_V6], m[lab.I_BAR10])}
    return res


def run_layer(name: str, Ps: Optional[dict], ckpt: Optional[Path] = None, smoke: bool = False) -> Optional[dict]:
    """한 층: 6판 걸음(체크포인트) → merge6 → BAR10·V10 을 더해 채점."""
    lab, r6 = L10(), R6()
    if Ps is None or len(Ps["base"]["date"]) == 0:
        return None
    P = Ps["base"]
    ck = None if ckpt is None else Path(ckpt)
    tags = lab.walk_tags(name)
    wkey = {t: _fp(name, t, int(smoke), Q=Ps[t]) for t in tags}
    lkey = _fp(name, int(smoke), *wkey.values())
    lpath = None if ck is None else ck / f"layer_{name}.pkl"
    saved = r6._load_pickle(lpath, lkey)
    if saved is not None:
        log(f"{name} 체크포인트에서 이어받음")
        return {"P": P, "Ps": Ps, **saved}
    t0 = time.time()
    wpath = {t: None if ck is None else ck / f"walk_{name}_{t}.pkl" for t in tags}
    dpath = None if ck is None else ck / "walk_seconds.json"
    secs = json.loads(dpath.read_text(encoding="utf-8")) if dpath is not None and dpath.exists() else {}
    done = {}
    progress = lambda tag, i, n: log(f"{name} {tag} 걸어 나가기 {i}/{n}")  # noqa: E731
    for t in tags:
        w = r6._load_pickle(wpath[t], wkey[t])
        if w is not None:
            done[t] = w
            log(f"{name} {t} 걸음을 체크포인트에서 이어받음")
            continue
        _check(1.2 * max([v for k, v in secs.items() if k.startswith(f"{name}:")], default=WALK_DEFAULT_SECONDS[name]), f"{name} {t} 걸음")
        t1 = time.time()
        done[t] = lab.walk_one(Ps[t], t, progress)
        secs[f"{name}:{t}"] = round(time.time() - t1, 1)
        if dpath is not None:
            dpath.write_text(json.dumps(secs), encoding="utf-8")
        if wpath[t] is not None:
            r6._save_pickle(wpath[t], wkey[t], done[t])
        log(f"{name} {t} 걸음 끝: {time.time() - t0:.0f}초")
    _check(1.2 * secs.get(f"{name}:merge", MERGE_DEFAULT_SECONDS[name]), f"{name} 합치기·채점")
    t1 = time.time()
    out = lab.merge6(name, done)
    del done
    o10 = lab.extend10(out, P)
    del out
    eras = R1().ERAS[name]
    layer = {"cells": lab.score_layer10(P, o10, eras, JUDGED_END, ALPHA), "scales": None, "holdout": holdout_cells(P, o10),
             "dd": lab.dd_stats(P, o10, eras, JUDGED_END)}
    layer["out"] = {k: v for k, v in o10.items() if k in ("calibrate", "dd_harx", "stats_short", "stats_long", "stats_v5")}
    del o10
    secs[f"{name}:merge"] = round(time.time() - t1, 1)
    if dpath is not None:
        dpath.write_text(json.dumps(secs), encoding="utf-8")
    gc.collect()
    if lpath is not None:
        r6._save_pickle(lpath, lkey, layer)
        for p in wpath.values():
            if p is not None and p.exists():
                p.unlink()
    log(f"{name} 완료: 점 {len(P['date'])}개, {time.time() - t0:.0f}초")
    return {"P": P, "Ps": Ps, **layer}


# ---------------------------------------------------------------- 판정
def _passes(d: dict) -> bool:
    """판정 규칙: 한쪽 p < ALPHA 이고 모든 시대의 기량 > 0."""
    return bool(d["p"] is not None and d["p"] < ALPHA and all(e["skill"] is not None and e["skill"] > 0 for e in d["eras"].values()))


def verdicts_of(layers: dict) -> dict:
    v = {}
    for key, layer, cell in FAMILY:
        c = (layers.get(layer) or {}).get("cells", {}).get(cell)
        if c is None or not c["vs_v1"]["evaluable"]:
            v[key] = {"label": "NOT_EVALUABLE", "layer": layer, "cell": cell, "grade": "없음"}
            continue
        d = c["vs_v1"]
        v[key] = {"label": "BEATS_V1" if _passes(d) else "FAIL", "layer": layer, "cell": cell, "skill": d["skill"], "p": d["p"],
                  "eras": {n: e["skill"] for n, e in d["eras"].items()}, "grade": d["grade"],
                  "skill_vs_v6": c["vs_v6"]["skill"], "p_vs_v6": c["vs_v6"]["p"], "grade_vs_v6": c["vs_v6"]["grade"],
                  "bar_skill_vs_v6": c["bar_vs_v6"]["skill"], "bar_skill_vs_v1": c["bar_vs_v1"]["skill"], "bar_label": "BEATS_V1" if _passes(c["bar_vs_v1"]) else "FAIL",
                  "v6_label": "BEATS_V1" if _passes(c["v6_vs_v1"]) else "FAIL", "v6_skill_vs_v1": c["v6_vs_v1"]["skill"], "v6_p_vs_v1": c["v6_vs_v1"]["p"],
                  "skill_vs_v5": c["vs_v5"]["skill"], "v5_label": "BEATS_V1" if _passes(c["v5_vs_v1"]) else "FAIL",
                  "v3_label": "BEATS_V1" if _passes(c["v3_vs_v1"]) else "FAIL",
                  "skill_vs_clim": c["vs_clim"]["skill"], "grade_vs_clim": c["vs_clim"]["grade"],
                  "v6_skill_vs_clim": c["v6_vs_clim"]["skill"], "v1_skill_vs_clim": c["v1_vs_clim"]["skill"], "v1_grade_vs_clim": c["v1_vs_clim"]["grade"]}
    return v


def switch_advice(verdicts: dict) -> dict:
    """판단판을 10판으로 바꾸기를 제안할 만한가, 6판보다 10판을 권할 만한가(미리 고정한 기준, 자동 반영 아님 — 사용자 확인이 필요하다)."""
    judged = [v for v in verdicts.values() if v["label"] != "NOT_EVALUABLE"]
    n_pass = sum(v["label"] == "BEATS_V1" for v in judged)
    n_pass6 = sum(v.get("v6_label") == "BEATS_V1" for v in judged)
    n_pass5 = sum(v.get("v5_label") == "BEATS_V1" for v in judged)
    n_pass3 = sum(v.get("v3_label") == "BEATS_V1" for v in judged)
    worst = min((v["skill"] for v in judged if v.get("skill") is not None), default=None)
    vs6 = [v["skill_vs_v6"] for v in judged if v.get("skill_vs_v6") is not None]
    ok = bool(n_pass >= SWITCH_MIN_PASS and worst is not None and worst >= SWITCH_WORST)
    prefer = bool(ok and vs6 and n_pass >= n_pass6 and float(np.mean(vs6)) > 0 and min(vs6) >= PREFER_WORST_VS_V6)
    return {"propose_switch": ok, "prefer_v10_over_v6": prefer, "n_pass": int(n_pass), "n_pass_v6": int(n_pass6), "n_pass_v5": int(n_pass5),
            "n_pass_v3": int(n_pass3), "n_judged": len(judged), "worst_skill_vs_v1": worst,
            "mean_skill_vs_v6": float(np.mean(vs6)) if vs6 else None, "worst_skill_vs_v6": min(vs6) if vs6 else None,
            "rule": f"BEATS_V1 {SWITCH_MIN_PASS}개 이상이고 1판 대비 기량이 {SWITCH_WORST} 아래인 열쇠가 없음",
            "rule_prefer": f"위 기준을 채우고, 통과 수가 6판(같은 실행에서 다시 계산) 이상, 6판 대비 기량 평균 > 0, 6판 대비 기량이 {PREFER_WORST_VS_V6} 아래인 열쇠가 없음"}


# ---------------------------------------------------------------- 모형
def model_of(layers: dict, data_info: dict, smoke: bool) -> dict:
    """6판 모형(층 설정·서고) + 낙폭 확률 규칙(식·섞는 비율 — 배우는 값 없음)."""
    lab, r6 = L10(), R6()
    m = {"study": STUDY, "lab_version": lab.LAB_VERSION, "base_model": "desk-engine-v6 (같은 실행에서 다시 계산)", "data_end": DATA_END,
         "smoke": smoke, "horizons": list(lab.HORIZONS), "taus": list(lab.TAUS), "events": list(lab.EVENTS), "kinds": list(lab.KINDS),
         "alpha_family": ALPHA, "dd_rule": {"mix_v6": lab.MIX, "z90": lab.Z90, "beta_discrete": lab.BETA_DISCRETE, "dd_log": lab.V.DD_LOG,
                                             "monotone_over_horizons": True}, "layers": {}}
    for name, r in layers.items():
        if r is None:
            continue
        lm = r6.layer_model(r["Ps"], r["out"])
        lm.update(library=f"library_{name}.csv", borrow_library="library_industry.csv" if r["P"].get("borrow") is not None else None,
                  cells={k: {"grade": c["vs_clim"]["grade"], "skill": c["vs_clim"]["skill"], "p": c["vs_clim"]["p"],
                             "evaluable": c["vs_clim"]["evaluable"], "grade_vs_v1": c["vs_v1"]["grade"], "skill_vs_v1": c["vs_v1"]["skill"],
                             "grade_vs_v6": c["vs_v6"]["grade"], "skill_vs_v6": c["vs_v6"]["skill"],
                             "bar_skill_vs_v6": c["bar_vs_v6"]["skill"]} for k, c in r["cells"].items()})
        m["layers"][name] = lm
    m["data"] = data_info
    return m


def now_reading(layers: dict, fr: dict) -> Optional[dict]:
    """시장의 마지막 날 읽기(보고용): 6판 실시간 경로 → 이론 낙폭 확률·V10."""
    lab, r6 = L10(), R6()
    r = layers.get("market")
    st = None if r is None else lab.L6.latest_state6(fr["mlp"], None, fr.get("lvix"))
    if st is None:
        return None
    libs, blibs = r6.live_libs(r, layers.get("industry"))
    f = lab.L6.forecast_live6(libs, r6.layer_model(r["Ps"], r["out"]), st, blibs)
    pbar, p10 = lab.v10_live(f["q"]["V6"], f["p"]["V6"])
    num = lambda a: [None if not np.isfinite(v) else float(v) for v in a]  # noqa: E731
    return {"date": str(st["date"].date()), "dd": float(math.expm1(st["x"][0])),
            "rows": [{"h": h, "p_v10": num(p10[hi]), "dd_bar": num([pbar[hi]])[0], "p_v6": num(f["p"]["V6"][hi]), "p_v1": num(f["p"]["ENS1"][hi]),
                      "p_clim": num(f["p"]["CLIM"][hi]), "q_v6": num(f["q"]["V6"][hi])} for hi, h in enumerate(lab.HORIZONS)]}


def run(smoke: bool, ckpt: Optional[Path] = None) -> tuple:
    lab = L10()
    fr, sets, data_info = R6().build_points(smoke)
    layers = {name: run_layer(name, sets[name], ckpt, smoke) for name in LAYERS}
    verdicts = verdicts_of(layers)
    summary = {k: (f"{v['label']} · 등급 {v['grade']}" + ("" if v["label"] == "NOT_EVALUABLE" else
                                                         f" · 1판 대비 기량 {v['skill']:+.3f} · p {v['p']:.4f} · 6판 대비 {v['skill_vs_v6']:+.3f}"))
               for k, v in verdicts.items()}
    meta = lambda r: {"n_points": int(len(r["P"]["date"])), "n_assets": len(r["P"]["names"]), "calibrate": bool(r["out"]["calibrate"]),  # noqa: E731
                      "dd_harx": bool(r["out"]["dd_harx"]), "first_origin": str(r["P"]["date"][0]), "last_origin": str(r["P"]["date"][-1]),
                      "dd": r["dd"], "holdout": r["holdout"]}
    for n, r in layers.items():
        if r is not None:
            r["name"] = n
    res = {"study": STUDY, "rules_version": RULES_VERSION, "lab_version": lab.LAB_VERSION, "smoke": smoke, "data_end": DATA_END,
           "judged_end": JUDGED_END, "family": {"keys": [k for k, _, _ in FAMILY], "alpha": ALPHA, "alpha_expr": "0.05/8"},
           "verdicts": verdicts, "switch_advice": switch_advice(verdicts), "summary": summary, "data": data_info, "limits": LIMITS,
           "layers": {n: None if r is None else meta(r) for n, r in layers.items()},
           "cells": {n: None if r is None else {"cells": r["cells"]} for n, r in layers.items()},
           "now": now_reading(layers, fr)}
    return res, layers, model_of(layers, data_info, smoke)


# ---------------------------------------------------------------- 보고서
def report(res: dict) -> str:
    lab, r1 = L10(), R1()
    _f, _pct, KN, LN = r1._f, r1._pct, r1.KIND_NAMES, r1.LAYER_NAMES
    adv = res["switch_advice"]
    yn = lambda b: "제안함" if b else "제안하지 않음"  # noqa: E731
    cmp = lambda d, g=True: f"{_f(d['skill'])} ({_f(d['p'], '{:.3f}')}" + (f", {d['grade']})" if g else ")")  # noqa: E731
    out = [f"# {STUDY} — 판단 엔진 10판: 이론 낙폭 확률(배우는 값 없음)을 6판과 반반 섞기 대 1판 앙상블", ""]
    if res["smoke"]:
        out += ["**스모크(가짜 자료) 실행 — 숫자에 뜻이 없다.**", ""]
    out += ["## 한눈에", "",
            "- 무엇을 했나: 6판을 같은 실행에서 그대로 다시 돌고, 15% 낙폭 확률만 바꿨다. 새 입력·새 후보·걸어 나가며 배우는 값은 없다.",
            f"  BAR10: 6판 분위수의 중앙값 μ 와 폭 σ = (q0.9 − q0.1)/(2·{lab.Z90:.4f}) 로, 표류 있는 브라운 운동이 기간 안에 ln 0.85 아래로 내려갈 확률(닫힌 식, "
            f"하루 단위 관측 보정 β = {lab.BETA_DISCRETE}).",
            f"  V10: 낙폭 = {lab.MIX} · 6판 + {1 - lab.MIX} · BAR10, 같은 기준일에서 기간이 길수록 작아지지 않게(누적 최댓값). 분위수·오를 확률·시장 초과 확률은 6판 그대로.",
            "- 비교 대상: 1판 앙상블(ENS1, 판정), 6판·5판·3판 최종·BAR10(보고) — 모두 같은 실행 안에서 원래 규칙 그대로 다시 계산.",
            f"- 판정 8개(유의수준 0.05/8 = {ALPHA:.5f}).",
            f"- 판단판 교체 제안 기준(미리 고정, 자동 반영 아님): {adv['rule']} → **{yn(adv['propose_switch'])}** "
            f"(통과 {adv['n_pass']}/{adv['n_judged']}, 가장 나쁜 열쇠 {_f(adv['worst_skill_vs_v1'])}).",
            f"- 6판보다 10판을 권하는 기준(미리 고정): {adv['rule_prefer']} → **{'10판을 권함' if adv['prefer_v10_over_v6'] else '10판을 권하지 않음'}** "
            f"(6판 통과 {adv['n_pass_v6']}/{adv['n_judged']}, 5판 {adv['n_pass_v5']}, 3판 {adv['n_pass_v3']}, 6판 대비 기량 평균 {_f(adv['mean_skill_vs_v6'])}, "
            f"가장 나쁜 열쇠 {_f(adv['worst_skill_vs_v6'])}).", "",
            "## 판정 (V10 대 1판)", "",
            "| 열쇠 | 층 | 칸 | 판정 | 1판 대비 기량 | p | 시대별 | 6판 대비 기량 (p, 등급) | 6판의 판정 · 1판 대비 (p) | BAR10 판정 · 대 6판 | 5판 · 3판 판정 | 과거 평균 대비: 10판 / 6판 / 1판 |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["verdicts"].items():
        h, kind = v["cell"].split(":")
        eras = " · ".join(f"{n} {_f(s)}" for n, s in (v.get("eras") or {}).items()) or "—"
        out.append(f"| {k} | {LN[v['layer']]} | {h}일 {KN[kind]} | {v['label']} | {_f(v.get('skill'))} | {_f(v.get('p'), '{:.4f}')} | {eras} | "
                   f"{_f(v.get('skill_vs_v6'))} ({_f(v.get('p_vs_v6'), '{:.3f}')}, {v.get('grade_vs_v6', '—')}) | "
                   f"{v.get('v6_label', '—')} · {_f(v.get('v6_skill_vs_v1'))} ({_f(v.get('v6_p_vs_v1'), '{:.4f}')}) | "
                   f"{v.get('bar_label', '—')} · {_f(v.get('bar_skill_vs_v6'))} | {v.get('v5_label', '—')} · {v.get('v3_label', '—')} | "
                   f"{_f(v.get('skill_vs_clim'))} / {_f(v.get('v6_skill_vs_clim'))} / {_f(v.get('v1_skill_vs_clim'))} |")
    out += ["", "기량 = 1 − 손실(10판)/손실(비교 대상). 양수면 10판이 더 잘 맞혔다. 분위수·오를 확률·시장 초과 칸은 정의상 6판과 같다.", ""]
    for name in LAYERS:
        r = res["layers"].get(name)
        cs = (res.get("cells") or {}).get(name)
        out += [f"## {LN[name]} 층", ""]
        if r is None or cs is None:
            out += ["평가 불가 — 자료 없음", ""]
            continue
        out += [f"점 {r['n_points']:,}개 · 자산 {r['n_assets']}개 · 기준일 {r['first_origin']} ~ {r['last_origin']}", "",
                "| 기간 | 종류 | 10판 등급(대 평균) | 기량 | 10판 대 1판 (p, 등급) | 10판 대 6판 (p, 등급) | BAR10 대 6판 (p, 등급) | 6판 대 1판 (p) | 2024-10~ 대 1판 / 대 6판 / BAR10 대 6판(보고) |",
                "|---|---|---|---|---|---|---|---|---|"]
        for key, c in cs["cells"].items():
            h, kind = key.split(":")
            if kind != "dd15" and h != "63":
                continue
            ho = (r["holdout"] or {}).get(key) or {}
            out.append(f"| {h}일 | {KN[kind]} | {c['vs_clim']['grade']} | {_f(c['vs_clim']['skill'])} | {cmp(c['vs_v1'])} | {cmp(c['vs_v6'])} | {cmp(c['bar_vs_v6'])} | "
                       f"{cmp(c['v6_vs_v1'], False)} | {_f(ho.get('skill_vs_v1'))} / {_f(ho.get('skill_vs_v6'))} / {_f(ho.get('bar_vs_v6'))} (n {ho.get('n_points', 0)}) |")
        out += ["", "(63일 칸 전부와 모든 기간의 낙폭 칸만 싣는다 — 나머지 칸은 6판과 같다. 전체는 cells_<층>.json.)", "",
                "낙폭 확률의 눈금(판정 기간, 결과를 아는 점): 실제 빈도 대 평균 확률", "",
                "| 기간 | 실제 빈도 | 6판 | BAR10 | V10 | 누적 최댓값이 올린 점 | 시대별 실제 / 6판 / BAR10 |", "|---|---|---|---|---|---|---|"]
        for h, d in (r.get("dd") or {}).items():
            pp = lambda x: _f(x, "{:.1%}")  # noqa: E731
            era = " · ".join(f"{n} {pp(e['rate'])}/{pp(e['V6'])}/{pp(e['BAR10'])}" for n, e in d["by_era"].items())
            out.append(f"| {h}일 | {pp(d['rate'])} | {pp(d['V6'])} | {pp(d['BAR10'])} | {pp(d['V10'])} | {pp(d['raised_by_monotone'])} | {era} |")
        out.append("")
    now = res.get("now")
    if now:
        out += ["## 시장의 지금 읽기 (설명용, 추천 아님)", "", f"기준일 {now['date']} · 1년 고점 대비 {_pct(now['dd'])}", "",
                "| 기간 | 오를 확률 6판 / 1판 | 15% 이상 빠질 확률 10판 / 이론(BAR10) / 6판 / 1판 / 평균 | 80% 구간 6판 |", "|---|---|---|---|"]
        for row in now["rows"]:
            band = lambda q: "—" if q[0] is None or q[4] is None else f"{_pct(math.expm1(q[0]))} ~ {_pct(math.expm1(q[4]))}"  # noqa: E731
            out.append(f"| {row['h']}일 | " + " / ".join(_f(row[k][0], "{:.0%}") for k in ("p_v6", "p_v1")) + " | " +
                       " / ".join([_f(row["p_v10"][1], "{:.0%}"), _f(row["dd_bar"], "{:.0%}")] + [_f(row[k][1], "{:.0%}") for k in ("p_v6", "p_v1", "p_clim")]) +
                       f" | {band(row['q_v6'])} |")
        out.append("")
    out += ["## 한계", ""] + [f"- {x}" for x in res["limits"]] + ["", "## 자료", "", "```", json.dumps(res["data"], ensure_ascii=False, indent=1), "```", ""]
    return "\n".join(out)


def _dump(path: Path, obj) -> None:
    """작은 JSON(실행기는 256KB 넘는 파일을 저장소에 올리지 않는다)."""
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--checkpoint", required=True)
    p.add_argument("--smoke", action="store_true")
    a = p.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    Path(a.checkpoint).mkdir(parents=True, exist_ok=True)
    global CLOCK
    night = NIGHT()
    CLOCK = None if a.smoke else night.Clock()
    if not a.smoke:
        night.govern()
        log(f"코어 {night.cores_at(time.time())}개로 시작(늘 1개, KST 0~8시 2개까지)")
    try:
        _check(LOAD_SECONDS, "자료 읽기")
        res, layers, model = run(a.smoke, Path(a.checkpoint))
    except night.Paused as e:
        log(f"멈춤 — {e}")
        return night.EXIT_PAUSED
    clean = R1()._clean
    res, model = clean(res), clean(model)
    lab = L10()
    for name in LAYERS:
        r = layers.get(name)
        df = pd.DataFrame(columns=["dd"]) if r is None else lab.L6.export_library6(r["Ps"]["short"])
        df.to_csv(out / f"library_{name}.csv", index=False)
    cells = res.pop("cells")
    for name in LAYERS:
        _dump(out / f"cells_{name}.json", cells.get(name))
    (out / "REPORT.md").write_text(report(dict(res, cells=cells)), encoding="utf-8")
    _dump(out / "model.json", model)
    _dump(out / "results.json", res)
    print(json.dumps(res["summary"], ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
