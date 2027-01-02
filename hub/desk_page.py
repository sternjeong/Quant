"""관제 센터 '판단판' 화면(/desk) — 시장·내 포트폴리오·보유·관심 종목의 앞으로 1·3·6·12개월 분포와 사건 확률(읽기 전용).

원천: data/decision_desk/latest.json (scripts/decision_desk.py 가 매일 만든다). 이 화면은 계산하지 않고 그 파일만 그린다.
매수·매도를 정해 주지 않는다. 숫자마다 과거 검증 성적(근거 등급)을 함께 보여 준다.
"""

from __future__ import annotations

from typing import Any, Optional

from core import decision_desk as dd
from hub import ui

E = ui.E
GRADE_TONE = {"강함": "ok", "보통": "info", "약함": "warn", "없음": "muted"}
H_LABEL = {21: "1개월", 63: "3개월", 126: "6개월", 252: "12개월"}
BAR_SPAN = 0.5          # 막대가 그리는 범위: −50% ~ +50%
STYLE = """<style>
.desk{background:var(--surface);border:1px solid var(--border);border-radius:10px;margin:8px 0;padding:0}
.desk>summary{cursor:pointer;list-style:none;padding:10px 12px}
.desk>summary::-webkit-details-marker{display:none}
.desk .hd{display:flex;justify-content:space-between;gap:8px;align-items:baseline;flex-wrap:wrap}
.desk .tk{font-weight:700;font-size:16px}
.desk .sub{color:var(--muted);font-size:12.5px;margin-top:2px}
.desk .in{padding:0 12px 12px}
.desk table{font-size:13px;margin:6px 0}
.desk td,.desk th{padding:5px 6px;text-align:right}
.desk td:first-child,.desk th:first-child{text-align:left}
.desk .base{color:var(--muted);font-size:11.5px}
.rng{position:relative;height:10px;background:var(--bg);border-radius:5px;margin:8px 0 2px}
.rng .f{position:absolute;top:0;bottom:0;background:var(--border);border-radius:5px}
.rng .z{position:absolute;top:-2px;bottom:-2px;width:1px;background:var(--muted)}
.rng .m{position:absolute;top:-3px;bottom:-3px;width:3px;border-radius:2px;background:var(--text)}
.rngl{display:flex;justify-content:space-between;color:var(--muted);font-size:11.5px}
.flags{margin-top:4px;display:flex;gap:4px;flex-wrap:wrap}
</style>"""


def collect() -> dict[str, Any]:
    return {"snap": dd.read_snapshot()}


def card_badge(data: Optional[dict] = None) -> str:
    snap = (data or collect()).get("snap")
    if not snap:
        return ui.pill("아직 없음", "muted")
    if snap.get("status") != "ok":
        return ui.pill("모형 대기", "warn")
    return ui.pill(f"기준 {snap.get('asof', '—')}", "ok")


def _pct(x: Optional[float], digits: int = 0) -> str:
    return "—" if x is None else f"{x * 100:+.{digits}f}%"


def _p(x: Optional[float]) -> str:
    return "—" if x is None else f"{x * 100:.0f}%"


def _money(x: Optional[float]) -> str:
    return "—" if x is None else f"{x:,.0f}"


def _row(sh: dict, h: int = 63) -> Optional[dict]:
    return next((r for r in sh.get("horizons", []) if r["h"] == h), None)


def range_bar(q: list) -> str:
    """10%~90% 범위(회색 띠)와 중앙값(굵은 눈금), 0%(가는 눈금). −50%~+50% 를 그린다."""
    def pos(v: float) -> float:
        return max(0.0, min(100.0, (v + BAR_SPAN) / (2 * BAR_SPAN) * 100))

    lo, mid, hi = pos(q[0]), pos(q[2]), pos(q[4])
    return (f'<div class="rng" role="img" aria-label="10%~90% 범위 {E(_pct(q[0]))} ~ {E(_pct(q[4]))}">'
            f'<i class="f" style="left:{lo:.1f}%;width:{max(hi - lo, 1):.1f}%"></i><i class="z" style="left:50%"></i>'
            f'<i class="m" style="left:{mid:.1f}%"></i></div>'
            f'<div class="rngl"><span>나쁜 10% {E(_pct(q[0]))}</span><span>중앙 {E(_pct(q[2]))}</span><span>좋은 10% {E(_pct(q[4]))}</span></div>')


def _g(grade: Optional[str]) -> str:
    """근거 등급 표시(작은 알약)."""
    grade = grade if grade in GRADE_TONE else "없음"
    return ui.pill(grade, GRADE_TONE[grade], plain=True)


