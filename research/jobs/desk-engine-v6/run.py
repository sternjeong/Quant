"""desk-engine-v6 — 판단 엔진 6판: 기간별 변동성 회귀 입력 + 낙폭 확률은 HAR-X 단독 + 시장 층 VIX, 대 1판 앙상블.

사전 등록(SPEC.md, research/jobs/desk-engine-lab-v6/SPEC.md): 판정 규칙·상수는 결과를 보기 전에 고정했다. 바꾸려면 새 id.
자료·점 집합·판정 열쇠 8개·유의수준은 1~5판과 같다. 1판 앙상블·3판 최종·5판 최종은 같은 실행 안에서 원래 규칙 그대로 다시 계산한다.
걸음(묶음 하나의 걸어 나가기)이 끝날 때마다, 그리고 층이 끝날 때 체크포인트에 저장하고 다시 실행되면 건너뛴다.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
import json
import math
import os
import pickle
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
STUDY = "desk-engine-v6"
RULES_VERSION = "desk-engine/v6"
DATA_END = "2026-11-20"
JUDGED_END = "2024-09-30"
VIX_START = "1990-01-01"
LAYERS = ("market", "industry", "stock")
FAMILY = (("MKT_Q63", "market", "63:q"), ("MKT_DD63", "market", "63:dd15"), ("IND_Q63", "industry", "63:q"),
          ("IND_DD63", "industry", "63:dd15"), ("IND_BEAT63", "industry", "63:beat"), ("STK_Q63", "stock", "63:q"),
          ("STK_DD63", "stock", "63:dd15"), ("STK_BEAT63", "stock", "63:beat"))
ALPHA = 0.05 / len(FAMILY)
LABELS = ("BEATS_V1", "FAIL", "NOT_EVALUABLE")
SWITCH_MIN_PASS, SWITCH_WORST = 3, -0.005     # 판단판 교체를 '제안'할 기준(3~5판과 같다, 자동 반영 아님)
PREFER_WORST_VS_V5 = -0.005                   # 5판보다 6판을 권할 기준: 통과 수가 5판 이상, 5판 대비 기량 평균 > 0, 가장 나쁜 열쇠가 이 값 이상
LIMITS = [
    "6판의 설계는 1~5판 결과(같은 자료)를 보고 정했다. 같은 자료를 여섯 번째 쓴다. 특히 '낙폭 확률은 HARX 단독'과 '긴 기간은 짧은 입력을 뺀다'는 5판 표에서 읽은 것이라 "
    "그 몫의 이득은 표본 안 선택이다 — 2024-10 이후 보고값과 판단판의 실전 기록이 깨끗한 확인이다. 새로 재는 것은 시장 층 VIX 뿐이다.",
    "VIX 는 1990년부터라 시장 층 시대 A·B 에서는 VIX 를 모른다(그 점에서는 HARX6 = 5판 입력). VIX 효과는 사실상 1990 이후 점에서만 나온다.",
    "범위 보정을 시장 층에만 쓰는 규칙은 3·4판 결과를 보고 정했다(5판과 같다).",
    "종목 층은 Yahoo 수정 종가라 상장폐지 종목이 빠져 있다(생존 편향). 하락 위험이 실제보다 낮게 잡힌다. 종목 가격 저장소는 실행 사이에 채워질 수 있어 앞선 실행과 점 수가 다를 수 있다(비교 대상은 같은 실행 안에서 다시 계산한다).",
    "겹치는 기간의 예측은 독립이 아니다. 달력 구획 검정은 이를 줄일 뿐 없애지 못한다.",
    "분포를 맞히는 것과 돈을 버는 것은 다르다. 이 연구는 수익률 개선을 주장하지 않는다.",
]


def _load(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, PROJECT_ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def L6():
    return _load("desk_engine_lab_v6", "research/jobs/desk-engine-lab-v6/lab.py")


def R3():
    """3판 run.py — 점 만들기(1판·2판과 같은 점)를 그대로 쓴다."""
    return _load("desk_engine_v3", "research/jobs/desk-engine-v3/run.py")


def R1():
    return R3().R1()


def NIGHT():
    """계산 자원·마감 규칙(늘 코어 1개, KST 0~8시 2개까지 — 2026-11-30 사용자 지시) — 판정·계산과 무관, 사전 등록 뒤에 더함."""
    return _load("desk_night", "research/jobs/desk-night/night.py")


WALK_DEFAULT_SECONDS = {"market": 180, "industry": 1200, "stock": 1800}   # 걸음 하나의 예상 시간(기록이 없을 때, 넉넉히)
LOAD_SECONDS = 420                                                        # 자료 읽기·점 만들기 예상 시간
CLOCK = None                                                              # main 이 정한다(None 이면 마감을 보지 않는다)


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------------------------------------------- 자료
def load_vix(smoke: bool, mlp: Optional[pd.Series] = None) -> tuple:
    """(ln 일 단위 VIX, 자료 정보). 스모크는 시장 자료 뒤쪽 절반에서 실현 변동성으로 만든 가짜 VIX."""
    lab = L6()
    if smoke:
        if mlp is None or len(mlp) < 100:
            return None, {"source": "synthetic", "n": 0}
        r = mlp.diff()
        vol = np.sqrt(r.pow(2).rolling(21, min_periods=15).mean()) * math.sqrt(252.0) * 100.0
        rng = np.random.default_rng(7)
        vix = (vol * 1.15 * np.exp(rng.normal(0.0, 0.1, len(vol)))).iloc[len(vol) // 2:].dropna()
    else:
        from core.market_data import get_price_history
        df = get_price_history("^VIX", start=VIX_START, interval="1d")
        vix = df["Close"]
        idx = pd.DatetimeIndex(vix.index)
        vix.index = (idx.tz_localize(None) if idx.tz is not None else idx).normalize()
        vix = vix[(vix.index >= VIX_START) & (vix.index <= DATA_END)]
        if len(vix) < 5000:
            raise RuntimeError(f"VIX 자료가 모자란다({len(vix)}개) — 6판은 VIX 없이 돌지 않는다")
    lv = lab.vix_log_daily(vix).dropna()
    return lv, {"source": "synthetic" if smoke else "Yahoo ^VIX 종가(VM 가격 저장소)", "n": int(len(lv)),
                "first": None if not len(lv) else str(lv.index[0].date()), "last": None if not len(lv) else str(lv.index[-1].date())}


def build_points(smoke: bool) -> tuple:
    """(시장 자료, {층: 점 표 묶음 또는 None}, 자료 정보). 점 집합은 1~5판과 같고 6판 열만 더한다."""
    lab = L6()
    lvix, vinfo = load_vix(smoke, R1().load_french(smoke)["mlp"] if smoke else None)
    with lab.extended_frames6(lvix):
        fr, points, data_info = R3().build_layers(smoke)
    ind, mkt, stock = points["industry"], points["market"], points["stock"]
    ind6 = None if ind is None else lab.variants("industry", ind)
    sets = {"market": None if mkt is None else lab.variants("market", mkt, ind6),
            "industry": ind6,
            "stock": None if stock is None else lab.variants("stock", stock)}
    data_info["vix"] = vinfo
    return dict(fr, lvix=lvix), sets, data_info


def holdout_cells(P: dict, out: dict) -> dict:
    """2024-10 이후 기준일 예측(보고만): V6 의 기량(대 CLIM·대 ENS1·대 V5·대 V3)."""
    lab = L6()
    res = {}
    late = P["date"] > np.datetime64(JUDGED_END)
    for hi, h in enumerate(lab.HORIZONS):
        for k, kind in enumerate(lab.KINDS):
            Lm = lab.L2.cell_loss(out, hi, k)
            ok = late & np.isfinite(Lm).all(axis=1)
            if ok.any():
                m = Lm[ok].mean(axis=0)
                res[f"{h}:{kind}"] = {"n_points": int(ok.sum()), "skill_vs_clim": lab.V._skill(m[0], m[lab.I_V6]),
                                      "skill_vs_v1": lab.V._skill(m[lab.I_ENS1], m[lab.I_V6]), "skill_vs_v5": lab.V._skill(m[lab.I_V5], m[lab.I_V6]),
                                      "skill_vs_v3": lab.V._skill(m[lab.I_V3], m[lab.I_V6])}
    return res


# ---------------------------------------------------------------- 체크포인트
def _fingerprint(*parts, Q: Optional[dict] = None) -> str:
    """체크포인트가 지금 점 집합·규칙과 같은 계산의 것인지 가리는 지문."""
    h = hashlib.sha1()
    h.update("|".join(map(str, (STUDY, RULES_VERSION, L6().LAB_VERSION) + parts)).encode())
    if Q is not None:
        h.update(f"{len(Q['date'])}|{len(Q['names'])}|{','.join(Q['hx'])}".encode())
        h.update(np.ascontiguousarray(Q["date"]).view(np.uint8).tobytes())
        h.update(np.ascontiguousarray(Q["asset"]).astype(np.int64).tobytes())
        h.update(np.ascontiguousarray(np.nan_to_num(Q["HX"], nan=-99.0)).tobytes())
    return h.hexdigest()


def _layer_key(name: str, Ps: dict, smoke: bool) -> str:
    return _fingerprint(name, int(smoke), *(_fingerprint(name, t, int(smoke), Q=Ps[t]) for t in L6().walk_tags(name)))


def _load_pickle(path: Optional[Path], key: str) -> Optional[dict]:
    if path is None or not path.exists():
        return None
    try:
        with path.open("rb") as f:
            saved = pickle.load(f)
    except Exception:  # noqa: BLE001 — 깨진 체크포인트는 버리고 다시 계산
        return None
    return saved["data"] if isinstance(saved, dict) and saved.get("key") == key else None


def _save_pickle(path: Path, key: str, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as f:
        pickle.dump({"key": key, "data": data}, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)


def run_layer(name: str, Ps: Optional[dict], ckpt: Optional[Path] = None, smoke: bool = False) -> Optional[dict]:
    """한 층을 걸어 나가 채점한다. 걸음마다·층마다 저장해 두고 다시 실행되면 끝난 것은 건너뛴다."""
    lab = L6()
    if Ps is None or len(Ps["base"]["date"]) == 0:
        return None
    P = Ps["base"]
    ck = None if ckpt is None else Path(ckpt)
    lpath = None if ck is None else ck / f"layer_{name}.pkl"
    lkey = _layer_key(name, Ps, smoke)
    saved = _load_pickle(lpath, lkey)
    if saved is not None:
        log(f"{name} 체크포인트에서 이어받음")
        return {"P": P, "Ps": Ps, **saved}
    t0 = time.time()
    wkey = {t: _fingerprint(name, t, int(smoke), Q=Ps[t]) for t in lab.walk_tags(name)}
    wpath = {t: None if ck is None else ck / f"walk_{name}_{t}.pkl" for t in wkey}
    done = {}
    for t in wkey:
        w = _load_pickle(wpath[t], wkey[t])
        if w is not None:
            done[t] = w
            log(f"{name} {t} 걸음을 체크포인트에서 이어받음")

    def on_walk(tag: str, w: dict) -> None:
        if wpath[tag] is not None:
            _save_pickle(wpath[tag], wkey[tag], w)
        log(f"{name} {tag} 걸음 끝: {time.time() - t0:.0f}초")

    dpath = None if ck is None else ck / "walk_seconds.json"
    secs = json.loads(dpath.read_text(encoding="utf-8")) if dpath is not None and dpath.exists() else {}
    progress = lambda tag, i, n: log(f"{name} {tag} 걸어 나가기 {i}/{n}")  # noqa: E731
    for t in lab.walk_tags(name):
        if t in done:
            continue
        need = 1.2 * max([v for k, v in secs.items() if k.startswith(f"{name}:")], default=WALK_DEFAULT_SECONDS[name])
        if CLOCK is not None:
            CLOCK.check(need, f"{name} {t} 걸음")
        t1 = time.time()
        done[t] = lab.walk_one(Ps[t], t, progress)
        secs[f"{name}:{t}"] = round(time.time() - t1, 1)
        if dpath is not None:
            dpath.write_text(json.dumps(secs), encoding="utf-8")
        on_walk(t, done[t])
    out = lab.merge6(name, done)
    del done
    eras = R1().ERAS[name]
    layer = {"cells": lab.score_layer6(P, out, eras, JUDGED_END, ALPHA), "scales": lab.scale_cells6(P, out, eras, JUDGED_END, ALPHA),
             "holdout": holdout_cells(P, out)}
    layer["out"] = {k: v for k, v in out.items() if k in ("calibrate", "dd_harx", "stats_short", "stats_long", "stats_v5")}
    del out
    gc.collect()
    if lpath is not None:
        _save_pickle(lpath, lkey, layer)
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
                  "skill_vs_v5": c["vs_v5"]["skill"], "p_vs_v5": c["vs_v5"]["p"], "grade_vs_v5": c["vs_v5"]["grade"],
                  "v5_label": "BEATS_V1" if _passes(c["v5_vs_v1"]) else "FAIL", "v5_skill_vs_v1": c["v5_vs_v1"]["skill"], "v5_p_vs_v1": c["v5_vs_v1"]["p"],
                  "skill_vs_v3": c["vs_v3"]["skill"], "v3_label": "BEATS_V1" if _passes(c["v3_vs_v1"]) else "FAIL",
                  "skill_vs_harx6": c["vs_harx6"]["skill"], "p_vs_harx6": c["vs_harx6"]["p"],
                  "harx6_vs_harx5": c["harx6_vs_harx5"]["skill"], "p_harx6_vs_harx5": c["harx6_vs_harx5"]["p"],
                  "skill_vs_clim": c["vs_clim"]["skill"], "grade_vs_clim": c["vs_clim"]["grade"],
                  "v1_skill_vs_clim": c["v1_vs_clim"]["skill"], "v1_grade_vs_clim": c["v1_vs_clim"]["grade"]}
    return v


def switch_advice(verdicts: dict) -> dict:
    """판단판을 6판으로 바꾸기를 제안할 만한가, 5판보다 6판을 권할 만한가(미리 고정한 기준, 자동 반영 아님 — 사용자 확인이 필요하다)."""
    judged = [v for v in verdicts.values() if v["label"] != "NOT_EVALUABLE"]
    n_pass = sum(v["label"] == "BEATS_V1" for v in judged)
    n_pass5 = sum(v.get("v5_label") == "BEATS_V1" for v in judged)
    n_pass3 = sum(v.get("v3_label") == "BEATS_V1" for v in judged)
    worst = min((v["skill"] for v in judged if v.get("skill") is not None), default=None)
    vs5 = [v["skill_vs_v5"] for v in judged if v.get("skill_vs_v5") is not None]
    ok = bool(n_pass >= SWITCH_MIN_PASS and worst is not None and worst >= SWITCH_WORST)
    prefer = bool(ok and vs5 and n_pass >= n_pass5 and float(np.mean(vs5)) > 0 and min(vs5) >= PREFER_WORST_VS_V5)
    return {"propose_switch": ok, "prefer_v6_over_v5": prefer, "n_pass": int(n_pass), "n_pass_v5": int(n_pass5), "n_pass_v3": int(n_pass3),
            "n_judged": len(judged), "worst_skill_vs_v1": worst, "mean_skill_vs_v5": float(np.mean(vs5)) if vs5 else None,
            "worst_skill_vs_v5": min(vs5) if vs5 else None,
            "rule": f"BEATS_V1 {SWITCH_MIN_PASS}개 이상이고 1판 대비 기량이 {SWITCH_WORST} 아래인 열쇠가 없음",
            "rule_prefer": f"위 기준을 채우고, 통과 수가 5판(같은 실행에서 다시 계산) 이상, 5판 대비 기량 평균 > 0, 5판 대비 기량이 {PREFER_WORST_VS_V5} 아래인 열쇠가 없음"}


# ---------------------------------------------------------------- 모형
def walk_model(Q: dict, stats: dict) -> dict:
    """묶음 하나의 실시간 설정(3판 forecast_live3 가 읽는 형식)."""
    lab = L6()
    r = lambda a: np.round(a, 6).tolist()  # noqa: E731
    return {"feats": list(Q["feats"]), "hx": list(Q["hx"]), "sixth": Q["sixth"], "weights1": r(stats["weights1"]), "weights2": r(stats["weights2"]),
            "shifts2": r(stats["shifts2"]), "weights3": r(stats["weights3"]), "shifts3": r(stats["shifts3"]), "blend": r(stats["blend"]),
            "cal_active": [bool(x) for x in stats["cal_active"]], "xs_grid": lab.L2.xs_grid(Q), "fx_grid": None}


def layer_model(Ps: dict, out: dict) -> dict:
    """실시간 예측(lab.forecast_live6)이 읽는 층 설정."""
    return {"calibrate": bool(out["calibrate"]), "dd_harx": bool(out["dd_harx"]), "short": walk_model(Ps["short"], out["stats_short"]),
            "long": walk_model(Ps["long"], out["stats_long"]), "last_origin": str(Ps["base"]["date"][-1])}


def model_of(layers: dict, data_info: dict, smoke: bool) -> dict:
    lab = L6()
    m = {"study": STUDY, "lab_version": lab.LAB_VERSION, "data_end": DATA_END, "smoke": smoke, "horizons": list(lab.HORIZONS),
         "short_horizons": [lab.HORIZONS[i] for i in lab.SHORT_H], "long_horizons": [lab.HORIZONS[i] for i in lab.LONG_H],
         "taus": list(lab.TAUS), "events": list(lab.EVENTS), "pool": list(lab.L3.POOL), "kinds": list(lab.KINDS), "alpha_family": ALPHA, "layers": {}}
    for name, r in layers.items():
        if r is None:
            continue
        lm = layer_model(r["Ps"], r["out"])
        lm.update(library=f"library_{name}.csv", borrow_library="library_industry.csv" if r["P"].get("borrow") is not None else None,
                  uses_vix="vgap" in lm["short"]["hx"],
                  cells={k: {"grade": c["vs_clim"]["grade"], "skill": c["vs_clim"]["skill"], "p": c["vs_clim"]["p"],
                             "evaluable": c["vs_clim"]["evaluable"], "grade_vs_v1": c["vs_v1"]["grade"], "skill_vs_v1": c["vs_v1"]["skill"],
                             "grade_vs_v5": c["vs_v5"]["grade"], "skill_vs_v5": c["vs_v5"]["skill"], "v1_grade": c["v1_vs_clim"]["grade"],
                             "coverage80": (c.get("coverage80") or {}).get("V6")} for k, c in r["cells"].items()})
        m["layers"][name] = lm
    m["data"] = data_info
    return m


def live_libs(r: dict, borrow: Optional[dict] = None) -> tuple:
    """저장하는 서고 표(export_library6)를 거쳐 묶음별 실시간 서고를 만든다 — 판단판이 읽는 경로와 같다."""
    lab = L6()
    df = lab.export_library6(r["Ps"]["short"])
    libs = {t: lab.library_from_frame6(df, list(r["Ps"][t]["hx"])) for t in ("short", "long")}
    blibs = None
    if borrow is not None and r["P"].get("borrow") is not None:
        bdf = lab.export_library6(borrow["Ps"]["short"])
        blibs = {t: lab.library_from_frame6(bdf, list(borrow["Ps"][t]["hx"])) for t in ("short", "long")}
    return libs, blibs


def now_reading(layers: dict, fr: dict) -> Optional[dict]:
    """시장의 마지막 날 읽기(보고용). 저장하는 모형과 같은 경로(export_library6 → forecast_live6)로 계산한다."""
    lab = L6()
    r = layers.get("market")
    st = None if r is None else lab.latest_state6(fr["mlp"], None, fr.get("lvix"))
    if st is None:
        return None
    libs, blibs = live_libs(r, layers.get("industry"))
    f = lab.forecast_live6(libs, layer_model(r["Ps"], r["out"]), st, blibs)
    num = lambda a: [None if not np.isfinite(v) else float(v) for v in a]  # noqa: E731
    ex = lambda a: [None if not np.isfinite(v) else float(math.expm1(v)) for v in a]  # noqa: E731
    rows = [{"h": h, "q_v6": ex(f["q"]["V6"][hi]), "q_v1": ex(f["q"]["ENS1"][hi]), "q_clim": ex(f["q"]["CLIM"][hi]),
             "p_v6": num(f["p"]["V6"][hi]), "p_harx6": num(f["p"]["HARX6"][hi]), "p_v1": num(f["p"]["ENS1"][hi]),
             "p_clim": num(f["p"]["CLIM"][hi]), "n": f["n"][hi]} for hi, h in enumerate(lab.HORIZONS)]
    return {"date": str(st["date"].date()), "dd": float(math.expm1(st["x"][0])), "vgap": st["hx_all"]["vgap"], "vknown": st["hx_all"]["vknown"],
            "rows": rows}


def run(smoke: bool, ckpt: Optional[Path] = None) -> tuple:
    lab = L6()
    fr, sets, data_info = build_points(smoke)
    layers = {name: run_layer(name, sets[name], ckpt, smoke) for name in LAYERS}
    verdicts = verdicts_of(layers)
    summary = {k: (f"{v['label']} · 등급 {v['grade']}" + ("" if v["label"] == "NOT_EVALUABLE" else
                                                         f" · 1판 대비 기량 {v['skill']:+.3f} · p {v['p']:.4f} · 5판 대비 {v['skill_vs_v5']:+.3f}"))
               for k, v in verdicts.items()}
    meta = lambda r: {"n_points": int(len(r["P"]["date"])), "n_assets": len(r["P"]["names"]), "sixth": r["P"]["sixth"],  # noqa: E731
                      "calibrate": bool(r["out"]["calibrate"]), "dd_harx": bool(r["out"]["dd_harx"]),
                      "hx_short": list(r["Ps"]["short"]["hx"]), "hx_long": list(r["Ps"]["long"]["hx"]),
                      "first_origin": str(r["P"]["date"][0]), "last_origin": str(r["P"]["date"][-1]),
                      **{f"{k}_{t}": np.round(r["out"][f"stats_{t}"][k], 4).tolist() for t in ("short", "long") for k in ("weights3", "shifts3", "blend")},
                      "realized_dates": r["out"]["stats_short"]["realized_dates"].astype(int).tolist(),
                      "holdout": r["holdout"]}
    res = {"study": STUDY, "rules_version": RULES_VERSION, "lab_version": lab.LAB_VERSION, "smoke": smoke, "data_end": DATA_END,
           "judged_end": JUDGED_END, "family": {"keys": [k for k, _, _ in FAMILY], "alpha": ALPHA, "alpha_expr": "0.05/8"},
           "verdicts": verdicts, "switch_advice": switch_advice(verdicts), "summary": summary, "data": data_info, "limits": LIMITS,
           "layers": {n: None if r is None else meta(r) for n, r in layers.items()},
           "cells": {n: None if r is None else {"cells": r["cells"], "scales": r["scales"]} for n, r in layers.items()},
           "now": now_reading(layers, fr)}
    return res, layers, model_of(layers, data_info, smoke)


# ---------------------------------------------------------------- 보고서
def report(res: dict) -> str:
    lab, r1 = L6(), R1()
    _f, _pct, KN, LN = r1._f, r1._pct, r1.KIND_NAMES, r1.LAYER_NAMES
    adv = res["switch_advice"]
    yn = lambda b: "제안함" if b else "제안하지 않음"  # noqa: E731
    cmp = lambda d, g=True: f"{_f(d['skill'])} ({_f(d['p'], '{:.3f}')}" + (f", {d['grade']})" if g else ")")  # noqa: E731
    out = [f"# {STUDY} — 판단 엔진 6판: 기간별 변동성 입력 · 낙폭 확률 HAR-X 단독 · 시장 층 VIX 대 1판 앙상블", ""]
    if res["smoke"]:
        out += ["**스모크(가짜 자료) 실행 — 숫자에 뜻이 없다.**", ""]
    out += ["## 한눈에", "",
            "- 무엇을 했나: 5판(HAR-X, 섞기는 3판 그대로, 범위 보정은 시장 층만)에서 세 가지를 바꿨다. (1) 21·63일은 5판 입력, 126·252일은 21일 이하로 재는 입력을 빼고 낙폭만 더한다.",
            "  (2) 업종·종목 층의 15% 낙폭 확률은 앙상블 대신 HARX6 단독. (3) 시장 층 21·63일 입력에 VIX(ln VIX − ln 21일 변동성, 아는지 여부)를 더한다.",
            "- 비교 대상: 1판 앙상블(ENS1, 판정), 5판 최종(V5)·3판 최종(V3, 보고) — 모두 같은 실행 안에서 원래 규칙 그대로 다시 계산.",
            f"- 판정 8개(유의수준 0.05/8 = {ALPHA:.5f}). 등급(강함·보통·약함·없음)은 판정과 별도로 모든 칸에 매긴다.",
            f"- 판단판 교체 제안 기준(미리 고정, 자동 반영 아님): {adv['rule']} → **{yn(adv['propose_switch'])}** "
            f"(통과 {adv['n_pass']}/{adv['n_judged']}, 가장 나쁜 열쇠 {_f(adv['worst_skill_vs_v1'])}).",
            f"- 5판보다 6판을 권하는 기준(미리 고정): {adv['rule_prefer']} → **{'6판을 권함' if adv['prefer_v6_over_v5'] else '6판을 권하지 않음'}** "
            f"(5판 통과 {adv['n_pass_v5']}/{adv['n_judged']}, 3판 통과 {adv['n_pass_v3']}, 5판 대비 기량 평균 {_f(adv['mean_skill_vs_v5'])}, "
            f"가장 나쁜 열쇠 {_f(adv['worst_skill_vs_v5'])}).", "",
            "## 판정 (V6 대 1판)", "",
            "| 열쇠 | 층 | 칸 | 판정 | 1판 대비 기량 | p | 시대별 | 5판 대비 기량 (p, 등급) | 5판의 판정 · 1판 대비 (p) | 3판 판정 | V6 대 HARX6 (p) | HARX6 대 HARX5 (p) | 과거 평균 대비: 6판 (등급) | 1판 (등급) |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in res["verdicts"].items():
        h, kind = v["cell"].split(":")
        eras = " · ".join(f"{n} {_f(s)}" for n, s in (v.get("eras") or {}).items()) or "—"
        out.append(f"| {k} | {LN[v['layer']]} | {h}일 {KN[kind]} | {v['label']} | {_f(v.get('skill'))} | {_f(v.get('p'), '{:.4f}')} | {eras} | "
                   f"{_f(v.get('skill_vs_v5'))} ({_f(v.get('p_vs_v5'), '{:.3f}')}, {v.get('grade_vs_v5', '—')}) | "
                   f"{v.get('v5_label', '—')} · {_f(v.get('v5_skill_vs_v1'))} ({_f(v.get('v5_p_vs_v1'), '{:.4f}')}) | {v.get('v3_label', '—')} | "
                   f"{_f(v.get('skill_vs_harx6'))} ({_f(v.get('p_vs_harx6'), '{:.3f}')}) | {_f(v.get('harx6_vs_harx5'))} ({_f(v.get('p_harx6_vs_harx5'), '{:.3f}')}) | "
                   f"{_f(v.get('skill_vs_clim'))} ({v.get('grade_vs_clim', '—')}) | {_f(v.get('v1_skill_vs_clim'))} ({v.get('v1_grade_vs_clim', '—')}) |")
    out += ["", "기량 = 1 − 손실(6판)/손실(비교 대상). 양수면 6판이 더 잘 맞혔다. HARX6 대 HARX5 는 변동성 예측만 바꾼 전문가 한 명끼리의 비교다"
            "(업종·종목 21·63일은 같은 입력이라 0, 시장 21·63일은 VIX 효과, 126·252일은 짧은 입력을 뺀 효과).", ""]
    for name in LAYERS:
        r = res["layers"].get(name)
        cs = (res.get("cells") or {}).get(name)
        out += [f"## {LN[name]} 층", ""]
        if r is None or cs is None:
            out += [f"평가 불가 — {(res['data'].get('stock') or {}).get('reason', '자료 없음') if name == 'stock' else '자료 없음'}", ""]
            continue
        out += [f"점 {r['n_points']:,}개 · 자산 {r['n_assets']}개 · 기준일 {r['first_origin']} ~ {r['last_origin']} · 범위 보정 {'씀' if r['calibrate'] else '안 씀'} · "
                f"낙폭 확률 {'HARX6 단독' if r['dd_harx'] else '최종 앙상블'}", "",
                f"회귀 입력 — 21·63일: {', '.join(r['hx_short'])} / 126·252일: {', '.join(r['hx_long'])}", "",
                "| 기간 | 종류 | 6판 등급(대 평균) | 기량 | 6판 대 1판 (p, 등급) | 6판 대 5판 (p, 등급) | 6판 대 3판 (p, 등급) | HARX6 대 HARX5 (p) | HARX5 대 HAR (p) | 6판 대 HARX6 (p) | "
                "HAR | HARX5 | HARX6 | 5판 | 80% 구간 적중 1판 → 3판 → 5판 → 6판 | 2024-10~ 대 1판 / 대 5판(보고) |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for key, c in cs["cells"].items():
            h, kind = key.split(":")
            es, cv, ho = c.get("expert_skill") or {}, c.get("coverage80") or {}, (r["holdout"] or {}).get(key) or {}
            cov = "—" if not cv else " → ".join(_f(cv.get(e), "{:.1%}") for e in ("ENS1", "V3", "V5", "V6"))
            out.append(f"| {h}일 | {KN[kind]} | {c['vs_clim']['grade']} | {_f(c['vs_clim']['skill'])} | {cmp(c['vs_v1'])} | {cmp(c['vs_v5'])} | {cmp(c['vs_v3'])} | "
                       f"{cmp(c['harx6_vs_harx5'], False)} | {cmp(c['harx5_vs_har'], False)} | {cmp(c['vs_harx6'], False)} | " +
                       " | ".join(_f(es.get(e)) for e in ("HAR", "HARX5", "HARX6", "V5")) +
                       f" | {cov} | {_f(ho.get('skill_vs_v1'))} / {_f(ho.get('skill_vs_v5'))} (n {ho.get('n_points', 0)}) |")
        out += ["", "변동성 예측 자체의 오차(보고) — 기량은 1 − 오차(앞)/오차(뒤), 양수면 앞이 더 정확:", "",
                "| 기간 | 로그 오차²: HARX6 대 HARX5 (p) | HARX5 대 HAR (p) | HAR 대 1판 축척 (p) | QLIKE: HARX6 대 HARX5 (p) | HARX5 대 HAR (p) |", "|---|---|---|---|---|---|"]
        for h in lab.HORIZONS:
            s = cs["scales"][str(h)]
            out.append(f"| {h}일 | {cmp(s['log2']['harx6_vs_harx5'], False)} | {cmp(s['log2']['harx5_vs_har'], False)} | {cmp(s['log2']['har_vs_v1'], False)} | "
                       f"{cmp(s['qlike']['harx6_vs_harx5'], False)} | {cmp(s['qlike']['harx5_vs_har'], False)} |")
        out += ["", "범위 보정 이동(변동성 단위, 분위수 10·25·50·75·90%)과 섞는 가중(보정 전 / 보정 후" + ("" if r["calibrate"] else ", 이 층은 쓰지 않음") + "): " +
                " · ".join(f"{h}일 [" + ", ".join(f"{s:+.2f}" for s in r[f"shifts3_{'short' if hi in lab.SHORT_H else 'long'}"][hi]) + "] " +
                           "{:.2f}/{:.2f}".format(*r[f"blend_{'short' if hi in lab.SHORT_H else 'long'}"][hi]) for hi, h in enumerate(lab.HORIZONS)), ""]
    now = res.get("now")
    if now:
        out += ["## 시장의 지금 읽기 (설명용, 추천 아님)", "",
                f"기준일 {now['date']} · 1년 고점 대비 {_pct(now['dd'])} · VIX " + (f"알려짐(ln VIX − ln 21일 변동성 {now['vgap']:+.2f})" if now["vknown"] else "모름"), "",
                "| 기간 | 6판 10% | 25% | 중앙 | 75% | 90% | 1판 10%~90% | 15% 이상 빠질 확률(6판/HARX6/1판/평균) |", "|---|---|---|---|---|---|---|---|"]
        for row in now["rows"]:
            out.append(f"| {row['h']}일 | " + " | ".join(_pct(v) for v in row["q_v6"]) + f" | {_pct(row['q_v1'][0])} ~ {_pct(row['q_v1'][4])} | " +
                       " / ".join(_f(row[k][1], "{:.0%}") for k in ("p_v6", "p_harx6", "p_v1", "p_clim")) + " |")
        out.append("")
    out += ["## 한계", ""] + [f"- {x}" for x in res["limits"]] + ["", "## 자료", "", "```", json.dumps(res["data"], ensure_ascii=False, indent=1), "```", ""]
    return "\n".join(out)


def _dump(path: Path, obj) -> None:
    """작은 JSON(실행기는 256KB 넘는 파일을 저장소에 올리지 않는다 — 5판 results.json 이 그랬다)."""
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
        if CLOCK is not None:
            CLOCK.check(LOAD_SECONDS, "자료 읽기")
        res, layers, model = run(a.smoke, Path(a.checkpoint))
    except night.Paused as e:
        log(f"멈춤 — {e}")
        return night.EXIT_PAUSED
    clean = R1()._clean
    res, model = clean(res), clean(model)
    lab = L6()
    for name in LAYERS:
        r = layers.get(name)
        df = pd.DataFrame(columns=["dd"]) if r is None else lab.export_library6(r["Ps"]["short"])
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