def tables(sh: dict) -> str:
    """수익 범위 표와 확률 표. 괄호 안은 과거 평균(상태를 보지 않은 값), 알약은 그 칸의 근거 등급."""
    rows = sh.get("horizons", [])
    if not rows:
        return ""
    if any("v1" in r for r in rows):
        return tables_vs_v1(rows)
    a = "".join(f'<tr><td>{E(H_LABEL[r["h"]])}</td><td>{E(_pct(r["q"][0]))}</td><td>{E(_pct(r["q"][2]))} '
                f'<span class="base">({E(_pct(r["q_base"][2]))})</span></td><td>{E(_pct(r["q"][4]))}</td><td>{_g(r["grade"].get("q"))}</td></tr>'
                for r in rows)
    evs = [k for k in ("up", "dd15", "beat") if any(k in r["p"] for r in rows)]
    names = {"up": "오를 확률", "dd15": "15% 이상 빠질 확률", "beat": "시장을 이길 확률"}
    out = ('<table class="tbl"><tr><th>수익 범위</th><th>나쁜 10%</th><th>중앙 (평균)</th><th>좋은 10%</th><th>등급</th></tr>' + a + "</table>")
    for k in evs:
        cells = "".join(f'<tr><td>{E(H_LABEL[r["h"]])}</td><td>{E(_p(r["p"].get(k)))}</td><td class="base">{E(_p(r["p_base"].get(k)))}</td>'
                        f'<td>{_g(r["grade"].get(k))}</td></tr>' for r in rows if k in r["p"])
        out += f'<table class="tbl"><tr><th>{E(names[k])}</th><th>엔진</th><th>과거 평균</th><th>등급</th></tr>{cells}</table>'
    return out


def tables_vs_v1(rows: list) -> str:
    """3판 이상 모형: 같은 표에 같은 자리의 1판 앙상블 값과 '1판 대비' 등급(그 칸에서 새 판이 1판보다 과거에 더 잘 맞았나)을 함께."""
    def v1q(r: dict, i: int) -> str:
        q = (r.get("v1") or {}).get("q")
        return "—" if not q else _pct(q[i])

    a = "".join(f'<tr><td>{E(H_LABEL[r["h"]])}</td><td>{E(_pct(r["q"][0]))}</td><td>{E(_pct(r["q"][2]))} '
                f'<span class="base">({E(_pct(r["q_base"][2]))})</span></td><td>{E(_pct(r["q"][4]))}</td>'
                f'<td class="base">{E(v1q(r, 0))} ~ {E(v1q(r, 4))}</td><td>{_g(r["grade"].get("q"))}</td>'
                f'<td>{_g((r.get("grade_vs_v1") or {}).get("q"))}</td></tr>' for r in rows)
    evs = [k for k in ("up", "dd15", "beat") if any(k in r["p"] for r in rows)]
    names = {"up": "오를 확률", "dd15": "15% 이상 빠질 확률", "beat": "시장을 이길 확률"}
    out = ('<table class="tbl"><tr><th>수익 범위</th><th>나쁜 10%</th><th>중앙 (평균)</th><th>좋은 10%</th><th>1판 10~90%</th>'
           '<th>등급</th><th>1판 대비</th></tr>' + a + "</table>")
    for k in evs:
        cells = "".join(f'<tr><td>{E(H_LABEL[r["h"]])}</td><td>{E(_p(r["p"].get(k)))}</td><td class="base">{E(_p((r.get("v1") or {}).get("p", {}).get(k)))}</td>'
                        f'<td class="base">{E(_p(r["p_base"].get(k)))}</td><td>{_g(r["grade"].get(k))}</td>'
                        f'<td>{_g((r.get("grade_vs_v1") or {}).get(k))}</td></tr>' for r in rows if k in r["p"])
        out += (f'<table class="tbl"><tr><th>{E(names[k])}</th><th>엔진</th><th>1판</th><th>과거 평균</th><th>등급</th><th>1판 대비</th></tr>'
                f'{cells}</table>')
    return out


def _stats_line(sh: dict) -> str:
    st = sh.get("stats") or {}
    ret = st.get("ret") or {}
    bits = [f"1년 고점 대비 {_pct(st.get('dd_252'))}", f"200일 평균 대비 {_pct(st.get('vs_200ma'))}",
            f"최근 3개월 {_pct(ret.get('63'))} · 12개월 {_pct(ret.get('252'))}", f"연 변동성 {_p(st.get('vol_ann'))}"]
    return '<div class="sub">' + E(" · ".join(bits)) + "</div>"


def asset_block(sh: dict, *, open_: bool = False) -> str:
    """자산 하나: 접힌 줄(3개월 범위·낙폭 위험)과 펼친 표."""
    pos = sh.get("position") or {}
    head_right = []
    if pos.get("weight") is not None:
        head_right.append(f"비중 {_p(pos['weight'])}")
    if pos.get("pnl_pct") is not None:
        head_right.append(f"손익 {_pct(pos['pnl_pct'])}")
    if sh.get("value") is not None:
        head_right.append(f"평가액 {_money(sh['value'])}")
    flags = "".join(ui.pill(f, "warn", plain=True) for f in sh.get("flags", []))
    flags = f'<div class="flags">{flags}</div>' if flags else ""
    head = (f'<div class="hd"><span class="tk">{E(sh["ticker"])}</span><span class="sub">{E(" · ".join(head_right))}</span></div>')
    if sh.get("error"):
        return f'<details class="desk"><summary>{head}<div class="sub">{E(sh["error"])}</div>{flags}</summary></details>'
    r = _row(sh)
    risk = ""
    if r:
        extra = "" if "beat" not in r["p"] else f" · 시장 이길 확률 {_p(r['p']['beat'])}"
        risk = (f'<div class="sub">3개월 안 15% 이상 빠질 확률 <b>{E(_p(r["p"].get("dd15")))}</b> (과거 평균 {E(_p(r["p_base"].get("dd15")))})'
                f'{E(extra)}</div>')
    bar = range_bar(r["q"]) if r else ""
    inner = _stats_line(sh) + tables(sh)
    if pos.get("bad_case_63") is not None:
        inner += f'<div class="base">3개월 나쁜 10% 경우 이 종목 평가 손익 약 {E(_money(pos["bad_case_63"]))}</div>'
    if sh.get("bad_case_63") is not None:
        inner += f'<div class="base">3개월 나쁜 10% 경우 포트폴리오 평가 손익 약 {E(_money(sh["bad_case_63"]))}</div>'
    if sh.get("dropped"):
        inner += f'<div class="base">이력이 짧아 뺀 종목: {E(", ".join(sh["dropped"]))}</div>'
    if sh.get("fx_known") is not None:
        inner += (f'<div class="base">재무 값 {sh["fx_known"]}/4 개를 앎' + (" — 재무 전문가는 변동성 회귀와 같은 값" if not sh["fx_known"] else "")
                  + "</div>")
    inner += f'<div class="base">{E(dd.LAYER_LABELS.get(sh.get("layer"), ""))} · 기준일 {E(sh.get("asof", "—"))}</div>'
    return (f'<details class="desk"{" open" if open_ else ""}><summary>{head}{bar}{risk}{flags}</summary>'
            f'<div class="in">{inner}</div></details>')


HOW_TO = (
    ("무엇을 보여 주나", "자산마다 앞으로 1·3·6·12개월 수익이 어디에 떨어질지(나쁜 10%·중앙·좋은 10%)와, 오를 확률·기간 중 15% 이상 빠질 확률·시장(SPY)을 이길 확률입니다."),
    ("괄호 안 숫자", "상태를 보지 않은 과거 평균입니다. 엔진 숫자가 괄호와 많이 다르면 지금 상태(변동성·낙폭·추세)가 평소와 다르다는 뜻입니다."),
    ("근거 등급", "그 칸의 예측이 과거에 과거 평균보다 얼마나 잘 맞았는지입니다. 강함 = 엄격한 검정을 통과, 보통 = 5% 수준에서 유의하고 모든 시대에서 나았음, 약함 = 평균적으로만 나았음, 없음 = 과거 평균보다 낫지 않았음. 약함·없음인 칸은 괄호 안 과거 평균과 같은 무게로 보세요."),
    ("이 엔진이 아는 것과 모르는 것", "검증(desk-engine-v1, 2026-11-23): 종목·업종의 '수익 범위'와 '15% 이상 빠질 확률'은 과거 평균보다 뚜렷하게 잘 맞았습니다(강함) — 대부분 지금 변동성에서 나옵니다. '오를 확률'과 '시장을 이길 확률'은 과거 평균보다 낫지 않았습니다(없음) — 방향은 이 엔진이 모릅니다. 시장(SPY) 자체는 모든 칸이 약함입니다. 그래서 이 화면은 '얼마나 흔들리고 얼마나 위험한가'를 보는 데 쓰고, '오를까'의 근거로 쓰지 마세요."),
    ("무엇이 아닌가", "매수·매도 신호가 아닙니다. 분포를 맞히는 것과 돈을 버는 것은 다릅니다. 개별 종목 모형은 상장폐지 종목이 빠진 자료로 만들어 하락 위험이 실제보다 낮게 잡힙니다."),
    ("검증에서 확인된 것", "급락 뒤 반등 신호를 기다린 쪽은 바로 산 쪽보다 나빴습니다(신호 7개 모두). 분할 매수는 1967년 이후 일괄 매수보다 뒤졌습니다. 시장이 1년 고점 −15%에 닿은 뒤 최종 낙폭 중앙값은 −21%, 나쁜 10%는 −50%였습니다."),
)


HOW_TO_V3 = (
    ("3판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v3 의 모형(V3)을 읽습니다. 표의 '1판' 열은 같은 자리에서 다시 계산한 1판 앙상블 값이고, "
     "두 값은 실전 기록에 함께 남아 나중에 실제 결과로 비교됩니다. '1판 대비' 등급은 그 칸에서 3판이 과거에 1판보다 더 잘 맞았는지입니다"
     "(검증 결과: 시장 3개월 수익 범위·시장 3개월 낙폭 확률·업종 3개월 수익 범위만 통과, 종목 칸은 통과 없음). 개별 종목은 재무 값(기준일 전날까지 공시된 것)을 "
     "함께 쓰고, 재무를 모르면 그 전문가는 변동성 회귀와 같은 값을 냅니다."),
)


HOW_TO_V10 = (
    ("10판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v10 의 모형(V10)을 읽습니다(2026-12-03 사용자 결정으로 1판에서 바꿈). 수익 범위·오를 확률·시장을 이길 확률은 6판"
     "(기간별 변동성 회귀, 시장은 VIX 도 씀) 그대로이고, 15% 이상 빠질 확률만 6판 값과 수익 분포에서 계산한 이론 낙폭 확률을 반반 섞습니다. 표의 '1판' 열은 같은 자리에서 다시 "
     "계산한 1판 앙상블 값이고, 두 값은 실전 기록에 함께 남아 나중에 실제 결과로 비교됩니다. '1판 대비' 등급은 그 칸에서 10판이 과거에 1판보다 더 잘 맞았는지입니다"
     "(검증 결과: 시장·업종·종목의 3개월 수익 범위와 시장 3개월 낙폭 확률 4칸 통과, 업종·종목 낙폭 확률과 시장을 이길 확률은 통과 없음). VIX 를 받지 못한 날에는 시장 층이 VIX 없이 계산합니다."),
)
HOW_TO_V35 = (
    ("35판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v35 의 모형(V35)을 읽습니다(2026-12-28, 미리 고정한 교체·권함 기준을 채워 10판에서 바꿈). 수익 범위·오를 확률·"
     "시장을 이길 확률은 10판과 같이 6판(기간별 변동성 회귀, 시장은 VIX 도 씀) 그대로입니다. 15% 이상 빠질 확률은 시장 줄은 10판 그대로이고, 업종(ETF·포트폴리오)·종목 줄은 "
     "6판 값과 시장 국면을 넣은 이론 낙폭 확률을 로짓으로 평균합니다. 이론값의 폭은 6판 63일 폭에 '그 자산이 시장과 함께 움직이는 정도(252일 결정 계수)'와 "
     "'지금 시장 국면 배율'(SPY 의 지금과 직전 60개 기준일 6판 폭·10판 낙폭 확률로 계산)을 곱해 넓히거나 좁힙니다. 표의 '1판' 열은 같은 자리에서 다시 계산한 1판 앙상블 값입니다"
     "(검증 결과: 10판과 같은 4칸 통과, 10판보다 업종·종목 3개월 낙폭 확률이 조금 더 잘 맞음 — 차이는 작고 유의하지 않음). VIX 를 받지 못한 날에는 시장 층이 VIX 없이 계산합니다."),
)
HOW_TO_V40 = (
    ("40판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v40 의 모형(V40)을 읽습니다(2026-12-28, 미리 고정한 교체·권함 기준을 채우고 35판보다 나아 바꿈). 35판과 같고, "
     "업종(ETF·포트폴리오)·종목의 15% 이상 빠질 확률에 쓰는 시장 국면 배율에 '신용 스프레드 배율'(회사채 BAA − 10년 국채 금리차가 지난 1년 중앙값보다 벌어진 정도, 0.5~2배의 제곱근)을 "
     "더 곱합니다. 스프레드가 벌어지면 낙폭 확률이 올라가고, 좁아지면 내려갑니다. 스프레드를 받지 못했거나 10일 넘게 묵은 날에는 이 배율을 1로 둡니다(35판과 같아짐). "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 10판과 같은 4칸 통과, 업종·종목 3개월 낙폭 확률이 10판·35판보다 더 잘 맞음 — 아직 유의 수준에는 못 미침)."),
)
HOW_TO_V41 = (
    ("41판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v41 의 모형(V41)을 읽습니다(2026-12-28, 미리 고정한 교체·권함 기준을 채우고 40판보다 나아 바꿈). 40판과 같고, "
     "업종(ETF·포트폴리오)·종목의 15% 이상 빠질 확률에 쓰는 시장 국면 배율에 '신용 스프레드 배율'(회사채 BAA − 10년 국채 금리차가 지난 1년 중앙값보다 벌어진 정도, 0.5~2배)을 "
     "제곱근이 아닌 그대로 곱합니다. 스프레드가 벌어지면 낙폭 확률이 40판보다 더 올라가고, 좁아지면 더 내려갑니다. 스프레드를 받지 못했거나 10일 넘게 묵은 날에는 이 배율을 1로 둡니다(35판과 같아짐). "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 10판과 같은 4칸 통과, 업종·종목 3개월 낙폭 확률이 10판·40판보다 더 잘 맞음 — 아직 유의 수준에는 못 미침)."),
)
HOW_TO_V44 = (
    ("44판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v44 의 모형(V44)을 읽습니다(2026-12-29, 미리 고정한 교체·권함 기준을 채우고 41판보다 나아 바꿈). 41판과 같고(신용 스프레드 배율 포함), "
     "업종(ETF·포트폴리오)·종목의 15% 이상 빠질 확률을 만들 때 6판 값과 국면 이론값을 섞는 비율만 이론값 쪽으로 옮겼습니다(업종 65%·종목 90%, 41판은 반반). "
     "종목은 사실상 국면 이론값(시장 국면·신용 스프레드로 폭을 늘이고 줄인 낙폭 확률)을 따릅니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 10판과 같은 4칸 통과, 업종·종목 3개월 낙폭 확률이 10판·41판보다 더 잘 맞음 — 아직 유의 수준에는 못 미침)."),
)
HOW_TO_V48 = (
    ("48판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v48 의 모형(V48)을 읽습니다(2026-12-29, 미리 고정한 교체·권함 기준을 채우고 44판보다 나아 바꿈). 44판과 같고, "
     "업종(ETF·포트폴리오)·종목의 15% 이상 빠질 확률에 쓰는 '신용 스프레드 배율'(회사채 BAA − 10년 국채 금리차가 평소보다 벌어진 정도, 0.5~2배)의 '평소'만 층마다 다르게 잡습니다: "
     "업종은 지난 3년 중앙값(1~2년 이어진 신용 긴장도 높게 봄), 종목은 지난 1년 중앙값(44판과 같음). 스프레드를 받지 못했거나 10일 넘게 묵은 날에는 이 배율을 1로 둡니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과 — 업종 3개월 낙폭 확률이 처음으로 1판보다 유의하게 잘 맞음, 10판·44판보다 낙폭 확률이 더 잘 맞음 — 층마다의 기간은 같은 자료에서 골랐음)."),
)
HOW_TO_V53 = (
    ("53판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v53 의 모형(V53)을 읽습니다(2026-12-30, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 48판보다 나아 바꿈). 48판과 같고, "
     "종목의 15% 이상 빠질 확률에 쓰는 신용 스프레드 배율에만 '금리 곡선 배율'을 더 곱합니다: 장단기 금리차(10년 − 3개월 국채)가 지난 1년 안에 0 아래였다가(역전) 지금은 다시 0 이상이면 1.2배, 아니면 1배. "
     "역전이 이어지는 동안에는 곱하지 않습니다(그때는 헛경보가 많았음). 업종에는 곱하지 않습니다(50·52판 검증에서 업종은 나빠짐). 금리차를 받지 못했거나 10일 넘게 묵은 날에는 1배로 둡니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 종목 3개월 낙폭 확률이 10판·48판보다 더 잘 맞음(업종은 48판과 같음) — 층마다의 조합은 같은 자료에서 골랐고, 최근 시대 종목은 48판보다 덜 맞았음)."),
)
HOW_TO_V56 = (
    ("56판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v56 의 모형(V56)을 읽습니다(2026-12-30, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 53판보다 나아 바꿈). 53판과 같고, "
     "종목의 15% 이상 빠질 확률에 쓰는 신용 스프레드 배율에 '산업 생산 배율'을 더 곱합니다: 그날 알 수 있는 가장 최근 달(발표가 늦으므로 두 달 전 달)의 산업 생산이 1년 전보다 줄었으면 1.2배, 아니면 1배. "
     "업종에는 곱하지 않습니다(54·55판 검증에서 업종은 나빠짐). 산업 생산을 받지 못했거나 묵은 날에는 1배로 둡니다. 53판의 금리 곡선 배율(종목)은 그대로입니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 종목 3개월 낙폭 확률이 10판·53판보다 더 잘 맞음(업종은 53판과 같음) — 층마다의 조합은 같은 자료에서 골랐고, 최근 시대(S2) 종목은 53판보다 덜 맞았음)."),
)
HOW_TO_V58 = (
    ("58판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v58 의 모형(V58)을 읽습니다(2026-12-31, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 56판보다 나아 바꿈). 56판과 같고, "
     "종목의 산업 생산 배율(산업 생산이 1년 전보다 줄었으면 1.2배)을 그날 신용 스프레드가 지난 1년 중앙값 이상으로 벌어져 있을 때만 곱합니다 — 실물이 꺾여도 신용 시장이 확인하지 않으면 1배. "
     "신용 스프레드를 모르는 날에도 1배입니다. 업종에는 곱하지 않습니다(54·55·57판 검증에서 업종은 나빠짐). 53판의 금리 곡선 배율(종목)은 그대로입니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 종목 3개월 낙폭 확률이 10판·56판보다 더 잘 맞음(업종은 56판과 같음) — 층마다의 조합은 같은 자료에서 골랐고, 최근 시대(S2) 종목과 2024년 10월 이후 따로 떼어 둔 기간의 종목은 56판보다 덜 맞았음)."),
)
HOW_TO_V59 = (
    ("59판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v59 의 모형(V59)을 읽습니다(2026-12-31, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 58판보다 나아 바꿈). 58판과 같고, "
     "종목의 산업 생산 배율(산업 생산이 1년 전보다 줄었으면 1.2배)을 신용 스프레드 대신 시장 추세로 확인합니다: 그날 SPY 가 지난 200 거래일 평균(로그 가격)보다 낮을 때만 곱합니다 — 시장이 오르는 중이면 1배. "
     "SPY 가 200일치보다 짧거나 묵은 날에도 1배입니다. 업종에는 곱하지 않습니다(54·55·57판 검증에서 업종은 나빠짐). 53판의 금리 곡선 배율(종목)은 그대로입니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 종목 3개월 낙폭 확률이 10판·58판보다 더 잘 맞음(업종은 58판과 같음) — 층마다의 조합은 같은 자료에서 골랐고, 최근 시대(S2) 종목은 58판보다 나았지만 10판보다는 여전히 덜 맞았음)."),
)
HOW_TO_V63 = (
    ("63판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v63 의 모형(V63)을 읽습니다(2026-12-31, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 59판보다 나아 바꿈). 59판과 같고, "
     "시장이 평온한 날 — 그날 SPY 가 지난 200 거래일 평균(로그 가격) 이상 — 에는 종목의 3개월 낙폭 확률을 조금 낮춥니다(신용·금리 곡선·산업 생산을 곱한 배율에 1/1.05 를 더 곱함). "
     "SPY 가 평균 아래이거나 추세를 모르는 날은 59판 그대로입니다. 업종에는 곱하지 않습니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 종목 3개월 낙폭 확률이 10판·59판보다 더 잘 맞음(업종은 59판과 같음) — 방향은 같은 자료의 62판 결과를 보고 정했고, 최근 시대(S2) 종목은 59판보다 나았지만 10판보다는 여전히 덜 맞았음)."),
)
HOW_TO_V64 = (
    ("64판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v64 의 모형(V64)을 읽습니다(2027-01-01, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 63판보다 나아 바꿈). 63판과 같고, "
     "시장이 평온한 날 — 그날 SPY 가 지난 200 거래일 평균(로그 가격) 이상 — 에는 종목뿐 아니라 업종의 3개월 낙폭 확률도 조금 낮춥니다(업종의 신용 배율에 1/1.05 를 더 곱함). "
     "SPY 가 평균 아래이거나 추세를 모르는 날은 59판 그대로입니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 업종 3개월 낙폭 확률이 10판·63판보다 더 잘 맞음(세 시대 모두), 종목은 63판과 같음 — 방향은 같은 자료의 63판 결과를 보고 정했고, 최근 시대(S2) 종목은 여전히 10판보다 덜 맞았음)."),
)
HOW_TO_V65 = (
    ("65판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v65 의 모형(V65)을 읽습니다(2027-01-01, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 64판보다 나아 바꿈). 64판과 같고, "
     "시장이 평온한 날 — 그날 SPY 가 지난 200 거래일 평균(로그 가격) 이상 — 에 업종·종목의 3개월 낙폭 확률을 64판보다 두 배 세게 낮춥니다(신용 배율에 1/1.05 대신 1/1.1 을 곱함). "
     "SPY 가 평균 아래이거나 추세를 모르는 날은 59판 그대로입니다. "
     "수익 범위·오를 확률·시장을 이길 확률·시장 줄은 10판과 같습니다(검증 결과: 8칸 중 5칸 통과, 업종·종목 3개월 낙폭 확률이 10판·64판보다 더 잘 맞음(모든 시대) — 세기는 같은 자료의 63·64판 결과를 보고 정했고, "
     "2024-10 이후 자료에서는 64판보다 조금 덜 맞았으며, 평균 확률은 실제 빈도보다 조금 낮음)."),
)
HOW_TO_V68 = (
    ("68판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v68 의 모형(V68)을 읽습니다(2027-01-01, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 65판보다 나아 바꿈). 확률은 65판과 같고, "
     "업종·종목의 3개월 수익 범위(10~90% 분위수)만 시장 국면에 따라 넓히거나 좁힙니다 — 낙폭 확률에 쓰는 것과 같은 시장 폭·신용 배율로, 시장이 거칠면 넓게, 평온하면 좁게(그 배율의 제곱근만큼, 가운데 값은 그대로). "
     "시장 줄은 10판과 같습니다(검증 결과: desk-engine-v68 판정 칸 8개 중 5개 BEATS_V1, 같은 실행의 65판 대비 사전 등록 교체 기준 충족(멈춤 층 없음))."),
)
HOW_TO_V70 = (
    ("70판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v70 의 모형(V70)을 읽습니다(2027-01-02, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 68판보다 나아 바꿈). 확률은 68판(= 65판)과 같고, "
     "3개월 수익 범위(10~90% 분위수)의 폭이 층마다 다릅니다 — 업종은 시장이 평온할 때만 좁히고 거칠어도 넓히지 않으며(낙폭 확률과 같은 시장 폭·신용 배율만큼), 종목은 68판처럼 그 배율의 제곱근만큼 넓히거나 좁힙니다(가운데 값은 그대로). "
     "시장 줄은 10판과 같습니다(검증 결과: desk-engine-v70 판정 칸 8개 중 5개 BEATS_V1, 같은 실행의 68판 대비 사전 등록 교체 기준 충족(멈춤 층 없음))."),
)
HOW_TO_V72 = (
    ("72판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v72 의 모형(V72)을 읽습니다(2027-01-02, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 70판보다 나아 바꿈). 확률은 70판(= 65판)과 같고, "
     "3개월 수익 범위(10~90% 분위수)는 시장이 평온할 때만 좁히고 거칠어도 넓히지 않습니다 — 낙폭 확률에 쓰는 것과 같은 시장 폭·신용 배율로, 업종은 그 배율만큼, 종목은 그 배율의 제곱근만큼(가운데 값은 그대로). "
     "시장 줄은 10판과 같습니다(검증 결과: desk-engine-v72 판정 칸 8개 중 5개 BEATS_V1, 같은 실행의 70판 대비 사전 등록 교체 기준 충족(멈춤 층 없음))."),
)
HOW_TO_V73 = (
    ("73판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v73 의 모형(V73)을 읽습니다(2027-01-02, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 72판보다 나아 바꿈). 확률은 72판(= 65판)과 같고, "
     "업종·종목의 3개월 수익 범위(10~90% 분위수)는 시장이 평온할 때만 낙폭 확률에 쓰는 것과 같은 시장 폭·신용 배율만큼 좁히고, 거칠어도 넓히지 않습니다(가운데 값은 그대로, 두 층 같은 규칙). "
     "시장 줄은 10판과 같습니다(검증 결과: desk-engine-v73 판정 칸 8개 중 5개 BEATS_V1, 같은 실행의 72판 대비 사전 등록 교체 기준 충족(멈춤 층 없음))."),
)
HOW_TO_V74 = (
    ("74판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v74 의 모형(V74)을 읽습니다(2027-01-02, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 73판보다 나아 바꿈). 확률은 73판(= 65판)과 같고, "
     "업종·종목의 3개월 수익 범위(10~90% 분위수)는 시장이 평온할 때만 낙폭 확률에 쓰는 것과 같은 시장 폭·신용 배율로 좁히고 거칠어도 넓히지 않습니다 — 업종은 그 배율의 1.5제곱만큼, 종목은 그 배율만큼(가운데 값은 그대로). "
     "시장 줄은 10판과 같습니다(검증 결과: desk-engine-v74 판정 칸 8개 중 5개 BEATS_V1, 같은 실행의 73판 대비 사전 등록 교체 기준 충족(멈춤 층 없음))."),
)
HOW_TO_V76 = (
    ("76판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v76 의 모형(V76)을 읽습니다(2027-01-02, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 74판보다 나아 바꿈). 확률은 74판(= 65판)과 같고, "
     "업종·종목의 3개월 수익 범위(10~90% 분위수)는 시장이 평온할 때만 좁히고 거칠어도 넓히지 않습니다 — 나쁜 쪽(아래쪽)은 74판만큼 좁히고, 종목의 좋은 쪽(위쪽)은 좁히지 않습니다 — 평온한 시장에서도 개별 종목의 큰 상승은 줄지 않기 때문입니다(업종은 양쪽 모두 74판만큼, 가운데 값은 그대로). "
     "시장 줄은 10판과 같습니다(검증 결과: desk-engine-v76 판정 칸 8개 중 5개 BEATS_V1, 같은 실행의 74판 대비 사전 등록 교체 기준 충족(멈춤 층 없음))."),
)
HOW_TO_V77 = (
    ("77판 모형으로 읽는 중", "이 판단판은 검증 연구 desk-engine-v77 의 모형(V77)을 읽습니다(2027-01-02, 미리 고정한 교체·권함 기준을 채우고 같은 실행에서 다시 계산한 76판보다 나아 바꿈). 확률은 76판(= 65판)과 같고, "
     "업종·종목의 3개월 수익 범위(10~90% 분위수)는 시장이 평온할 때만 좁히고 거칠어도 넓히지 않습니다 — 나쁜 쪽(아래쪽)은 낙폭 확률에 쓰는 시장 폭·신용 배율의 1.5제곱만큼 좁히고, 종목의 좋은 쪽(위쪽)은 좁히지 않습니다(업종은 양쪽 같은 세기, 가운데 값은 그대로). "
     "시장 줄은 10판과 같습니다(검증 결과(2027-01-02, desk-engine-v77): 10판 대비 기량 평균 +0.003873 > 판단판 76판 +0.003754, 종목 Q63 10판 대비 +0.003738(76판 +0.002789), 멈춤 층 없음·2024-10 이후 멈춤 층 없음 → 자동 교체)."),
)
HOW_TO_BY_LAB = {"desk-engine-lab/v3": HOW_TO_V3, "desk-engine-lab/v10": HOW_TO_V10, "desk-engine-lab/v35": HOW_TO_V35, "desk-engine-lab/v40": HOW_TO_V40, "desk-engine-lab/v41": HOW_TO_V41, "desk-engine-lab/v44": HOW_TO_V44, "desk-engine-lab/v48": HOW_TO_V48, "desk-engine-lab/v53": HOW_TO_V53, "desk-engine-lab/v56": HOW_TO_V56, "desk-engine-lab/v58": HOW_TO_V58, "desk-engine-lab/v59": HOW_TO_V59, "desk-engine-lab/v63": HOW_TO_V63, "desk-engine-lab/v64": HOW_TO_V64, "desk-engine-lab/v65": HOW_TO_V65, "desk-engine-lab/v68": HOW_TO_V68, "desk-engine-lab/v70": HOW_TO_V70, "desk-engine-lab/v72": HOW_TO_V72, "desk-engine-lab/v73": HOW_TO_V73, "desk-engine-lab/v74": HOW_TO_V74, "desk-engine-lab/v76": HOW_TO_V76, "desk-engine-lab/v77": HOW_TO_V77}


def live_score_block(ls: Optional[dict]) -> str:
    """실전 기록 채점: 기간이 지난 예측의 범위 적중률과 사건 확률 대 실제 빈도."""
    if not ls:
        return ""
    rows = ls.get("horizons") or []
    if not rows:
        return ui.note(f"기간이 다 지난 예측이 아직 없습니다(대기 {ls.get('pending', 0)}건). 첫 채점은 기록 시작 약 1개월 뒤입니다.")
    names = {"up": "오름", "dd15": "15%↓", "beat": "시장↑"}
    body = ""
    for r in rows:
        ev = " · ".join(f"{names.get(k, k)} 예측 {_p(e['mean_p'])} / 실제 {_p(e['freq'])}" for k, e in r["events"].items())
        body += (f'<tr><td>{E(H_LABEL.get(r["h"], str(r["h"])))}</td><td>{r["n"]}</td><td>{E(_p(r["coverage80"]))}</td>'
                 f'<td style="text-align:left">{E(ev)}</td></tr>')
        c = r.get("vs_v1")
        if c:
            bits = [] if c.get("pinball") is None else [f"범위 손실 {c['pinball']:.4f} / 1판 {c['pinball_v1']:.4f}"]
            bits += [f"{names.get(k, k)} 브라이어 {e['brier']:.3f} / 1판 {e['brier_v1']:.3f}" for k, e in c["events"].items()]
            body += f'<tr><td></td><td>{c["n"]}</td><td class="base">1판과 비교</td><td style="text-align:left" class="base">{E(" · ".join(bits))}</td></tr>'
    return ('<table class="tbl"><tr><th>기간</th><th>건수</th><th>범위 적중(목표 80%)</th><th>확률: 예측 평균 / 실제 빈도</th></tr>' + body + "</table>"
            + ui.note("겹치는 날짜의 예측은 서로 독립이 아니어서, 건수가 많아 보여도 근거는 그보다 적습니다."))


def render_body(data: dict) -> str:
    snap = data.get("snap")
    if not snap:
        return (ui.verdict("muted", "판단판이 아직 없습니다", "자동 잡 decision_desk 가 화~토 아침에 만듭니다.")
                + ui.callout("지금 만들려면 VM 에서 <code>python scripts/decision_desk.py</code> 를 실행합니다."))
    parts = [STYLE]
    if snap.get("status") != "ok":
        parts.append(ui.verdict("warn", "판단판을 만들지 못했습니다", snap.get("message", "")))
        if snap.get("crash"):
            parts.append(ui.section("급락 상황", "".join(ui.note(line) for line in snap["crash"])))
        return "".join(parts)
    model = snap.get("model") or {}
    sub = f"모형 {model.get('study', '—')} · 학습 자료 {model.get('data_end', '—')}까지 · 만든 시각 {str(snap.get('generated_at', ''))[:16].replace('T', ' ')} UTC"
    parts.append(ui.verdict("info", f"기준일 {snap.get('asof', '—')}", sub))
    if model.get("smoke"):
        parts.append(ui.callout("가짜 자료로 만든 시험용 모형입니다. 숫자에 뜻이 없습니다.", icon="⚠", tone="warn"))
    if model.get("vix_known") is False:
        parts.append(ui.note("오늘은 VIX 를 받지 못해 시장(SPY) 줄을 VIX 없이 계산했습니다."))
    parts.append(ui.callout(E(snap.get("note", dd.NOTE)) + " 괄호 안은 과거 평균입니다.", icon="ℹ"))
    parts.append(ui.section("시장 (SPY)", asset_block(snap["market"], open_=True)))
    if snap.get("crash"):
        parts.append(ui.section("급락 상황", "".join(ui.note(line) for line in snap["crash"])))
    if snap.get("portfolio"):
        parts.append(ui.section("내 포트폴리오 전체", asset_block(snap["portfolio"], open_=True)
                                + ui.note("지금 비중을 계속 유지했다고 놓고 만든 가격 이력으로 읽은 값입니다. 현금은 넣지 않았습니다.")))
    if snap.get("positions"):
        parts.append(ui.section(f"보유 종목 {len(snap['positions'])}", "".join(asset_block(sh) for sh in snap["positions"])))
    if snap.get("watch"):
        parts.append(ui.section(f"관심 종목 {len(snap['watch'])}", "".join(asset_block(sh) for sh in snap["watch"])))
    if snap.get("live_score"):
        parts.append(ui.section("실전 기록 (이 화면이 낸 예측의 채점)", live_score_block(snap["live_score"])))
    how = HOW_TO + (HOW_TO_BY_LAB.get(model.get("lab_version"), ()) if model.get("compare") else ())
    parts.append(ui.section("읽는 법", ui.kv_table((k, E(v)) for k, v in how)))
    return "".join(parts)
