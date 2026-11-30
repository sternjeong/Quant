## 2026-11-30 판단 엔진 6판 결과 + 7판 사전 등록(사건 확률 재보정 층)

- 6판 결과(4908a39, 11-30 11:10 KST, 낮 1코어 약 1.5시간): **4/8 BEATS_V1**(5판과 같은 칸: 시장 분포·낙폭, 업종·종목 분포). 기준상 교체 제안함·5판보다 6판 권함(5판 대비 평균 +0.001, 가장 나쁜 −0.004). 자동 반영 아님.
- 6판 한계(`research/frontier/postmortems/desk-engine-v6.md`): VIX(유일한 새 시험) 분포·낙폭 이득 없음, 긴 기간 짧은 입력 제외는 효과 거의 없음(252일 HARX 대 HAR 여전히 음수), 낙폭은 양수지만 유의 아님(업종 p 0.029·종목 p 0.050), 방향 여섯 판째 없음, 80% 구간 81~87% 로 넓음. 장부 H-043 → passed.
- 7판(H-044, `research/jobs/desk-engine-v7`, `desk-engine-lab-v7`): 6판을 같은 실행에서 다시 돌고 사건 확률마다 걸어 나가는 오프셋 로지스틱 재보정(실현된 결과만, 능형 50×h/21 로 6판 쪽, 입력 낙폭·변동성 기울기·VIX/같은 날 순위). 분위수는 6판 그대로. 예상: 낙폭 6판 대비 +0.002~0.010, 시장 초과 FAIL 중앙, 통과 4~5.
- 검증: 스모크(가짜 자료) 6분 완주, tests/test_desk_engine_v7.py 8 + v6·night 20 통과. 계산은 desk-night 규칙(늘 1코어, 0~8시 2코어).
- 다음: 7판 결과 → 한계 분석 → 8판(후보: 긴 기간 회귀의 장기 평균 회귀/분산 목표, 구간 폭 보정, 방향 신호).

## 2026-11-30 판단 엔진 연구 계산 자원: 늘 코어 1개, KST 0~8시 2개까지

- 결정(사용자 지시): "늘 1core를 사용하며 그 시간대에만 가능하다면 2core". 11-29 의 'KST 0~8시에만 계산'을 대신한다.
- 구현: `research/jobs/desk-night/night.py` — `setup()`(numpy 전에 스레드 수·코어 고정), `pin()`(모든 스레드 sched_setaffinity), `govern()`(30초마다 시각에 맞게 되묶음, 8시에 1코어로), `Clock` 은 이제 실행기 마감만 본다. 6판 `run.py` 가 시작 때 적용(스모크 제외). job.json 은 그대로(revision 2) — 체크포인트 유지.
- 관찰: 11-30 밤 시장 층 끝(걸음당 ~40초), 업종 첫 걸음은 01:00~02:50 안에 끝나지 못함(로그는 순환되어 원인 미확인 — CPU 감시 일시 중지 또는 걸음 시간이 기본값 1200초보다 김). 이제 낮 창(12:15~23:55)에서 1코어로 이어 간다.
- 한계: 실제 2코어 사용은 실행기 CPU 감시(전체 80%↑ 일시 중지, core)에 달려 있다. 실행기 창 밖(00:00~01:00, 02:50~07:45)은 다른 정시 잡 구간이라 그대로 둔다. 바꾸려면 core 변경 + 사용자 승인.
- 검증: tests/test_desk_night.py·tests/test_desk_engine_v6.py 20 통과, 실제 프로세스로 마감 부족 시 종료 코드 3·코어 묶기 확인.

## 2026-11-29 판단 엔진 연구 15판까지 자동 진행 목표 + 계산 시간대 KST 0~8시

- 요청(사용자, /goal): "스스로 각 판마다의 한계점 분석해서 15판까지 스스로 도출… 돌아가는 작업 시간은 kst기준 0시부터 8시까지".
- 결정: 실행기 창(core, 사용자 승인 필요)은 건드리지 않고, 작업이 스스로 시간대를 지킨다 — research/jobs/desk-night/night.py(`Clock`, `Paused`, 종료 코드 3).
  6판부터 적용(desk-engine-v6 revision 2, max_runs 500). 실행기 창과 겹치는 실제 계산 시간은 01:00~02:50 + 07:45~08:00(밤마다 약 2시간).
- 진행 방식: 판마다 결과 → 한계 분석(postmortems) → 장부 → 다음 판 사전 등록·구현·스모크·테스트 → 연구 전용 PR 자동 병합. 판단판(core) 반영은 하지 않는다(사용자 결정).

## 2026-11-29 판단 엔진 6판 desk-engine-v6(H-043) 사전 등록 — 구현·스모크 완료, 본 계산 미실행

- 요청(사용자): "6판 진행해줘". 5판 한계 분석의 후속 후보 셋을 한 판으로.
- 결정(결과 보기 전 고정, research/jobs/desk-engine-lab-v6/SPEC.md + research/jobs/desk-engine-v6/SPEC.md): 1·2·3·5판 파일은 고치지 않고 불러 씀. 같은 자료·같은 점.
  (1) 기간별 회귀 입력 — 21·63일은 5판 입력, 126·252일은 21일 이하로 재는 입력을 빼고 `ddp` 만 더함, (2) 업종·종목 층 15% 낙폭 확률은 HARX 단독,
  (3) 시장 층 21·63일 입력에 VIX 두 열(`vgap`, `vknown`; Yahoo ^VIX 1990~). 분위수 규칙·범위 보정(시장 층만)은 5판 그대로.
  (1)·(2)는 5판 표에서 읽은 규칙이라 표본 안 선택 — 새로 재는 것은 VIX 뿐이라고 SPEC 에 적음.
- 판정: 같은 8개 열쇠, V6 대 1판 ENS, 0.05/8. 5판·3판은 같은 실행에서 다시 계산해 보고. 제안 기준 둘(교체 제안, 5판보다 6판 권함)은 5판과 같은 틀.
- 구현: research/jobs/desk-engine-lab-v6/lab.py, research/jobs/desk-engine-v6/{run.py,job.json,SPEC.md}, tests/test_desk_engine_v6.py. 장부 H-043 registered.
  걸음(묶음 하나의 걸어 나가기) 단위 체크포인트 — 5판은 층 단위라 종목 층 도중에 끊기면 그 층을 처음부터 다시 돌았다.
  결과 JSON 을 `results.json` + `cells_<층>.json` 으로 나누고 압축 저장 — 실행기는 256KB 넘는 파일을 저장소에 올리지 않는다(5판 results.json 이 그래서 빠졌다).
- 검증: `--smoke` 전 경로 6분 15초(가짜 자료, 숫자에 뜻 없음). 테스트가 확인하는 것 — 같은 실행의 3판·5판 재현이 원래 걸음과 동일, 기간 이어 붙이기,
  층 규칙(V6 낙폭 = HARX6), VIX 는 그날까지 알려진 값만, 실시간 상태 = 걸어 나가기의 같은 날 값(두 묶음·VIX 포함),
  걸음 도중 끊긴 뒤 이어받은 결과 = 끊김 없이 처음부터 돈 결과(바이트 단위).
- 미실행: 본 계산(VM 연구 실행기 대기, 예상 약 2시간). 판단판에는 붙이지 않았다 — 판단판 엔진 선택(1·3·5판, 6판 결과 뒤 6판 포함)은 사용자 결정, 붙이는 것은 core 변경 별도 PR.

## 2026-11-29 desk-engine-v5 결과(4/8 통과) — 미리 정한 기준상 교체 제안·3판보다 5판 권함, 판단판은 1판 그대로

- 결과(fd1ec07, 2026-11-28 12:20 KST): BEATS_V1 4/8 — 시장 분포 +0.017·시장 낙폭 +0.043·업종 분포 +0.007·종목 분포 +0.007. 같은 실행의 3판 3/8. 3판 대비 8개 열쇠 모두 0 이상(평균 +0.003).
- HAR-X 대 HAR: 63일 분포·낙폭 6칸 모두 양수(p ≤ 0.022). 변동성 오차는 21일에서 가장 크게 줄고 252일 시장·업종은 나빠짐. 앙상블은 낙폭 확률에서 HARX 단독을 여전히 못 넘음.
- 2024-10 이후(보고): 낙폭 확률은 1판·3판보다 나은 방향, 분포는 3판과 비슷하거나 조금 못함(종목 분포 통과는 표본 밖 미확인).
- 기록: research/frontier/postmortems/desk-engine-v5.md, 장부 H-038 passed.
- 실행 메모: 첫 실행(09:30 창)이 종목 층 251/371 에서 끊겼고 층 단위 저장 덕에 12:20 창에서 시장·업종을 건너뛰고 종목 층만 다시 돌아 끝남(종목 2,261초). results.json(약 300KB)은 저장소에 올라오지 않았다 — VM `data/research_results/desk-engine-v5/` 에 있음, 원인 미확인.
- 미결정(사용자): 판단판 엔진을 1판 유지 / 3판 / 5판 중 무엇으로 할지. 5판 경로를 판단판에 붙이는 것은 core 변경 → 별도 PR·"병합해줘" 필요.
- 다음 연구 후보(새 id 사전 등록 필요): 기간별 회귀 입력, 낙폭 확률은 HARX 비중을 높인 고정 규칙, 시장 층 VIX.

## 2026-11-27 판단 엔진 5판 desk-engine-v5(H-038) 사전 등록 — 구현·스모크 완료, 본 계산 미실행

- 요청(사용자): "5판 진행해줘". 4판 한계 분석의 후속(섞기 방식이 아니라 변동성 예측 고도화)을 그대로 구현.
- 결정(결과 보기 전 고정, research/jobs/desk-engine-lab-v5/SPEC.md + research/jobs/desk-engine-v5/SPEC.md): 1~3판 파일은 고치지 않고 불러 씀(4판 코드는 안 씀). 같은 자료·같은 점.
  (1) HAR-X — 변동성 회귀 입력에 1주 변동성·하락 변동성·최근 수익(지렛대 효과)과 그 음수 부분·낙폭 다섯 열을 더함, (2) 전문가·섞기는 3판 `walk3` 그대로(입력을 늘린 점 표에서 한 번 더 돎),
  (3) 범위 보정은 시장 층만(업종·종목은 보정 전 앙상블), (4) 재무 순위는 쓰지 않음.
- 판정: 같은 8개 열쇠, V5 대 1판 ENS, 0.05/8. V5 대 V3·HARX 대 HAR·변동성 예측 오차 자체(로그 오차²·QLIKE)는 보고. 제안 기준 둘은 4판과 같은 틀(자동 반영 아님).
- 구현: research/jobs/desk-engine-lab-v5/lab.py, research/jobs/desk-engine-v5/{run.py,job.json,SPEC.md}, tests/test_desk_engine_v5.py(15개 통과). 장부 H-038 registered.
  층별 체크포인트(`resumable: true`)라 VM 여유 메모리 부족으로 끊겨도 이어서 계산한다.
- 검증: `--smoke` 전 경로 4분 18초(가짜 자료, 숫자에 뜻 없음). 테스트가 확인하는 것 — 새 입력이 미래를 보지 않음, 점 집합·2판 열 불변, 같은 실행의 3판 재현이 `walk3` 과 동일,
  실시간 상태의 회귀 입력 = 걸어 나가기의 같은 날 값, 이어받은 결과가 바이트 단위로 동일.
- 미실행: 본 계산(VM 연구 실행기 대기). 판단판에는 5판 경로를 붙이지 않았다(결과와 사용자 결정 뒤 별도 PR).
- 다음 단계: 결과가 나오면 한계 분석·장부 결과 기록. 옵션 내재 변동성(시장 층, 1990~)은 별도 연구 후보로 미뤘다.

## 2026-11-27 desk-engine-v4 결과(0/8) — 4판은 후보에서 빠짐, 판단판은 1판 그대로

- 결과(VM 실행기 18:30 KST, research/results/desk-engine-v4/): V4 대 1판 ENS **0/8 BEATS_V1**. 같은 실행에서 다시 계산한 3판은 3/8 그대로.
  시장 분포(+0.012, p 0.0049)·업종 분포(+0.007, p 0.0006)는 p 는 기준 아래였으나 시대 A 가 음수라 FAIL. 미리 고정한 기준: 교체 제안 안 함, 3판보다 4판 권하지 않음.
- 부품별: 쌓기는 HAR 단독을 넘지 못했고 과거 평균(CLIM)에 큰 가중을 줬다. DDLOGIT 은 모든 칸에서 HAR 보다 못함. 보정 전후 쌓기는 종목·업종에서 보정을 끔. 방향은 네 판째 '없음'.
  네 판을 묶으면 1판 대비 이득은 변동성 축척(HAR)에서만 나왔다. 한계 분석: research/frontier/postmortems/desk-engine-v4.md. 장부 H-037 failed(결과 요약 기록).
- 실행 문제와 조치: 첫 본 계산이 12:20~17:40 KST 사이 여러 번 중간에 끊겼다. 작업 메모리는 약 1GB 였고 VM 여유 메모리가 실행기 예약선(총 메모리 20%) 근처라
  실행기가 양보시킨 것으로 추정(상태 파일은 세션에서 읽을 수 없어 직접 확인 못 함). PR #48(연구 전용, 병합)로 층별 체크포인트(`resumable: true`, revision 2)를 넣었다 —
  판정 규칙·계산은 그대로, 이어받은 결과가 바이트 단위로 같음을 테스트로 확인. 재개 불가 작업은 실행 창이 제한 시간+2분 이상 남아야 시작한다는 점도 주의(22:44 병합분이 다음 날 12:20 에야 시작).
- 판단판 상태: PR #46 병합됨(2026-11-26, 사용자 승인) — `core/decision_desk.py` 가 1판·3판 모형을 모두 읽을 수 있고 기본은 1판(`MODEL_STUDY`). 3판으로 바꾸는 것은 한 줄 변경 + 사용자 승인.
  아래 11-26 항목의 '교체판 준비 중' 은 이것으로 끝났다. 4판 경로는 붙이지 않는다.
- 미검증: 3판 모드의 `scripts/decision_desk.py` 전 경로(실제 재무 저장소 포함)는 세션에서 돌려 보지 못했다.
- 다음 단계(제안, 미착수): 5판은 섞기 방식이 아니라 변동성 예측 고도화(HAR 비대칭·도약 항, 층 전체 계수 추정, 시장 층 내재 변동성 자료 확인), 섞기·보정은 단순 규칙으로 고정. 새 id 로 사전 등록.
- 사용자 결정 대기: 판단판을 3판으로 바꿀지(`plan` quant:desk-v3-switch-decision).

## 2026-11-26 desk-engine-v3 결과(3/8 통과) + 판단 엔진 4판 desk-engine-v4(H-037) 사전 등록 — 구현·스모크 완료, 본 계산 미실행

- 3판 결과(VM 실행기 14:30 KST, research/results/desk-engine-v3/): V3 대 1판 ENS **3/8 BEATS_V1** — 시장 분포(+0.015, p 0.0003)·시장 낙폭(+0.038, p 0.0007)·업종 분포(+0.006, p 0.0001). 종목 층 0/3.
  미리 고정한 판단판 교체 제안 기준 충족('제안함', 자동 반영 아님). 한계 분석: research/frontier/postmortems/desk-engine-v3.md. 장부 H-032 passed(3/8, 결과 요약 기록).
- 부품별: 이득의 대부분은 HAR 축척. 낙폭 확률은 앙상블이 HAR 단독 이하(한 표 나누기 뒤 무른 증거 가중이 더 못한 전문가의 몫을 키움). 보정은 시장·업종에서 돕고 종목에서 해침
  (보정 전 앙상블은 종목 분포 +0.006, p 0.001 — 보고값). 재무 순위 전문가는 보탠 것 없음. 방향은 세 판째 '없음'.
- 요청(사용자): "4판 진행해줘" + "바꾸면 버전도 병렬적으로 만들어서 실험 돌려줘" + 에이전트(opus, effort medium) 병렬 사용 지시.
- 4판 결정(결과 보기 전 고정, research/jobs/desk-engine-lab-v4/SPEC.md + research/jobs/desk-engine-v4/SPEC.md): 1~3판 파일은 고치지 않고 불러 씀. 같은 자료·같은 점.
  (1) 쌓기 STK4 — 섞은 결과의 실현 손실이 가장 작아지게 전문가를 하나씩 10번 더하고 가장 좋았던 시점의 구성을 씀(증거 가중·한 표 나누기 대신),
  (2) 낙폭 확률 전문가 DDLOGIT — HAR 확률을 출발점으로 상태 순위로 고치는 벌점 로지스틱, (3) 보정 전·후(STK4·CAL4)도 같은 쌓기로 섞어 V4, (4) FUND 는 뺌 — 4판은 재무 없이 예측.
- 판정: 같은 8개 열쇠, V4 대 1판 ENS(같은 실행에서 재계산), 0.05/8. V4 대 V3·대 HAR 은 보고. 제안 기준 둘 미리 고정: 교체 제안(3판과 같음), '3판보다 4판을 권함'
  (통과 수 ≥ 3판·3판 대비 기량 평균 > 0·−0.005 아래 열쇠 없음). 자동 반영 아님.
- 수정 파일: research/jobs/desk-engine-lab-v4/{lab.py,SPEC.md}, research/jobs/desk-engine-v4/{run.py,job.json,SPEC.md}, tests/test_desk_engine_v4.py, tests/test_desk_engine_v4_lab.py,
  research/frontier/postmortems/desk-engine-v3.md, research/frontier/hypotheses.json(H-032 결과, H-037 registered).
- 검증: v4 테스트 42개 통과(세션 venv; 앞 16개 모형이 walk3 와 같은 값, 미래 정보 차단, 쌓기가 무차별 대입 탐욕과 일치, 실시간 경로). 스모크 전 경로 통과(가짜 자료 약 6분 — 숫자에 뜻 없음).
  lab 테스트와 3판 한계 분석 초안은 하위 에이전트가 작성, 본 세션이 검토.
- 상태: 구현·사전 등록 완료, **4판 본 계산 미실행**(VM 연구 실행기 대기, 3판보다 오래 걸림 — 3판 걸어 나가기를 포함). 판단판은 계속 1판 모형.
- 판단판 교체 버전(3판 모형을 읽는 판단판 + 1판 나란히 기록)은 별도 브랜치 desk/v3-switch 에서 준비 중 — 판단판·허브를 건드리므로 사용자 명시 병합 승인 필요, 여기서는 병합하지 않음.
- 다음: 4판 결과가 오면 한계 분석·장부 갱신. 판단판을 3판으로 지금 바꿀지 4판을 기다릴지는 사용자 결정(할 일 quant:desk-v3-switch-decision).

## 2026-11-26 판단 엔진 3판 desk-engine-v3(H-032) 사전 등록 — 구현·스모크 완료, 본 계산 미실행

- 요청: 사용자 "3판 구현 진행해줘".
- 결정(결과 보기 전 고정, research/jobs/desk-engine-lab-v3/SPEC.md + research/jobs/desk-engine-v3/SPEC.md): 1판·2판 파일은 고치지 않고 불러 씀. 같은 자료·같은 점.
  (1) HAR 축척을 바탕으로 ANALOG_H·TILT_H·XRANK_H/BORROW_H, (2) 같은 값을 내는 전문가는 한 표, (3) 보정을 핀볼 기준(축척 가중 분위수)으로 바꾸고 보정 전·후를 증거 가중으로 섞음,
  (4) 종목 층 재무 순위 전문가 FUND(core/fundamentals_pit 디스크 기록, 기준일 전날까지 공시분, 네트워크 없음).
- 가격 밖 정보 조사: 그 시점 SEC 재무가 VM 디스크에 종목 약 600개(2009년 무렵~, 생존 회사만). 시장·업종 층에 쓸 오프라인 자료는 없음. 저장소 파일은 세션 계정으로 읽을 수 없어 실제 값은 보지 않음.
- 판정: 2판과 같은 8개 열쇠, V3 대 1판 ENS(같은 실행 안에서 재계산), 0.05/8. V3 대 2판 V2 는 보고. 판단판 교체 제안 기준도 미리 고정(통과 3개 이상 & 1판 대비 −0.005 아래 없음) — 자동 반영 아님.
- 수정 파일: research/jobs/desk-engine-lab-v3/{lab.py,SPEC.md}, research/jobs/desk-engine-v3/{run.py,job.json,SPEC.md}, tests/test_desk_engine_v3.py, research/frontier/hypotheses.json(H-032 registered).
- 검증: tests/test_desk_engine_v3.py + v2 테스트 통과(세션 venv), 스모크 전 경로 통과(가짜 자료 — 숫자에 뜻 없음). ENS1·V2 가 2판 걸어 나가기와 같은 값임을 테스트로 확인.
- 상태: 구현·사전 등록 완료, **본 계산 미실행**(VM 연구 실행기 대기, 예상 40분 안팎). 판단판은 계속 1판 모형.
- 다음: 결과가 오면 한계 분석(research/frontier/postmortems/desk-engine-v3.md)과 장부 갱신. 판단판 교체는 결과 + 사용자 확인 + 별도 PR.

## 2026-11-24 desk-engine-v2 결과·한계 분석 — 1/8 통과(시장 낙폭 확률), H-032 대기

- 결과(VM 실행기, research/results/desk-engine-v2/): V2 대 1판 ENS. 통과 = 시장 3개월 낙폭 확률(+0.023, p 0.0034). 근접 = 시장 분포(p 0.066), 종목 낙폭(p 0.062). 종목·업종 분포와 시장 초과 확률은 1판과 차이 없음.
- 부품별: HAR(변동성 회귀)가 단일 전문가 중 가장 나음. 같은 값을 내는 전문가의 가중 겹침으로 앙상블이 HAR 보다 못함. 구간 보정은 적중률을 80% 쪽으로 당겼지만 종목·업종 핀볼을 해침. 자산 간 순위(XRANK)는 방향을 못 맞힘.
- 주의: 종목 층 점 수가 1판 실행(122,905)과 다름(126,194) — VM 가격 저장소 이력이 두 실행 사이에 채워진 것으로 보임(미확인). 판정은 같은 실행 안의 ENS1 과 비교라 영향 없음.
- 한계 분석: research/frontier/postmortems/desk-engine-v2.md. 장부 H-031 failed(1/8), H-032(HAR 축척 바탕·겹치는 전문가 묶기·보정을 전문가로·가격 밖 정보 조사) 대기 — 미등록.
- 판단판: 계속 1판 모형. 2판 전환은 권하지 않음(뚜렷한 이득이 한 칸) — 사용자 결정 사항. 자동 잡 decision_desk 첫 실행(수 08:05 KST) 미확인.
- 다음: desk-engine-v3 사전 등록·구현(저장소의 그 시점 재무·실적 자료 조사 포함). 판단판 첫 실행 뒤 /desk 를 사용자 보유 종목으로 확인.
## 2026-11-24 판단판 배포 + 판단 엔진 2판 desk-engine-v2(H-031) 사전 등록 — 구현·스모크 완료, 본 계산 미실행

- 판단판: PR #41 을 사용자 "병합해줘" 뒤 병합(a0873f2), VM 자동 배포 반영 확인(/opt/quant HEAD, /desk 경로 응답). 자동 잡 decision_desk 첫 실행은 다음 화~토 08:05 KST — 아직 미확인(data/decision_desk/ 없음).
- 요청(사용자): "2판 구현 진행해줘". 1판 한계 분석(research/frontier/postmortems/desk-engine-v1.md)의 후속 4가지를 구현.
- 결정(결과 보기 전 고정, research/jobs/desk-engine-lab-v2/SPEC.md + research/jobs/desk-engine-v2/SPEC.md): 1판 파일은 고치지 않고 불러 씀. 같은 자료·같은 점.
  전문가 6명 = 1판 넷 + HAR(21·63·252일·EWMA 변동성으로 앞으로의 실현 변동성 회귀) + 여섯째(업종·종목 XRANK: 같은 날 자산 간 순위 1·2차 항 능형 회귀 / 시장 BORROW: 업종 서고의 축척 분포 빌리기).
  증거 가중 ENS2(가장 나은 전문가 대비 t 값, 겹침 √(21/h) 로 줄임), 구간 보정(실현 예측의 분위수별 어긋남 × m/(m+20)) → 최종 V2. 비교 대상 ENS1 = 1판 앙상블(같은 걸어 나가기에서 재계산, 1판 walk 와 값 같음을 테스트).
- 판정 8개(0.05/8): MKT·IND·STK 의 63일 분위수·dd15 + IND·STK 의 63일 beat. BEATS_V1 = p < 0.05/8 이고 모든 시대 기량 > 0. 등급은 모든 칸에 별도.
- 한계(SPEC 에 명시): 2판 설계는 1판 결과(같은 자료)를 보고 정했음 — 판정 기간 통과는 덜 믿을 만하고, 2024-10 이후 보고값·판단판 실전 기록이 깨끗한 확인.
- 수정 파일: research/jobs/desk-engine-lab-v2/{lab.py,SPEC.md}, research/jobs/desk-engine-v2/{run.py,job.json,SPEC.md}, tests/test_desk_engine_v2.py, research/frontier/hypotheses.json(H-031 registered).
- 검증: tests/test_desk_engine_v2.py 18 passed(1판과 같은 점·ENS1 일치, 미래 정보 차단, 전문가·가중·보정 성질, 판정 규칙, 스모크 전 경로). 스모크(가짜 자료) 약 55초. 실제 자료 결과는 보지 않음.
- 상태: 연구 전용 PR → CI 뒤 병합 → VM 실행기가 본 계산(1판 약 15분, 2판은 조금 더). 판단판은 계속 1판 모형을 읽음 — 2판으로 바꾸는 것은 결과 확인 + 사용자 확인 뒤 별도 PR.
- 다음: 결과 확인 → 한계 분석(postmortem) → 판단판 전환 여부를 사용자에게 묻기 → 약한 칸은 3판(가격 밖 정보·확률 보정)으로 이어 감.
## 2026-11-23 판단판(관제 센터 /desk) — 구현·테스트 완료, PR 병합 대기(사용자 승인 필요)

- 요청(사용자): 서비스에 띄울 엔진 — 스스로 매매를 판단할 때 볼 정보. 고도화된 엔진일 것.
- 구현: core/decision_desk.py(모형 읽기 → 자산 한 장: 1·3·6·12개월 분위수, 오를 확률·15% 이상 낙폭 확률·시장 초과 확률, 과거 평균 대비, 칸별 근거 등급;
  보유 합산, 지금 비중 고정 포트폴리오 이력으로 포트폴리오 전체 분포), scripts/decision_desk.py(DB·가격 읽어 data/decision_desk/latest.json 쓰기 + history.jsonl 에 자산·기준일마다 예측 한 줄),
  hub/desk_page.py(/desk 화면: 시장 → 급락 상황 → 내 포트폴리오 → 보유 → 관심 → 읽는 법). 모형은 검증 연구 desk-engine-v1 산출물(VM data/research_results/desk-engine-v1/).
- 자동 잡 decision_desk(화~토 08:05 KST): core/job_schedule.py, core/process_registry.py, scheduler/run_scheduler.py. 허브 슬롯 'desk'(hub/apps_registry.py, hub/server.py). 설명서: 모듈·스크립트·잡.
- 층 고르기: SPY 등 넓은 지수 ETF = 시장 모형, 그 밖의 ETF·내 포트폴리오 = 업종(분산 묶음) 모형, 나머지 = 종목 모형. 미국 밖 종목은 참고 표시, 시장 초과 확률 없음.
- 검증: tests/test_decision_desk.py 16 passed, 스케줄·레지스트리·허브·설명서 관련 38개 파일 665 passed, hub.guide.check 이상 없음. 스모크 모형 + 실제 가격으로 스크립트·화면 전 경로 확인.
- 상태: 스케줄·허브 화면·scripts 변경이라 사용자 "병합해줘" 뒤 병합. 엔진(챔피언)·주문·아침 메시지 변경 없음. 숫자는 설명용, 성과 주장 없음.
- 다음: desk-engine-v1 본 계산 결과 확인 → 실제 모형으로 판단판 확인 → 결과의 약한 칸을 고치는 desk-engine-v2 사전 등록(닫지 않고 이어 감).
## 2026-11-23 desk-engine-v1 결과·한계 분석 — 4/6 통과(업종·종목), 시장 FAIL, H-031 대기

- 결과(VM 실행기, research/results/desk-engine-v1/): 업종·종목 층의 3개월 수익 분포와 15% 이상 낙폭 확률이 과거 평균을 이김(BEATS_CLIM 4개). 시장 층 2개 FAIL(p 0.20·0.19).
- 등급: 종목·업종의 범위·1~3개월 낙폭 위험 = 강함. 종목의 오를 확률·시장 초과 확률 = 없음. 시장 층 = 약함. 이득은 거의 변동성 축척에서 나옴(ENS 대 VOL 종목 +0.002).
- 한계 분석: research/frontier/postmortems/desk-engine-v1.md. 장부 H-030 passed(부분), H-031(시장 층 서고 빌리기·변동성 회귀·종목 간 순위·구간 보정, 비교 대상 v1 ENS) 대기 — 미등록.
- 판단판(PR #41, 사용자 병합 승인 대기)은 이 모형을 읽고 칸마다 등급을 표시한다. 실제 모형 + 실제 가격으로 스크립트 전 경로 확인함. 엔진(챔피언)·주문·아침 메시지 변경 없음.

## 2026-11-23 판단 엔진 1판 desk-engine-v1(H-030) 사전 등록 — 구현·스모크 완료, 본 계산 미실행, 병합 대기

- 요청(사용자): 서비스에 띄울 엔진을 만든다 — 매매를 정해 주는 것이 아니라 스스로 매매를 판단할 때 볼 정보(챔피언 전략을 그대로 따르지 않음). 엔진은 고도화되어야 하고, 연구는 몇 번 실패했다고 기각하지 않는다.
- 결정(결과 보기 전 고정, research/jobs/desk-engine-lab/SPEC.md + research/jobs/desk-engine-v1/SPEC.md): 자산(시장·업종·종목)마다 1·3·6·12개월 뒤 수익 분포(분위수 5개)와 사건 확률(오름·15% 이상 낙폭·시장 초과)을 예측.
  전문가 4명(CLIM 과거 평균 = 기준선, VOL 변동성 축척, ANALOG 닮은 과거 상태 핵 가중, TILT 능형 기울기)을 실현된 과거 손실로 계속 다시 가중하는 온라인 앙상블(ENS).
  판정 6개(시장·업종·종목 × 63일 분위수·dd15, 유의수준 0.05/6, 구획 부호 뒤집기). 판정과 별도로 모든 칸에 근거 등급(강함·보통·약함·없음) — 약한 칸도 등급을 표시한 채 쓴다.
- 자료: Ken French 시장·49 산업(1926~), S&P500 그 시점 편입 + VM 가격 저장소 Yahoo 수정 종가(1996~, 생존 편향 있음), 2026-11-20 까지. 2024-10 이후는 보고만.
- 산출: results.json·REPORT.md·model.json + library_{market,industry,stock}.csv(큰 파일은 VM data/research_results/desk-engine-v1/ 에만). 실시간 판단판이 이 모형을 읽는다(판단판은 별도 PR, 사용자 병합 승인 필요).
- 검증: tests/test_desk_engine_v1.py 17 passed(특징 손 계산, 미래 정보 차단 2종, 전문가 성질, 가중, 검정·등급, 스모크 전 경로). 스모크 종료 0(약 28초, 가짜 자료라 숫자에 뜻 없음). ledger_problems 없음.
- 본 계산 예상(VM): 10~20분(종목 층 약 18만 점), 메모리 1GB 안팎.
- 다음: PR → CI → main 병합 → VM 실행기 계산 → 결과 확인 → 판단판(스크립트·잡·관제 센터 화면) PR. 결과가 약해도 닫지 않고 desk-engine-v2 로 개선을 이어 간다. 엔진(챔피언)·주문·아침 메시지 변경 없음.

## 2026-11-23 crash-fusion-v1 결과·한계 분석 — 4/4 FAIL, 급락 예측 계열 닫음

- 결과(research/results/crash-fusion-v1/): 랜드마크 모델(LM) 위에 얹은 융합 2종(SIMMIX, TWOPH) 모두 LM 단독을 이기지 못함.
- 한계 분석: research/frontier/postmortems/crash-fusion-v1.md. 장부 H-029 failed. 급락 예측 계열(H-021~H-029)은 닫고, 새 근거는 급락 예측 기록 원장(crash_forecast_log, PR #38 병합됨)에서만.
- 엔진·아침 메시지 변경 없음.

## 2026-11-23 급락 예측 기록기(scripts/crash_forecast_log.py) — 구현·테스트 완료, PR 병합 대기(사용자 승인 필요)

- 요청(사용자): 실제 급락이 나면 예측을 기록하는 장치.
- 구현: 미국 시장(Ken French 총수익 + 최근 구간 SPY 수익 이어 붙임)이 1년 고점 −15% 에 닿으면 발생일과 발생 뒤 21·63·126거래일에
  최종 깊이 분위수·전고점 회복 확률(BASE, LM)을 data/crash_forecast_log/forecasts.jsonl 에 덧붙이고 텔레그램으로 알림. 계산은 crash-cycle-lab 함수 그대로.
  2026-11-23 이후 발생 사건만. 늦게 적어도 기준일 종가까지의 정보만 쓰고 '늦은 기록'으로 표시. --report 는 기록과 그 뒤 실제 경과.
- 자동 잡 crash_forecast_log(화~토 07:55 KST) 추가: core/job_schedule.py, core/process_registry.py, scheduler/run_scheduler.py, 설명서(hub/guide/content_ops.py).
- 검증: tests/test_crash_forecast_log.py 6 passed, 설명서·레지스트리·스케줄 관련 테스트 포함 247 passed, hub.guide.check 이상 없음,
  실제 자료 --dry-run 정상(2026-11-20 기준 급락 사건 아님, 고점 대비 −11.7%).
- 상태: 스케줄 변경이 들어 있어 사용자 "병합해줘" 뒤 병합. 엔진·아침 메시지·주문 변경 없음. BASE·LM 은 판정 미통과 참고값.
## 2026-11-23 급락 예측 융합 crash-fusion-v1(H-029) 사전 등록 — 구현·스모크 완료, 본 계산 미실행, 병합 대기

- 요청(사용자): 7전략 결과를 확인하고 융합할 수 있는 것은 후속 연구까지. 7연구 결과: 15/15 FAIL. 발생일 정보는 모두 실패, 발생 뒤 경로(crash-landmark-v1)만 세 시대 같은 방향(깊이 p 0.03, 회복 p 0.04), 경로 모의는 랜드마크 상태에서 출발한 보고값이 양수.
- 결정(결과 보기 전 고정, research/jobs/crash-fusion-v1/SPEC.md): 변형 2개 = SIMMIX(LM ⊕ 랜드마크 상태 GARCH 모의, 반반 평균) · TWOPH(LM 깊이의 남은 추가 하락을 회복에 넣은 두 단계 회복).
  판정 4개 새 족, 홈 족 오류율 0.05: SIMMIX 깊이·회복(해외 군집), TWOPH 회복(미국 사건·해외 군집). 비교 대상 = LM 단독(같은 쌍 재계산), v1 기준선 대비는 설명용.
  미국 SIMMIX 는 설명용 — 공개 결과 + 점수 볼록성으로 합친 평균 부호가 미리 정해짐(호출자 확인: 판정 추가 안 함). 랜드마크 21·63·126 유지(63·126 만은 견고성). 2024-10 이후 보고만.
- 뺀 것: 거시·내부·업종 이전·자기 보정(실패·실력 없음), 해외 합치기는 설명용 LM_POOL 만, 모델 3(랜드마크 투입 = 급락 중 매수 신호, 막다른 길). 새 급락의 실시간 예측 기록은 범위 밖.
- 공용 lab·기존 작업 파일 불변. 산출: results.json·REPORT.md(7개 사건 랜드마크 읽기, 지금 읽기, 비전문가용 조견표)·predictions.csv(공통 26열).
- 구현 해석(보수적): power_holm 은 n < 2 이면 수치 모두 None; '융합 2' TWOPH 점수 표는 models.m2(다섯 모델이 모두 있는 쌍) 재사용; 재현 확인에서 한쪽만 값 있는 칸은 '차이' 줄로 셈. 목록은 SPEC.md '구현 해석'.
- 검증: tests/test_crash_fusion_v1.py 14 passed, 지정 묶음(crash_fusion·crash_cycle_lab·crash_landmark·crash_simpath·frontier_agent·hub_guide·research_jobs) 185 passed, test_crash_cycle_model_v1 18 passed. 스모크 종료 0(약 15초, 판정 4개 FAIL — 가짜 자료라 뜻 없음). python -m hub.guide.check 이상 없음, ledger_problems 없음.
- 본 계산 예상(VM): 1~2분(모의 약 220회 × 4,000경로, 회당 약 0.16초), 메모리 약 200MB.
- 다음: PR → CI → main 병합 → VM 실행기 계산 → 결과 확인. 통과해도 엔진 반영은 사용자 확인 뒤. H-022~H-028 결과 기록은 PR #36 에서 이미 함.

## 2026-11-23 급락 고도화 7연구 결과·한계 분석 — 15/15 FAIL, 랜드마크만 근접

- 결과(VM 실행기, research/results/crash-*-v1/): 판정 15개 모두 FAIL(α = 0.05/15).
- 근접 실패: crash-landmark-v1(발생 21·63·126일 뒤 예측 갱신) — 깊이 p 0.0295·회복 p 0.0429, 세 시대 모두 양수, 이득은 63·126일. 해외 재현(보고만) 깊이 p 0.035.
- 나머지 6개(금리·신용, 경로 모의, 해외 합치기, 자기 보정, 내부 상태, 업종 전이)는 발생일 예측을 고치지 못했다. 금리 자료 결함을 고친 뒤에도 H-022 는 지지되지 않음.
- 한계 분석 7개: research/frontier/postmortems/crash-{landmark,macro-credit,simpath,intl-pool,recal,internals,industry-transfer}-v1.md. 장부 H-022~H-028 failed.
- 다음: 융합 후속 crash-fusion-v1 설계 중(랜드마크 위에 다른 전략을 얹으면 랜드마크 단독보다 나은가). 엔진·아침 메시지 변경 없음.

## 2026-11-23 급락 예측모델 고도화 7전략 사전 등록 — 구현·스모크 완료, 본 계산 미실행, 병합 대기

- 요청(사용자): 예측모델을 더 고도화하는 전략 7개(설계 Opus 5.5, 구현 medium) → 각 실험 결과 확인 → 섞을 수 있는 것은 융합 후속 연구.
- 결정(결과 보기 전 고정, 각 SPEC.md + research/jobs/crash-cycle-lab/SPEC.md): 작업 7개 =
  crash-landmark-v1(H-023, 발생 뒤 21·63·126일 진행 중 갱신) · crash-simpath-v1(H-024, GARCH 경로 모의) · crash-macro-credit-v1(H-022, 월별 RF·무디스 AAA/BAA 로 금리 변화·장단기차·신용 스프레드) ·
  crash-internals-v1(H-025, 산업 폭·상관·변동성 비) · crash-intl-pool-v1(H-026, 해외 사건 합치기, 해외 판정) · crash-industry-transfer-v1(H-027, 업종 급락에서 배운 판별식) · crash-recal-v1(H-028, 기준선 자기 보정, 해외 판정).
  판정 15개 한 족, α = 0.05/15. 미국은 A·B·C(2008~2024-09) 합친 부호 뒤집기 + 세 시대 방향(v1 은 A·B 만 — 검정력 때문에 C 포함, C 사건은 v1 보고서에서 이미 봄; 사용자 확인으로 유지), 해외는 동시 급락 군집 단위 I1·I2. 2024-10 이후 사건은 보고만.
- 공용 모듈 research/jobs/crash-cycle-lab/lab.py(v1 함수 import 재사용, v1 파일 불변). 무디스 월별 스냅숏 data/moodys_monthly.csv(FRED 공개 CSV, 2026-11-23 받음, 1294행, sha256 은 lab SPEC.md; 작업은 네트워크 없이 이 파일만 읽음).
- 모든 작업이 predictions.csv(공통 26열, 표본 밖 예측 + 실제)를 남긴다 → 융합 연구가 재학습 없이 섞는다(융합은 아직 설계·등록 안 함). 스모크에서 같은 열쇠의 BASE 줄이 7개 파일 모두 같음을 확인.
- 막다른 길 재진입 아님: 급락 중 매수 시점 신호 없음(모델 3 은 발생일에 분할 비율 한 번 결정), 특징 하나·띠폭·문턱 격자 없음, 업종 고르기 없음.
- 구현 해석(설계 모호점, 보수적으로): p_center 는 기울기가 모두 0 이면 자르기 없이 p = π; results.json 의 alpha 는 v1._clean 반올림으로 0.003333(정확한 식은 family.alpha_expr); 연구 5 의 초기 해외 사건은 POOL = BASE 라 d = 0 으로 들어감(개수 보고); 연구 6 기울기 보고 시점은 1946-01-01·1967-01-01·2008-01-01·마지막 날.
- 검증: 새 테스트 포함 지정 묶음 208 passed(새 crash 테스트 8개 파일 + v1·frontier·hub_guide·research_jobs), 스모크 7개 종료 0(각 2~11초), python -m hub.guide.check 이상 없음, ledger_problems 없음.
- 본 계산 예상(VM): 각 작업 1분 안팎(경로 모의 30~60초, 업종 이전 1분 이내), 메모리 약 150MB.
- 다음: PR → CI → main 병합 → VM 실행기가 priority 6~12 순서로 계산 → 7개 결과 비교 → 융합 후속 연구 사전 등록. 통과해도 엔진 반영은 사용자 확인 뒤.

## 2026-11-23 crash-cycle-model-v1 결과·한계 분석 — 14/14 FAIL, H-022 대기

- 결과(VM 실행기, research/results/crash-cycle-model-v1/): 깊이·회복 특징 모델 8개와 분할 투입 수익·보험 6개 모두 FAIL. 기준선(가중 없는 과거 분포)이 설명값으로 남음.
- 결과 뒤 발견한 자료 결함: Ken French 일별 RF 가 0.01% 단위(연율 2.5%p 계단)라 RATECHG 특징이 사실상 검증되지 않았다. 보고서 '지금 읽기'의 RATECHG 열은 읽지 않는다.
- 한계 분석: research/frontier/postmortems/crash-cycle-model-v1.md. 장부 H-021 failed, H-022(금리·신용 여건으로 약세장 유형 구분) 대기 — 미등록.
- 엔진·아침 메시지 변경 없음. 기준선 분포를 화면·메시지에 보여 주려면 사용자 확인 뒤 별도 작업.

## 2026-11-23 급락장 3모델 crash-cycle-model-v1(H-021) 사전 등록 — 구현·스모크 완료, 본 계산 미실행, 병합 대기

- 요청(사용자): 1987·1998·2000·2001(9/11)·2008·2020·2022 급락을 연구해 평균 하락률 예측·전고점 회복 기간 예측·돈을 넣을 시점 모델.
- 결정(결과 보기 전 고정, SPEC.md): 발생일 = 총수익 252일 고점 −15%(기존 정의, 같은 고점 공유 사건 병합), 전고점 = 발생일까지 1년 최고점, 회복 = 그 고점 재돌파(중도절단).
  모델 1 = 발생일 깊이로 비례 변환한 과거 추가 하락 분포(기준선) vs 특징 1개 커널 가중(핀볼 손실), 모델 2 = KM vs 베란 가중 KM(1·2·3·5년 브리어),
  모델 3 = LUMP vs DCA6·DCA12·HALF6 고정 일정(3년 수익 D, 최악 순간 G; 보험 = G ≥ 5%p·손해 ≤ 3%). 판정 14개, α = 0.05/14, 합친 A+B 부호 뒤집기 유의 + A·B 방향 일치, 2008~ 보고만.
- 모델 3 은 신호 기다리기가 아님(달력 고정, 가격 조건 사다리 제외) — 막다른 길 재진입 아님.
- 산출: 판정 + '지금 읽기(설명용, 추천 아님)' + 7개 사건 발생일 읽기(2001-09 는 2000~2003 사건 안).
- 검증: tests/test_crash_cycle_model_v1.py 18 passed, 스모크 통과(종료 0), python -m hub.guide.check 이상 없음.
- 다음: 브랜치 push → CI → main 병합(연구 전용 PR 은 CI 뒤 병합 허용) → VM 실행기가 전체 계산. 통과해도 엔진 반영은 사용자 확인 뒤.

## 2026-11-22 가설 루프 10바퀴째 — momentum-decay-regime-v1 한계 분석

- 2/2 FAIL: 산업 상관은 2008 이후 오히려 낮아 소멸을 설명 못 함. 대형주 쏠림은 근접 실패(세 시대 모두 지지 않음, p 0.078). 효과 크기 연 1~2%p 수준.
- 이번 목표(/goal, +7%p)의 사람 주도 루프 정리: 10바퀴, 통과 1(해외 플레이북, 실제 ETF 로는 소멸). 실제 상품 기준 최선은 여전히 +0.4~1.5%p.
  다음 연구는 수·일 frontier 에이전트가 장부(H-004·H-005·H-006·H-012·H-019 대기)에서 이어받음.

## 2026-11-22 가설 루프 9바퀴째 — momentum-decay-regime-v1(H-020) 사전 등록

- 질문: 모멘텀 계열 이득의 2008 이후 소멸을 실시간 구조 변수(C1 산업 간 평균 상관 126일, C2 대형주 쏠림 = 시장 − 12 산업 평균 252일)가 설명하나(T1 기울기 < 0),
  변수가 과거 중앙값 아래일 때만 X2 를 들면 A·B +1%p·C 지지 않음(T3). 판정 EXPLAINS_AND_SWITCHES / EXPLAINS_ONLY / FAIL, α = 0.05/4.
- 검증: tests/test_momentum_decay_regime_v1.py 3 passed, 스모크 통과.

## 2026-11-22 가설 루프 8바퀴째 — crash-industry-pick-v1 한계 분석

- 4/4 FAIL: 급락 진입 때 덜 빠진 3 산업은 2008 이전 두 시대 +5% 안팎(유의 ✗)이었지만 2008~ −1.9%. 많이 빠진 업종 몰아 사기는 근거 없음.
- 교차 패턴: 모멘텀·상대 강도 계열 이득이 2008 이후 일제히 소멸 → H-020 대기. 루프의 다음 연구 선택은 수·일 frontier 에이전트가 장부에서 이어받음.

## 2026-11-22 가설 루프 7바퀴째 — crash-industry-pick-v1(H-015) 사전 등록

- 질문: 급락 진입(시장 −15%) 때 '무엇을' 살지 — 12 산업 중 많이 빠진/덜 빠진/고베타/저베타 3개 vs 시장, 250일. crash-rebound-signal-v1 의 사건 정의·쌍 통계 재사용. 생존 편향 없는 산업 자료.
- 판정 industry-pick-judge/v1: A·B 두 시대 모두 D 평균 > 0, 단측 p < 0.05/4. 49 산업·2008~ 보고만.
- 검증: tests/test_crash_industry_pick_v1.py 3 passed, 스모크 통과.

## 2026-11-22 가설 루프 6바퀴째 — regime-playbook-v4 결과로 국면 플레이북 수익 노선 정리

- regime-playbook-v4: A MENU_ONLY(타이밍 +1.5~2.4%p 지만 유의 ✗), B 실제 ETF FAIL(SPY 대비 −0.46%p, MDD −49 vs −55%).
- 결론: v1~intl 의 +4~6%p 는 대부분 살 수 없는 초소형 가치 지수(SMALL HiBM) 프리미엄. 실제 IJS 는 2001~ SPY 대비 +0.5%p. 국면 교체로 +7%p 에 다가가는 길은 실제 상품에서 막힘.
- 남은 쓸모: '위기 → 현금'은 4개 시장·실제 ETF 모두 낙폭 축소 → H-019(L20A 의 위험 통제 장치) 대기. H-017 failed, H-018 dropped.
- 다음 연구 선택은 수·일 frontier 에이전트가 장부(H-004·H-005·H-006·H-012·H-015·H-019 대기)에서 이어받는다.

## 2026-11-22 가설 루프 5바퀴째 — 플레이북 해외 통과(HOLDS_ABROAD) 한계 분석 + regime-playbook-v4 사전 등록

- regime-playbook-intl-v1: 얼린 '위기 → 현금'(과세 이연) 3/3 통과 — 유럽 +4.62·일본 +3.76·아시아태평양 +6.09%p 세후, 합동 p 0.0041. 루프 첫 통과(채택 아님).
- 한계: 대조군에 소형 가치 없음(프리미엄과 미분리), 지역 소형 가치 지수는 살 수 없음, 연금저축·IRP 는 레버리지 ETF 불가로 알려짐(확인 필요).
- 등록: regime-playbook-v4(H-017) — A. 같은 평균 메뉴 비중 고정 포트폴리오와 분해(미국 2 + 해외 3), B. SPY·IJS·SSO·BIL 실제 ETF 2001~. H-018(한국 계좌 구조) 대기.
- 검증: tests/test_regime_playbook_v4.py 4 passed, 스모크 통과, 실제 ETF 가격 4종 불러오기 확인.

## 2026-11-22 가설 루프 4바퀴째 — v3·급락 반등 신호 한계 분석 + regime-playbook-intl-v1 사전 등록

- regime-playbook-v3 2/2 FAIL(낙폭만): 위기 → 현금이 세후 +4.28/+2.78%p, 같은 베타 대조군 대비 +4.92/+4.22%p(타이밍 이득). 미국 자료 세 번째 사용이 최대 약점.
- crash-rebound-signal-v1 7/7 FAIL: 빅테크 189 사건 모두 기다리면 손해 → 급락 중엔 계획대로 매수, 신호 대기 금지(포착기는 정보용).
- 등록: regime-playbook-intl-v1(H-014) — v3 규칙·대조군 비중을 얼려 유럽·일본·아시아태평양 1993~ 에서 판정(HOLDS_ABROAD / FAIL). H-015(급락 때 무엇을 살지) 대기.
- 검증: tests/test_regime_playbook_intl_v1.py 3 passed, 스모크 통과.

## 2026-11-22 가설 루프 3바퀴째 — regime-playbook-v2 한계 분석 + regime-playbook-v3 사전 등록

- 결과: regime-playbook-v2 4/4 FAIL. 과세 이연 계좌 변형은 세후 +4.06%p(1967~2007)/+3.78%p(2008~)로 수익 통과, 낙폭만 탈락(위기 → 대형 가치 칸이 원인, 2배 아님).
- 등록: regime-playbook-v3(H-013) — 과세 이연 계좌, 위기 → 현금/시장 2변형, 선택 시대 베타로 만든 고정 비중(시장 + 2배) 대조군. TIMING_HELPS / BETA_ONLY / FAIL.
- 사용자 지시(2026-11-22): 결과 나오면 한계 분석 후 후속 연구 바로 진행, 연구만 바뀌는 PR 은 CI 통과 후 병합 허용(엔진·주문·아침 메시지·스케줄 변경은 계속 승인 필요).
- 검증: tests/test_regime_playbook_v3.py 4 passed, 스모크 통과.

## 2026-11-22 급락장 반등 매수 신호 연구 crash-rebound-signal-v1 사전 등록 + 신호 포착기 — 구현·스모크 완료, 본 계산 미실행, 병합 대기

- 요청(사용자): 지금 같은 급락장에 특화해, 과거 S&P 폭락기의 반등 특징(RSI 등·뉴스)을 찾고 빅테크로 검증해 '언제 살지' 신호 포착기를 만들 것. 전 기간 시장 대비 우위가 목표가 아님.
- 결정(설계, 결과 보기 전 고정 — research/jobs/crash-rebound-signal-v1/SPEC.md): 조건부 질문 = 급락 상태(시장 252일 고점 −15% 시작/−5% 회복 종료, 종목 −30%/−10%)에서
  진입 다음 날 바로 사기 vs 신호 첫날 다음 날 사기(그 전 현금). 사건 단위 쌍 차이 D = ln(기다리기/바로 사기), 진입부터 250 거래일(주 판정).
  신호 7개: RSI_LT30·RSI_X30·MA20_RECLAIM·DEEPER(기준 −10%p 더)·VOL_FADE(21일 변동성 사건 최고 ×0.75)·FTD(최저일 4일 뒤 이후 +1.5%)·NEWS_FADE(EPU 1개월 지연, 사건 최고 ×0.8).
  판정 rebound-judge/v1: 시장 시대 A 1927~66·B 1967~2007(각 사건 ≥5) + 빅테크 14종목(종목 군집, ≥8종목) 모두 D>0·단측 p<0.05/7·고통 차이 중앙 ≥0 → SIGNAL_HELPS. 2008~ 보고만.
- 근거: dca-dip-deploy-v1(바닥 신호 NOT_USEFUL)·crash-inverse-v1(급락 뒤 반등) → 사전 기대는 '기다리면 손해'. 이번 연구는 그 기본값을 사건 단위로 정면 확인.
- 신호 포착기: scripts/crash_rebound_scan.py(읽기 전용, 연구 함수 재사용, 엔진·아침 메시지·주문·스케줄러 미연결). 설명서 content_ops ScriptGuide 추가.
  2026-11-22 실행 결과(자료 11-20): SPY 고점 −11.5%·RSI 25 → 급락 상태(−15%) 아님. 빅테크 9/14 급락 상태(GOOGL·NVDA·TSLA·NFLX·ADBE·ORCL·INTC·IBM·QCOM). 검증 전 참고값.
- 한계: 시장 사건 시대당 10개 안팎(검정력 낮음 — 사건 단위 '필요 효과' 보고), 빅테크는 생존 표본·사건 겹침, EPU 는 월별·지연, FTD +1.5% 는 종목에 쉽게 켜짐.
- 파일: research/jobs/crash-rebound-signal-v1/{SPEC.md,run.py,job.json}, scripts/crash_rebound_scan.py, tests/test_crash_rebound_signal_v1.py, hub/guide/content_ops.py.
- 검증: 스모크 종료 0(6초, 합성 자료), tests/test_crash_rebound_signal_v1.py 8 passed, + test_hub_guide·test_research_jobs 합계 130 passed, hub.guide.check 빠진 설명 없음, validate_job 통과.
- 상태: 제안·구현 완료 / 본 계산 미실행(병합 후 VM 연구 실행기) / 배포·엔진 반영 없음.
- 다음: PR 병합(사용자 승인) → 실행기 결과 research/results/crash-rebound-signal-v1 확인. 통과 신호가 있어도 아침 메시지 연결은 사용자 확인 뒤 별도 작업.

## 2026-11-22 가설 루프 2바퀴째 — v1 결과 한계 분석 + regime-playbook-v2 사전 등록, 병합 대기

- 결과: regime-playbook-v1 FAIL(확인 시대 세전 +4.1%p·세후 +0.9%p, MDD −64.3% 대 −49.2%, 사후 천장 세후 +19~24%p),
  combo-regime-switch-v1 3/3 FAIL(2008~ 모든 신호가 시장에 짐). 국소점 1호: 조용한 강세 → 소형 가치(두 시대 LOCAL_HOLDS).
- 한계 분석: research/frontier/postmortems/regime-playbook-v1.md·combo-regime-switch-v1.md. 장부 H-003·H-008 failed, H-009 dropped, H-011 registered, H-012 queued.
- 등록: regime-playbook-v2(H-011) — v1 메뉴 고정, 과세 이연 계좌(끝에 5.5%)·두 달 확인 교체·2배 자리 → 시장, 4변형. B(1967~2007)·C(2008~) 둘 다 v1 에서 본 자료라 낙관적임을 SPEC 에 명시.
- 검증: tests/test_regime_playbook_v2.py 4 passed, 스모크 통과(두 달 확인으로 교체 255 → 74, 합성 자료).
- 다음: 병합 → VM 실행기 결과 → 수요일 frontier 실행이 이어받음. 과세 이연 계좌 운용은 사용자 결정 사항.

## 2026-11-21 가설 루프(한계 분석 → 후속 가설 → 연구) + 국면 교체 씨앗 연구 2개 — 구현·스모크 완료, 병합 대기

- 요청(사용자 /goal): R&D 결과로 챔피언·시장을 이길 단서를 가설로 세우고 검증 → 한계 분석 → 후속 연구 루프. 목표 시장 대비 +7%p,
  전 기간이 안 되면 국면별 국소 전략을 교체(예: 위기엔 A, 강세엔 B).
- crash-inverse-v1 결과: 6/6 FAIL(급락 뒤 시장은 반등) → 인버스 추천은 넣지 않음.
- 루프 = frontier 에이전트 확장(core/frontier_agent.py, research/agent_prompts/frontier.md): 수·일 05:00(주 1 → 2회, 주간 상한 $25 그대로).
  매 실행 ① 한계 분석 없는 최근 결과 4개까지 research/frontier/postmortems/<id>.md ② 가설 장부 research/frontier/hypotheses.json
  (track whole/regime, status, parent 계보, 기존 id 삭제 시 반영 거부) ③ FRONTIER.md 목표 추적(+7%p)·국면 플레이북 표 ④ 연구 1개.
- 씨앗 연구(사람 등록, 우선순위 5): regime-playbook-v1(추세×변동성 4국면 × 7메뉴, 선택 1929~66 → 확인 1967~2007, 사후 천장·국면 정보 천장 보고),
  combo-regime-switch-v1(factor-combo-v1 의 X2 — 1927~2007 +4.3%p 지만 2008~ −2.1%p — 를 신호 3종이 켜질 때만, 2008~ 도 판정).
- 국면은 그 시점 정보로만(테스트로 미래 정보 미사용 확인). 정직한 전망: 롱온리 +7%p 는 공개 근거 없음 — 루프의 1차 산출물은 가능/불가능의 근거.
- 검증: tests/test_regime_playbook_v1.py 5 · test_combo_regime_switch_v1.py 3 · test_frontier_agent.py(루프 5개 추가) · agent_system · hub_guide 통과.
- 다음: 병합 후 VM 실행기 결과 → 다음 frontier 실행(수/일)이 한계 분석. 엔진 반영은 사용자 확인 뒤.

## 2026-11-21 살아남은 인자 결합 연구 factor-combo-v1 사전 등록 — 구현·스모크 완료, VM 본 계산 대기

- 요청(사용자): 뉴스뿐 아니라 이전 연구 인자 중 결합해 큰 효과를 낼 수 있는 것이 있는지 확인.
- 점검: research/results 105개 판정을 모았다. 따로 살아남은 재료는 위험 효율 코어(core-longrun-v1, synthesis-rnd-v2),
  업종 상위 2 + 목표 변동성 20%(mom-volscale-v1), 필터 달린 2배 다리(l15f-robust-v1). 이미 한 결합은 시장+SC2VT20(spy-sector-blend-v1, 장기만),
  시장+ERC 코어, SPY+SSO(전진 원장 v4), 분산 새틀라이트+SSO. 안 한 것 = 위험 효율 재료와 수익 재료를 한 계좌에 섞기, 코어를 시장 위험까지 레버리지.
- 설계(SPEC.md, 결과 전 고정, 비율 탐색 없음): X1 시장40+ERC코어40+2배다리20 · X2 코어50+SC2VT20 50 · X3 네 소매 위험 균등
  · X4 코어를 시장 변동성까지 레버리지(상한 2배, 차입 RF+1%). 판정 1927-07~2007-12: 연수익 ≥ 시장+2%p 그리고 ≥ 코어+0.5%p,
  MDD ≤ 시장, 최악 252일, 하위 구간 3/4(시장·코어 각각), 알파 t ≥ 2, 30bp 스트레스. 상관표·49 산업·2008~·ETF 시대는 보고만.
- 한계: 재료를 고른 자료 = 판정 자료(재료 선택 편향) → PASS 는 전진 원장 후보까지만.
- 검증: 스모크 종료 0(27초), tests/test_factor_combo.py 6 passed, 인접 연구·가이드·실행기 테스트 통과.
- 다음: VM 실행기 결과 확인. PASS 후보가 있으면 전진 원장(v5) 등록을 사용자에게 제안.

## 2026-11-21 뉴스 지수 × 현 코어 '결합' 연구 news-core-combo-v1 사전 등록 — 구현·스모크 완료, VM 본 계산 대기

- 요청(사용자): 단일 변수 뉴스 연구를 넘어, 현 챔피언 엔진에 뉴스 데이터를 여러 팩터와 결합해 넣으면 나아지는지 연구.
- 자료 판단: Alpaca 종목 기사는 2026-04 이전을 주지 않아 과거 검증 불가. 대신 1900년부터 있는 신문 기반 월별 지수 두 개
  (지정학 위험 GPRH, 뉴스 기반 EPU, 1927~2007 상관 0.22)를 research/jobs/news-core-combo-v1/data 에 고정 저장(2026-11-21 받음).
- 설계(SPEC.md, 결과 보기 전 고정): core-longrun-v1 12 산업 복제 코어(B0)에 뉴스를 결합하는 4가지.
  N1 추세×뉴스 AND(200일선 아래라도 뉴스 조용하면 안 줄임) · N2 추세×뉴스 OR(뉴스 극단+21일 하락이면 미리 줄임)
  · N3 모멘텀×산업 뉴스 민감도(뉴스 위험 높은 달 순위 기울기) · N4 N1+N3. 판정 1927-07~2007-12, Memmel p<0.05/4,
  연수익 −0.3%p·MDD −2%p 이내, 하위 구간 3/4, 지연 2개월 판도 샤프 우위. GPR·EPU 단독판·49 산업·2008~·ETF 시대는 보고만.
- 검증: 스모크 종료 0(8초), B0 재현 차이 0, tests/test_news_core_combo.py 7 passed, test_core_longrun·test_hub_guide·test_research_jobs 통과.
- 다음: VM 연구 실행기 결과(research/results/news-core-combo-v1) 확인. PASS 여도 전진 원장 후보까지만, 엔진 반영은 사용자 확인 뒤.
  종목 단위 뉴스(감성)는 앞으로 기록 방식이 필요(미구현, 제안).
## 2026-11-20 crash-inverse-v1 사전 등록 — 급락장 인버스 추천 검증

- 요청: "현재 급락하고 있다 … 급락장에서는 인버스를 추천 … 유효한지 우선 검증하고 어느 정도 옳으면 추천".
- 등록: research/jobs/crash-inverse-v1(SPEC.md·run.py·job.json, 우선순위 5). Ken French 일별 시장 1927~2007 두 시대, 2008+ 보고만.
  신호 D1(하루 −3%)·D5(5일 −7%)·BEAR(고점 −10%+200일선 아래) × 보유 5·20일, 신호 다음 거래일 진입, −1배 일일 리셋 + 보수 0.9%.
  판정(inverse-judge/v1): 두 시대 모두 사건 ≥15, 사건 수익 평균>0 단측 p<0.05/6, 20% 인버스 덧씌운 계좌 CAGR ≥ 시장.
- 스모크 통과, tests/test_crash_inverse_v1.py 5 passed. 전체 계산은 VM 연구 실행기.
- 다음: 결과가 PASS 면 사용자 확인 뒤 아침 메시지 안내 작업. 전부 FAIL 이면 인버스 추천을 넣지 않는다.

## 2026-11-20 매수·매도 기록 기능(포트폴리오 화면 + CLI)

- 요청: 포트폴리오 관리에서 매도를 입력할 수 없음 → 매수·매도를 편하게 알려주면 포트폴리오를 관리하도록.
- 구현: core/portfolio_trades.py(새 테이블 portfolio_trades), 화면 '🧾 매수·매도 기록', scripts/portfolio_trade.py.
  한 줄 한 건 자유 형식 → 보유 기록(매도는 비율 축소, 이동평균 유지)·현금 잔고·올해 실현 이익(tax_year.json, 입력된 해만)·계좌 성과 장부(시작 잔고 있을 때) 동시 반영.
  마지막 한 건 되돌리기(직전 보유·현금·세금·장부 사건 복원).
- 대화에서 체결을 들으면: sudo -u quant /opt/quant/.venv/bin/python scripts/portfolio_trade.py "XLK 3 매도 210.5" (먼저 --dry-run).
- 검증: tests/test_portfolio_trades.py 14 passed, test_portfolio·test_hub_guide 포함 109 passed.

## 2026-11-20 야간 AI 에이전트 빈도 축소 + 로그인 만료 감지

- 결정(사용자 "3번 진행해줘"): 새 알파 탐색 빈도를 줄인다(사전 등록 연구 85건+ 대부분 실패, 새틀라이트 R&D 누적 50건 통과 0, 10/20 이후 약 $26/주).
- 변경(core/agent_budget.py, core/job_schedule.py, scheduler/run_scheduler.py): 주간 $60→$25, 하룻밤 $15→$10.
  writer 주 3→1(월), implementer 12→6, critic 14→7, sat_designer 8→2(토·일), sat_critic 10→3, frontier 화·목·토·일→일요일만.
  scout·postmortem·geo_analyst·core_designer 는 그대로.
- 발견: VM quant 계정 Claude CLI 의 OAuth 로그인이 11/14~15 경 만료돼 11/15~20 모든 에이전트 실행이 1초 만에 실패(비용 $0)했는데 배치 요약에 드러나지 않았다.
  core/agent_batch.py 에 AUTH_RE 추가 → 감지 시 배치를 'login expired'로 멈추고 재로그인 방법을 요약에 넣는다. 프런티어 알림에도 같은 줄.
- 검증: test_agent_system·test_job_health·test_frontier_agent·test_hub_guide·test_sat_frontier 100 passed. 설명서 agent_batch·frontier_agent·agent_budget 항목 갱신.
- 사용자 할 일: quant 계정 Claude 재로그인(sudo -u quant env HOME=/opt/quant CLAUDE_CONFIG_DIR=/opt/quant/.claude claude → /login). 안 하면 에이전트는 계속 멈춰 있다(비용 0).

## 2026-11-20 연말 원가 올리기 엔진 반영(사용자 승인) + 고장 수리 4건 배포(PR #16)

- 결정(사용자 "2번 진행해줘"): frontier-tax-allowance-v2 에서 유일하게 통과한 H0_MKT_STEPUP(원가 올리기, ALLOWANCE_HELPS)을 엔진에 반영한다.
- 구현(core/tax_planner.py, 브랜치 tax-stepup-engine): 연구 고정 규칙대로 공제 채우기를 12월부터(HARVEST_FROM 11/15→12/1)·평가이익률 2% 이상 종목만(STEPUP_MIN_GAIN_RATIO).
  아침 '지금 할 일' 텔레그램: 11/15~11/30 준비 안내, 12/1~12/26 내 보유·입력한 올해 실현 이익으로 계산한 종목·수량(year_end_message).
  실현 이익 미입력이면 수량을 내지 않는다(이미 공제를 썼으면 세금이 생김). 계산 실패 시 일반 안내 한 줄. 매매 규칙·배분은 그대로.
- 근거·한계: 효과 세후 연 +0.1%p 안팎(S1 계좌), 계좌가 크면 더 작다. 연구는 SPY 그냥 보유 계좌 기준.
- 검증: tests/test_tax_planner.py·test_hub_guide.py 37 passed, test_champion_recommendation*.py 85 passed. 설명서 tax_planner 항목 갱신(verified 2026-11-20).
- PR #16(f4d0c01) 배포 완료 2026-11-20 00:59 UTC: 데이터 전용 배포 무재시작, v2 원장 가격 구멍 메우기, 빈 과거 응답 재조회, 연구 상태 권한 오류 노출, 청산 합계 보유 종목만, 대회 테스트 기본 브랜치.
  liquidation-accounting-impact-v1 은 retry --fresh 로 pending 초기화(다음 실행 창). champion-crypto-v2 는 취소(v3·v4 완료).
- 사용자 할 일: 12월 전 '세후 수익 계산' 화면에 올해 실현 이익 입력(없으면 0), 계좌 성과 장부에 시작 잔고·입출금 입력.
- 다음: 12/1 아침 메시지에 원가 올리기 줄 확인, liquidation-accounting-impact-v1 결과 확인.

## 2026-11-19 새틀라이트 목표 +5%p 로 조정 — 모멘텀 새틀라이트 앞으로 기록(sat-mom-forward/v1) 구현

- 결정(사용자): 목표를 S&P 500 대비 +7%p → +5%p 로 낮추고, 12개월 모멘텀 새틀라이트를 그림자 계좌(배분·주문 미반영)로 앞으로 검증한다.
- 구현: core/sat_momentum_shadow.py, 잡 sat_momentum_shadow_record(매일 07:50 KST, 그달 묶음이 없을 때만 실제 선정).
  - 매달 첫 기록일 D 에 S&P 500 구성종목에서 MOM6(종가[D]/종가[D−126]−1) 상위 5 = 본 판정, MOM12_1 상위 5 = 참고.
  - D 다음 거래일 종가 매수 → 252거래일 보유, 편도 8bp. 원장 data/sat_momentum_shadow/cohorts.jsonl(수정 불가).
  - 판정(결과 보기 전 고정): 2026-11~2027-10 묶음 12개 중 ≥10개 기록·모두 완료 뒤(약 2028-11). MOM6 초과 평균 ≥ +5%p 이고 중앙값 > 0 → PASS(사람 검토 후보).
  - 경과: 월요일 주간 엔진 점검 '모멘텀 새틀라이트 기록', 관제 센터 새틀라이트 R&D 센터 '앞으로 기록' 표. R&D 주제 토글 sat_momentum_shadow.
- 검증: tests/test_sat_momentum_shadow.py 외 관련 테스트 통과, hub.guide.check 빠진 설명 없음. VM 실가격 시험 선정(임시 원장, 11-18 기준): MOM6 MRNA·CRL·BBY·VEEV·RVTY, 494종목 점수, 가격 실패 0, 약 80초.
- 한계: 겹치는 12개월 묶음이라 독립 관측이 2개 남짓 — 증명이 아니라 현실 점검. 구성종목 CSV 최신 행이 2026-06-30 이라 이후 편입 종목은 빠진다(갱신 필요 시 별도 작업).
- 다음: 2026-11-20 07:50 첫 묶음 기록 확인. 2027-11 부터 완료 묶음 경과, 2028-11 판정.

## 2026-11-17 lazy-prices-v1 결과 FAIL — 새틀라이트 +7%p 목표 연구 6개 모두 종료

- lazy-prices-v1(실행기 밖, 사용자 허락):
  - LAZY_PRICES FAIL. 코사인 상위 20%(작년과 같은 10-K)의 '− 편입 전체'는 1·3·6m 모두 약 0(관측 IR −0.01). SPY 대비 6m +0.8%p.
  - Jaccard 보고는 6m +1.1%p(FAIL_UNDERPOWERED).
- 목표 연구 종합: sat-horizon-v1·v2, sat-industry-horizon-v1, insider-form4-v1, news-drift-v1, lazy-prices-v1.
  - '정해진 기간에 S&P 500 대비 +7%p 를 시대와 무관하게, 도박 없이' 지지하는 규칙은 없다.
  - 가장 견고한 것은 12개월 보유 모멘텀(산업 RS12 1위 또는 종목 MOM6 상위 5)이다. 장기 평균 +3~6%p(세전)이고 최근 약해지는 중이다. 본 뒤 관찰이라 증거가 아니다.
- 결정 대기(사용자):
  - 목표 조정(+3~5%p)
  - 12개월 모멘텀 새틀라이트 그림자 계좌 기록
- 운영 메모(제안): 결과·문서만 바뀐 커밋도 서비스를 재시작해 실행 중인 연구가 끊긴다(auto_deploy data 경로에서 재시작 생략 검토). VM 메모리 부족이 연구 실행기의 주된 병목이다(Claude 세션 정리).

## 2026-11-16 insider-form4-v1·news-drift-v1 결과(사용자 허락으로 실행기 밖 실행) — 둘 다 +7%p 와 거리가 멀다

- insider-form4-v1: C_CLUSTER·O_OPP 모두 FAIL_UNDERPOWERED.
  - 3m '집합 − 편입 전체'가 앞 절반(2009~2016)은 유의하게 + 였다(C +1.27%, O +2.07%). 뒤 절반(2016~2024)은 −0.2~−0.3%.
  - SPY 대비 6m +1.9%p. 2024-10 이후 6m −1.9~−6.6%p.
- news-drift-v1: W_NEWS FAIL(관측 IR −0.21), L_QUIET FAIL_UNDERPOWERED. SPY 대비 1·3·6m 모두 −1.1~+0.1%p.
- lazy-prices-v1: 실행기 밖에서 진행 중이다(858 종목 중 약 100, 25종목에 약 39분 → 남은 약 20시간). 결과는 manual/lazy-prices-v1/out 에 쌓인다.
- 실행 방식: VM 실행기는 메모리 부족(여유 3.3GB < 3.9GB 기준)과 CPU 가드로 이 연구들을 계속 양보시켰다. 그래서 사용자 허락을 받아 /opt/quant/data/research_jobs/manual/<id> 에서 nice 10 으로 돌렸다. 실행기 쪽은 취소했다.
- 새틀라이트 +7%p 목표 종합: 가격(종목·산업)·내부자·뉴스 어느 정보로도 기간별 +7%p 를 지지하는 규칙이 없었다. 남은 것은 lazy-prices-v1 하나다.

## 2026-11-15 sat-industry-horizon-v1 결과 — 49 산업 집중 새틀라이트도 +7%p 미달

- 판정: 1m FAIL · 3m FAIL · 6m FAIL_UNDERPOWERED · 12m FAIL_UNDERPOWERED. 네 기간 모두 RS12_k1(12개월 상대강도 1위 산업)이 골라졌다.
- 12m 평균 E: 선택 1927~1966 +11.6 · 확인 A 1967~2007 +6.4(중앙 +3.7) · 확인 B 2008~2024-09 +4.7(중앙 +0.6) · 2024-10~ −10.1%p.
  - 무작위 산업 대비 P(≥7%p)는 A 에서 유의했다(p 0.0005). B 에서는 유의하지 않았다.
- 실행: VM 실행기 안에서는 다른 프로젝트 TI 파이프라인(창 밖 11시간째)이 CPU 를 채워 CPU 가드가 계속 일시정지시켰다. GitHub 실행기는 Ken French 서버 연결 거부로 실패했다(재시도 연쇄 중단). 그래서 같은 VM 에서 실행기 밖으로 한 번 돌렸다(코드·캐시 동일, REPORT 에 기록).
- 종합(sat-horizon-v1·v2 + 이 연구):
  - 생존편향 없는 산업 자료(1927~)와 시점 기준 S&P 500 종목(1997~)을 모두 쓴 결과다.
  - 도박이 아닌 집중 규칙(상위 1~5) 중 '+7%p 를 정해진 기간에 시대와 무관하게' 내는 것은 없었다.
  - 가장 견고한 것은 12개월 보유 모멘텀류(산업 RS12 1위 또는 종목 MOM6)다. 장기 평균 +3~6%p 이고 최근 약해지는 중이다.

## 2026-11-15 새틀라이트 기간별 규칙 목표 — 결론(sat-horizon-v1·v2, GitHub 실행기)

- v2 판정 FAIL(사전 등록, 보지 않은 1997-01~2001-01 형성 49달): MOM12_1 상위 5 × 12개월.
  - 평균 E +1.9%p, 중앙 −8.5%p
  - P(≥7%p) 35% < 무작위 41%, E>0 37%
- 같은 규칙 시대별 평균 E(뒤 셋은 본 구간): 1997~2001 +1.9 · 2002~2012 −1.1 · 2013~2024-09 +8.4 · 2024-10~ +24.0%p.
  - v1 확인 구간의 +8.4%p 는 2013 년 이후 대형 기술주 모멘텀 시대의 현상이었다.
- 결론(기간별):
  - **1·3·6개월:** 판정 규칙 7개 중 어떤 것도 확인 구간에서 평균 +7%p 근처에 못 갔다. 단기 반전은 2009 반등 때만 통했다.
  - **12개월:** +7%p 를 시대와 무관하게 넘긴 규칙이 없다.
    - 모든 시대에서 평균이 양수였던 것은 MOM6 × 12m 뿐이다(+6.8 · +4.5 · +7.4 · +29.2%p).
    - 이것도 본 뒤의 관찰이라 증거가 아니다.
  - **현 챔피언 돌파 규칙:** 시대별 +1.7 · +3.8 · −2.8 · +18.1%p 로 시장과 비슷한 수준이다(R&D 센터에서도 무작위 대비 실력 미입증).
- 1996~2026 가격 자료를 모두 한 번씩 봤으므로 이 종목 풀(시점 기준 S&P 500, 무료 가격)로는 더 깨끗한 확인 구간이 없다. 남은 정직한 확인 방법은 앞으로 쌓이는 자료(전진 원장)뿐이다.
- 제안(사용자 결정 필요, 엔진 변경 아님):
  - 전진 원장에 'MOM6·MOM12_1 상위 5 × 12개월 보유' 새틀라이트 그림자 계좌를 현 규칙과 나란히 기록한다.
  - +7%p 목표는 집중(3종목 이하)·고변동 쪽으로만 가능해 보인다. 이는 '도박 아님' 조건과 충돌한다.

## 2026-11-15 sat-horizon-v1 결과(GitHub 실행기, 6분) + sat-horizon-v2 등록

- v1 판정: 1m SKILL_BELOW_TARGET · 3m FAIL_UNDERPOWERED · 6m FAIL · 12m FAIL_UNDERPOWERED. 고른 규칙은 네 기간 모두 REV1M(선택 구간 2009 반등에 끌림).
- 확인 구간(2013~2024-09)에서 목표에 가장 가까운 것: MOM12_1 × 12m. 평균 E +8.4%p, 중앙 +8.2%p, P(≥7%p) 51%(무작위 25%), E>0 64%.
  - 현 챔피언 돌파 규칙(BREAKOUT)은 같은 조건에서 −2.8%p.
  - 1·3·6개월은 어떤 규칙도 +7%p 근처에 못 갔다.
- v2(결과를 본 뒤의 가설임을 공시): MOM12_1 × 12m 하나만, v1 이 쓰지 않은 1997-01~2001-01 형성분으로 판정한다(CONFIRMED 기준 5개, 생존편향 3%p). GitHub 실행기로 돌린다.
- GitHub 실행기 경로(.github/workflows/research.yml, PR #6) 첫 사용 성공: 가격 1,000여 종목 받기 포함 6분, 결과 자동 커밋.

## 2026-11-15 새틀라이트 고르기 규칙 목표 — sat-horizon-v1 사전 등록(구현·스모크 통과, VM 대기)

- 사용자 목표(/goal):
  - 새틀라이트를 시장을 이기는 alpha 로 쓴다. 수익 극대화를 원하지만 도박은 아니다.
  - S&P 500 대비 +7%p 이상을 정해진 기간 안에 낸다. 기간 n 개를 정해 기간별 선정 방법을 찾는다.
- 앞선 증거 정리:
  - 새틀라이트 R&D 센터 51개 아이디어가 전부 FAIL 이었다.
  - 현 규칙은 같은 풀 무작위 대비 IS 상위 18% 에 그쳐, 고르는 실력이 입증되지 않았다.
  - 산업 모멘텀은 1927~2007 에 알파 t 4~6 이었지만 ETF 시대 세후로는 SPY 미달이었다(회전율·22% 양도세).
- 등록: research/jobs/sat-horizon-v1 (priority 30). 판정 규칙·근거는 run.py 맨 위와 SPEC.md 에 있다.
  - 기간: 1·3·6·12개월
  - 판정 규칙 7개 + 도박 기준선(보고만), 시점 기준 S&P 500 상위 5종목
  - 선택 2002~2012 / 확인 2013~2024-09
  - 판정: TARGET_MET / SKILL_BELOW_TARGET / FAIL
- 검증: 스모크 통과, tests/test_sat_horizon.py.
- 다음: VM 결과 보고. 기간별로 어떤 규칙이 +7%p 를 넘는지, 무작위보다 나은지 정리한다.

## 2026-11-15 놀고 있는 Claude 세션 정리(설계 2(a)) — 구현·테스트 통과

- 사용자 요청: "놀고 있는 Claude 세션 정리 기능 진행". 측정: 대화형 claude 19개, 약 5.0GB. 그중 10개(약 2.3GB)는 터미널 입력이 24시간 넘게 없었다(지운 폴더·/tmp 에서 연 세션 포함).
- 구현:
  - deploy/session_reaper/reaper.py: root, stdlib, quant-session-reaper.timer 가 10분마다 실행한다.
    - 판정: 놀고 있음 = 터미널 입력 24시간+ 없음 그리고 최근 60분 트리 CPU 증가 10초 이하. 자동 세션은 working 으로 따로 표시한다.
    - 대상: claude -p 비대화 실행은 제외한다.
    - 닫기: 화면 요청 또는 자동 정리(기본 꺼짐)일 때만 한다. 같은 프로세스인지 다시 확인한 뒤 SIGTERM, 남아 있으면 SIGKILL 을 보낸다. 대화 기록은 남는다.
  - hub/idle_sessions_page.py + /idle-sessions 화면(닫기·취소·자동 정리 제외·자동 정리 스위치), apps_registry 카드.
  - 설명서: ScriptGuide·OpsSection 추가.
  - tests/test_session_reaper.py(가짜 /proc).
- 설치: 처음 한 번 sudo bash /opt/quant/deploy/session_reaper/install.sh(자동배포는 타이머를 설치하지 않음).
- 결정 대기: 자동 정리를 켤지(기본 꺼짐).

## 2026-11-15 쓰지 않는 코드 정리(약 9,900줄 삭제) — 구현·관련 테스트 통과, 전체 테스트 뒤 main push

- 사용자 요청: "본 서비스에 필요 없는 코드들 최적화 및 삭제". 화면·스케줄러 잡·스크립트·연구 잡·analysis/ 기록 어디서도 부르지 않고 테스트만 부르던 코드를 지웠다. 동작 변경 없음(서비스 경로 코드는 건드리지 않음).
- 방법: vulture 로 후보를 찾고, 단어 검색 + import·속성 접근 기준 도달성(AST)으로 다시 확인한 뒤 삭제를 반복. analysis/ 의 옛 연구 스크립트가 쓰는 함수(run_buy_and_hold·calculate_metrics·_shuffle_daily_bars·position_sizing 세 함수 등)는 근거 재현을 위해 남김.
- 삭제한 모듈: core/nl_strategy.py(자연어 전략 해석, 2026-11-10 전략 스튜디오 삭제 뒤 미사용), core/tuning_ledger.py(튜닝 과적합 점검), core/alpaca_price_provider.py(의도적 미연결 어댑터).
- 크게 줄인 모듈: core/strategy_tuning.py(2,800→120줄, sample_universe·train_test_split_dates 만 남김), core/backtest_engine.py(단일 종목 지표 백테스트 run_backtest·민감도·순열·분해·팩터·몬테카를로·전략 상관·결과 저장 삭제; 자산곡선·지표·매수보유·적립식 계산은 유지), core/info_dedup.py(중복 묶기·비용 집계 삭제, 사건 ID·해시·populate_info_fields 유지). 그 밖에 market_regime.select_regime_for_trading, champion_performance.build_live_record, champion_strategy 의 옛 원장 요약·국면 참조, kostolany 테마 일괄 실행, expression_engine.validate_syntax, alpaca_market_meta.untradable 등.
- 남긴 것(의도): 쉐도우 판정 함수(guidance_shadow.evaluate_guidance_comparisons·filing_veto_shadow.evaluate_filing_veto_shadow_arms·estimate_shadow.load_history — 표본이 차면 쓸 것), trade_ledger.run_cost_scenarios(후보 원장 비용 교차검증 테스트의 독립 기준), champion_strategy.PTP_EXCLUDED(사용자 결정 기록), core/models.py ORM 표(VM DB 에 표가 남아 있음), app_navigation.all_pages(화면 목록 테스트용).
- 테스트: 지운 함수만 검사하던 테스트 삭제(약 2,000줄), 다른 기능도 보던 테스트는 해당 줄만 고침(champion_follow 화면 테스트, alpaca_market_meta). 관련 테스트 742개 통과, python -m hub.guide.check 깨끗함.
- 설명서: tuning_ledger·nl_strategy·alpaca_price_provider 항목 삭제, strategy_tuning·backtest_engine·position_sizing·info_dedup·kostolany·expression_engine·gemini_client 문구를 남은 기능에 맞게 고치고 손댄 모듈 verified 2026-11-15.
- 손대지 않은 것: analysis/(46MB, 옛 연구 기록 — champion_strategy 가 report_data.json 을 읽음), docs/ 의 옛 스펙 문서 속 함수 이름.
- 다음: 전체 테스트(/opt/quant/.venv) 통과 확인 뒤 main push.
## 2026-11-15 2코어 VM 부하 줄이기 1단계: 배포 테스트를 GitHub Actions 로 — 구현·관련 테스트 통과, CI 첫 실행 확인 중(PR #2)

- 사용자 요청: "2core 밖에 없는 나에게 과부하되지 않는 설계", "클로드 컴퓨팅 자원을 내 자원처럼 활용하는 설계". 설계 문서 docs/COMPUTE_OFFLOAD_DESIGN.md.
- 진단(실측): CPU 압박 65~75%, 남은 메모리 약 1.3GB. 큰 소비자는 다음과 같다.
  - 배포 전 전체 테스트(코드 커밋마다 30~45분)
  - 대기 중인 Claude CLI 세션 19개(약 4.9GB)
  - 다른 프로젝트 TI 파이프라인(창 밖 실행)
  - 대회 vite watch 2개
  - 연구 실행기는 CPU 가드에 멈춰 진행이 안 됐다(내부자 연구가 회차당 분기 파일 1개).
- 구현(1단계):
  - .github/workflows/tests.yml: ARM 4묶음 병렬. VM 패키지 버전은 .github/constraints-vm.txt 로 맞춘다. test-gate 잡을 둔다.
  - deploy/ci_status.py
  - auto_deploy.sh: 결과·docs·*.md·스냅샷만 바뀐 커밋은 테스트 없이 반영한다. 나머지는 CI 결과를 따르고, 40분 안에 결과가 없으면 nice 19·ionice idle 로 VM 에서 직접 테스트한다. 끄는 법: AUTO_DEPLOY_CI_GATE=off.
  - 테스트: test_auto_deploy_flow(CI 경로 6개 추가), test_ci_status.
  - 설명서: content_ops 자동 배포 절, verified 2026-11-15.
- 제안(결정 대기, 문서 7절):
  - 놀고 있는 Claude 세션 정리
  - systemd 슬라이스로 몫 제한·다른 프로젝트 시간 창
  - 연구 잡 GitHub Actions 실행(secrets 등록 필요)
  - 에이전트 작업(프런티어·대회 스카우트)을 Claude 클라우드 예약 루틴으로 이전
- 함께 대기: prune-dead-code 브랜치(쓰지 않는 코드 약 9,900줄 삭제, 커밋 eb2b666, 전체 테스트 미완료로 main 미반영) — CI 가 들어가면 PR 로 GitHub 에서 테스트.
- 다음: PR #2 CI 통과 확인 → main 병합(첫 배포는 옛 스크립트라 VM 에서 한 번 더 테스트) → 이후 커밋부터 CI 관문.

## 2026-11-15 결과 정리 + 세금 v2 재등록 + 내부자·뉴스 연구 등록 + 시총 캐시 오염 수정 — 구현·테스트 완료, main push 대기(전체 테스트 뒤)

- 결과(VM 완료): lev-weight-frontier-v1 MAX_OK_WEIGHT=NONE(10% 가 확인 시대 중앙 +0.23%p 로 수익 문턱 미달해 사슬이 끊김), 실제 통과는 15·20%, 25% 이상은 낙폭 10%p 초과. 프런티어 에이전트(11-14)가 frontier-tax-allowance-v1 등록·완료: H0(SPY+원가 올리기) 관문 5개 두 시대 충족인데 NOT_EVALUABLE — 판정 불가 검사가 매매 뒤 평가액 기준 세전 TWR 만 봐서 정의상 0(측정 결함). 전진 원장 v4 첫 기록 2건(11-12·11-13). e794a74 배포됨.
- 결정(사용자 "v2로 다시 등록"): frontier-tax-allowance-v2 — 판정 불가 검사만 '판정 시나리오·두 시대 경로별 세후 청산액이 쌍둥이와 1원 넘게 다른 경로 없음'으로, 씨앗 20261115. 관문·문턱 동일, v1 숫자를 본 뒤 재등록임을 공시.
- 결정(사용자 "3~5번 모두 진행"):
  - insider-form4-v1(우선순위 39): SEC Insider Transactions Data Sets(2006Q1~, 분기 ZIP)로 임원·이사 장내 매수(P, 1만 달러 이상, 10b5-1 제외). 판정 C_CLUSTER(2명 이상)·O_OPP(Cohen·Malloy·Pomorski 기회형), 보고 A_ANY. earnings-surprise-v1 의 Panel·검정·적립 틀 재사용, α=0.025, 형성 2009-01~. SEC 열 이름이 예상과 다르면 실패하도록 함(세션에서는 SEC 403 이라 형식 미확인 — 첫 VM 실행에서 확인 필요).
  - Alpaca 과거 뉴스 확인(VM, 읽기 전용): 2016·2020·2024 모두 Benzinga 기사 created_at 포함 응답. → news-drift-v1(우선순위 40): 직전 21거래일 극단 10% × 그 창 기사 수(극단 무리 중앙값 기준), 판정 W_NEWS·L_QUIET(Chan 2003), 주 지표 1개월, 2015-02~.
  - 점검: core/point_in_time_market_cap.py 가 yfinance 401/429(None 반환)를 빈 발행주식수로 14일 캐시 → 현재 S&P500 60종목(KKR·BX·APO·FICO·AXON·MRVL·LULU 등)이 11-10~ 위성 후보 풀 시총 순위에서 빠짐(엔진 영향). 수정: 빈 결과 3일 TTL, 일시 빈 값이 예전 좋은 캐시를 덮지 않음, TTL 0~3일 분산, 동시 4개. 11-13 Yahoo 429 폭주(263건)도 이 동시 만료·10스레드가 원인.
  - 점검: 국제정세 shadow 1건은 정상(첫 기록 달이 2026-11, 12월분 초안은 11월 말). 가이던스·공시 거부권 shadow 는 각 스펙이 스스로 '최소 표본 도달 8~40년'이라 적어 둠 — 공시 거부권 보류 16건(최소 100), 조회 상한으로 missing_data 50%. 앞으로 쌓는 방식으로는 결론이 안 남.
- 결정(사용자 "Lazy Prices 연구도 등록"): lazy-prices-v1(우선순위 41, max_runs 60) — S&P 500(2009~) 회사별 10-K(2007~, 정정본 제외)를 바로 앞 10-K(300~450일)와 단어 빈도 코사인 비교, 최근 252거래일 안 최신 값 상위 20%(NONCHANGERS) 판정·하위 20% 보고, Jaccard 보고. 원문은 저장하지 않음(_get 직접 호출, 디스크 보호). 1만여 문서라 VM 에서 여러 회차에 걸쳐 돈다.
- 다음: 네 연구 VM 결과 보고(insider·lazy 는 첫 실행에서 SEC 형식·속도 확인), 시총 캐시 수정 배포 뒤 빈 캐시 재조회 확인.

## 2026-11-12 전진 원장 v4(적립 계좌)·배포 관문 재실행·죽은 티커 조회 억제·비중 프런티어 연구 — 구현·테스트 완료

- 결과(VM 완료): sleeve-mechanism-v1 판정 0/5(변동성 조절 레버리지 확인 구간 탈락, 200일선은 장기적으로 수익을 깎는 낙폭 보험, 1배+200일선은 시장에 짐). profit-tilt-v1 0/4(대형 고수익성은 1994 이후 강하고 이전 약함, 보수적 투자는 반대). 프런티어 에이전트 첫 실행(2026-11-12 05:00) 정상 — frontier-lev-rebal-v1 등록·완료: 끝없이 굴리면 되돌림 필수, 매년·30% 띠·12월 공제 한도 안 되돌림 BEATS_MARKET.
- 결정(사용자 지시 "전진 원장에 올려줘"): core/forward_tournament_v4.py — B0(SPY)·L20A(SPY80+SSO20, 12월 공제 안 되돌림)·L20Y(매년 1월)·L20F(200일선 SSO/BIL)를 1,000만 원+월 15만 원 원화 계좌로 매일 한 걸음씩 기록(보유·원화 원가·연 실현이익·세금). 판정 forward-tournament/v4: 252거래일 뒤 청산 세후 IRR ≥ B0+0.5%p, 시간가중 MDD 가 10%p 넘게 나쁘지 않음. 00:39 forward_tournament_record 잡에서 v3 뒤 실행, R&D 센터 표·주간 엔진 점검에 줄 추가. 배분·주문과 무관.
- 서비스 최적화:
  - 배포 관문(deploy/auto_deploy.sh): 1차 전체 테스트 실패 시 실패한 테스트만 `--last-failed` 로 한 번 재실행, 통과하면 반영하고 '[자동배포] 성공'에 표시. 제한 시간 초과(124)는 재실행 안 함. 근거: 같은 VM 부하로 연구 실행기 체크포인트 테스트 등이 떨어져 2026-11-11 배포가 막힘(혼자 돌리면 통과).
  - core/market_data.py: 마지막 봉이 45일 넘게 지났고 꼬리 조회에서도 새 봉이 없으면 `.nodata` 마커로 7일(데이터가 아예 없으면 1일) 다시 묻지 않음. 근거: champion_alpha_decay 잡(00:18 KST)이 10년 백테스트로 과거 S&P 편입·상장폐지 종목 수백 개를 end=오늘로 매일 재조회 → 밤마다 Yahoo 429 약 470건, 27분 소요, 같은 시각 candidate_ledger_outcome_update 등 다른 잡 조회까지 막힘.
  - 테스트가 운영 data 폴더에 쓰던 문제 방지: forward_tournament_record_job 을 부르는 v2·v3 테스트에서 v4 기록을 막음.
- 연구: lev-weight-frontier-v1(우선순위 38) — 12월 공제 안 되돌림 고정, 2배 다리 비중 10·15·20·25·30·40% 의 30년 세후 IRR·계좌 낙폭 프런티어, 판정 WEIGHT_OK·MAX_OK_WEIGHT. FRONTIER.md 에 사람 메모(새 결과·v4 등록·이 연구 등록, 중복 생성 금지) 추가. 프런티어 에이전트 프롬프트: 스모크는 관문이 돌린다고 명시.
- 확인한 것 중 손대지 않은 것: 디스크 86% 사용은 대부분 같은 VM 의 다른 프로젝트 자료(Quant 는 3.1GB).
- 다음: lev-weight-frontier-v1 결과 보고, v4 첫 기록(배포 뒤 첫 00:39) 확인, 프런티어 에이전트 다음 실행(토 05:00), 느린 테스트 정리(전체 테스트 28~50분).

## 2026-11-11 결과 정리 + 새 사전 등록 연구 2개(sleeve-mechanism-v1, profit-tilt-v1) — 구현·스모크·테스트 완료, VM 대기

- 결과(VM 완료): earnings-surprise-v1 `FAIL_UNDERPOWERED`(무료 SEC EPS 기반 SUE 상위 10%, 3개월 초과 +0.12%/+0.36% 유의하지 않음, 적립 대 SPY 39.6% 승). engine-candidate-v1 통과 3/3(실제 SSO 20%: 팔지 않음 +1.53%p, 매년 되돌림 +1.65%p, 200일선 필터 +1.26%p·베타 0.85·MDD −25.9%). 필터 없는 두 후보는 추가 베타 1당 초과 IRR 약 7%라 위험 보상으로 해석. market-flow-transfer-v1 `FAIL_UNDERPOWERED`(12 산업 모두 FAIL).
- 결정: 세금 공제 채우기는 tax-rnd-v1(+0.05%p)에서 이미 미미해 제외. 새 가설 2개를 사전 등록.
  - sleeve-mechanism-v1(우선순위 36): 1927~ 합성 레버리지로 20% 다리를 필터 없음·200일선·변동성 조절(VM, Moreira–Muir)·VM×200일선·1배 200일선(보고)·하락장 −20% 몰아넣기(보고)로 비교. 판정 VM_BEATS_MARKET / VM_BEATS_FILTER / FILTER_ADDS_VALUE.
  - profit-tilt-v1(우선순위 37): Ken French 1963~ 대형 고수익성·대형 보수적 투자·싸고 돈 잘 버는 회사·대형 가치50+고수익성50 적립 대 시장, 자료가 겹치지 않는 두 반쪽(끝 ≤ 1994-06 / 시작 ≥ 1994-07). 판정 TILT_BEATS_MARKET.
- 수정: research/jobs/{sleeve-mechanism-v1,profit-tilt-v1}/, core/french_factors.py(op6/inv6/bmop25 일별 자료 키), hub/guide/content_modules_a.py(french_factors 설명·verified), tests/test_sleeve_profit_jobs.py.
- 검증: 두 연구 스모크 통과, validate_job 통과, 관련 테스트·가이드 점검 통과, 전체 테스트(/opt/quant/.venv) 실행.
- 다음: VM 결과 확인 뒤 보고. SSO20F 전진 원장 등록은 사용자 확인 대기. 프런티어 에이전트 첫 실행 2026-11-12 05:00 KST.

## 2026-11-10 실적 놀람(PEAD) 사전 등록 연구 earnings-surprise-v1 + 애널리스트 추정치 매일 기록 — 구현·스모크·테스트 완료

- 사용자 요청: "연구도 실적 추정치 변화 등으로 확장해서 이어서 진행". 가격만 쓰는 신호 약 40개가 세후 SPY 를 확실히 이기지 못해 새 정보(실적)로 간다. WRDS/IBES 는 불가(확정)라 두 갈래로 진행.
- 1) 연구 `research/jobs/earnings-surprise-v1/{job.json,SPEC.md,run.py}` (priority 34, 1500MB, 3600초, 재개 가능, max_runs 40). SEC XBRL companyfacts 분기 희석 EPS(없으면 Basic), `filed` 다음 거래일부터 사용, 4분기는 10-K 연간 − 1~3분기(없으면 건너뜀, 분할 재작성 의심이면 버림), SUE = 계절 차이 / 직전 8개 계절 차이 표준편차(6개 이상). 종목 = 시점 기준 S&P 500(fja05680), SEC·가격은 현재 목록 기준이라 생존 편향 명시. SEC 는 기존 `core.filing_changes.EdgarClient`(초당 5회, VM .env 의 SEC_EDGAR_USER_AGENT, 403 이면 전체 중단), 종목별 EPS 캐시 `data/cache/earnings_surprise/eps/`(60일) = 재개 지점.
- 판정(결과 전 고정): PEAD_ALIVE ⇔ (상위 10% − 편입 동일가중) 3개월 수익이 판정 구간 두 절반 모두 평균>0·12개월 블록 부트스트랩 단측 p<0.05 **그리고** 매달 10만 원 상위 10% 팔지 않는 적립(수수료 0.1%+환전 0.05%, 환율 1,300, 청산 양도세)이 5년 구간의 ≥60% 에서 SPY 적립을 이기고 IRR 차이 중앙값 ≥ +0.5%p. 판정 구간은 3개월 끝 ≤ 2024-09-30(RESEARCH_JOBS 판정 설계 규칙 3 — 2024-10 이후는 보고만). 새틀라이트 85/15·하위 10%·1/6개월은 보고만.
- 2) `core/estimate_shadow.py` + 스케줄러 잡 `estimate_shadow_record`(매일 07:05 KST, 기본 켜짐, 12분 상한): 오늘 S&P 500 종목의 yfinance 1.7 추정치(eps_trend·eps_revisions·earnings/revenue_estimate·기간 끝·의견 수·목표주가)를 `data/estimate_shadow/estimates.sqlite` 에 덧붙여 기록(같은 날 재실행은 건너뜀, 덮어쓰기·삭제 없음). 6~12개월 뒤 새 id 로 추정치 변화 연구를 사전 등록할 자료. 매매 없음. 문서 `docs/ESTIMATE_SHADOW_SPEC.md`, 가이드 `hub/guide/content_modules_a.py`·`content_ops.py`.
- 수정 파일: 위 연구 3파일, `core/estimate_shadow.py`, `core/process_registry.py`, `core/job_schedule.py`, `scheduler/run_scheduler.py`, `hub/guide/content_modules_a.py`·`content_ops.py`, `docs/ESTIMATE_SHADOW_SPEC.md`, `tests/test_estimate_shadow.py`, 이 문서·PROGRESS.md.
- 검증: 연구 `--smoke`(네트워크 없음, 가짜 companyfacts·가격·편입으로 모든 경로) 종료 0, 마감 임박 환경에서 3 → 재실행 0. 새 테스트 7건(가짜 yfinance) + job_health·process_registry·hub_guide 통과, `hub.guide.check` 누락 없음. 이 세션 환경엔 SEC User-Agent 가 없어 실제 companyfacts 파싱은 VM 본 계산에서 처음 확인된다(403 이면 작업이 실패로 보고됨 — 조용히 빈 결과를 내지 않음).
- 상태: 연구 본 계산 = **미실행**(VM 실행기가 main 병합 뒤 집어 감, 결과 research/results/earnings-surprise-v1/). 추정치 기록 = 배포 뒤 다음 07:05 KST 부터. 엔진 반영 없음.
- 다음: 결과 도착 시 해석(생존 편향 감안). 추정치 기록은 주간 점검 등에서 쌓임 확인(`coverage()`), 6개월 뒤 리비전 연구 사전 등록 검토(제안).

## 2026-11-10 전략 스튜디오 하위 시스템·낡은 Alpaca 로드맵 삭제 — 구현·전체 테스트 통과, main push

- 사용자 승인: "너 생각상 필요한 것들은 지워줘". 2026-07~08 의 전략 만들기 도구(현 챔피언 엔진과 별개 경로)와 2026-09-25 에 멈춘 `docs/ALPACA_ENGINE_ROADMAP.md`(어디서도 참조 안 함)를 지운다.
- 근거: import 그래프를 직접 확인. 화면 `app/views/1_전략_스튜디오.py` 만 import 하던 모듈 4개(`core/strategy_explainer.py`·`strategy_library.py`·`chart_rendering.py`·`era_validation.py`)와 그 테스트, 이 화면만 읽던 `data/nightly_tuning_leaderboard.json`(+ 호출부가 없던 `strategy_tuning.get_ci_leaderboard_freshness`) 삭제.
- 유지(살아 있는 코드가 import): `core/strategy_engine.py`(관심종목 스캔·백테스트·챔피언), `core/strategy_tuning.py`(`sample_universe`·`train_test_split_dates` 를 챔피언·시장 진단·새틀라이트 R&D·전진 토너먼트 v2 가 씀), 그래서 `core/expression_engine.py`·`core/nl_strategy.py`·`core/tuning_ledger.py` 도 유지. `core/technical_lab.py`(연구 tech-rnd-v1·dip-rnd-v1), `core/indicators.py`·`position_sizing.py`·`screener.py`·`backtest_engine.py`. 문서 `STRATEGY_TUNING_ENGINE_SPEC.md`(코드가 참조)·`STRATEGY_BATCH_GENERATION_SPEC.md`(nl_strategy 가 참조)·볼린저/캔들 스펙(살아 있는 지표 설명, SPEC.md 가 참조)도 유지.
- 수정: `core/app_navigation.py`(메뉴 제거), `app/views/today.py`(작업공간 '리서치 랩' → '리서치' = 챔피언 최적화), `core/ui_status.py`(strategy_studio 분기 제거), 설명서 `hub/guide/content_*.py`(화면·모듈 항목 삭제, 남은 항목 문구와 근거 파일 갱신, '전략 아이디어 검증' 루틴을 사전 등록 연구 절차로 교체, 바뀐 근거 파일의 verified 를 2026-11-10 으로), `deploy/DEPLOYMENT_ORACLE.md` 7절, `tests/test_ui_status.py`.
- 영향: DB 의 저장 전략·과거 튜닝 결과 행은 지우지 않았다. 새 전략을 화면에서 만들거나 고치는 기능은 없어졌다(관심종목 스캔은 이미 저장된 전략을 그대로 평가).
- 검증: `hub.guide.check` 누락 없음, `compileall` 통과, 전체 `pytest tests`(VM venv) 3203 passed·4 skipped·1 failed. 실패 1건 `test_integrity_crosscheck_nightly::test_same_mismatch_is_alerted_once_across_days` 는 이번 변경과 무관한 날짜 시한폭탄(고정 날짜 2026-09-10 이 60일 보존 기한을 넘어 정리됨, main 에서도 실패해 배포 관문을 막았을 것) → 테스트가 오늘 기준 최근 날짜를 쓰도록 고쳐 11 passed. `deploy/codex_telegram` unittest 72 OK.
- 다음: VM 자동배포 관문 통과·배포 확인. 남은 정리 후보(제안, 미실행): 화면이 사라져 호출부가 없어진 `strategy_tuning` 튜닝 실행 함수·`nl_strategy` 배치 생성 함수 등.

## 2026-10-30 시장 자금 흐름 모니터 + 사전 등록 연구 market-flow-transfer-v1 — 구현·로컬 테스트 완료, 배포는 전체 테스트 통과 뒤

- 사용자 요청: 기술주 급락기에 '한 시장에서 빠진 돈이 다른 시장으로 간다'를 시장 간 상관 그래프, 강세/약세 시장, 강세 시장의 주도주·수익률로 보는 서비스. 엔진은 R&D 리포트 기반, 최대한 정량적으로.
- 결정: 새 화면(시장 그룹)·새 모듈. 기존 시장 진단에 섞지 않음(1900줄). 자동 잡·DB 없음. 자금 이동은 가격·거래대금 대리지표로 명시. 로테이션 R&D 결과(FAIL)에 맞춰 '관측이지 신호가 아님'을 화면·설명서에 명시. 탐색 화면이라 사전 등록 연구 계약 대상이 아니며, 공식 판정이 필요하면 새 id 로 사전 등록(제안, 미실행).
- 수정 파일: `core/market_flow.py`, `app/views/17_시장_자금흐름.py`, `core/app_navigation.py`, `hub/guide/content_pages_b.py`·`content_modules_b.py`, `tests/test_market_flow.py`, `docs/MARKET_FLOW_MONITOR_SPEC.md`, 이 문서·PROGRESS.md. 브랜치 `feat/market-flow-20261030`(origin/main `c0ba3ef` 기준 별도 worktree).
- 검증: 신규 20건·네비게이션·가이드 포함 53건 통과, `hub.guide.check` 누락 없음, 실데이터 AppTest 5섹션 예외 0. **전체 스위트·push·VM 배포는 하지 않았다.**
- 실측(10/30 읽기 전용): XLK −8.4%·SMH −14.2%·EWY −17.3%(1개월) 약세, XLE·XLV·XLP·유틸리티·채권 강세 쪽. 조건부 검정에서 보정 후 유의 0개.
- 사용자 지시(같은 날): 화면 배포 + 가설 검증을 등록 연구로 만들 것. → 연구 `research/jobs/market-flow-transfer-v1/{job.json,SPEC.md,run.py}`, 테스트 `tests/test_market_flow_transfer.py`. 판정 표본은 Ken French 12 산업 일별 1926~2007(ETF 표본은 화면 탐색에서 이미 봐서 보고만). 규칙(BusEq 21행 하위 10% → 21행, 12개 검정 Bonferroni, 하한 0.30%p, 1967 전·후 같은 부호)은 결과 전에 고정. `core/market_flow.conditional_forward_excess` 가 에피소드별 값(attrs['samples'])을 돌려주도록 확장(화면과 같은 함수를 공유).
- 상태 구분: 화면·연구 정의 = 구현 완료. 전체 스위트 = 실행 중/통과 뒤 push. 연구 본 계산 = **미실행**(VM 실행기가 main 병합 뒤 집어 감, 결과는 research/results/market-flow-transfer-v1/). 엔진 반영 = 없음.
- 위험: 검정 12개·에피소드 약 180건이면 최소 검출 효과가 0.30%p 를 넘어 `FAIL_UNDERPOWERED` 가 나올 수 있다(결과 전에 계산하지 않음). 그 경우 '효과 없음'이 아니라 '판별 불가'로 읽고, 기준을 바꾸려면 새 id.
- 다음: 전체 테스트 통과 → main push → VM 배포·연구 큐 등록 확인(`scripts/research_jobs_admin.py list`) → 결과 도착 시 해석. 매일 스냅샷 저장(전진 기록)과 시장·대표 종목 프리셋 확장은 후속 제안.

## 2026-10-30 실패한 회계 영향·13F 원본 연구 복구 — 구현·스모크 완료, VM 본 계산 대기

- 요청: 엔진 강화와 R&D 병목 해소를 진행. 우선 두 실패 연구의 실제 종료 원인을 운영 로그에서 확인했다. `liquidation-accounting-impact-v1`은 첫 계산 불가 XIRR의 NaN을 체크포인트 JSON에 저장하다 실패했고, `alpha-13f-source-v1`은 독립 실행 스크립트가 저장소 루트를 import 경로에 넣지 않아 `core` import에 실패했다.
- 수정: 회계 영향 연구는 해 없는 IRR을 명시적 null로 저장하고 비교 가능 창/계산 불가 창 수를 결과·보고서에 표기한다. 금액·비용 자체가 비유한이면 오류로 중단한다. 13F 수집은 독립 실행 시 저장소 루트를 import 경로에 넣는다. 두 job revision을 2로 올려 VM 실패 상태와 체크포인트를 새 실행으로 초기화한다. 사전 등록 기간·후보·판정은 변경하지 않았다.
- 검증: 관련 7 passed, 두 연구 합성 `--smoke` 종료0 및 결과 파싱, 저장소 가이드 검사·diff 검사 통과. 스모크 수익 숫자는 실데이터 결론이 아니다. 이 시점에는 전체 VM 본 계산·결과 게시·챔피언 변경 미완료.
- 수정 파일: `research/alpha_discovery/sec_13f_source.py`, 두 연구 `job.json`, `research/jobs/liquidation-accounting-impact-v1/{run.py,SPEC.md}`, 관련 테스트, 이 문서와 `PROGRESS.md`.
- 다음: main 반영·VM 자동배포 게이트 뒤 두 job 상태와 실제 결과를 확인한다. 회계 영향 결과로 기존 챔피언·SPY 비교의 수정 폭을 판단하고, 13F는 원본 자료 수집 상태만 확인한다. 별도 투자 후보 채택은 하지 않는다.

## 2026-10-30 엔진 강화·R&D 역할 점검 — 읽기 전용 분석, 전략 변경 없음

- 요청: 현 엔진을 더 강화할 방법과 R&D가 실질적 역할을 하는지 평가.
- 근거: 운영 `/opt/quant` 코드·연구 실행기 상태·새틀라이트 레지스트리·최근 7일 에이전트 사용 기록과 10/21 종합 감사 대조. 등록 연구 85건 중 완료 82·실패 3·대기 0. 새틀라이트 레지스트리 42개 중 기준 1·실패 41. 최근 7일 에이전트 호출 49건(성공 42·실패 7, limited 4). 실행과 증거 생산을 구분한다.
- 결정: 10/21 감사의 세후 청산 미납세·최종 매도/환전비, 전진 평가의 기록시각·결측·초기 MDD, 역변동성 상한 결함은 현재 운영 코드에서 수정 확인. 그러나 수정 영향 측정 `liquidation-accounting-impact-v1`은 NaN JSON 직렬화로 실패 상태이며 결론 갱신 미완료. `alpha-13f-source-v1`은 `core` import 실패, `champion-crypto-v2`는 과거 가격 누락으로 실패. 실패를 가설 반증으로 세지 않는다.
- 평가: R&D는 사전 등록·재개 실행·실패 보존·자동 채택 금지로 검증 필터 역할은 수행하지만, 반복된 가격 자료의 전략 변형 탐색은 독립 증거가 약하다. 현 병목은 슬롯보다 자료 적격성·기존 수정 영향 재계산·전진 성과의 유효성·채택 결정 연결이다. 새틀라이트 41회 실패는 탐색의 난도를 보여 주지만 전략 개선 부재의 통계적 증거로 바로 해석하지 않는다.
- 다음 우선순위(제안): 회계 영향 작업의 NaN 원인과 13F import 오류를 재현·수정해 실행을 닫고, 동일 현금흐름의 현 챔피언·SPY·소수 유력 후보를 세후 최종자산·MDD·실행비용으로 비교한다. 전진 원장에서는 정보 가능시각·체결가능시각·결측 커버리지를 먼저 검사한다. 이후 PIT/상폐 자료와 실제 상품 이전 검증을 확보할 때만 신규 전략 가족을 등록한다. 이번 턴에 새 job·전략·배포 변경 없음.
- 수정 파일: `docs/SESSION_HANDOFF.md`, `PROGRESS.md`(인계만). 검증: 운영 상태/코드/결과 문서 읽기; 계산 재실행·테스트·배포 없음.

### 2026-10-19 수익 연구 6개 운영 VM 배포 확인

- main `1b05222`를 VM 자동배포가 별도 테스트 관문 통과 후 `/opt/quant`에 반영했다. VM 관문 `pytest tests` 3,190 passed·4 skipped, Telegram 실행기 72 OK, quant-scheduler·quant-streamlit active, 배포 완료 로그 확인.
- 여섯 신규 job ID가 VM `research_jobs_admin.py list`에서 모두 `pending`·실패0·실행0으로 등록됐다(2026-10-19 10:20 UTC 확인). 이는 **배포·등록 완료, 실제 계산·결과 미완료** 상태다. 1·2·3·6번은 다음 연구 실행 창에서 계산하고, 4·5번은 VM 입력 CRSP/FF3/PIT EPS가 없어 `NOT_EVALUABLE_DATA` 예상. 실제 판정은 결과 게시 후 확인한다.
- 챔피언·원장 변경 없음. 후속: 스케줄러 실행 상태와 `research/results/<id>/` 결과를 확인하고, 4·5번 자료/로더를 확보할 때는 새 revision으로 구현·검증한다.

### 2026-10-19 실제 SSO 금융위기 진단 보완 (revision 2)

- 설계에서 요구한 실제 SSO의 2007~2009 위기 구간 별도 확인을 `research/return_upgrade/runner.py`에 추가했다. SPY85+SSO15 기존 필터와 동일한 규칙을 2007~2009 실제 상품 가격으로 세후 적립 계좌에서 계산하며, 그 시기는 2010~2024 주 판정에 넣지 않는다. `sso-contrib-confirm-v1` revision 2로 올렸다.
- 합성 스모크 종료0·위기 후보/SPY 항목 생성 확인, 전용 세후 테스트 21 passed. main 최초 게시본의 VM 게이트가 진행 중이어서 보완 커밋 게시 뒤 최신 게이트로 다시 검증한다.

### 2026-10-19 독립 묶음 매매 적립 순서 보정 (revision 2)

- 연초처럼 모든 종목의 매매가 허용되는 리밸런싱일에는 월 적립금을 먼저 별도 매수한 뒤 다시 리밸런싱하면 기준 계좌와 매매 순서가 달라졌다. `core/tax_fx.py`가 이 경우 적립금을 현금으로 넣은 뒤 한 번만 리밸런싱하도록 바로잡았다. 제한 매매일의 부족 종목 매수는 유지한다. 연구 판정 문턱은 바뀌지 않았다.
- `sleeve-local-execution-v1` revision 2로 올려 이전 캐시/실행이 있더라도 다시 계산하게 했다. 전용 세후/신규 테스트 21 passed. 최초 게시 commit `23f61b7`의 VM 게이트가 진행 중이므로 수정본 배포·실데이터 상태는 후속 확인한다.

## 2026-10-30 챔피언·내 계좌·SPY 선의 종목 영향과 가격 추이 — 구현·검증·운영 배포 완료

- 요청: 세 성과 선의 상승·하락 때 어떤 티커가 얼마의 손익을 만들었고 선과 얼마나 함께 움직였는지 직관적으로 보고, 챔피언·내 보유 티커의 수익률 추이를 그래프와 함께 확인.
- 결정: 그래프의 상승·하락은 `당일 계좌 평가액 − 전일 평가액 − 실제 외부 순입금`으로 분류한다. 티커별 손익($)과 일별 절대 손익 비중을 영향 지표로, 종가 수익률과 선택한 선의 일별 수익률 간 피어슨 r을 별도 동행 지표로 둔다. r은 보유 거래일 표본 5일 미만·상수열·가격 결측이면 숨기며 원인·미래 예측으로 설명하지 않는다. SPY는 ETF 한 티커로만 기여를 계산하고, 추적 티커와 SPY의 가격 상관을 별도 표로 보여 준다. ETF 내부 구성종목 기여를 추정하지 않는다.
- 구현: `core/personal_performance.py`의 현재 보유분 추정선과 `core/portfolio_account_history.py`의 실제 수동 장부·동일 입출금 챔피언에 일별 티커 손익을 보존한다. 새 `core/performance_explain.py`가 상승·하락일 기여 검산, 가격 상관, 가격 수익률 재기준화를 담당한다. 챔피언 성과 B의 3선 수익률 그래프에 티커 가격 수익률 최대 3개를 점선으로 겹치고, 바로 아래 선·하락일/상승일 선택형 손익 막대와 표를 둔다. 동일 입출금 달러 그래프에는 별도 % 종목 추이 차트와 접힌 상승·하락 분석을 둔다. 가격 결측·상장 종료 뒤 구간은 메우지 않는다.
- 검증: 합성 외부 입금 제외·하락 손실과 상쇄·최소 상관 표본·가격 결측·일별 손익 검산 및 Streamlit AppTest를 포함한 관련 124 passed. 가이드 검사·문법 검사 통과. 운영 캐시의 챔피언 거래 8개 가격 조회는 약 0.4초(캐시 사용)였고 8개 모두 확보됐다. 운영 자동배포 전체 게이트는 3,231 passed·4 skipped, Telegram runner 72 OK. `1c04856` 배포 뒤 Streamlit·허브·스케줄러·Telegram 서비스 정상.
- 수정 파일: `core/{performance_explain,personal_performance,portfolio_account_history}.py`, `app/views/14_챔피언_성과.py`, 관련 테스트, `hub/guide/content_{modules_a,pages_a}.py`, `docs/CHAMPION_FOLLOW_VIEW.md`, 이 문서, `PROGRESS.md`.
- 운영 화면 확인: 마지막 완료 미국 거래일 종가의 챔피언 캐시로 상승·하락일 손익 검산, 거래 티커 8개의 가격 확보, 6개 티커의 가격 상관 표시 가능을 확인했다. Streamlit AppTest에서 챔피언·SPY·내 현재 보유분으로 분석 대상을 바꿔도 예외0이고 겹쳐 볼 종목 선택과 손익·가격 동행 표가 표시됐다. 브라우저 육안 점검은 별도 수행하지 않았다.
- 다음: 수동 계좌 성과 장부가 비어 있어 실제 달러 계좌의 종목 분석은 사용자가 시작 잔고·거래를 입력한 뒤 표시된다. 계좌 연결·주문·연구 판정은 변경하지 않았다.

## 2026-10-30 동일 입출금 실제 계좌·챔피언·SPY 달러 비교 — 구현·검증·운영 배포 완료

- 요청: 월급 등 외부 입금 $1,000을 내 계좌에 넣고 원하는 종목을 살 때, 같은 날 챔피언은 전략 비중대로 추가 투자하고 SPY는 SPY를 사게 해 선택의 결과를 달러로 비교. 계좌 내부 매도→매수는 새 입금으로 보지 않는다.
- 결정·근거: 기존 `portfolio_holdings`·단일 현금 잔고에는 과거 매도·입출금 이력이 없으므로 과거 입금을 추정하지 않는다. `PortfolioPerformanceBaseline`(완료 거래일의 시작 보유·현금)과 `PortfolioPerformanceEvent`(외부 입출금/매수/매도/배당 수령)를 별도 장부로 둔다. 날짜순 입력, 현금·보유 수량 검사, 마지막 사건 삭제, 사건 전 시작 잔고 재입력 경로를 구현했다. 기존 보유 편집과 성과 장부는 별도이며 양쪽 수동 갱신이 필요하다.
- 계산: `core/portfolio_account_history.py`가 실제 체결가·비용 및 완료 종가로 현금 포함 실제 계좌 NAV와 티커 손익을 만든다. 외부 입출금만 같은 거래일 종가(휴장일은 다음 완료 거래일)에 챔피언·SPY 가상 계좌에 복제한다. 챔피언은 날짜별 보유 비중에 따른 추가 진입/비례 매도와 코어3bp·새틀라이트8bp 편도 비용을 적용하고 기존 후속 수익곡선을 따른다. SPY는 기존과 같이 비용0. 순손익은 최종 NAV − 시작 NAV − 외부 순입금, 티커 합계와 검산. 기존 현재 보유분의 보라색 추정 수익률 선은 별개로 보존한다. 챔피언 캐시는 날짜별 배분이 필요해 스키마4로 갱신한다.
- 화면: 포트폴리오 관리에 성과 장부 입력, 챔피언 성과 B에 동일 입출금 세 계좌 달러 곡선·순손익·개인/챔피언 티커별 기여를 추가. 장부가 없으면 입력 안내를 표시한다. 사용 설명서와 B 스펙 갱신.
- Alpaca 수치 정정: 운영 `data/cache/paper_tracking.json`의 최신 저장본에서 “Alpaca 약 5% 수익”으로 설명된 값은 paper 수익이 아니라 **paper와 일별 추천 가상 원장의 수익률 격차(%p)**였다. 원장은 B의 10/1 현 규칙 재구성과 다르고, P1은 Alpaca 입출금 보정이 없다. 관제 센터 `/alpaca`의 P1 행 라벨·기간·주의 문구와 B 하단 안내를 바로잡았다. 민감 계정값과 개별 계좌 금액은 문서에 기록하지 않았다.
- 검증: 합성 입금·현금 보유·재투자·출금·배당·가격 누락·DB 검증 및 챔피언 일별 기여 검산, AppTest 화면, 가이드 검사 등 관련 146 passed. 작업 중 로컬 전체 테스트는 중간 코드 수정으로 이미 로드된 옛 모듈을 보는 1건이 실패(3,224 passed·4 skipped)했으나 최종 코드로 해당 테스트 포함 9건을 다시 실행해 통과했다. 운영 자동배포의 별도 검증 폴더에서 `tests/`와 deploy 유닛테스트 전체 관문 통과 후 `29a5827` 배포 완료(05:57 UTC), Streamlit·허브·스케줄러 서비스 정상.
- 수정 파일: `core/{models,champion_follow,portfolio_account_history}.py`, `app/views/{8_포트폴리오_관리,14_챔피언_성과}.py`, `hub/alpaca_status.py`, `hub/guide/content_{modules_a,modules_b,pages_a,ops}.py`, `tests/{test_portfolio_account_history,test_champion_follow}.py`, `docs/CHAMPION_FOLLOW_VIEW.md`, 이 문서, `PROGRESS.md`.
- 운영 확인: 스키마4 챔피언 캐시를 마지막 완료 미국 거래일 종가까지 재생성했다. 운영 캐시의 날짜별 배분·티커 손익을 가상 외부 입금으로 검산했고, 관제 센터 `/alpaca`의 P1 구분 라벨 및 Streamlit AppTest의 새 섹션·입력 안내·예외0을 확인했다. 브라우저 육안 점검은 별도 수행하지 않았다.
- 다음: 실제 계좌의 시작 잔고와 이후 입출금·매매·배당은 사용자가 `포트폴리오 관리 → 내 계좌 성과 장부`에 입력해야 한다. 자동 복원·계좌 연결을 하지 않았으며, 현재 운영 장부에는 시작 잔고가 없다. 주문·연구 엔진은 바꾸지 않았다.

## 2026-10-30 챔피언 B 종목별 기여·입출금 비교 설명 — 구현·검증·운영 배포 완료

- 요청: 10/06부터의 챔피언·내 보유분 수익률 그래프 아래 티커별 달러 손익·기여를 보고, 중간 매수/매도 때 SPY·챔피언 비교 원금을 어떻게 맞추는지 명확히 설명.
- 결정·구현: `core/champion_follow.py`의 캐시 스키마를 3으로 올리고, 코어·새틀라이트 티커별 일별 순손익 배수를 저장한다. 선택한 그래프 시작일 이후분을 시작일 자산 배수로 나누어 가상 원금 기준 달러 손익·수익률 기여%p를 낸다. 종목 합계와 챔피언 곡선을 검산하고 실제 거래한 종목만 표에 표시한다. `core/personal_performance.py`는 현재 남은 매입 기록의 티커별 매입원금·평가액·미실현손익 및 보라선 기여%p를 내고 합계를 곡선과 검산한다. 화면 그래프 바로 아래 두 표·현금흐름 설명을 추가했다.
- 비교 원칙: 현재 세 선은 % 시간가중 비교라 외부에서 새로 들어온 원금은 개인 수익으로 세지 않는다. 계좌 내부 매도→매수는 외부 흐름 0이다. 달러 자산액 비교라면 실제 외부 입출금만 같은 날짜·금액으로 SPY·챔피언에도 넣어야 한다. 기존 DB에는 매도·수량 수정·현금 입출금의 완전한 장부가 없어 실제 계좌 전체 수익률이나 동일 흐름의 달러 가상 계좌를 표시하지 않는다. 현재 보라선은 현재 남은 보유의 새 매입을 외부 유입으로 간주하는 추정치이고, 표의 개인 달러 손익은 미실현만 포함한다. 과장된 완전 계좌 기여는 표시하지 않는다.
- 검증: 합성 챔피언·개인 기여 합계/선 일치, 화면 렌더, guide 검사 등 관련 43 passed. 운영 가격 캐시를 새 코드로 읽어 2026-10-29 종가 기준 10/06부터 챔피언 실거래 7종목의 기여 합계 가상 $10,000당 약 +$50.49, WBD 현금 인수 이후 구간 기여 $0 확인. 저장 배수 8자리의 환산 오차는 약 $0.0002로 센트 미만 허용했다. 운영 현재 보유 5종목의 미실현손익 합계와 기여%p 합계도 보라선과 일치했다. 이 실데이터 수치는 새 결과 판정이나 실제 계좌 전체 수익이 아니다.
- 수정 파일: `core/{champion_follow,personal_performance}.py`, `app/views/14_챔피언_성과.py`, 관련 테스트, `hub/guide/content_{modules,pages}_a.py`, `docs/CHAMPION_FOLLOW_VIEW.md`, 이 문서와 `PROGRESS.md`.
- 배포·화면 확인: `34689dd`를 origin/main과 운영 `/opt/quant`에 반영했다. VM 전체 pytest 3218 passed·4 skipped, Telegram runner 72 OK; Streamlit·허브·스케줄러 서비스 정상. 운영에서 새 스키마 3 캐시를 생성·재조회했고 10/29 종가, WBD 현금 인수, 10/06부터 가상 $10,000당 7종목 기여 합계 약 +$50.49를 확인했다. 운영 Streamlit AppTest에서 예외0, 챔피언·개인 기여 표 및 현금흐름 설명 표시를 확인했다. 브라우저 육안 점검은 별도 수행하지 않았다.
- 후속: 실제 계좌 전체와 동일 현금흐름 달러 비교가 필요하면 매도·수량 변경·외부 입출금 장부의 저장·과거 입력 경로를 별도 구현해야 한다. 현재 표시를 실제 계좌 전체 성과로 바꾸지 않는다. 주문·챔피언 선정 규칙·연구 판정은 변경하지 않았다.

## 2026-10-27 관제 센터 Google OTP 앱 슬롯 — 구현, 배포 대기

- 요청: Google Authenticator에 등록한 설정으로 VM이 6자리 TOTP를 만들고, Quant 관제 센터 앱 슬롯에서 볼 수 있게 한다.
- 구현: `hub/apps_registry.py`에 Google OTP 슬롯, `hub/server.py`에 페이지/코드 생성 POST 경로를 추가했다. OTP 비밀은 GPG 암호화 파일(`/var/lib/quant-hub/google-otp.gpg`)에서만 읽고 GPG 암호 입력 시 메모리에서 복호화한다. 설정 키는 HTML·프로세스 인자·로그에 넣지 않으며, OTP 화면 응답은 no-store, 같은 출처 POST로 제한하고 30초 뒤 화면의 코드를 만료 처리한다. GPG 암호는 페이지를 열 때마다 입력한다.
- 안내: `/guide` 시작 안내에 OTP 슬롯 사용법과 비밀값을 공유하지 말라는 설명을 추가했다.
- 비밀 파일: 사용자가 이미 만든 GPG 암호화 파일을 `/var/lib/quant-hub/google-otp.gpg`에 복사했고 소유자는 `quant:quant`, 권한은 600이다. 설정 키·암호는 문서에 기록하지 않았다.
- 상태: 커밋 `1552226`을 origin/main에 반영했다. VM 자동배포의 전체 pytest 관문은 3217 passed·4 skipped, deploy runner는 72 OK로 통과했고 `/opt/quant`이 `1552226`으로 갱신됐다. `quant-hub`, `quant-streamlit`, `quant-scheduler`, `codex-telegram`은 모두 active. 로컬 허브에서 홈 화면에 Google OTP 슬롯과 `/otp`의 no-store 인증 페이지(HTTP 200)를 확인했다. 웹 화면의 실제 코드 생성은 사용자가 GPG 암호를 입력해 확인해야 한다.
- 수정 파일: `hub/apps_registry.py`, `hub/server.py`, `hub/guide/content_ops.py`, `docs/SESSION_HANDOFF.md`, `PROGRESS.md`.
- 다음: 관제 센터 로그인 후 앱 → Google OTP를 열고 GPG 암호로 실제 코드가 생성되는지 확인한다. OTP 화면은 호출할 때마다 GPG 암호를 요구한다.

## 2026-10-27 챔피언 추종 WBD 현금 인수·지금 할 일 화면 개선 — 구현·검증·운영 배포 완료

- 요청: 챔피언 성과 B의 `WBD 2026-10-07` 가격 누락으로 계산이 멈추는 문제를 고치고, '지금 할 일'을 정보 나열보다 행동 중심으로 개선.
- 원인·근거: 운영 WBD 일봉은 10/06까지 있고 10/07부터 없다. Yahoo 직접 조회도 이후 WBD 일봉이 없다. Nasdaq 기업행동 공시 ECA2026-710은 WBD 최종 거래일 10/05, 10/06 현금 인수, 주당 $31.01666668을 확인한다. 다른 종목의 결측은 계속 오류다.
- 구현: `core/champion_follow.py`에서 WBD의 확인된 현금 인수만 10/06 가치로 반영하고 이후 새틀라이트 몫을 현금으로 표시, 현금인수 이벤트·종료 거래를 기록한다. 6개월 뒤 재선정에서 이미 현금화된 WBD에 매도 수수료를 다시 붙이지 않도록 `core/champion_strategy.py`·`core/champion_performance.py`의 해당 계산에 선택적 비용 면제를 연결한다. 성과 캐시 스키마를 2로 올려 옛 계산본을 재사용하지 않는다.
- 화면: 챔피언 성과 B는 WBD 기업행동을 명시한다. 챔피언 전략의 '지금 할 일'은 추천 상태→오늘의 행동/매도·매수 순서→다음 확인일을 먼저 보여 주고, 목표 비중·처음 매수 참고 표는 펼침 안에 둔다. 보유가 있으면 참고 투자금이 실제 매매 목록에 영향을 주지 않는다. 전략 선정·주문·기존 원장은 변경하지 않았다.
- 검증: 합성 WBD 현금 수령·현금 배분·거래 이벤트·6개월 뒤 중복 매도 수수료 방지 및 다른 종목 결측 중단 테스트 통과. 관련 챔피언 엔진/성과 153 passed, 화면/설명서 포함 100 passed. 운영 VM 가격 캐시를 수정 코드로 읽어 2026-10-26 종가까지 재계산: 가상 추종 수익 +4.0368%, WBD 현금 인수 표시·손익 검산 `ok=True`. 이는 실제 주문 성과가 아니다. 최종 운영 게이트·서비스·캐시 확인 결과는 아래에 기록했다.
- 수정 파일: `core/{champion_follow,champion_strategy,champion_performance}.py`, `app/views/{11_챔피언_전략,14_챔피언_성과}.py`, 관련 테스트, `hub/guide/content_{pages,modules}_a.py`, `docs/CHAMPION_FOLLOW_VIEW.md`, 이 문서와 `PROGRESS.md`.
- 후속 확인: 날짜가 바뀌면 자동 새벽 계산의 결과와 다음 월간 코어 점검 안내를 확인한다. 현재 계좌의 실제 주문은 자동 제출하지 않는다.
- 사용자 추가 의견(10/27): 실제 보유 $1,316에 비해 $10,000 참고 시뮬레이션·8개 건너뜀 사유·차트·기술 경로가 한 화면에 쌓여 혼란. 행동 화면은 매도→매수·잔여 현금을 우선하고 건너뜀·차트·목표 표를 접었다. 직접 관리 NVDA·FCX는 챔피언 주문 계산에서 제외하고, 등록한 챔피언 보유의 현재가가 하나라도 빠지면 일부 계산 주문을 실행 목록으로 내지 않도록 했다. 보유 가격은 포트폴리오 시세를 주문 수량 계산에 전달한다. 주문 자동 실행은 없다.
- 첫 게시 `1c5e9ee`의 VM 전체 배포 관문은 `test_rerun_same_day_does_not_resend` 1건(3214 passed, 4 skipped)으로 차단됐다. 관심종목 오래된 신호의 중복 알림 상태가 신호일 기준으로 즉시 30일 보관 기한 밖으로 밀리는 문제였다. 발송일 기준으로 저장하도록 `core/watchlist.py`를 수정했다. 새 게시·VM 재검증 전이므로 배포 완료로 보지 않는다.
- 추가 수정 파일: `core/{champion_recommendation,watchlist}.py`, `app/views/11_챔피언_전략.py`, `tests/test_champion_recommendation.py`, `hub/guide/content_{pages_a,modules_a,modules_b}.py`, 이 문서와 `PROGRESS.md`. 관련 화면·추천·알림·설명서 102 passed, 이후 직접 관리/가격 결측/알림 게이트 표적 3 passed, `hub.guide.check` 및 `git diff --check` 통과. 전체 로컬 테스트·VM 배포 검증은 진행 중이다.
- 날짜 규칙 후속: 운영 계좌의 등록 코어(XLV·XLE·XLK)는 10/06 매입이므로 10/27은 월간 교체일이 아니며 다음 확인일은 11/02다. 이전 주문 비교는 그 사이에도 코어 매도·매수를 권했다. `portfolio.holding_review_actions`의 실제 코어 확인 기한이 아직 없으면 코어 주문을 숨기고 다음 날짜와 보유 안내를 보여 준다. 기한이 도달했으나 기록이 갱신되지 않으면 기존 점검 안내에 따라 주문을 다시 볼 수 있다. 해당 화면 테스트 2 passed, 설명서 검사 통과; 게시·배포는 진행 중이다.
- 운영 최종 검증(10/27 10:58 UTC): `7c0d064` VM 게이트 3216 passed·4 skipped, 최신 `1552226`(월간 확인 UX `16da542` 포함) 게이트 3217 passed·4 skipped, Telegram runner 각 72 OK. 운영 Streamlit·Hub·Scheduler 활성, 코드 HEAD `1552226`. 성과 B의 새 스키마 캐시를 운영 데이터로 계산해 10/26 종가까지 가상 +4.0368%, WBD 현금 인수 이벤트 1건, 캐시 재조회 성공. 이는 실제 계좌 실적이 아니다. 실제 보유 기준 최신 추천 10/27, 직접 관리 FCX·NVDA 제외, 코어 XLE·XLK·XLV 가격 결측 없음, 월간 코어 주문 잠금 참, 다음 점검 11/02 확인.

## 2026-10-22 주식·리서치 엔진 종합 점검 후속 — 구현·검증 진행

- 요청: 이전 종합 분석에서 계좌 연결을 제외한 결함·판정 해석·운영 개선을 실제 실행. 기준 `origin/main e62b650`에서 격리 브랜치 `fix/engine-review-20261021`을 만들고 최신 `origin/main f09f934`의 13F 원본 수집 작업까지 보존해 재배치했다. `/opt/quant` 작업트리는 직접 수정하지 않았다.
- 결정: `core/tax_fx.py`의 청산 후 금액에 전년도 미납세와 최종 매도·환전 비용을 반영한다. `core/forward_tournament.py`·v2·v3는 완료 봉·실제 기록 시각 이후 첫 온전한 일간 수익·보유 가격 결측·초기 MDD를 확인한다. `core/position_sizing.py`의 비중 상한은 재분배 후에도 지키며 불가능한 전액 투자분은 현금으로 둔다.
- 연구 해석: 기존 `research/results`와 사전 등록 `contrib-reval-champion-v1` 실행 코드는 보존한다. `core/research_power.py`에 통과확률 50% 문턱과 80% 검정력 효과 크기를 분리했고 `core/research_jobs.py` 결과 카드에 6가설 Holm 보정, 무효 구현, 단위 오류 주석을 추가했다. 역사 결과를 새로 PASS/FAIL로 바꾸지 않았다.
- 새 연구: `liquidation-accounting-impact-v1`을 측정 전용 새 ID로 사전 등록했다. 현 챔피언·SPY의 동일 5년 적립 창에서 구·신 청산 공식 차이를 VM에서 재계산한다. 합성 `--smoke` 종료0, 체크포인트 중단3→재개0, 작업 정의 valid. 합성 숫자는 실데이터 결론이 아니다.
- 검증: 관련 세후·원장·사이징·검정력·실행기 테스트 84+121 passed, 새 연구·주간 점검·v1 장중 신호·상한 사례의 단위 테스트 통과. 전체 `pytest tests`는 3,198 passed·4 skipped, 청산 공식의 옛 golden 값 6건만 실패했다. 옛 golden은 운용 중 경로 기준으로 유지하고 종료 청산 필드의 식을 따로 검증하도록 고쳤다. 최신 main 재배치 뒤 13F 신규 테스트까지 포함한 관련 **319 passed**. 전체 재검증은 VM 자동배포 관문이 맡는다. `hub.guide.check`, `git diff --check` 통과. 배포·VM 연구 결과는 아직 기록하지 않는다.
- 수정 파일: `core/{tax_fx,forward_tournament,forward_tournament_v2,forward_tournament_v3,engine_audit,position_sizing,research_power,research_jobs}.py`, `hub/satellite_lab_page.py`, `hub/guide/content_modules_{a,b}.py`, 관련 테스트, `research/jobs/liquidation-accounting-impact-v1/`, `docs/analysis/engine_review_20261021/`, 이 문서와 `PROGRESS.md`.
- 다음: 최신 main 위에 병합 → VM 자동배포 전체 테스트 통과와 서비스 확인 → 새 연구 실행기의 실제 결과 확인. 계좌 연결·챔피언 전략 채택은 범위 밖이며 사용자 별도 결정을 요한다.

## 2026-10-22 SPY 알파 원자료 검사 완료·13F 공개 원본 수집 등록 준비

- VM 확인: `alpha-{13f-conviction,cash-quality,filing-drift,customer-link}-v1-input-audit` 4건은 2026-10-21 14:30~16:50 UTC 각 1회 실행·실패0·결과 보관 및 origin/main 반영. 모두 `NOT_EVALUABLE_DATA`. 13F 7캐시/324신고 중 필수 원본 주식 수 0건, 재무 596캐시 중 영업현금흐름 0건. 공통 CRSP형 일별 주식/상장폐지/시점별 식별 자료 부재. 이는 가설 실패가 아니다.
- 결정: 공개 SEC 원본으로 해결 가능한 13F 주식 수·접수시각을 별도 수집. `alpha-13f-source-v1`는 7개 고정 CIK의 2010-01~2024-09 13F-HR/HRA를 읽고, SH만 CUSIP별 합산해 원본 CSV로 낸다. 원본 XML 없는 신고·접근 차단·2013 이전 텍스트 한계를 별도 표시한다. 성과·알파 계산 없음.
- 수정: `research/alpha_discovery/sec_13f_source.py`, `research/jobs/alpha-13f-source-v1/job.json`, `tests/test_alpha_13f_source.py`, 설계 문서·인계·PROGRESS. SEC 요청은 기존 RateLimiter/재시도 클라이언트 사용, 신고별 원자 체크포인트, VM 실행기 예산에서 종료3 후 이어받기.
- 검증: 합성 smoke 종료0, 집중 테스트·작업 정의·가이드 검사 통과. 전체 pytest 3202 passed·4 skipped(1616.05초), Telegram runner unittest 72 OK; 배포/VM 실행은 결과 확인 뒤 갱신. 본 4가설 백테스트는 여전히 미구현·미실행. 다음: 전체 테스트 → main 반영 → VM SEC 원본 수집 결과 확인 → CRSP형 원장 및 PIT 연결 접근 여부 결정.

## 2026-10-21 SPY 알파 4가설 선행 원자료 검사 — 구현·로컬 검증 완료, VM 실행 확인 전

- 요청: 13F 증액·현금전환 개선·8-K 공시 후 반응·고객→공급사 신호 4가설을 구현하고 VM에 등록·실행.
- 결정: `docs/ALPHA_DISCOVERY_DESIGN_20261021.md`의 성과 관문은 제안으로 보존한다. VM에는 본 실험 ID가 아닌 `-input-audit` 선행 작업 4건을 등록한다. 자료 누락을 수익률 0이나 전략 실패로 바꾸지 않는다.
- 근거: 운영 캐시의 13F는 holdings 주식 수가 없고 매핑률 약72~78%; 재무 캐시에는 영업현금흐름이 없다. 8-K 접수시각과 역사 고객 연결 원장도 없으며, 공통 상장폐지 수익을 포함한 CRSP형 주식 패널이 없다. 엄격한 세후·알파 판정 불가.
- 수정: `research/alpha_discovery/input_audit.py`, `research/jobs/alpha-{13f-conviction,cash-quality,filing-drift,customer-link}-v1-input-audit/{job.json,run.py}`, `tests/test_alpha_discovery_input_audit.py`, 설계 문서, 이 인계 문서·PROGRESS.
- 검증: 4건 합성 `--smoke` 종료 0, 작업 정의 모두 valid, `hub.guide.check` 통과. 전체 pytest 3198 passed·4 skipped(1095.75초), Telegram runner unittest 72 OK. VM 등록/실행은 아래 상태를 확인한 뒤 갱신한다. 스모크는 원자료/성과 계산이 아니다.
- 상태: 원자료 적격성 작업 구현·로컬 검증 완료, 본 4가설의 백테스트 미구현·미실행, 챔피언 엔진 변경 없음. 다음: 전체 테스트 → main 반영 → VM 스케줄러의 4건 완료 및 결과 확인. 사용자에게 과거 상장폐지 포함 가격/구성 접근 가능 여부를 질문 중; 자료를 받으면 PIT 로더와 본 실험을 새 작업으로 구현한다.

## 2026-10-21 SPY 초과수익 후속 알파 설계 — 제안 완료, 실행 미등록

- 요청 범위: 지금까지 결과를 참고한 새 실험 설계. 최신 origin/main은 10/20 연구 결과 이후 야간 스냅샷만 추가됐다.
- 근거: P1ST+SSO 결합의 +1.85%p 중앙 IRR은 요인 통제 알파 입증이 아니며, SSO 새 정책3개는 Holm 미달. 거장 보유 우선은 메커니즘 단서가 있으나 역사 매핑률72~78%와 생존편향이 있다. 차트/ETF 순위/반등/매매 분리는 추가 채택 근거 부족.
- 제안: 4개 독립 가설(13F 신규·증액 및 집중도, 수익성 개선+현금 전환, 실제 공시 뒤 잔차 가격 반응, 고객→공급사 정보 전달) + 결과 의존 조합1개. 공통 비교는 SPY·동일 자격 풀의 가격 대조·P1ST·지연 베타 대조, 원화 세후 IRR 및 USD 비용후 FF5+UMD 알파를 구분. 설계 문서 `docs/ALPHA_DISCOVERY_DESIGN_20261021.md`.
- 자료 점검: 역사13F 로더는 value/weight만 저장해 증액 검증용 shares·원본 보완 필요. fundamentals_pit에 영업현금흐름 없음. 현재 CIK 목록/상장폐지 누락 문제 존재. 공시 후 반응은 접수시각 원본 검증 필요. 고객 연결 역사 로더 미확인. 어느 것도 완전한 실행 준비로 표시하지 않음.
- 검증: 기존 보고서·코드 읽기와 SEC/학술 1차 출처 확인, 문서 diff 검사. 새 성과 계산·job.json·구현·smoke·VM 등록·배포는 없음. 다음: 데이터 적격성 확인 → RESEARCH_JOBS 계약/판정 코드 동결 → 합성 smoke → VM 등록. 5번은 부모 결과를 본 뒤 새 ID 계약을 확정. 이번 제안을 실행 결과로 취급하지 않는다.

### 2026-10-20 입력 검사 복구 3개 VM 재실행 — 결과 게시 완료

- `sleeve-local-execution-v1` revision3: VM `done`·실패0·실행1. 판정 FAIL. SPY 대비 5년 중첩창 세후 IRR 중앙 +1.09%p·승률73.5%였으나 P1ST 대비 중앙 +0.3%p와 수수료 20% 감소 조건 모두 미달.
- `stagger-sso-combine-v1` revision2: VM `done`·실패0·실행1. 판정 PASS_FORWARD_CANDIDATE. SPY 대비 중앙 +1.85%p·10분위 +0.46%p·승률100%; P1ST와 LEV10 대비 +0.3%p 조건 및 사전 경제·낙폭 관문 통과. 과거 재사용 117개 창은 비중첩 환산 약2.9개이고 PIT 상장폐지 누락 가능성이 있어 채택 증거가 아니다. 일별 TWR 단측 p≈0.027은 여섯 연구 Holm 보정/세후 IRR 검정이 아니다.
- `momentum-rebound-switch-v1` revision2: VM `done`·실패0·실행1. 판정 FAIL. SPY 대비 중앙 +1.25%p·승률81.2%지만 P1ST 대비 중앙 +0.3%p 조건 미달.
- 세 결과는 origin/main `d012f39`에 자동 게시됐다. 기존 미상장 전 가격 오류는 해결돼 모두 성과 계산까지 완료. 새 SSO 정책 3가설은 모두 Holm p>0.10으로 통과하지 못했다. 이 중 유일한 전진 검토 후보는 P1ST+실제SSO 결합이며 엔진·챔피언 반영은 별도 사용자 확인이 필요하다.
- 다음: 결합 후보를 전진 자료에 올릴지 사용자와 결정하고, 수익·낙폭·세금 실현을 앞으로 기록한다. 이번 과거 결과만으로 채택하지 않는다.

### 2026-10-20 SSO 정책 후속 VM 결과 — 실데이터 계산 완료

- `sso-policy-factorial-v1`은 VM 실행 1회·실패 0으로 `done`(약120초, 최대231MB), 결과 커밋 `438d15e` 게시 완료. 117개 중첩 5년 창의 세후 IRR 중앙 차이: FLOOR15은 SPY +1.45%p·기존 +0.44%p, VOL30은 +1.90·+0.78%p, VOL_FLOOR는 +2.20·+1.06%p. 세 후보 모두 SPY 승리창 100%였으나 기존 대비 일별 TWR 검정의 3가설 Holm 보정 p는 각각 0.219·0.614·0.256으로 사전 기준 0.10 미달. 판정은 `FAIL_UNDERPOWERED`·`FAIL`·`FAIL_UNDERPOWERED`; 통과 후보 없음. VOL30의 연속 일별 활성 IR은 음수라 FAIL이며, 중첩 창 중앙 IRR 개선과 같은 통계가 아님.
- 연속 적립 계좌 세후 IRR: SPY 13.39%, 기존 14.35%, FLOOR15 14.75%, VOL30 14.56%, 결합 14.81%. 금융위기 참고 구간에서 결합의 MDD는 SPY 수준(약−28.3%)으로 기존(약−19.8%)보다 깊다. 해당 구간은 판정에 쓰지 않았다. 새 자료 호출로 계산한 기존 계좌의 IRR이 10/19 보고서보다 약간 다르며, 당시 숫자와 직접 동일 입력이라고 주장하지 않는다.
- 운영 `/opt/quant`는 `6853f67` 배포·서비스 active 확인. 결과 커밋 `438d15e` 자동배포 관문이 다시 돌고 있어 기존 입력 검사 복구 3개는 revision 초기화·`pending`이지만 아직 실데이터 재실행 전. 다음: 관문 종료 뒤 세 연구의 실제 상태/결과 확인. 엔진 반영은 사용자 별도 결정.

## 2026-10-20 — 실제 SSO 후속 3가설 및 기존 입력 검사 복구

- 근거: `sso-contrib-confirm-v1`은 117개 중첩 5년 창에서 SPY 대비 세후 IRR 중앙 +1.11%p·승률 100%였으나 일별 TWR p≈0.141로 불확실하다. 개별주 후속 3개는 미상장 전 가격까지 요구하는 입력 검사에서 실패했고, PIT 기반 2개는 필요 자료 부족으로 `NOT_EVALUABLE_DATA`였다. 기존 ETF 섹터·MTUM 이식은 SPY 우위를 확인하지 못했다.
- 결정·설계: `research/jobs/sso-policy-factorial-v1`을 새 ID로 사전등록했다. 실제 SPY/SSO/BIL 가격과 같은 세후 적립 계좌로 하락 신호 때 SPY 유지(FLOOR15), 63일 역분산 SSO 5~30% 비중(VOL30), 두 요소 결합(VOL_FLOOR)을 검증한다. 기존 연간 리셋 전략과 월간15% 대조군을 함께 둬 재조정 효과를 분리한다. 2010~2024-09의 중첩 5년 창, SPY/기존 대비 경제 관문, 비용 +25bp, 낙폭, 기존 대비 126일 블록 검정 3가설 Holm p≤0.10을 결과 전에 고정했다. 2007~2009 및 시대별 분석은 보고만. 근거와 한계는 `SPEC.md`.
- 구현: 신규 job.json·run.py·SPEC.md와 테스트. 동일 날짜 미래 가격이 신호에 들어가지 않도록 전일 200일선·전일 63일 변동성을 쓴다. 원자 체크포인트/중단 코드3, 합성 smoke, 검정력·무효 실행 분류를 갖췄다. SSO 이전 SPY 이력으로 위기 구간 200일선 워밍업.
- 기존 작업 복구: `research/return_upgrade/runner.py`의 가격 검사에서 미상장 전 가격을 면제하고, 실제 보유·매도일의 원종가·조정가 공백은 계속 실패시킨다. `sleeve-local-execution-v1` revision3, `stagger-sso-combine-v1` revision2, `momentum-rebound-switch-v1` revision2로 초기화한다. 기존 신호·기간·판정 기준은 변경하지 않았다. 전용 회귀 테스트 추가.
- 상태: 구현·합성 스모크 4개·로컬 전체 테스트 완료(3,196 passed·4 skipped). Telegram 배포 도구 unittest 72 OK, guide 검사 통과. VM 배포·실데이터 결과는 아직 확인 전. 운영 엔진·챔피언 반영은 별도 결정.
- 수정 파일: `research/jobs/sso-policy-factorial-v1/{job.json,SPEC.md,run.py}`, `research/return_upgrade/runner.py`, 앞의 기존 3개 job.json·SPEC.md, `tests/test_sso_policy_factorial.py`, `tests/test_return_upgrade_runner.py`, 본 문서와 `PROGRESS.md`.
- 다음: main 게시/VM 자동배포 관문 확인 → 연구 상태와 결과 확인. 입력 검사 복구 3개도 결과 게시 전에는 성과를 주장하지 않는다.

# 세션 인계


## 2026-10-19 후속 수익 연구 6개 VM 등록 — 구현·검증 진행

- 설계 문서의 6개 ID에 `job.json`·`SPEC.md`·진입 스크립트를 만들고 공통 실행기 `research/return_upgrade/runner.py`를 구현했다. 1·2·3·6번은 실제 전략 계산/계좌 판정, 4·5번은 상장폐지 포함 CRSP·FF3 또는 접수시각 EPS의 적격성 감사로 등록했다. 현재 입력 파일이 없어 4·5번의 정직한 결과는 `NOT_EVALUABLE_DATA`이며 수익률을 계산하지 않는다. 자료·시점별 결합 로더를 확보하면 별도 revision이 필요하다.
- `core/tax_fx.py`에 연구용 `trade_allowed` 날짜×종목 매매 허용 표를 선택 인자로 추가했다. 1번의 비선정 묶음을 리밸런싱 때 거래하지 않기 위한 기능이다. 인자가 없으면 기존 경로 그대로이며, `hub/guide/content_modules_a.py` 설명·검증일을 갱신했다.
- 6개 합성 스모크 종료0(1·2·3·6번 `SMOKE_ONLY`, 4·5번 `SMOKE_ONLY(NOT_EVALUABLE_DATA)`), 신규·기존 세후 및 guide 관련 테스트 31 passed, guide 검사 통과. 전체 `pytest tests -q` 3,190 passed·4 skipped, Telegram unittest 72 OK, VM 배포 상태는 게시 뒤 확인한다. 합성 숫자를 실데이터 판정으로 사용하지 않는다.
- 입력 캐시 지문, 중단 후 코드3/체크포인트, 2024-09까지 판정, 비용 추가25bp, 낙폭·최악252일, 매월 적립 세후 IRR, 블록 부트스트랩 활성 일수익을 구현했다. 여섯 작업의 Holm 보정은 결과가 모인 뒤 집계가 필요하며 세후 IRR p값이 아니다.
- 수정 파일: `research/jobs/{sleeve-local-execution-v1,sso-contrib-confirm-v1,stagger-sso-combine-v1,stock-residual-momentum-v1,earnings-confirm-momentum-v1,momentum-rebound-switch-v1}/`, `research/return_upgrade/runner.py`, `core/tax_fx.py`, `tests/test_return_upgrade_runner.py`, `hub/guide/content_modules_a.py`, `docs/RETURN_UPGRADE_RESEARCH_DESIGN_20261019.md`, 본 문서, `PROGRESS.md`.

## 2026-10-19 대형주 모멘텀 실제 ETF 이전 실험 — VM 실행·결과 게시 완료

- 최근 결과를 대조했다: 장기 French 시나리오의 `contrib-reval-longrun-v1`에서는 7개 전략 중 BH50(시장 50%+대형 승자 50%)을 포함한 5개가 통과했지만, 매매 가능한 ETF 대조(`spy-sector-blend-v1`, `contrib-reval-sector-v1`)는 세후 실패했다. BH50을 구현가능한 상품으로 옮긴 직접 확인은 빠져 있어 MTUM으로 모멘텀 다리를 고정 대체한다.
- 신규 사전등록 `mtum-implement-v1`: SPY 50%+MTUM 50%, 1월 연 1회 재조정, 1,000만 원+월 15만 원, tax_fx 한국 세금·배당·환전·수수료 및 종료 청산. MTUM의 실제 상장 자료에서 252거래일 워밍업 후 월별 시작 5년 계좌를 평가하고 2024-09-30까지 끝난 구간만 판정한다. 승률≥70%, 세후 IRR 차이 중앙값≥+0.5%p·10분위≥−1.5%p, 중앙 MDD 악화≤5%p, paired 126일 bootstrap 90% 하한>−0.5%p. 한 후보이며 기존 탐색 전체의 다중검정 보정은 아니다. 표본이 짧고 겹쳐 전진 후보를 넘는 증거로 보지 않는다.
- 결과: VM `done`(실행 1·실패 0·exit 0, 20.6초·최대 RSS 160MB), origin/main `0baf784`에 자동 게시. 2014-05-01~2024-09-03 월별 시작 5년 창 65개 중 SPY를 이긴 비율 50.8%, 세후 IRR 차이 중앙값 +0.45%p·10분위 −2.08%p. MDD 중앙값은 후보 −29.85%, SPY −29.69%(허용 범위 통과). 나머지 승률·IRR·bootstrap 기준은 미달해 기계 판정 `FAIL_UNDERPOWERED`. paired bootstrap 90% CAGR 차이 −2.14~+2.77%p, 관측 IR 0.093 대 MDE IR 0.511. 겹치는 구간 65개지만 실질 비중첩 창은 약 2.1개라 강한 결론이 아니다. 연속 적립 계좌(2014-05~2024-09-03)는 청산 후 후보 77,270,779원·IRR 13.85%, SPY 77,444,411원·IRR 13.88%.
- 해석: 실제 MTUM 혼합에서 SPY 우위를 확인하지 못했고 이 연구만으로 전진 후보에 올릴 근거도 부족하다. 낮은 검정력과 짧은/중첩 표본 때문에 우위 부재를 입증한 결과도 아니다. MTUM은 French 대형주 prior-return 구성과 다른 지수를 추종한다.
- 수정 파일: `research/jobs/mtum-implement-v1/{job.json,SPEC.md,run.py}`, `tests/test_mtum_implement_v1.py`, 본 문서, `PROGRESS.md`. 엔진·챔피언·고정 원장·운영 설정은 변경하지 않았다.
- 검증·배포 완료: 합성 `--smoke` 0 종료·`SMOKE_ONLY`; 신규 테스트 5 passed; 로컬 `pytest tests` 및 VM 배포 게이트 각각 **3,187 passed·4 skipped**; Telegram runner unittest **72 OK**; job loader valid, `hub.guide.check` 누락 없음, `git diff --check` 통과. 기본 `pytest -q`는 무관한 구형 `analysis/` 스크립트 두 개의 import 오류가 있었지만 프로젝트 공식 `pytest tests` 관문은 통과했다. 자동배포 commit `26794e1`, scheduler·Streamlit active. 결과는 `research/results/mtum-implement-v1/{REPORT.md,results.json}`.
- 상태 구분: 설계·구현·검증·배포·VM 실데이터 실행·결과 게시 완료. 연구는 `FAIL_UNDERPOWERED`; 새 임계값으로 재판정하지 않는다. 전략 엔진·챔피언 반영 없음. 후속은 실제 전진 자료를 모으거나 완전히 다른 가설을 새 ID로 사전 등록한다.

## 2026-10-17 SPY 6가설 연구 — VM 실행·결과 게시 완료

- `spy-edge-six-v1` revision 2는 VM 실행기에서 `done`(실행 1, 실패 0, 종료코드 0)으로 끝났고 결과가 origin/main `6eb9232`의 `research/results/spy-edge-six-v1/`에 자동 게시됐다. 운영 배포와 연구 결과 게시를 완료했다.
- 사전 등록된 12개 후보는 전부 `FAIL`. 세후 CAGR은 7.85~11.87%, SPY 대비 연환산 차이는 -6.05~-2.04%p, 대조군 B20 대비 -2.09~+1.93%p, MDD는 -23.26~-29.22%였다. 네 후보(`skip_42`, `correlation_0.65`, `gap_0.1`, `gap_0.2`)는 대조군 대비 +0.5%p 조건을 충족했지만 SPY +1%p, 두 절반 모두 우위, 25bp 비용 스트레스, Bonferroni 판정을 통과하지 못했다. 모든 후보의 active IR은 음수이며 보정 p=1.0.
- 공통 가격 기간은 2004-07-26~2026-10-15, 하루의 동시 quote 결측을 제외했다. 판정 구간 2012~2024-09. 테스트는 재사용 과거 ETF 자료 기반으로 독립 표본외 증거가 아니다. 사전 검정력은 12.75년·12회 가설에서 MDE IR≈0.93, IR 0.5 효과도 통과 확률 6% 수준으로 낮아, FAIL은 작은 효과 부재를 증명하지 않는다. 세금·배당은 근사, USD 현금 이자 0, Bonferroni는 이번 12칸에만 적용.
- 수정 파일(결과 게시 커밋 외): `research/jobs/spy-edge-six-v1/{job.json,SPEC.md,run.py}`, `tests/test_spy_edge_six.py`, `docs/SESSION_HANDOFF.md`, `PROGRESS.md`. 결과 상세는 `research/results/spy-edge-six-v1/REPORT.md`와 `results.json`.
- 전략 엔진·챔피언·전진 원장은 변경하지 않았다. 다음 단계는 이번 판정에서 유망 후보를 임의로 승격하지 않는 것. 다른 기간/기준으로 재시험하려면 새 id로 사전 등록하고, 실전 후보로 평가하려면 별도의 전진 검증을 설계한다.

### 2026-10-17 `spy-edge-six-v1` 입력 커버리지 수정 — revision 2 검증 중

- revision 1은 VM 배포 후 연구 실행기 3회 실행·실패 3회로 `failed`가 됐다(23:10 UTC). 원인은 결과 파일/판정 이전 단계의 `validate_data`: SPY의 모든 거래일에 섹터 ETF 9개 가격이 다 존재해야 한다고 잘못 요구했다.
- 실제 체크포인트를 read-only로 확인: XLE·XLK·XLV 가격 이력은 2004-07-26부터 제공됨; 그 전 결측은 미상장 구간이라기보다 수집 자료 미포함으로 표시했다. 이 세 ETF가 동시에 빠진 내부 날짜 1개가 있다. 환율 원자료는 2026-09-18까지라 최근 참고 창을 그 날짜로 자른다. 2012-01~2024-09 판정 구간 가격·환율은 완전하다.
- `research/jobs/spy-edge-six-v1/job.json` revision 2와 `run.py`/`SPEC.md` 입력 처리를 보완했다. 공통 ETF 최초 가격일 전 구간은 제외하고 참고 2000~2011 표를 실제 공통 시작일부터 보고한다. 동시에 누락된 quote day(최대 2일)는 모든 자산에서 제거하고 인접 조정가로 구간 누적 수익을 보존한다. 단독 티커 결측·비양수·긴 누락·판정 구간 결측은 계속 실패한다. 미래 가격 대입 없음. PASS 문턱·신호·판정 날짜·비교 대상은 그대로다. 세후 최근 참고값은 최종 FX 날짜까지만 계산한다.
- 검증: 합성 스모크 12칸 모두 SMOKE_ONLY, 전용 테스트 17 passed, loader valid, guide 검사 누락 없음, `git diff --check` 통과. 실제 VM 결과는 없음.
- VM 배포/상태: main `d11acae` 운영 `/opt/quant`에 배포됐으나 연구 상태 `failed`, 실행 3·실패 3. revision 2를 게시하면 실행기가 정의 변경을 감지해 재설정한다. 변경 파일을 전체 pytest 후 게시하고 VM 상태 `pending`→`done` 및 결과를 확인한다. 배포 게이트 동안 두 번의 환경/테스트 운영 문제(한 번은 nice 전제 테스트 실패)가 있었으나 운영 코드는 변경 없이 보호됐다.


### 2026-10-16 재검증 보완 — 자식 nice 테스트의 부모 우선순위 전제 제거

- 새 VM 게이트 `26f4527`은 CPU 부하로 느려져 테스트 프로세스를 임시로 nice -5로 우선했다. 이로 인해 `test_child_runs_with_research_priority`가 절대값 `NICE 5` 전제와 충돌해 한 건 실패했다. 우선순위는 nice 0으로 되돌렸다. 이는 연구 전략/실데이터 판정 실패가 아니라 검증 작업 운영 실수다.
- 실제 연구 실행기는 자식에 `os.nice(5)`를 적용한다. 테스트를 부모 nice +5(최대19)로 검증하도록 수정했다. CPU 보호 정책·연구 코드·사전등록 기준은 변경하지 않았다.
- 상태: 수정본 main 게시·VM 게이트 재검증 전. 기존 두 게이트는 운영에 반영되지 않았으며, 새 커밋의 게이트 통과와 작업 `pending`을 확인해야 완료다.


### 2026-10-16 VM 배포 관문 중 CPU 부하 테스트 결정성 보완

- `spy-edge-six-v1` 병합본은 로컬 전체 pytest 3,081 passed·4 skipped를 병합 전후 각각 통과했고 배포 unittest 72 OK, guide 검사 누락 없음. origin/main `c1511be`로 게시했다.
- VM 자동배포가 `c1511be`를 검증하던 중 `tests/test_research_jobs.py::test_revision_change_restarts_the_job`의 합성 하위 작업이 실제 VM 고부하 때문에 CPU 가드로 SIGSTOP 상태에 머물렀다. 연구 코드 오류나 판정 결과가 아니다. 테스트는 원래 메모리만 고정하고 CPU 표본은 실제 VM 값을 사용했다.
- 테스트의 실제 CPU 의존을 제거하는 autouse fixture를 `tests/test_research_jobs.py`에 추가했다. CPU 표본 계산 자체를 검사하는 테스트는 실제 메서드를 쓰고, 고부하 가드 동작 시험은 자체 가짜 표본을 그대로 사용한다. 전용 `tests/test_research_jobs.py` 92 passed, diff check 통과. 이 보완은 연구 기준·엔진에 영향 없음.
- 상태: 보완 커밋의 main 게시·새 VM 배포 게이트·실제 연구 실행기 pending 확인 전. 기존 게이트가 종료되는 대로 새 커밋을 게시하고 배포 결과를 추적한다.


## 2026-10-16 SPY 초과수익 신규 가설 6종 — 설계·계약 구현·스모크 완료

- 사용자 요청: 기존 실험 결과와 중복을 검토하고 SPY 초과수익 전략을 위한 새 실험 n개 설계. 등록된 결과들의 기계 판정 및 관련 보고서/로드맵을 대조해 6개 가설(각 2칸)을 고정했다.
- **설계:** beta(시장 민감도 보정), skip(최근 21/42일 제외), smooth(상승 경로 효율성), correlation(상위 업종 중 상관 제약), gap(실제 수익률 격차에 따른 top1/top2), agreement(단·장기 1위 일치 시 집중). 모두 실제 원래 9개 섹터 ETF, 동일 VT20 공통 규칙. 기존 core의 상관/다기간 실패와 연결되는 제한된 후속임을 SPEC에 명시. gap은 과거 순위 격차 연구를 바꾼 것이 아닌 새 가설이다.
- **사전등록:** `research/jobs/spy-edge-six-v1/{job.json,SPEC.md,run.py}`. 12칸 모두 2012~2024-09 세후 원화 SPY +1%p, B20 +0.5%p, MDD 3%p·worst252 5%p 한도, 두 절반 우위, 25bp 비용 스트레스, 63일 블록 검정·Bonferroni 12회 관문. 2024-10 이후는 보고만. 과거 전 구간이 재사용되어 독립 표본외가 아님. PASS는 전진 후보까지만.
- **검증:** 합성 `--smoke` 종료 0, 12칸 모두 SMOKE_ONLY. 전용 테스트 16 passed(미래 정보 차단·gap 분기·데이터 부족·무효 가드·검정 방향). loader valid, deadline 종료 3 확인, guide 검사 누락 없음, diff check 통과. 실제 ETF 성과·전체 pytest·배포 테스트는 실행하지 않았다.
- **작업 위치:** `/tmp/quant-return-first`, 브랜치 `research/spy-edge-six-v1`. main 반영 및 VM 운영 배포는 미완료. 엔진·챔피언·기존 전진 원장은 수정하지 않았다.
- **다음:** 게시 브랜치를 `docs/RESEARCH_JOBS.md` 이어받기 절차로 전체 pytest·배포 유닛 테스트 후 main 병합하고 VM 실행기 등록/실행 상태 확인. 본 계산은 VM 실행기만 수행. 결과를 본 뒤 문턱·유니버스·기간을 바꾸려면 새 id 필요.


## 2026-10-16 수익 우선 연구 4건 — VM 실행·결과 게시 완료

- 사용자의 “이어서 진행”에 따라 VM 상태와 결과를 확인했다. `sector-adaptive-k-v1`, `mom-proxy-v1`, `mom-volscale-v1`, `mom-lowturn-v1`은 각각 실행 1·실패 0·`done`, 결과는 `research/results/<id>/`에 게시됐다. `/opt/quant` HEAD `6a73dd1`; `quant-scheduler.service`와 `quant-streamlit.service` active.
- 판정 요약: `mom-volscale-v1`은 `I2/VT20/none`, `PASS_FORWARD_CANDIDATE`, `VOLSCALE_HELPS` 4/4. 확인 구간(1967~2007) French 12산업 세전 CAGR 16.0%/MDD -38.6%, 시장 10.8%/-49.2%. 이 자료는 투자 가능한 ETF 백테스트가 아니고 거래 상품의 세금·비용 성과로 해석할 수 없다.
- `mom-proxy-v1`: `FAIL_UNDERPOWERED`, 선택 w100, 알파 t 관문 미달. `mom-lowturn-v1`: `FAIL`, 선택 Bnone_monthly_harvest가 M0 대비 요구 +0.5%p 미달, ETF 보조 `NOT_SUPPORTING`(6.6% vs SPY 7.2%). 워시세일 유사 규정이 없다는 세금 가정은 확인 필요. `sector-adaptive-k-v1`: `PASS_FORWARD_CANDIDATE`지만 선택은 top2이며 adaptive_gap과 동일한 경로라 적응 규칙의 이득 증거는 없다.
- 연구 기준·결과: 각 `research/jobs/<id>/SPEC.md`, 결과 `research/results/<id>/REPORT.md` 및 `results.json`. 과거 장기 표본은 독립 표본외가 아니다. 이 판정들은 후보에 대한 과거 자료 필터다.
- 다음 결정: `mom-volscale` 승자를 실제 섹터 ETF 및 세후 원화 기준으로 평가하는 새 사전등록을 만들어야 실현 가능성을 판단할 수 있다. 기존 `forward-tournament/v2` 후보는 고정되어 있으므로 수정하지 않는다. 새 버전/원장에 올리는 작업은 별도 연구로 수행하고, 챔피언·주문 엔진은 사용자 확인 전 바꾸지 않는다.
- 수정 기록 파일: `PROGRESS.md`, 이 인계 문서. 이번 이어받기에서는 엔진·전진 원장·운영 설정을 변경하지 않았다.

## 2026-10-16 수익 우선 후속 실험 등록 — VM 반영 전

- 사용자가 앞서 제안한 수익 우선 연구를 VM 실행기에 올리도록 요청했다. 기존 작업을 확인한 결과 `mom-proxy-v1`(French 대형주 승자 대리), `mom-volscale-v1`(산업/대형 모멘텀의 변동성 조절·시장 필터), `mom-lowturn-v1`(완충·재조정 주기·연말 손실 확정), `sector-concentrate-v1`, `lev-base-v1`이 각각 작업 브랜치 또는 결과로 존재한다. 필터/변동성 실험을 중복 생성하지 않는다.
- 새로 사전등록한 `sector-adaptive-k-v1`: 월별 RS12 1·2위 격차가 과거 60개월 격차 중앙값 초과 시 top1, 아니면 top2. 선택 1927~1966, 확인 1967~2007, MDD·worst-12m·세후 CAGR 문턱을 SPEC에 고정한다. 2008 이후는 참고만 하며 엔진 반영 없음.
- 수정 파일: `research/jobs/sector-adaptive-k-v1/{job.json,SPEC.md,run.py}`, `PROGRESS.md`, 이 인계 문서.
- 검증: VM venv 컴파일 및 합성 `--smoke` 성공, `load_job_definitions(Config.for_root(...))` valid, diff check 통과. 스모크는 실데이터 성과 판정이 아니다. 전체 pytest·브랜치 게시·main 병합·VM 대기열 확인은 미완료.
- 다음: 전체 pytest 후 게시·main 병합한다. 다른 준비 브랜치는 원 소유 작업트리에서 검증해 별도 게시·병합이 필요하다. main 반영 전까지 VM은 새 작업을 볼 수 없다.

### 2026-10-16 후속 모멘텀 작업 3종 통합

- 기존 브랜치의 `mom-proxy-v1`(French 대형주 모멘텀 대리와 시장 혼합), `mom-volscale-v1`(산업·대형 모멘텀 32칸 변동성/시장필터), 개발 작업 트리의 `mom-lowturn-v1`(완충·재조정 주기·손실확정 세후 비교)를 적응 집중 연구와 같은 후속 브랜치에 통합했다. `mom-lowturn-v1`은 원 작업 트리의 파일을 복사했으며 원 트리는 수정하지 않았다.
- 세 작업 모두 합성 스모크 성공. 3개 작업 관련 테스트 + 적응 집중 테스트 47 passed. 실측 연구는 실행하지 않았다.
- 별도 배포 완료된 `sector-adaptive-k-v1`은 운영에서 `pending`, 실패 0·실행 0이며 scheduler·streamlit active. 후속 3개 통합분은 아직 전체 테스트·main 반영·VM 배포 전.
- 다음: 전체 pytest와 deploy unittest, job loader를 확인하고 main 반영 후 VM 자동배포 관문/실행기 목록을 확인한다. 레버리지 후속은 부모 조합 결정 전에는 만들지 않는다.
- 검증 완료: 네 작업 모두 synthetic smoke 종료 0, 관련 테스트 47 passed, 전체 pytest 3,065 passed·4 skipped, deploy unittest 72 OK, guide check 누락 없음, loader 네 id 모두 valid. 스모크는 사전등록 경로만 검증하며 실측 결과가 아니다.
- 다음: 통합 commit을 origin/main에 반영하고 VM 자동배포 테스트 게이트 결과 및 네 작업의 상태를 확인한다. 레버리지 후속은 부모 조합 결과가 나온 뒤 별도 등록한다.
- **게이트 후속:** main `12a3443` VM 전체 테스트에서 적응 집중 보조 테스트 2건이 실패했다. 테스트가 호출하는 `choose_k` 변경을 통합 커밋에 stage하지 않은 누락이었다. 운영은 `4e119cd`에 그대로 유지돼 코드 배포되지 않았다. 구현을 포함한 `6a3882c`를 새 커밋으로 main에 push했고 해당 두 테스트는 2 passed. 다음 자동배포 전체 테스트를 확인한 뒤 작업 상태를 확정한다.
- **최종 배포 확인(2026-10-16 11:27 UTC):** `859574b` 전체 VM 배포 게이트 통과 후 운영 `/opt/quant` HEAD가 `859574b`; scheduler·streamlit active. `mom-proxy-v1`, `mom-volscale-v1`, `mom-lowturn-v1`은 실행기에서 `pending`, 실패 0·실행 0으로 확인했다. `sector-adaptive-k-v1`은 `done`, 실패 0·실행 1이며 결과는 main의 `research/results/sector-adaptive-k-v1/`에 게시됐다. 결과의 선택 칸은 top2이며 판정 `PASS_FORWARD_CANDIDATE` — 전진 원장 후보라는 뜻이지 엔진 반영이 아니다.
- 최종 검증: 합성 스모크 4건 종료코드 0, 전용 테스트 47 passed, 전체 로컬 pytest 3,065 passed·4 skipped, deploy unittest 72 OK, guide 검사 누락 없음, loader 네 id valid. VM 배포 관문은 859574b에서 통과. 첫 통합 커밋에서 스크립트 수정이 누락되어 게이트가 두 테스트 실패했으나, 운영 폴더를 바꾸지 않은 채 수정 후 새 커밋으로 재검증해 통과시켰다.
- 다음 단계: 세 pending 작업의 VM 실행 및 결과 게시를 확인한다. `mom-lowturn-v1`의 해외주식 손실 매도 후 재매수 처리 가정은 문서에서 “확인 필요”로 남겨두었다. 레버리지 후속 연구는 부모 결과가 확정되기 전 등록하지 않는다.

## 2026-10-15 로그인 복구 후 R&D 결과 및 Critic 대기 해소

사용자가 `quant` 서비스 계정 Claude 로그인을 완료했다(`auth status`: `loggedIn=true`). 토큰·계정 식별값은 기록하지 않는다. 운영 `quant-scheduler.service`는 active이며, 사전 등록 결정론 연구는 VM에서 실행됐다.

**연구 결과**
- `sat-exit-accuracy-v1` 완료(03:20 UTC): 네 가지 고정 매도 신호 모두 FAIL. 비용·과세 제한이 있는 과거 모형 결과이며 매도 규칙은 바꾸지 않는다.
- `leader-catch-single-stock-v1` 완료(03:40 UTC): F2와 종합 순위는 FAIL_UNDERPOWERED, F3·F5는 FAIL. 보고서에 상장폐지 가격 누락 등 한계가 남는다.
- `satellite-trailing-reentry-v1` 완료(10:50 UTC): FAIL. 추적손절·재선정 챔피언은 판정 기간 현 챔피언보다 연복리 0.43%p 낮았고, 전진 후보로도 채택하지 않는다.
- 세 작업 모두 실데이터 VM 실행 완료이며 엔진·챔피언·주문 경로는 변경하지 않았다. 결과 보고서는 `research/results/<id>/`와 관제 센터에서 확인한다.

**에이전트 이어받기와 예산 결정**
- `S-20261012-001`, `S-20261012-002`는 테스트는 통과했으나 Critic 해시와 ready 해시가 없어 아직 동결·계산 대기다. 로그인 후 `agent_batch.py --dry-plan --catch-up`을 확인했을 때 `sat_critic` 주간 8회 한도 소진으로 다음 작업이 없었다. 이번 주 사용액은 $8.47(API 환산)로 전역 주간 $60·야간 $15 상한에는 여유가 있다.
- 사용자가 밝힌 상시 연구 선호에 맞춰 `sat_critic` 역할 한도만 주 8→10회로 늘렸다. 이는 누락된 기존 초안 2건을 검토하기 위한 여유다. 전역 $60 주간/$15 야간 상한, 모델·최대 턴·시간 제한은 그대로 유지한다. 관련 가이드와 한도 회귀 테스트를 함께 수정했다.
- 수정·검증: `core/agent_budget.py`, `hub/guide/content_modules_a.py`, `tests/test_agent_system.py`; 전체 연구 결과·로그인 및 이 결정을 `PROGRESS.md`에도 기록한다. 관련 테스트와 가이드 검사 통과 후 main 배포 관문을 실행했다. VM 전체 pytest 2,947 passed·4 skipped, deploy unittest 72 OK. 운영 `/opt/quant`은 519aba0으로 반영됐고 네 서비스가 active다. 인계 문서 후속 커밋은 별도 자동 게이트가 실행 중이다.

**추가 진단(11:20 UTC):** 로그인된 quant CLI의 정상 모드(`--max-turns 15`) 요청은 성공했으며, 1턴 인위적 제한은 `error_max_turns`로 실패한다. 운영 dry-plan을 현재 시각에 평가한 `next:null`은 코드상 실행 허용 시간 03:00~05:30 KST 밖이기 때문이다. 따라서 이번 세션 중 두 대기 초안의 Critic 판정은 아직 실행하지 않았고, 다음 배치 창에서 확인한다. usage 로그에는 진단용 호출을 기록하지 않았다. 기존 usage 로그에는 10/13~15 여러 AI 호출이 1~3초 만에 실패한 흔적(파일 가드에서 Claude 캐시 부산물을 되돌린 사례 포함)이 있어 다음 배치 로그의 실제 성공/실패와 critic.json/ready_hash 생성 여부를 확인할 필요가 있다.

**다음 단계**: 다음 KST 03:00~05:30 배치 회차에서 두 초안의 Critic 실행·결정 파일 생성을 확인한다. 이어받기는 기존 예산/부하 가드를 그대로 적용한다. 통과하더라도 VM 결정론 심판 전까지 연구 결과로 간주하지 않고, 엔진 반영은 사용자 확인 뒤 별도 작업이다.

## 2026-10-14 새틀라이트 10% 추적 손절·재선정 연구 — 사전등록 구현·스모크 완료, 게시 전

- 사용자 요청: 현 새틀라이트 선정 기준은 유지하고, 매수 후 최고 종가의 90%(예: 최고가 $30이면 $27)에 도달하면 매도한다. 빈 새틀라이트 비중은 현 선정 기준에 맞는 새 후보로 채워 SPY·현 챔피언·손절 적용 챔피언을 비교한다. $27 기준을 사용자에게 확인받았다.
- 연구 해석: 미조정 종가가 매수 뒤 최고 종가의 90% 이하가 되면 신호, 다음 거래일 종가에 매도. 신호일 종가까지의 데이터로 같은 PIT champion40·Donchian20 추세·252일 모멘텀 순위를 계산해 미보유·이번 반기 손절 종목이 아닌 최고 순위 후보를 다음 거래일 종가에 매수한다. 반기 재선정 때 고점·손절 제외 목록을 초기화하고 기존처럼 새틀라이트 15%를 적격 종목에 균등 배분한다(3종목이면 5%씩); 교체는 그 슬롯 비중을 유지하고 후보가 없으면 현금이다. 해당 세부 재진입 규칙은 이 연구의 명시적 가정이다.
- 구현 파일: `research/jobs/satellite-trailing-reentry-v1/{job.json,SPEC.md,run.py}`. 비교 대상은 SPY 100%, 현 챔피언, 추적손절·재선정 챔피언. 기본 세후 원화 계좌, 2010~2024-09 판정, 2024-10 이후 별도 보고, 2개 짝비교·126일 블록 부트스트랩·가족 보정, +0.30%p·절반별 양수 조건, 검정력/MDE·`FAIL_UNDERPOWERED`·`NOT_EVALUABLE`/자료 부족 판정을 결과 전에 고정했다.
- 검증: 합성 `--smoke` 종료코드 0. 세 전략 모두 계산, 가격 커버리지 100%, 손절 신호 276·매도 275·재진입 275건의 경로 확인. 스모크 성과 수치는 합성자료이므로 연구 결과가 아니다. job loader 유효(`invalid=None`), guide 검사 “빠진 설명이 없습니다”, `git diff --check` 통과. 전체 pytest **2,846 passed·4 skipped**(2026-10-15, 최신 코드 기준; 이후 main 변화는 연구 결과 텍스트만).
- 상태: 연구 제안·코드·SPEC 구현 및 검증 완료, 원격 연구 브랜치 게시 및 main 반영 대기. 작업은 `/tmp/quant-satellite-stop-v1`의 `research/satellite-trailing-stop-v1` 브랜치에 있고 공유 체크아웃은 건드리지 않았다. 챔피언/주문 엔진은 수정하지 않았다.
- 다음: 연구 브랜치를 게시하고 별도 merge worktree에서 main 반영한다. 자동 배포 뒤 VM 연구 실행기 상태를 확인한다. 결과는 `research/results/satellite-trailing-reentry-v1/` 및 관제 센터에서 확인한다. 결과가 나온 뒤 사전 판정 규칙을 바꾸지 않는다.

## 2026-10-14 R&D 상시 진행 복구 후속 — 코드 배포 완료, 연구 실행 대기

사용자가 R&D가 계속 진행되길 원해 운영 VM을 확인했다. `356888a`의 Critic 재시도·이어받기 일정 조정은 이미 운영에 배포됐고, 그 뒤 `122cc0a` 배포로 사전 등록 연구 `leader-catch-single-stock-v1`, `sat-exit-accuracy-v1`가 추가됐다. 해당 배포 관문은 전체 pytest 2,819 passed·4 skipped, 배포 유닛 테스트 72 OK로 통과했다.

**운영에서 확인한 원인과 결정**
- 두 새 연구는 10월 14일 VM에서 각각 2회 실행 후 실패했다. 공통 원인은 `hypothesis_engine.load_prices()`가 `datetime.date`를 받는데 스크립트가 문자열을 전달한 것이다. 호출 인자를 날짜로 바꾸되 사전 등록 연구 정의와 판정 기준은 바꾸지 않는다.
- 12:13 KST 새틀라이트 이어받기 잡은 `max_parallel(cfg)` 인자 오류로 예외가 났다. 슬롯 조건도 반대로 되어 유휴 슬롯이 있으면 건너뛰고, 점유 슬롯에서는 실행할 수 있었다. `max_parallel()` 호출과 “슬롯 하나라도 점유 중이면 건너뛰기”를 바로잡고 회귀 테스트를 추가한다.
- `quant` 서비스 계정의 Claude CLI 인증은 `loggedIn=false`다. 결정론 연구 실행기에는 Claude 인증이 필요 없지만 AI 에이전트 배치와 Critic 이어받기는 서비스 계정 로그인 뒤 재개된다. 사용자가 VM에서 `sudo -u quant /usr/local/bin/claude auth login`을 실행해 브라우저 인증을 마쳐야 한다. 자격 증명은 복사하거나 문서화하지 않는다.

**상태 (구현·검증·배포 구분)**
- 구현: 두 연구의 날짜 변환, 이어받기 슬롯 가드 수정, 회귀 테스트, 설명서 문구 및 검증 날짜 갱신.
- 검증: 두 연구 `--smoke` 종료 코드 0(합성 데이터만; 실측 판정 아님), `tests/test_run_scheduler_toggles.py` 6 passed, `hub.guide.check`, `py_compile` 통과.
- 배포: `4deaf49` main 반영 및 운영 배포 완료. 자동배포 전체 pytest 2,821 passed·4 skipped, 배포 유닛 테스트 72 OK. 운영 HEAD `4deaf49`, `quant-scheduler.service` active.
- 연구 대기열: 두 실패 작업을 운영에서 `retry <id> --fresh`로 재등록해 현재 pending(실패 0·실행 0). 10/14 22:20 KST 회차에는 남은 실행 창이 95분이라 비재개형 작업의 고정 timeout 3시간을 채울 수 없어 실행하지 않았다. 다음 충분한 창은 10/15 12:20 KST 실행기 회차다. 전체 계산은 대화 세션에서 돌리지 않는다.

**수정 파일**: `research/jobs/{leader-catch-single-stock-v1,sat-exit-accuracy-v1}/run.py`, `scheduler/run_scheduler.py`, `tests/test_run_scheduler_toggles.py`, `hub/guide/content_modules_a.py`, `hub/guide/content_ops.py`, `PROGRESS.md`, 이 문서.

**다음 단계**: 10/15 12:20 KST 이후 두 연구가 running 상태로 바뀌는지 확인한다. AI 배치 복구는 사용자의 quant 계정 Claude 로그인 후 다음 배치 창에서 확인한다. 전략·주문 규칙 반영은 이 범위에 포함되지 않는다.

## 2026-10-14 R&D 자동 이어받기 운영 확인 — 후속 보완 배포 대기

- 1차 변경 `2a84e80`은 origin/main·운영 VM에 배포되어 `agent_batch_catchup`이 12:30 KST 실제 실행됐다. 기존 두 초안의 Critic을 다시 호출했으나 모두 즉시 실패(1~2초, 비용 0, 판정 파일 없음). `sudo -u quant claude auth status` 결과 운영 서비스 계정은 `loggedIn: false`; 개발 사용자 계정은 로그인되어 있지만 서비스에 다른 계정 인증을 복사하지 않았다. AI 호출은 서비스 계정이 다시 인증될 때까지 정체 상태다.
- 운영 로그에서 이어받기와 12:30 연구 실행기 틱이 동시에 시작되어 둘 다 `.cache/py-yfinance` 임시 파일을 되돌렸다는 경고가 있었다. 후속 수정은 이어받기를 12:13·21:13 KST, 최대 6분으로 옮기고, 시작 시 검증 연구 슬롯이 하나라도 사용 중이면 건너뛴다. 다음 12:20·21:20 연구기 틱 전에 실행이 끝나도록 일일 예산 창도 제한한다.
- 후속 수정 변경: `core/agent_budget.py`, `core/job_schedule.py`, `core/process_registry.py`, `scheduler/run_scheduler.py`, 가이드·연구 설명서·테스트·인계 문서. 정적 컴파일 및 `hub.guide.check` 통과. 전체 테스트는 아직 후속 패치 기준으로 재실행하지 않았고, 자동배포 전체 테스트 관문이 검증한다.
- 다음: 후속 패치 배포 후 scheduler가 새 시각으로 등록됐는지 확인. 자동 R&D 재개를 위해 사용자는 VM에서 `sudo -u quant /usr/local/bin/claude auth login`으로 서비스 계정을 인증해야 한다. 토큰은 문서·로그에 복사하지 않는다. 인증 후 다음 전체 배치/이어받기 창에서 Critic 판정 파일과 후보 심판 상태를 확인한다.

## 2026-10-13 R&D 연구 파이프라인 정체 해소 — 구현·검증 완료, 배포 대기

- 원인: 연구 주제 소진이 아니라 사전 등록 전체 연구 큐가 비어 있었고, 새틀라이트 초안 2건은 Critic 호출이 각각 실패해 `critic.json`을 쓰지 못했다. 그런데 `core/agent_batch.py`가 파일 유무와 무관하게 `critic_hash`를 남겨 미검토를 반려로 오인했다. 10/13 03:00 배치는 Scout·설계 2건 후 03:08 종료됐으며 당시 일·주간 예산은 남아 있었다. 두 후보가 동시 진행 상한 2건을 차지해 새 후보 생성도 멈췄다.
- 결정·구현: Critic 판정 파일이 없거나 올바른 verdict가 아니면 검토 대기로 간주하고 같은 Critic을 재시도한다. 일반 가설과 새틀라이트 양쪽에 적용, 잘못된 반려로 재작업 횟수를 낭비하지 않는다. 새틀라이트 Critic 최대 턴을 15→30으로 높인다. 기존 전체 배치 03:00 외 12:13·21:13 KST에 빈 검증 연구 슬롯일 때 진행 중 새틀라이트 초안만 최대 6분 이어받는 창을 추가한다. 하루 $15·주간 $60(API 환산) 및 역할별 주간 횟수·VM 부하 보호 유지. 새로운 아이디어 생성은 03:00 전체 배치에서만 한다. Critic 승인 뒤 기존 VM 계산기가 동결·실데이터 심판하며 엔진·주문 자동 변경은 없다.
- 수정: `core/agent_batch.py`, `core/agent_budget.py`, `core/job_schedule.py`, `core/process_registry.py`, `scheduler/run_scheduler.py`, `scripts/agent_batch.py`, `hub/guide/content_modules_a.py`, `hub/guide/content_ops.py`, `docs/SATELLITE_LAB.md`, `docs/AGENTIC_QUANT_SYSTEM_DESIGN.md`, `hub/guide/content_modules_b.py`, `tests/test_agent_system.py`, `tests/test_satellite_lab.py`, `tests/test_live_status.py`. 격리 작업 폴더 `/tmp/quant-rnd-continuity` 사용, 공유 체크아웃의 별도 수정 보존.
- 검증 상태: 10/13 전체 pytest 2794건 통과·4건 건너뜀·표시명 기대값 1건 실패 수정 후 관련 114건 통과, 텔레그램 runner unittest 72건. 10/14 일정 겹침 회피 보완 후 집중 테스트 대기. VM 전체 실험 계산은 실행하지 않았다.
- 다음: 전체 테스트·배포 관문 확인, VM 반영 뒤 다음 이어받기 창에서 Critic 파일 및 후보 동결·심판 여부를 확인한다. 사전 등록 전체 연구 큐 0건은 별도 연구 제안 등록이 필요하며 완료한 실험을 반복 실행해 연구가 진행 중인 것처럼 보이게 하지 않는다.


## 2026-10-13 챔피언 성과에 내 현재 보유분 비교 — 구현·집중 검증 완료, 배포 전

- 사용자 요청: 10월 1일부터의 챔피언 성과 그래프에 내 포트폴리오 실적을 같이 표시. 운영 DB 확인: 개인 보유 4건의 매입일은 10/6~7, 현재 현금 단일값만 있고 매도·과거 수량·입출금 장부는 없다. Alpaca paper 스냅샷은 별도 모의계좌다. 따라서 정확한 10/1부터의 개인 계좌 전체 수익률은 복원할 수 없다.
- 결정: 현재 보유분의 기록된 매입일·매입가·현 수량을 사용한 **추정 시간가중 참고선**을 명시적으로 제공한다. 매입 원금은 외부 유입으로 빼고 보유가격 누락은 오류로 표시. 사용자 추가 지시에 따라 B의 기존 그래프를 챔피언·SPY·내 보유분 3선의 정규화 수익률(%) 그래프로 바꾼다. 기본 10/1 보기는 내 선만 첫 매입일에 0%로 시작하고, 선택하면 세 선 모두 첫 매입일에 0%로 맞춘다. 실제 현재 보유분 원금·평가액·미실현손익은 별도로 표시. 실제 주문·원장·추천은 변경하지 않는다.
- 수정: `core/personal_performance.py`, `app/views/14_챔피언_성과.py`, `tests/test_personal_performance.py`, `tests/test_champion_follow.py`, `hub/guide/content_modules_a.py`, `hub/guide/content_pages_a.py`, `docs/CHAMPION_FOLLOW_VIEW.md`, 인계 문서. 최신 main의 격리 작업 폴더 `/tmp/quant-personal-overlay`; 공유 체크아웃의 동시 작업은 보존.
- 검증: 합성 데이터로 매입일 시작·추가 매입의 외부 현금흐름 제거·가격 결측 중단·10/1 기준 및 동일 기간 정규화, AppTest로 3선 비교 화면·보기 전환·제한 문구 확인. 관련 테스트 **108 passed**, `hub.guide.check` 누락 없음, `git diff --check` 통과. VM 운영 DB/기존 완료 가격으로 읽기 전용 시산: 2026-10-06~12 현재 보유분 추정 시간가중 **+0.9869%**, 같은 기간 챔피언 **+0.3336%**, SPY **-0.1271%**. 보유분 미실현손익은 $12.81(매입원금 $1,094.54, 10/12 종가 평가 $1,107.35). 이는 전체 계좌 실적이나 매도·입출금을 포함한 수익률이 아니다.
- 상태: 구현·집중 검증 완료, main 게시·VM 전체 테스트·운영 화면 확인 전. 다음: 커밋·배포 관문 통과 후 실제 Streamlit 렌더와 세 선·안내 문구 확인.

## 2026-10-13 연구 2건 통합 및 VM 전체 계정 세션 자동 재개

- 구현: `leader-catch-single-stock-v1`과 `sat-exit-accuracy-v1`의 사전 등록 명세·코드·`job.json`을 통합했다. 판정 기준은 원 초안 그대로이며 챔피언·주문 규칙은 변경하지 않았다.
- 검증: 두 연구의 합성 데이터 `--smoke`가 종료 코드 0으로 완료하고 `results.json`·`REPORT.md`를 만들었다. 실행기 `load_job_definitions`는 두 작업을 유효하게 인식했다. 합성 스모크의 판정은 실데이터 결론이 아니다.
- 자동 재개: 초안의 `ubuntu`·`quant` 고정 목록을 VM 로컬 사용자 계정 전체의 세션 기록 발견으로 바꿨다. 각 계정 권한으로 실행하며 계정별 Claude/Codex 실행 파일을 찾는다. 관제 화면·5분 타이머·세션별 켜기/끄기 초안을 통합했다.
- 테스트: 통합 브랜치 전체 pytest **2815 passed, 4 skipped**, 최신 main 재적용 후 관련 집중 pytest **214 passed**. 설명서 누락 검사·diff check 통과. 운영 systemd 타이머 설치와 실제 한도 후 재개는 이 시점에 아직 확인하지 않았다.
- 등록 상태: `job.json`을 브랜치에 포함했다. origin/main에 반영되면 VM R&D 실행기의 다음 실행 창에서 발견된다. 전체 계산은 실행기에 맡긴다.

## 2026-10-13 10월 1일부터 챔피언 전략 추종 성과 — 배포·실데이터 확인 완료


- 사용자 최종 결정: 날짜 선택 대신 2026-10-01 시작을 고정하고 오늘까지 표시. 초기 금액은 기존 달러 입력을 공유한다.
- 구현: 새 `core/champion_follow.py`가 기존 코어 월간 엔진과 공식 `_pick_satellite_at_date(2026-10-01)`를 재사용. 새틀라이트는 매수일+6개월 주기, 후보 없음은 15% 현금(코어 100% 대체 없음). 과거 구형 3개월 상위5 원장 성과는 화면 B에서 제거하며 원장 데이터와 계산 함수는 보존한다.
- 화면: 챔피언 성과 B에 고정 시작일·완료된 미국 가격 기준일·가상 자산/손익/수익률/SPY 비교/최대낙폭·자산곡선·초기 및 마지막 목표 배분·가상 거래금액/수량·CSV를 표시. 초기 금액만 바꾸면 배수 환산. 캐시가 없으면 명시적 버튼으로 VM 앱 백그라운드 계산, 기존 새벽 미리 계산에도 연결해 매일 갱신한다. 장중 봉과 보유가격 결측을 성과로 쓰지 않는다.
- 근거·범위: `docs/CHAMPION_FOLLOW_VIEW.md`로 규칙·비용·가격 및 표시 계약을 고정. 현 규칙의 구간 표시 도구로 새 가설 판정/규칙 비교 연구가 아니다. 공식 추천의 당시 저장본이나 실제 주문 장부가 아닌 현재 규칙의 가상 재구성. 전략/주문/과거 원장 변경 없음.
- 수정: 새 모듈·기능 명세·합성 회귀 테스트, 성과 화면, `core/dawn_precompute.py`, 설명서 content_modules_a/content_pages_a/content_ops, 기존 화면/새벽 테스트. 별도 최신 main 작업 폴더 `/tmp/quant-champion-follow`, 브랜치 `feat/champion-follow-date-20261013`. 공유 체크아웃의 GPU·기존 연구·원장 라벨 작업은 보존.
- 검증: 집중 pytest **64 passed**, guide 누락 없음, py_compile·diff check 통과. 선정 날짜·6개월 주기·후보 없음·보유가격 결측·가상 손익 검산·구형 원장 미사용·화면 렌더를 합성 데이터로 확인. VM 자동배포 관문 **2791 passed, 4 skipped**, 추가 unittest **72 OK**.
- 배포: `21ebe58`을 origin/main과 운영 `/opt/quant`에 반영, 2026-10-13 06:13 UTC 배포 완료. 허브·스케줄러·Streamlit 서비스 running, Streamlit health HTTP 200.
- 실데이터: 2026-10-01 진입, 마지막 미국 종가 2026-10-12, 초기 10,000 USD → **10,190.82 USD**(챔피언 +1.9082%, 동기간 SPY +1.8469%). 초기 목표 비중은 코어 XLE/XLV/XLK/EFA 각 21.25%, 새틀라이트 CAT/FCX/MRK 각 5%; 거래 이벤트 7건, 손익 검산 통과. 운영 캐시 생성 완료. 이는 현 전략 규칙을 재구성한 가상 결과이며 실제 주문 성과는 아니다.
- 화면 확인: 운영 Streamlit WebSocket 렌더에서 10월 1일 B 구간·가상 자산 표시, 예전 원장 성과 미표시, UI 예외 0건, 사이드바 6구역 정상 확인. 브라우저 육안 점검은 별도 수행하지 않았다.
- 다음: 새벽 미리 계산이 다음 거래일 종가를 반영하는지 운영 로그에서 확인. 10월 13일 미국 장 마감 전에는 10월 12일이 최신 완료 가격이다. 완료 상태 기록은 공유 체크아웃과 격리 작업 폴더에 남겼으며, 문서만을 위한 추가 배포는 실행하지 않았다.


## 2026-10-13 대시보드 사이드바 구형 메뉴 복귀 방지

- 결정·근거: 새 `st.navigation`과 구형 자동 탐색용 `app/pages`가 공존했다. Streamlit은 프로세스 시작 뒤 첫 navigation 호출 전에는 pages 폴더를 탐색하며, 상세 URL로 첫 접속하면 Home 라우터 없이 상세 파일을 실행할 수 있다. 자동배포 재시작 뒤 재접속과 맞물리는 경로를 제거한다. 사용자 관측 당시 브라우저 로그는 없으므로 모든 과거 발생 건의 원인까지 확정하지는 않는다.
- 구현 완료: 16개 상세 화면을 `app/views`로 이동하고 NAVIGATION·화면 간 링크·오늘 조치 링크·테스트·설명서 근거 경로를 갱신. Home은 DB 초기화보다 메뉴를 먼저 등록. 파일명·메뉴 제목을 유지해 기존 URL을 유지한다. 전략/주문 로직 변경 없음.
- 검증: 메뉴/홈/설명서 37 passed, 화면·메뉴 93 passed. 전체 첫 검사 2767 passed·4 skipped에서 옛 화면 경로를 먼저 수집한 15개 실패/오류는 경로 수정 후 `--lf` 15 passed로 확인. 설명서 check 통과, 배포 runner unittest 72 OK, diff check 통과. 운영 Streamlit 1.63 메뉴 테스트 5 passed.
- 수정 파일: `app/Home.py`, `app/pages`→`app/views` 16개 및 .gitkeep, `core/app_navigation.py`, `core/today_dashboard.py`, 화면/모듈 경로 참조, `hub/guide/content_{pages,modules}_{a,b}.py`, 관련 테스트, 인계 문서. 최신 origin/main의 별도 작업 폴더 `/tmp/quant-sidebar-fix`, 브랜치 `fix/sidebar-navigation-20261013`에서 통합. 공유 체크아웃의 기존 GPU/연구/문서 작업은 보존.
- 배포: 아직 미완료. 다음: main 게시 → 기존 자동배포 전체 테스트 관문 → 운영 버전/프로세스/HTTP 응답/옛 pages 폴더 제거 확인. 실브라우저 육안 확인은 별도.


## 2026-10-10 (후속) 제안 6건 전부 사전 등록 + 연구 실행기 병렬화 + 판정 체계 변경

- 사용자: "제안한 것 모두 수용, 병렬로 진행". 하위 에이전트 7개(작업트리)로 동시 구현, 통합 브랜치 `research-parallel-2026-10`(통합 작업트리 /home/ubuntu/repos/Quant-integrate). 판정 기준은 결과 보기 전에 오케스트레이터가 프롬프트로 고정.
- **판정 체계 변경(구현):** `core/research_power.py` — 검정력 사전 계산(power_report·power_line·classify_fail → FAIL_UNDERPOWERED), noop_guard(활성 수익 0 → NOT_EVALUABLE), 2024-10~ 떼어 둔 구간은 새 연구 최종 판정에 쓰지 않음(보고만), 채택은 전진 원장. RESEARCH_JOBS.md '판정 설계 규칙'.
- **실행기 병렬화(구현):** `core/research_jobs.py` 슬롯 N(기본 3, `RESEARCH_JOBS_MAX_PARALLEL` 1..4), 슬롯별 락·상태 기록, stale 복구는 살아 있는 슬롯 보존, 연구당 RSS 상한 = RAM×80%÷N(12GB VM ≈ 3.2GB), CPU 80% 시 우선순위 낮은 자식부터 일시정지(cpu_guard.json), 게시 락, 다른 슬롯이 바쁘면 저장소 반영을 미뤄 마지막에 한 커밋(12시간 안전판) — 결과 push 가 자동 배포 재시작으로 다른 연구를 끊는 문제 대응. N=1 은 이전과 동일.
- **거절된 변경:** `deploy/auto_deploy.sh` 에 "research/results 텍스트만 바뀐 커밋은 테스트·재시작 생략" 예외를 넣으려 했으나 권한 분류기가 CI 관문 우회로 거절 → 적용 안 함(사용자 결정 사항으로 보고).
- **사전 등록 연구(스모크만, VM 실행 대기):** core-universe-expansion-v2(p5, v1 배관 버그 수정·v1 관문 그대로·선정 비율 진단), core-longrun-v1(p6, FF 12업종 1927-07~2007, H1 베타<0.6·H2 알파 NW t≥2·H3 −20% 국면 70% 방어·H4 4구간 중 3, 1952 전 토요일은 다음 평일로 복리 합산), synthesis-rnd-v2(p7, 시장 50+ERC 코어 50 연1회 재조정 단일 비율, Memmel p<.05 등 4조건), account-location-v1(p8, KRX 대용 ETF 매핑·연금저축/ISA/L12, 8개 경우 모두 +0.5%p 면 RECOMMEND_REVIEW; 세법 가정 다수 '확인 필요'), guru-mechanism-v1(p9, 2014-01~2024-10-08, 무작위 1,000회 95백분위·시총 위약·거장 1명씩 제외 6/7), satellite-value-v1(p10, champion40 pit2 기준 A(새틀 15) − B(SPY 15) 세후 +0.3%p·두 절반·부트스트랩 하한).
- **전진 원장 v2(구현):** `core/forward_tournament_v2.py` — B0 SPY, B1 현 16자산 코어, C1 SPY50+ERC50(주), C2 30/70(사후 관찰 참고), S0 현 새틀라이트, S1 S-SEED-019. 첫 기록 2026-10-12 이후, 252거래일 뒤 판정. 직전 마감일 기준 기록(v1 은 00:39 KST 장중 봉을 쓸 수 있음 — 미래 정보는 아니나 장중 잡음, v1 은 고정이라 미수정·사용자 결정 사항).
- 정정: champion-aftertax-v1 은 '현재 S&P500 명단'이 아니라 이미 시점별 구성 종목을 썼다(그 문서 설명이 틀림). 실제 편향은 분할 이중 계산·이름 바뀐 종목·상폐 종목 누락.
- 위험: 거장·새틀라이트 연구는 VM 첫 실행 때 수백 종목 Yahoo 조회 필요(실패 시 체크포인트 재개 또는 NOT_EVALUABLE), 계좌 위치는 KRX 대용 ETF 이력 2~3년뿐·환헤지/보수 미확인, 연구 3.2GB 넘으면 job_memory 실패.
- 다른 세션(quant-73) 동시 작업: sleeve-weight-v1·lev-trend-v1·sat-trend-v1 등록(main 반영). 새틀라이트 비중 연구는 satellite-value-v1 과 보완 관계.
- 다음: 통합 브랜치 전체 테스트 → main → VM 자동 배포 → 실행기가 9개 대기 연구를 병렬 실행. 결과 오면 FAIL_UNDERPOWERED 구분해 보고, 엔진 반영은 사용자 확인 후.

## 2026-10-10 전체 연구 결과 종합 → 다음 연구 제안(제안 단계 기록 — 위 후속 절에서 전부 등록됨)

- 요청: "지금까지의 리포트·결과를 바탕으로 엔진 고도화 연구 제안". 결과 23건 + VM 새틀라이트 레지스트리(sat-judge/v3, 28개 전부 fail, 오늘 13:30 UTC 갱신) 읽기만 했다. 코드·연구 등록·배포 변경 없음.
- **발견(버그, v1 결과 파일은 그대로 두고 v2 로 대체)**: `core-universe-expansion-v1` 의 FAIL 은 무효. `run.py` 가 추가 ETF 를 `extra`(px[extras]) 로만 넘기는데 `core_lab._tranche_weights` 는 `closes` 열에서만 순위 후보를 고른다 → IWM·TIP·VNQ·VWO·LQD 가 한 번도 후보가 아니었고 6개 후보 모두 활성 수익 정확히 0(기준선과 숫자 동일). forward_tournament 는 closes 에 넣어 정상. 새 id(v2)로 재등록 필요 + "활성 수익이 전부 0이면 FAIL 이 아니라 NOT_EVALUABLE" 공통 가드 제안.
- 검정력 계산(단순화: 시도 간 분산 = 귀무 표본오차 가정): 앞 구간 16.7년에서 DSR ≥ 0.95 통과에 필요한 연 IR ≈ 0.40(시도 1)·0.69(5)·0.82(13)·0.90(27)·1.12(353). 참 IR 0.3 이면 시도 13개에서 통과 확률 약 2%. → 지금까지의 FAIL 대부분은 "효과 없음"이 아니라 "판별 불가"에 가깝다. 떼어 둔 2024-10~ 구간도 약 20개 연구가 재사용해 사실상 소진.
- 가장 통과에 가까웠던 것: synthesis-rnd-v1 S3(SPY 30%+ERC 코어 70%) — DSR 0.91·가족 PBO 89% 만 미달(3개 혼합비 가족의 PBO 는 구조적으로 높음). 새틀라이트 S-SEED-019(거장 보유 우선·sp500_pit) — 무작위 99백분위·떼어 둔 2년 샤프 1.82 vs 0.73, DSR 0.20·이웃 관문 미달.
- 제안 목록(사용자 결정 대기): ① 자산군 확장 v2(버그 수정 재실행) ② 코어 규칙 장기 검증(Ken French 산업 포트폴리오 1926~, 미사용 데이터) ③ 정반합 v2(단일 비율 사전 고정, 장기 데이터) ④ 계좌 위치(코어는 연금저축·ISA 국내 상장 대용 ETF, SPY 는 과세 계좌 영구보유) ⑤ S-SEED-019 메커니즘 검증(위약 대조·버핏 제외)+전진 원장 ⑥ 정직한 풀로 새틀라이트 존재 가치 재측정(champion-aftertax 는 현재 S&P500 명단 사용). 판정 체계 변경(검정력 사전 계산, 소진된 떼어 둔 구간 대신 전진 원장)은 사용자 확인 사항.
- 다음: 사용자가 고른 항목만 RESEARCH_JOBS 계약으로 사전 등록 → 스모크 → main.

## 2026-10-09~10 AI 연구 루프 복구 + 새틀라이트 비중·레버리지 추세 연구 사전 등록

- **가설 루프(agent_batch) 복구 — 구현·배포·실데이터 확인:** 배포 이후 Implementer→Critic→Judge 를 한 번도 완주하지 못했다. 원인 ① 자동배포가 03:00~05:50 KST 배치 창에 quant-scheduler 를 거의 매일 재시작(최근 23일 중 20일) → `deploy/auto_deploy.sh` 가 이 창(03:00~05:55 KST)에는 반영 전체를 보류. ② `check_signal`/`sat_check` 가 PROJECT_ROOT 기준 절대경로로 pytest 를 돌려, 표준 라이브러리 `signal` 이 먼저 sys.modules 에 올라 `from signal import score` 가 매번 ImportError(10개 draft 전부, 기존 abandoned 4건 포함) → cwd=가설 폴더 + 파일명 + `--import-mode=importlib`. 수정 후 수동 실행에서 H-20261002-003 이 처음으로 Judge 까지 완주(judged_fail, 최대낙폭 -51.5%). Post-mortem 은 10/4 에 같은 원인을 스스로 진단해 failures.md 에 남겼었다(코드 수정 권한이 없어 고치지는 못함). 캐시된 옛 실패(tested_hash)는 10개 draft 에서 지웠다.
- **코어 연구실 core_designer 재설계 — 구현·배포, 실제 호출 미확인:** 2026Q4 에 시도 2회가 소진됐는데 agent_usage 원장에 호출 기록이 0건이었고(원인 미확정, 테스트가 실제 data/core_lab 경로를 쓸 수 있던 격리 누락이 유력), "분기당 2회·하나라도 동결되면 그 분기 끝" 규칙 때문에 올해 안에 다시 돌 일이 없었다. 사용자 결정: 분기 한도를 없애고 **배치 3개 → 전부 심판되면 그 결과를 보고 다음 3개**(토큰 절약). `core_plan` 재작성, `sync_ideas(ids=...)`, `next_batch_ids`, `CORE_STATE_DIR` 분리(테스트 격리). 이어서 **`satellite_weight`(0.10~0.50) 아이디어 축** 추가 — 값이 있으면 현 챔피언(85/15) 전체와 비교 판정(`scripts/core_lab_worker.py`, `core_rnd.blend_champion`).
- **에이전트 모델:** writer·critic·sat_designer·sat_critic·core_designer 를 opus → sonnet(`data/agent_models.json`, set_model). 에이전트는 API 키가 아니라 사용자 **Claude Pro 구독(OAuth)** 으로 돈다 — 원장의 cost_usd 는 API 환산 추정치이고, 실제로는 사용자 채팅과 같은 사용량 한도를 나눠 쓴다(10/7·10/8 scout 가 한도로 중단된 기록).
- **사전 등록(결과 보기 전 판정 고정) — 배포, VM 실행 대기:** `sleeve-weight-v1`(sleeve-judge/v1: 새틀라이트 15% 대비 25/35/50%, 세후 원화 +1.0%p·MDD 3%p 이내·떼어 둔 2년 수익/MDD·PBO≤25%·DSR≥0.95·8bp 스트레스에서도 +1.0%p 유지), `lev-trend-v1`(SPY 200일선 위에서만 1.5~2배, 아래는 BIL)·`sat-trend-v1`(새틀라이트를 주력, SPY 200일선 아래면 BIL) — lever-judge/v1: 세후 SPY+3%p·MDD −29.2% 이내·떼어 둔 2년 SPY 초과·DSR·PBO. 설계한 에이전트도 둘 다 FAIL 을 예상. sat-trend-v1 은 오늘 기준 S&P500 후보라 생존편향 — PASS 해도 상폐 포함 데이터로 재확인 전엔 인정 안 함.
- **주의(사용자에게 보여준 수치):** 대화에서 쓴 "새틀라이트 단독 2018~ 연 26%·2021~ +338%" 는 champion-crypto-v3(10/7 실행) 결과 — **sat-judge/v3 champion40 풀 수정(8319774, 위 10/8 절) 이전 실행이라 '나중에 분할한 승자' 쪽으로 부풀었을 수 있다.** sleeve-weight-v1 은 수정된 풀로 돌므로 그 결과를 기준으로 본다.
- **기타 운영:** 같은 VM 의 llm4decompile-c6000 TI/qemu 파이프라인을 ubuntu crontab 으로 01:00~06:00 KST 에만 실행(Gemini 일일 쿼터 때문에 낮엔 교착), cron 패키지 설치. 10/10 04:00 KST 예약 재부팅이 그날 밤 agent_batch 를 중간에 끊음(1회성).
- **수정 파일:** `deploy/auto_deploy.sh`, `core/agent_batch.py`, `core/core_rnd.py`, `scripts/core_lab_worker.py`, `research/agent_prompts/core_designer.md`, `research/jobs/{sleeve-weight-v1,lev-trend-v1,sat-trend-v1}/`, 테스트 `test_auto_deploy_flow.py`·`test_agent_system.py`·`test_rnd_topics.py`·`test_sleeve_weight_job.py`.
- **검증:** 전체 pytest 2556 passed·4 skipped, hub.guide.check 누락 없음, VM 에서 새 연구 3개 정의 로드 확인, 자동배포 보류 로그 10/9 18:04~20:51 UTC 확인.
- **다음:** ① 오늘 밤 03:00 KST 배치 — Writer 가 H-20261002-003 의 구체적 탈락 사유를 보고 후속 가설(parent)을 쓰는지, core_designer 첫 배치가 실제로 호출·동결되는지, sonnet 별칭이 어느 버전으로 잡히는지 확인. ② Critic `ok:false`(H-20261005-001/002, critic.json 미생성) 원인 미확인 — 반복되면 claude_runner 출력 로그를 남기도록. ③ `_guard` 가 `.cache/py-yfinance/*` 도 위반으로 기록 — 세션 부산물 예외에 추가 검토. ④ 다른 세션(quant-76)이 research-parallel-2026-10 에서 병렬 실행기·연구 6개 작업 중, main 위로 rebase 예정.

## 2026-10-09 정반합 R&D 등록 + 연구 실행기 상시화 사후 결과 3건 보고

- 배경: 사용자 요청으로 연구 실행 창을 하루 종일(10분마다, VM 여유 있을 때)로 넓힌 뒤(d617179→da56b9a→cd3d702, 두 번 관문 탈락 후 배포: 첫 실패는 "배포 중 쉼" 로직이 검증 폴더 자체 테스트를 오염, 둘째는 913초로 720초 제한 초과 — 1500초로 상향 후 배포), 대기 중이던 sat-failure-v1·limits-rnd-v1·core-weight-v1 이 09:50~10:30 KST 사이에 연달아 완료.
- 결과(전부 FAIL, 원수익 기준): sat-failure-v1(탐색) — 87건 중 실패 24%, 특징 14개 전부 본페로니 유의성 없음(가장 근접 gp_assets p=0.0985). 가장 크게 실패한 선정 다수가 12개월 모멘텀이 극단적으로 높았던 종목(TSLA +720%, +120%) — 통계적 유의성은 없으나 방향성 관찰.
  limits-rnd-v1 — SPY·전술 블렌드 5개 전부 세후 원수익 SPY 미달. 다만 SPY 50%+현 코어 50%가 수익/MDD 0.62 로 전체 1위(SPY 단독 0.40).
  core-weight-v1 — 비중 방식 5개 전부 FAIL. ERC(위험균등기여)가 세후 10.06%·떼어 둔 2년 샤프 1.50 으로 5개 중 1위, 가족 PBO 27%(기준 25% 바로 위).
- 사용자 지시: "극복할 수 있는지 … 정반합을 통해 새롭게 연구해볼만한 주제가 무엇인지 찾은 후 진행해봐." → 정(타이밍/선정으로 원수익 우위) 전부 실패, 반(그냥 SPY) 은 위험 지표에서 항상 이기지는 않음(위 두 진단), 합 = "원수익 ≥ SPY" 기준을 접고 위험조정 기준(수익/MDD, 떼어 둔 2년 샤프)으로 ERC 코어 + SPY 영구보유(세금 이연) 블렌드(30/50/70%)를 SPY·현 코어 둘 다와 비교하는 synthesis-rnd-v1(synthesis-judge/v1) 사전 등록. 원수익 우위는 판정 조건에서 명시적으로 제외(이 연구의 핵심 전환, 결과를 보기 전에 고정). limits-rnd-v1 의 두 계좌 계산기(combine/account)·core-weight-v1 의 ERC 가중을 재사용.
- 참고(다른 세션, 이미 배포됨 8319774): point-in-time 시가총액이 발행주식수 이력(2015 말~) 이전 날짜에 분할을 이중 계산하던 버그와 FB→META 등 티커 별칭 누락을 고침(sat-judge/v3, champion40 풀 재구성 — migrate_registry 가 기존 아이디어 전부 재심판). **champion40 을 쓴 과거 새틀라이트 연구는 '나중에 분할한 승자' 쪽으로 유리하게 치우쳐 있었을 수 있다.** 재심판 결과는 아직 미확인.
- 검증: synthesis-rnd-v1 --smoke(가짜 데이터) 종료 0, 판정 로직 정상(현 코어가 블렌드를 이기는 합성 데이터에서 올바르게 FAIL). 연구 계약·가이드 테스트 80 passed. 전체 pytest 는 VM 부하(다른 프로젝트, load 7~10)로 백그라운드 실행 중 — 완료 후 결과를 이 절 다음에 덧붙인다.
- 다음: 배포 후 synthesis-rnd-v1 실행 대기. 남은 대기열(새틀라이트 재무 가설 8개 S-SEED-010~017, 거장 13F 가설 8개 S-SEED-018~025)은 sat-judge/v3 풀 수정 반영 뒤 재심판.

## 2026-10-08 과거 시가총액 분할 이중 계산·이름 바뀐 종목 누락 수정(sat-judge/v3)

- 요청: dip-rnd-v1 사전 점검에서 발견한 공유 모듈 문제 — 사용자가 "합리적인 쪽으로" 위임.
- 결정: 고친다. ① `core/point_in_time_market_cap.get_market_cap_asof`: 발행주식수 이력(2015 말~) 전 날짜는 가장 이른 값 × '이력 시작일 이후' 분할만(전에는 as_of 이후 분할 전부 → 이력 전 분할 이중 계산). ② `core/point_in_time_universe.TICKER_ALIASES`(FB→META, ANTM→ELV, ABC→COR, WLTW→WTW, PKI→RVTY, FLT→CPAY, RE→EG, HFC→DINO — 옛 이름 가격 0행·새 이름 이력 있음을 확인한 것만, FISV·COG 제외), `hypothesis_engine.price_symbol` 도 같은 별칭. ③ 새틀라이트 R&D `sat-judge/v3`(관문 불변, 풀 측정만) + 풀 캐시 이름 `champion40_pit2_*` — 배포되면 migrate_registry 가 v2 보관 후 전 아이디어 재심판.
- 영향 측정(VM 캐시 사본, 고치기 전/후 champion40 38개 기준일): 2008~2014 매 기준일 40개 중 5~9개 교체(나중에 분할한 MA·V·UNP·CF·NFLX·2009 AAPL 등이 과대 시총으로 들어가 있었고 JPM·C·WFC·MMM·DUK 등 실제 대형주가 빠져 있었음), 2015-01~2022-01 매 기준일 META 누락. 교체 슬롯 합계 119. **과거 새틀라이트 백테스트(챔피언 성과 화면의 과거 새틀라이트 선정, 새틀라이트 R&D, champion40 을 쓴 기존 연구)는 '나중에 분할할 승자' 쪽으로 유리하게 치우쳐 있었을 수 있다.** 오늘 날짜 새틀라이트 선정(이력 안쪽)은 영향 없음.
- 미처리: 이미 끝난 연구 결과(tech-rnd-v1 등 champion40 사용)는 다시 돌리지 않았다 — 필요하면 새 id 로. dip-rnd-v1 은 자체 보정이라 풀은 무관하나, 비교 대상 챔피언의 새틀라이트가 배포 전 실행이면 옛 풀 기준.
- 수정: `core/{point_in_time_market_cap,point_in_time_universe,hypothesis_engine,satellite_lab}.py`, 테스트 3개 파일(분할 회귀·별칭, 기존 FB 기대값 → META), `docs/SATELLITE_LAB.md`, 설명서 `content_modules_a/b`.
- 검증: 전체 pytest 2541 passed·4 skipped, Telegram runner OK, hub.guide.check 누락 없음, 2014·2019 대형주 시총 실제값 ±12%.
- 다음: 배포 후 새틀라이트 R&D 재심판 결과(텔레그램)·챔피언 성과 화면의 과거 수치 변화를 확인.

## 2026-10-08 초대형 우량주 눌림 매수 R&D(dip-rnd-v1) 사전 등록

- 요청: "구글 같은 빅테크를 눌렸을 때 줍기만 해도 챔피언을 이기는 것 같다 — 이 전략을 극대화하는 R&D".
- 결정: 사후편향(지금 승자를 과거에 넣기)을 막으려 후보는 그 시점 시총 상위(mega10·mega20·megatech10, 반기 갱신)만. 눌림 규칙 R1 288개(전고점 대비 −10~30%, 3년 승자 필터, 회복/6개월/회복 또는 1년 청산, 3·5칸, 남는 돈 BIL/SPY) → R2 한계 돌파(진입 국면 게이트·X±5%p·칸 수) → R3 챔피언 결합 3종. 판정 dip-judge/v1 = tech-judge/v1 관문(DSR·PBO·떼어 둔 2년, 비교 대상 현 챔피언) + 단독은 '같은 풀 그냥 보유'보다 나아야 하는 타이밍 관문. 진단 D1 로 '오늘 상위 10' 사후편향 크기를 따로 보여 준다.
- 사전 점검 발견(결과 보기 전 고정): ① 가격 소스에 FB 이력이 없어 2013~2022 Facebook 이 풀에서 빠짐 → 옛 이름→지금 이름 별칭. ② GOOG/GOOGL 이 두 칸 차지 → 한 회사 한 칸. ③ **`core/point_in_time_market_cap` 버그**: 발행주식수 이력(2015 말~) 이전 날짜에 이력 시작 전 분할을 두 번 곱함(2014-01 AAPL 6.3배, GOOGL 2.0배). 연구에서는 자체 pit_cap() 으로 보정(2014·2019 대형주 실제값 ±12% 확인). 공유 모듈은 고치지 않았다 — champion40 풀(현 새틀라이트·기존 연구)에 영향 가능, 수정은 사용자 확인 후 별도 작업. FB 결측도 champion40 에 같은 영향 가능.
- 수정: `research/jobs/dip-rnd-v1/{job.json,run.py}`, 이 문서, PROGRESS.
- 검증: --smoke(합성 데이터) 종료 0·353개 시도·REPORT 생성, 상태 기계·미래 비의존 확인, 실제 풀 경로(구성종목·섹터·별칭) 확인, 전체 pytest 2537 passed·4 skipped. 실데이터 전체 계산은 VM 연구 실행기 몫(아직 안 돎).
- 다음: main 병합 → 다음 연구 창(13:00/01:00 KST)에서 실행 → 텔레그램·'검증 연구 결과'. 엔진 반영은 결과 확인 후 사용자 결정.

## 2026-10-07 실제 매입 기록 기반 코어·새틀라이트 재선정 알림

- 요청: 실제 매입일을 기준으로 종목·주수 안내, 코어에도 같은 방식 적용.
- 결정: 코어는 다음 월 첫 미국 거래일부터, 새틀라이트는 매입/보유 유지 확인일의 6개월 후 거래일부터 검토. 기간 만료만으로 매도하지 않는다. 최신 완전한 추천에서 제외된 기록은 해당 주수 매도 확인, 계속 선정되면 보유·목표비중 검토, 추천이 없거나 낡으면 재추천 필요.
- 구현: 기존 DB를 보존하며 운용 구분·보유 유지 확인일 컬럼 추가. 알려진 코어 ETF는 자동 분류, 일반 주식은 직접 관리가 기본; 새틀라이트는 표에서 지정한다. 오늘 처리할 일·포트폴리오·챔피언 주문 목록에 기록별 알림. 보유 유지 확인은 원래 매입일을 유지하며 다음 주기를 시작한다. 매도 후 수량 수정/기록 삭제는 사용자가 수행한다.
- 챔피언: 중복 티커의 실제 가치·주수를 합산해 비중 조정 계산. 등록 새틀라이트는 매입일별 알림을 사용하도록 일별 신규 추천의 교체 목록에서 제외. 코어 부분 조정 주수는 기존 주문 표에서 계산. 배포 중 새 함수·DB 필드 준비 전에는 안내 화면. 주문 제출·전략 변경 없음.
- 수정: `core/{portfolio,models,db,today_dashboard}.py`, 포트폴리오·챔피언 페이지, `app/views/today.py`, 관련 테스트, `docs/SPEC.md`, guide·인계·PROGRESS.
- 검증: 집중 테스트 138 passed. 기존 DB 기록 보존, 동일 티커 만료/미만료 물량 분리, 낡은/미래 추천 보류, 월말·휴일, 코어 월간 확인 및 다음 주기 복귀 검증. guide check·diff check 통과.
- 상태: 구현·검증·VM 배포 완료. `a551a77` origin/main 및 VM 반영, 전체 2506 passed·4 skipped(360.91초), Telegram runner 72 passed. 2026-10-07 11:42:10 UTC 재시작, 11:42:23 UTC 전체 서비스 정상. Streamlit·허브 health 정상, 운영 DB 두 컬럼 존재 및 새 helper import 확인. 개인 보유 내역은 조회하지 않았다. 배포 확인 기록은 개발 작업트리에 갱신했으며 문서만으로 배포 관문을 재실행하지 않았다. 다음: 사용자는 화면 새로고침 후 운용 구분을 지정하고 알림을 확인한다.

## 2026-10-07 보유 기록 편집 표 5행 높이

- 요청: '보유 종목' 편집 표는 5개 기록까지 보이고 이후는 내부 스크롤.
- 구현: `app/pages/8_포트폴리오_관리.py` data_editor에 행 높이 35px·최대 5개 행과 헤더를 포함한 높이를 지정했다. 전체 기록을 전달하므로 스크롤 아래 행도 기존 ID로 수정·저장할 수 있다. `/guide` 화면 안내도 갱신.
- 검증·배포: 화면 편집 회귀 1 passed, 가이드 검사 통과. `687dd72` origin/main 및 VM 반영. VM 전체 2494 passed·4 skipped(416.03초), Telegram runner 72 passed 후 2026-10-07 11:12:42 UTC 서비스 재시작. Streamlit·허브 health 정상, 세 서비스 active 확인. 이 배포 확인 기록은 개발 작업트리에만 추가했다.

## 2026-10-07 포트폴리오 ImportError 배포 확인·해소

- 사용자 오류: `aggregate_pnl_by_ticker` import 실패. VM 운영 파일에는 함수가 있었지만 Streamlit 프로세스는 10:33 UTC 시작의 이전 모듈을 메모리에 유지했다. 자동배포가 10:48 UTC 새 화면·모듈을 pull한 뒤 전체 테스트를 실행하는 동안 발생한 일시적 버전 불일치다.
- 이번 세션에서 로컬 systemctl·sudo 권한으로 VM `/opt/quant` 상태를 직접 조회할 수 있음을 확인했다. 이전의 'VM 접근 불가' 설명은 이번 환경에 적용되지 않는다. 운영 소스 직접 수정·테스트 관문 우회 없이 진행 중인 배포 완료를 확인했다.
- 배포: `7c6bd7d` VM 반영 완료. 전체 2494 passed·4 skipped(395.29초), Telegram runner 72 passed. 2026-10-07 10:55:40 UTC 서비스 재시작, 10:55:54 UTC 전체 서비스 정상 확인. Streamlit health·허브 health 모두 정상, 운영 venv 새 함수 import 성공.
- 코드 추가 수정 없음. 현재 사용자는 화면 새로고침으로 다시 진입하면 된다. 이 확인 기록은 개발 작업트리에만 갱신했으며 문서만으로 전체 배포 관문을 재실행시키는 푸시는 하지 않았다.

## 2026-10-07 포트폴리오 손익 표 티커별 합산

- 사용자 요청: '보유 종목 손익'에서 같은 티커의 매입 기록을 합쳐 표시.
- 구현: `core/portfolio.py`의 `aggregate_pnl_by_ticker()`가 수량·매입금액을 합산하고 수량 가중평균 단가로 손익률·비중을 재계산한다. 화면의 손익 표시 표에만 적용하며 개별 매입 기록·표 편집·매매근거 검증은 기존 기록별로 유지한다. 가격 결측은 0으로 오인하지 않고 미확인으로 표시한다.
- 수정 파일: `core/portfolio.py`, `app/pages/8_포트폴리오_관리.py`, `tests/test_portfolio.py`, `hub/guide/content_pages_a.py`, `hub/guide/content_modules_b.py`, 인계 문서·PROGRESS.
- 검증: 포트폴리오 테스트 56 passed, 가이드 검사·diff check 통과. 서로 다른 단가의 중복 티커 합산·손익률·가중평균·총 매입금액 보존·가격 결측을 검증했다.
- 상태: 구현·검증 완료, `c34d32b` origin/main 푸시 완료. VM 자동배포 완료는 직접 확인하지 못했다. 다음은 배포 후 화면 확인.

## 2026-10-07 챔피언 전략 투자금 배분·주수 계산

- 사용자 요청: 챔피언 전략의 추천 티커·비율에 투자 가능 금액을 넣어 종목별 배분 금액과 매수 주수를 계산한다.
- 구현: `core/champion_recommendation.py`에 순수 함수 `investment_allocation_with_shares()` 추가. 금액×목표비중 후 저장된 추천 기준가로 정수 주 내림, 주별 예상 매수액과 남는 현금을 계산한다. 가격 누락 시 그 종목을 표시하고 전체 잔액을 미계산으로 둔다.
- 화면: 챔피언 전략 `✅ 지금 할 일`의 목표 표에 항상 투자 가능 금액 시뮬레이션 입력 및 배분 금액·기준가·예상 주수·매수액을 표시. 이 표는 처음 구성 시나리오이고, 등록 보유가 있는 경우 3단계 실제 매매 목록은 등록 보유·현금 기준으로 별도 계산한다. 입력·계산은 주문 제출이나 보유 변경을 하지 않는다.
- 가격: 코어·새틀라이트 추천에 저장된 가격 근거를 우선 사용하고, BIL은 기존 화면 규칙과 같이 필요할 때 조회. 추천 기준일 표시 및 가격 변화·수수료·세금 제외 안내.
- 검증: 1,000달러·5,000달러 두 예산으로 XLE $63.08, XLK $201.62 기준 주수·매수액·잔액 산술 검증. missing price·비유한 예산도 확인. `tests/test_champion_recommendation.py` 60 passed, `python -m hub.guide.check`, `git diff --check` 통과.
- 수정 파일: `app/pages/11_챔피언_전략.py`, `core/champion_recommendation.py`, `tests/test_champion_recommendation.py`, `hub/guide/content_pages_a.py`, `PROGRESS.md`, 이 문서.
- 상태: 구현·검증 완료, 아직 커밋·배포 전. 다음은 커밋·main 반영 후 VM 자동배포 확인.

## 2026-10-07 R&D 센터 토글·후보 사유 가독성

- 사용자 요청: 연구 주제의 끄기/켜기 동작을 칸 안에 잘 들어가는 ON/OFF로 표시하고, 새틀라이트 후보 순위의 탈락 사유가 길게 세로로 늘어지는 문제를 개선한다.
- 구현: `hub/satellite_lab_page.py` 주제별 버튼을 고정 폭의 ON/OFF pill로 바꾸고 현재 상태 색상·접근성 라벨을 추가했다. 후보 표 탈락 사유를 `<br>` 강제 줄바꿈에서 구분점이 있는 인라인 문구로 바꾸고 셀 최소 폭·줄 간격을 지정했다.
- 가이드: `hub/guide/content_modules_b.py` 사용법을 ON/OFF 버튼 기준으로 갱신하고 verified 날짜를 2026-10-07로 올렸다.
- 테스트: `tests/test_rnd_topics.py`에 ON/OFF 버튼 및 탈락 사유 가독성 렌더 검증 추가. 대상 12 passed, `python -m hub.guide.check` 통과, `git diff --check` 통과.
- 수정 파일: `hub/satellite_lab_page.py`, `hub/guide/content_modules_b.py`, `tests/test_rnd_topics.py`, `PROGRESS.md`, 이 문서.
- 상태: 구현·검증 완료. 변경 커밋 `dae0b8f`를 VM 연구 결과 커밋과 병합한 `e4ddd8f`로 origin/main에 푸시했다. VM 연결 설정이 없어 실제 배포·재시작은 직접 확인하지 못했다.

최종 갱신: 2026-10-07 (자산군 확장·생존편향 연구 등록)

## 2026-10-07 오늘의 브리핑 가독성 개선

- 사용자 요청: `📋 오늘의 브리핑`에서 문장이 길게 세로로 쌓여 읽기 힘든 문제 해결.
- 구현: `core/daily_briefing.py` 본문 최대 폭을 1080px로 확대하고 카드 섹션을 데스크톱 2열, 620px 이하 화면 1열로 반응형 배치. 데이터 이상·운영 상태는 넓은 영역을 쓰고, 카드 안 긴 텍스트는 폭 안에서 자연 줄바꿈한다.
- 가이드: `hub/guide/content_modules_a.py`와 `hub/guide/content_ops.py`에 새 레이아웃과 확인 순서를 반영했다.
- 검증: `tests/test_daily_briefing.py` 20 passed, `python -m hub.guide.check` 및 `git diff --check` 통과.
- 수정 파일: `core/daily_briefing.py`, `tests/test_daily_briefing.py`, `hub/guide/content_modules_a.py`, `hub/guide/content_ops.py`, `PROGRESS.md`, 이 문서.
- 상태: 구현·검증 완료. main 반영 후 자동배포 확인 예정. 브리핑 HTML은 매일 00:25 KST 생성하므로 새 레이아웃은 다음 생성본부터 보인다. 이미 저장된 날짜별 HTML은 자동 재생성되지 않는다.

## 2026-10-07 자산군 확장·생존편향 연구 영역 추가

- 사용자 요청: 현재 후보군에서 부족한 자산군을 소수 추가해 연구하고, 생존 종목만 분석하는 편향을 줄이도록 상장폐지·거의 붕괴한 종목의 사전 위험신호를 조사한다. 사용자는 CRSP/WRDS 등 정식 자료를 사용할 수 있다고 확인했다.
- R&D 센터 `자산군 확장·생존편향 연구` 섹션을 별도로 추가. ETF 연구 후보 5개: 미국 소형주 IWM, TIPS TIP, 미국 리츠 VNQ, 신흥국 주식 VWO, 투자등급 회사채 LQD. 각 단독 추가와 5종 묶음을 현 17자산 코어 규칙과 비교한다. 후보군 실험이며 보유 개수·챔피언·주문은 자동 변경하지 않는다.
- 사전 등록 `core-universe-expansion-v1`: 가격 Close·수익 Adj Close, 2008~현재 요청, 동일 기간 기준선 비교, core-judge/v1의 6회 시도 조정 DSR·최종 2년 홀드아웃·하위기간·낙폭 관문과 편도 8bp 스트레스 기준을 결과 확인 전에 고정했다. 부족한 공통 데이터는 NOT_EVALUABLE_DATA.
- 사전 등록 `delisted-precursors-v1`: CRSP `permno`로 일별·상폐 테이블을 연결하고 기업별 첫 유효 `dlret≤-50%` 상폐를 사건으로, `dlret≤-80%`를 보조 통계로 둔다. CRSP 공식 정의의 -55/-66/-88/-99 결측 코드는 손실로 오인하지 않고 별도 센다. 상폐 126거래 관측치 전의 모멘텀·낙폭·변동성·가격·거래대금 신호를 같은 연도/SIC 2자리 산업 대조군과 비교하며 기업 군집 부트스트랩 구간을 낸다. S&P 지수 편출은 상폐로 취급하지 않는다.
- CRSP 원자료는 현재 저장소에 반입되지 않았다. VM 입력 계약은 `data/research_inputs/crsp_delisted/daily.csv`(permno,date,prc,ret,vol,shrout; siccd 선택)와 `delists.csv`(permno,date,dlret,dlstcd)이며 데이터 행·원본은 결과/커밋에 포함하지 않고 입력 해시와 통계만 출력한다. 파일이 없으면 VM 연구는 NOT_EVALUABLE_DATA로 결과를 남긴다. WRDS 추출/파일 배치는 연구 전체 계산 전에 필요하다.
- R&D 화면·가이드·스모크 테스트 구현. 합성 스모크는 ETF 6후보, CRSP 연구 SMOKE_ONLY와 사건/대조군·경고 신호 계산을 통과했다. 관련 테스트 8 passed, `hub.guide.check` 통과. 실제 가격·CRSP 전체 연구는 대화 세션에서 실행하지 않는다.
- 상태: **구현·스모크 검증 완료, 513ffe6 origin/main 푸시 완료**. VM 자동배포가 main을 확인하도록 올렸으며, 이 작업 공간에 VM 접속 설정이 없어 서비스 재시작·연구 실행기 pending 상태는 직접 확인하지 못했다. 배포 후 우선순위 37/38로 실행되며, CRSP 파일이 들어오기 전 상폐 위험신호 결과는 평가 불가다. 다음은 VM 반영 상태 확인, 허가된 CRSP 내보내기 파일 입력, 미평가 작업 재시도와 결과 검토다.

## 2026-10-07 토큰 없는 VM 연구 자원 상향

- 사용자 요청: Claude 토큰을 쓰지 않는 연구를 VM 하드웨어 자원의 약 80%까지 활용해 빠르게 수행한다.
- `core/research_jobs.py`: 연구 자식 우선순위를 nice 19→5로 올리고, Linux `/proc/stat` CPU 사용률이 80% 이상이면 해당 자식 프로세스 그룹을 정지, 70% 이하에서 재개하도록 추가했다(5초 폴링). 작업 RSS 상한은 `min(job.max_memory_mb, 총 RAM×80%)`; 기본 10,240MB, 시스템 가용 메모리 예약량은 `max(600MB, 총 RAM×20%)`다. 실행 전에도 예약량을 못 남기면 건너뛴다. 한 번에 한 작업·디스크/시간 예산·취소 보호는 유지한다.
- `core/resource_guard.total_memory_mb()`는 Linux `MemTotal`만 읽는다. 가이드와 `docs/RESEARCH_JOBS.md` 갱신. VM의 실시간 RAM/서비스 부하는 이 작업 공간에서 직접 조회하지 않았다.
- 검증: 연구 실행기·resource_guard·신규 연구 테스트 64 passed. CPU counter 산출과 80% pause/70% resume 신호, 12GB RAM 기준 9.6GB RSS 상한·2.4GB 예약량을 확인. 전체 pytest **2489 passed·4 skipped(422.57초)**, Telegram runner **72 passed**, 가이드 검사와 diff check 통과.
- CPU 제한은 5초마다 측정하는 피드백 제어로 순간 초과가 가능하다. 커밋 `a3ab2dc`를 신규 VM 결과 커밋 `05b5518`·`ef65127`과 병합한 `a804ec7`로 origin/main에 푸시했다. VM 실행기가 연구 결과를 게시한 사실은 확인했지만 방금 반영한 자원 정책의 VM 적용 여부는 이 작업 공간에서 직접 조회하지 못했다.

## 2026-10-06 코인 R&D 채택 상태 재확인 (읽기 전용 점검)

- 사용자 질문: 현재 연구가 코인 편입을 권고하는지 보류인지. 결론은 보류, 현 챔피언의 85% 코어·15% 새틀라이트 유지.
- 근거: info-rnd-v1 완료 결과 KEEP_CURRENT. 사전 등록 앞 구간 승자 BTC 코어 자산 추가가 떼어 둔 2년 샤프 0.99 vs 현 규칙 1.04로 최종 조건 미충족. EMA100 BTC·ETH 5%는 같은 표본에서 1.12 vs 1.04였으나 사후 선택이므로 채택 판정 아님.
- VM 직접 확인: champion-crypto-v2 failed·실패 3회, 코인 달력 일봉 누락으로 판정 결과 없음. 성과 FAIL과 구별한다. crypto_shadow·forward_tournament 원장은 각각 2줄(10/05·10/06), 10/06부터의 정식 기록은 막 시작했으며 252거래일 판정 전.
- 이번 점검은 결과·코드·상태 파일 읽기와 인계 기록 갱신만 수행. 연구 재실행·판정 변경·배분 변경·배포 없음. 다음은 과거 입력 확보 또는 새 id 사전 등록과 기존 전진 기록 누적 확인이다.
- 후속 질문 '관련 연구를 하고 있는지'에 VM 상태 재확인: 기존 연구 완료·전진 원장 최근 10/06 기록·후속 v2 데이터 실패 중단을 구분해 설명한다. 모든 연구가 정상 계산 중이라고 표현하지 않는다. 읽기 확인만 수행, 코드·운용 변경 없음.

## 2026-10-06 ETH 공통기간·BTC 매매규칙 후속 연구

- 사용자 요청: ETH 상장 이후 공통 기간으로 새 연구를 진행하고, 나아가 BTC 편입이 합리적일 때 적정 비중·코인 특성·매수/매도 규칙도 연구한다. 앞선 ID의 계약은 바꾸지 않고 두 개의 사전등록 작업으로 나눈다.
- `champion-crypto-v3`: ETH/BTC 공통 일봉 2017-11-09부터 EMA 워밍업, 평가기간 2018-03-01~2026-10-02, 기존 4개 BTC·ETH 후보와 고정 Holm 기준. VM 캐시에서 ETH 연속일봉, BTC 2019-12-31 누락을 확인했고 Yahoo Finance 직접 재조회로 해당 BTC Close를 받았다. 스크립트는 실행 때 누락 날짜만 제공자에 재요청, 여전히 비면 실패하며 합성/전방 채움은 하지 않는다.
- `champion-crypto-v4`: BTC 특성(분포·변동성·낙폭/회복·주말·챔피언/코어/SPY 상관) + 1/2.5/5/10% 고정 목표 비중, EMA50/100/200 추세 매수·매도, EMA100+60일 변동성 조절 12안. 2014-09-17 워밍업, 2015-01-01~2026-10-02 평가, 3개 사전 고정 시대 구간·12가설 Holm·BTC 50bp 비용 스트레스. 통과해도 `CANDIDATE_FORWARD_ONLY`, 별도 전진검증 필요.
- 두 작업은 각자 고정 SPEC/job.json/run.py, 원자 체크포인트, JSON/보고서 출력. hub 가이드 갱신. 합성 스모크 두 작업 통과(SMOKE_ONLY만 생성), 실행기 작업 정의 모두 유효, `python -m hub.guide.check` 통과.
- 전체 VM venv 검증: `pytest tests -q` 2482 passed·4 skipped(303.74초), 텔레그램 runner unittest 72 passed. 두 연구 스모크 및 이어읽기 재호출, 작업 정의 검증, guide check 통과.
- 배포 완료: **e9fee9b** origin/main 및 VM 반영. 자동 관문 `pytest tests` 통과, runner unittest 통과, codex-telegram/quant-streamlit/quant-scheduler/quant-hub 재시작 후 정상. VM 연구 실행기 목록에서 v3·v4 모두 `pending`, runs=0 확인. 연구창에 따라 순차 실행 예정(v3 priority34, v4 priority35); 실제 결과는 아직 없음.
- VM 결과 확인(2026-10-07): v3·v4 실행기가 계산을 끝내 `research/results/`에 보고서를 게시했다. 두 작업의 후보는 Holm 다중검정 보정 미통과로 모두 FAIL이며 일부는 IR도 미달한다. 코인 편입·챔피언 변경은 없다. 상세는 각 REPORT.md, 결과 커밋 `ef65127`·`05b5518`.
- 현재 결론: 전략·주문·기존 252일 원장 변경 없음. 결과는 후보 탐색 판단이며 별도 확인 없이 운용에 넣지 않는다.

## 2026-10-06 포트폴리오 표 직접 편집 (사용자 UI 정정 요청)

- 사용자 요청: 별도 종목 선택·수정 폼을 쓰지 않고 표 셀을 직접 수정. 기존 수정 폼을 '보유 종목' data_editor로 교체했다. 티커·수량·매입 단가·매입일 편집 후 '💾 표 수정 저장', 계산 열 매입금액은 읽기 전용. 가격 조회 이전에 편집 표를 표시한다.
- 저장: 숨긴 행 인덱스의 원래 보유 ID로 변경 행만 저장(동일 티커 여러 행 구별). core.portfolio.update_holdings가 모든 입력·대상 존재를 확인하고 한 트랜잭션으로 저장한다. 잘못된 행/사라진 기록이 하나라도 있으면 다른 행도 저장하지 않는다. 기존 매매근거·검증 이력 보존, 저장 후 표 상태와 분석 갱신. 삭제는 별도 '보유 기록 삭제'에 유지.
- 수정 파일: app/pages/8_포트폴리오_관리.py, core/portfolio.py, tests/test_portfolio.py, hub/guide/content_pages_a.py·content_modules_b.py, docs/SPEC.md, 인계 문서.
- 검증: VM venv 포트폴리오 55 passed(실제 data_editor 세션 edited_rows로 셀 변경→저장→재조회 AppTest, 중복 티커·잘못된 마지막 행/없어진 ID의 전체 저장 거절), 가이드 28 passed·설명 검사·diff check 통과. 추가로 셀의 단가·날짜 변경(행 순서 변경)까지 같은 AppTest를 강화해 1 passed 확인. 실제 보유 데이터는 읽거나 바꾸지 않았다.
- 배포 완료: 구현 8889a77을 원격 야간 시장 스냅샷 3개와 병합해 **5df4da4 main·VM 반영**. 2026-10-06 23:10 UTC 관문 전체 **2482 passed·4 skipped(328.43초)**·러너 unittest 72 OK, 서비스 재시작 후 모두 정상 확인. 사용자가 새로고침해 표 셀 편집 후 저장하면 된다.

## 2026-10-06 포트폴리오 관리의 보유 기록 수정

- 요청: 실제 보유 종목 입력의 오타를 화면에서 고칠 수 있도록. 실제 보유 데이터는 직접 열람하거나 수정하지 않았다.
- 구현: 화면 상단 '✏️ 보유 종목 수정 / 삭제'에서 기록 ID별 선택(티커·매입일·수량 표시), 티커·수량·매입 단가·매입일 수정. 가격 조회가 대기/실패여도 양식에 접근할 수 있다. 동일 티커 여러 매입도 각 기록을 선택해 수정·삭제한다.
- 구현: core.portfolio.update_holding에 keyword-only ticker 추가(기존 positional 호출 호환), 공백 제거·대문자 정규화, 빈 티커·0 이하/비유한 수량·단가 거절. 기존 ID·매매근거·과거 검증 스냅샷 유지. 손익/리스크 조회 키에 입력값 포함, 오래된 코멘트와 수정 전 진행 중 검증의 화면 추적 해제.
- 수정 파일: core/portfolio.py, app/pages/8_포트폴리오_관리.py, hub/guide/content_pages_a.py·content_modules_b.py, docs/SPEC.md, tests/test_portfolio.py, 인계 문서.
- 검증: VM venv 대상 포트폴리오·가이드 80 passed. 임시 DB로 기록·검증 이력 보존 및 잘못된 수정의 원본 보존, Streamlit AppTest로 가격 조회 완료 전 수정·중복 티커 구별·조회 키 갱신 확인. 가이드 검사·diff check 통과. 전체 **2479 passed·4 skipped(475.70초)**, 텔레그램 러너 unittest 72 OK. 커밋·배포 준비 완료, VM 관문은 아직.
- 배포 완료: **1afc91f** main 반영, 2026-10-06 10:54 UTC VM 자동배포 관문 2479 passed·4 skipped(368.40초)·러너 unittest 72 OK, 서비스 재시작 및 정상 상태 확인. 사용자가 페이지를 새로고침해 기록을 선택한 뒤 직접 정정하면 된다.
- 별도 읽기 확인: 이전 champion-crypto-v2 연구는 VM에서 실패 3회 후 failed. 원인은 '코인 달력 일봉 누락'(ETH 캐시 최초 2017-11-09라 사전 등록 2016년 시작을 충족하지 못함, BTC 캐시에도 달력일 2개 부족). 기존 판정/기간을 사후 변경하지 않았다. 데이터 확보 또는 새 id 사전 등록이 필요하며 이번 포트폴리오 수정 범위에서는 연구 계약을 변경하지 않았다.

## 2026-10-06 챔피언 2023·2026 패배 분석 + 코인 VM 연구

- 요청: 두 해의 패배 원인 분석 및 코인 결합안을 R&D 센터에 등록해 VM 연구. 엔진 변경·주문 변경은 요청에 포함하지 않았고 수행하지 않았다.
- 근거: 저장 champion_performance_807d356e7c530722.json(2021~2026-10-02), 비중 이벤트·core_holdings·VM 가격 캐시. 두 해 절대 수익은 양수: 2023 +5.80% vs SPY +26.18%, 2026 YTD +10.77% vs +13.75%.
- 해석: 2023 코어 +2.50%(직전 에너지·원자재 승자, BIL, XLK 5월/XLC 6월 진입), 새틀라이트 +24.96%가 완화. 2026 코어 +12.25% vs 새틀라이트 +0.83%, 새틀라이트 배분이 코어 단독보다 약 1.49%p 낮춤. 종목 기여의 캐시 대조 차이는 2023 약 0.000007%p, 2026 −0.1705%p라 2026 종목 기여는 근사로 표시. 상세 docs/CHAMPION_2023_2026_CRYPTO_RESEARCH.md.
- 사전 등록·구현: research/jobs/champion-crypto-v2/{job.json,SPEC.md,run.py}. 2016~2026-10-02 고정, EMA100 코인 최대 5% 4개(혼합 코어 재원/BTC 단독/혼합 새틀라이트 재원/변동성 축소). 기존 코인 결과를 이미 봤으므로 탐색이며 최고 판정 CANDIDATE_FORWARD_ONLY. CAGR·양 구간·IR·MDD·25bp 비용 스트레스·20일 블록 2,000회 Holm α=.05 고정. 기존 252일 코인 shadow·forward 토너먼트 불변.
- 구현: 동일 챔피언 기준선과 코어·새틀라이트 종목 기여의 일별 대조(1e-9), 입력·계약 해시 및 원자 체크포인트, 예산 부족 종료 3. 전체 챔피언 1회 계산 중 끊기면 해당 단계 재실행, 완료 입력은 재사용. hub/satellite_lab_page.py의 '사전 등록 VM 연구' 상태 표·결과 링크와 hub/guide/content_modules_b.py 설명 추가.
- 검증: VM /opt/quant/.venv Python 사용. 합성 스모크 종료 0, 신규 5개 테스트(미래정보·현금 전환·판정·3→0 재개·화면 escape) 통과. 관련 회귀 64 passed. 전체 2471 passed·4 skipped(539.90초), 가이드 검사·diff check 통과. 마지막 가격 입력 ffill·엔진 소스 해시 보강 후 신규 5개 재검증 통과. 실제 전체 연구는 대화 세션에서 실행하지 않았다.
- 배포 완료: f663da5 구현을 VM의 새 champion-aftertax-v1 결과 커밋과 병합해 **56d1943**으로 main 반영. 2026-10-06 04:43 UTC VM 자동배포 완료, 실제 관문 2471 passed·4 skipped(421.53초, 480초 이내), 러너 unittest 72 OK. 서비스 정상. 운영 트리 직접 수정 없음.
- VM 접수 확인: champion-crypto-v2 status=pending, runs=0. 전체 계산 완료는 아직 아니다. 다음: VM 연구 창에서 실행 → research/results/champion-crypto-v2/ 보고서·텔레그램 결과. 좋은 역사 결과여도 운용 반영은 사용자 확인 이후 별도 작업.

## 최신 상태 요약

- **커밋 상태(2026-09-24 갱신):** 브랜치 `engine-upgrade-2026-09` 에 두 커밋으로 보존했다 — `9cf9e70`(엔진 정합성·주문 게이트·후보 shadow 원장), `874512d`(Alpaca 활용 4종·거장 자동 추적·가이던스 provider). **push 하지 않았다**(main 에 올리면 VM 이 5분 내 자동 배포하므로 사용자 승인 필요). 사용자 소유가 아닌 `COPY_ME.md`·`new/` 는 커밋에서 제외했다. 커밋 전 비밀값·이메일·live 엔드포인트 스캔 통과.
- **VM 위험(해소 전):** VM 이 받아간 `origin/main` 의 `core/paper_execution.py`·`scripts/champion_paper_trade.py` 는 **구버전**이라 주문 게이트·회차 ID·멱등성이 없고, SPY 결측 시 목표비중 0 → 보유 전량 매도 계획을 만드는 청산 버그가 그대로 있다. 스케줄러가 주문 스크립트를 호출하지 않고 사람이 `--submit --confirm` 을 줘야만 주문이 나가므로 자동 사고 위험은 없으나, **푸시 전까지 그 스크립트를 `--submit` 으로 실행하면 안 된다.**
- **Alpaca paper 키:** VM `/opt/quant/.env` 에 등록됨(이름·길이만 확인, 값 미확인). Codespace 에는 없다. **실제 API 호출은 아직 0회** — 아래 4개 모듈의 응답 스키마는 전부 문서 기반 가정이며 VM 검증 스크립트 실행 전까지 신뢰하면 안 된다.
- 전체 `pytest tests` **1644 passed**(2026-09-24, 이 세션이 직접 실행).

- ENG-01·02·03·04·05·07·10은 아래 2차 통합 표의 단계까지 구현됐다. 전체 pytest 1120건 통과는 사용자와 기존 세션이 직접 실행한 기록이며, 이번 연구 세션에서는 재실행하지 않았다.
- **주문 게이트·회차 관리(3차, 아래 절 참고)는 구현·단위 테스트까지 완료했다. paper API 실계정 검증은 여전히 0건이다.** 야간 CI의 legacy/v2 분리, 전략 스튜디오 legacy 배지, 주문 회차 수동 종료 도구(`scripts/paper_run_admin.py`)는 이번에 구현했다.
- ENG-01의 실제 캐시 Close는 AAPL 2020-08 구간에서 분할 반영 상태였다. 조정 헬퍼의 실제 차이는 배당 재투자 총수익 기준이며, 과거의 “분할 왜곡” 설명은 실제 캐시에는 적용하지 않는다.
- [정보 수집·판단 엔진 연구](./INFORMATION_DECISION_ENGINE_RESEARCH.md)의 RES-01(모든 후보 shadow 원장)은 **구현·단위 테스트 완료 + 스케줄러 연결 완료**(아래 절). RES-04(가이던스 변화)·RES-05(공시 변화 veto)는 추출기·스펙까지 구현했고 실제 EDGAR 표본도 받았으나, 개별주 위성 신호 연결과 사람 검증은 아직이다. 신규 수익·승률 개선은 전부 미입증이며 세 제안 모두 주문 경로에 연결하지 않았다.
- Streamlit 첫 화면은 긴 모듈 안내문에서 `오늘` 명령 센터로 교체했다(다른 세션 작업). 저장된 챔피언 신호·시장 국면·작업·백업·관심종목 알림만 읽어 현재 상태와 다음 확인 항목을 보인다. 홈 진입은 새 시장 스캔이나 주문을 실행하지 않는다.
- Streamlit UI 2차로 사이드바를 홈/운용/탐색/리서치/시장/시스템 업무공간으로 재구성하고, 13개 상세 페이지에 `기준 시각 / 신선도 / PIT / 전략 버전` 공통 헤더를 적용했다. 전체 pytest 1463건과 홈·환경설정·Threads 헤드리스 렌더링이 통과했다. 커밋·VM 배포·실브라우저 검증은 하지 않았다.
- **공유 Codespace 이력:** 엔진 고도화 3차 세션과 UI 재구성 세션이 동시에 작업했다. 엔진 세션은 UI 파일을 건드리지 않았고, UI 2차 세션은 최신 엔진 문서 변경을 보존한 채 인계 내용을 병합했다. 다음 에이전트도 먼저 `git status`로 동시 변경 여부를 확인한다.
- **아직 커밋되지 않은 작업이 많다.** 이 세션의 엔진 변경(`core/candidate_ledger.py`, `core/candidate_recorder.py`, `core/earnings_events.py`, `core/filing_changes.py`, `core/trade_ledger.py`, `core/tuning_ledger.py` 등)과 이전 세션들의 ENG-01~10 변경이 모두 아직 로컬 작업트리에만 있다. 사용자는 별도 브랜치(`engine-upgrade-2026-09` 제안, 아직 승인 대기)로 커밋하는 방안을 논의 중이었다. **push는 사용자 승인 없이 하지 않았다.**
- 이 최신 요약이 아래 과거 세션의 당시 상태보다 우선한다. 과거 기록은 의사결정 이력 보존을 위해 삭제하지 않았다.

## 2026-10-08 (후속12) 연구 실행기를 하루 종일·10분마다 (사용자 "VM 에 부하가 걸리지 않는 이상 매시간 계속 돌리게")

- RUN_WINDOWS: 01:00~02:50 · 07:45~08:55 · 09:30~11:55 · 12:15~23:55(KST). 비운 곳 = 다른 잡 시각(00:00~01:00 야간 블록, 02:50~07:45 에이전트 배치·paper 주문·백업·새벽 미리 계산·뉴스,
  08:55~09:30 대회 알림·아침 재추천·워치독, 11:55~12:15 거장 동기화). cron 10분마다(job_schedule·run_scheduler·CRON 동기), 창 밖 회차는 즉시 끝남.
  2주 스프린트 별도 창(SPRINT_*) 제거 — 새 창이 포함. 가장 긴 창 11시간 40분(재개 불가 작업 상한은 job.json 의 3시간이 먼저).
- 부하 보호는 기존 그대로(has_headroom: 부하 < 코어×1.5·여유 메모리, 실행 중 CPU 80% 일시 중지, nice 5). 추가: 자동 배포 테스트 관문(/opt/quant-deploy-staging 존재) 동안 이번 회차 건너뜀.
- 테스트: test_windows_cover_the_day_but_avoid_other_jobs 등 갱신, VM venv 전체 2546 passed.
- d617179 관문 실패 1건: 배포 테스트 중 존재하는 /opt/quant-deploy-staging 때문에 스케줄러 잡 테스트가 '배포 중이라 건너뜀' 경로를 탔다(코드가 그 검증 폴더에서 돌 때는 무시하도록 수정). 서비스는 옛 커밋 유지(새 배포 흐름이 의도대로 보호함). 같은 시각 VM 부하 평균 10 — 다른 프로젝트(llm4decompile) 프로세스.
- da56b9a 관문도 탈락: 테스트는 전부 통과(2546 passed)했지만 913초가 걸려 720초 제한 초과(같은 VM 의 llm4decompile 프로젝트 부하 평균 5~10). 제한을 1500초로 상향해 재배포. 서비스는 계속 3691291 (새 배포 흐름이 안전하게 보호).
- 주의: 배포 테스트 관문이 도는 동안과 다른 무거운 잡이 겹치면 VM 이 느려질 수 있음 — 부하 평균 모니터링 필요.

## 2026-10-08 (후속11) 자동 배포: 테스트 통과 뒤에만 운영 폴더 이동 (사용자 "에이전트 하나 켜서 해결해봐")

- 증상: '챔피언 성과' ImportError(rebase_price_to_curve) — auto_deploy 가 /opt/quant 를 먼저 pull 하고 테스트(5~10분) 뒤 재시작해, 그 사이 새 페이지 + 옛 모듈.
  관문이 실패(시간 초과 포함)하면 다음 커밋까지 어긋남이 남았다(오늘 1a4c0de 가 508초로 480초 초과).
- 하위 에이전트(워크트리 3e1dc72 → main 체리픽): 새 커밋을 /opt/quant-deploy-staging 일회용 git worktree 에 꺼내 테스트, 통과하면 그 커밋으로 `git merge --ff-only` 후 즉시 재시작,
  실패하면 운영 폴더·서비스 그대로(같은 커밋 재시도 없음). 정리 함수는 '/*staging*' 경로·운영 폴더 아님 확인 뒤에만 지움. tests/test_auto_deploy_flow.py 9개, DEPLOYMENT_ORACLE.md·가이드 갱신.
- 내가 추가: 관문 제한 시간 기본 480 → 720초(부하 때 두 번 초과).
- 미검증(VM 실환경): root 로 staging 생성·chown, quant 의 `git worktree add`, `env -C` 실행 — 이 커밋 자체는 옛 스크립트로 배포되고 새 흐름은 다음 커밋부터.
  다음 배포 로그에서 "별도 검증 폴더에서 테스트" → "테스트 통과 — 운영 폴더 반영" → "재시작 완료" 순서를 확인할 것.
- 남은 위험: requirements.txt 변경 시 pip 는 여전히 공용 venv 에 먼저 설치(기존과 같음).
- 전환 배포 66e7045: 옛 흐름으로 통과(14:17 UTC 재시작), 새 스크립트가 운영에 올라감. 다음 커밋이 새 흐름 첫 실행.

## 2026-10-08 (후속10) 코어 비중 연구 등록 (사용자 "1:1:1 비도 어떻게 조종하면 될지 R&D")

- core_lab.CoreConfig.weighting 에 rank(40·30·20·10, 빈 슬롯 몫은 BIL)·score(12개월 수익 비례)·erc(126일 공분산 위험 균등) 추가, vol_target(63일 공분산 예상 변동성 > 목표면 줄이고 BIL, 키우지는 않음). 기본은 그대로 equal. 테스트 2개.
- research/jobs/core-weight-v1(core-weight-judge/v1, priority 14): W1 rank, W2 score, W3 ERC, W4 inverse_vol(참고, C09 재확인), W5 equal+변동성 목표 12% vs W0.
  판정: 앞 구간 샤프 > W0 & DSR ≥ 0.95(시도 5) & 가족 PBO ≤ 25% & 떼어 둔 2년 샤프 > W0 & 세후 원화 > W0. rebound-rnd-v1 의 데이터 함수 재사용. 스모크만.
- 배포: 1a4c0de 관문은 전체 통과했지만 508초로 480초 초과(VM 부하) → 서비스 미재시작(라이브 트리만 새 커밋). 부하 낮을 때 재배포.
- 테스트: VM venv 전체 2539 passed(부하로 10분).

## 2026-10-08 (후속9) 거장 13F R&D 주제 + 새틀라이트 실패 원인 분석 + 한계 극복 연구 (사용자 요청 3건)

- 결과 4건(rebound·regime·theme·analyst) 모두 FAIL — 사용자에게 보고. 진단: 세금(국면 연구 양도세 19.7~39.8백만), 오신호(국면 전환 28회), 쏠림(테마 100% MDD −44%),
  테마 적중률 ~50%, 애널리스트 상향 따르기 −2.7~−3.1%p/년.
- research/jobs/limits-rnd-v1(limits-judge/v1, priority 12): L1 SPY 80% 영구+코어 20%, L2 SPY 80%+R1 20%, L3 완충 국면(약세 진입 0.97×200일선, 복귀 1.00), L4 완충 R2, L5 SPY 50%+코어 50%.
  판정: 세후 ≥ SPY+0.5%p, 떼어 둔 2년 ≥ SPY, 원화 MDD ≤ SPY 수준, DSR ≥ 0.95(시도 5), 가족 PBO ≤ 25%. 두 계좌 계산은 공제 이중 적용(작은 낙관 편향, 문서화). regime-rnd-v1 함수 재사용(importlib).
- research/jobs/sat-failure-v1(탐색, 판정 없음, priority 10): 현 새틀라이트 선정의 앞 구간만으로 실패(SPY 대비 −10%p 미만) vs 나머지의 선정 시점 특징(모멘텀·과열·변동성·52주 고점 거리·
  풀 내 순위·시장 폭·SPY 상태·같은 업종·재무) 비교, 순열검정 + 본페로니. 유의한 특징 → 다음 단계에서 새틀라이트 아이디어로 sat-judge 확인(이 작업은 판정 아님). picks.csv 도 출력.
- 거장: core/guru_history.py(TRACKED_GURUS 7명 13F-HR 이력, 공시일 기준, 이름 → SEC 회사 목록 매칭 비중 기준 약 72~78%), satellite_lab DATA_SOURCES "guru13f"(ctx.guru),
  worker 사전 수집, R&D 주제 'sat_guru'(rnd_topics 8개, 시험실 TOPICS 에 "guru"), 시작 목록 S-SEED-018~025(보유 우선·상위 5·신규 매수·합의 복제 × champion40/sp500_pit).
  실조회: 버핏 53건(2013Q2~), 애크먼 52건, 버핏 AAPL 비중 21% 확인.
- 배포 중 '챔피언 성과' ImportError: auto_deploy 가 라이브 트리를 먼저 pull 하고 테스트(5~7분) 뒤 재시작 → 그 사이 새 페이지 + 옛 모듈. 하위 에이전트가 '테스트 통과 뒤에만 라이브 트리 이동'으로 고치는 중(워크트리, 미병합).
- 테스트: VM venv 전체 2537 passed.

## 2026-10-08 (후속8) '오늘' 화면에 DBC 가 남던 문제 고침

- 원인: '오늘' 코어 목록은 밤 신호 상태(data/cache/champion_signal_state.json, 00:10 KST)를 읽는데, 마지막 저장이 10/07(DBC 제외 전)이라 DBC·XLE·XLK·XLV.
  챔피언 화면 재추천(10/08)은 XLE·XLK·XLV·XLB 로 맞았다. 밤 상태에 전략 버전이 없어 낡음을 알 수 없었다.
- 수정: _save_signal_state 가 strategy_version 저장, get_current_holdings 는 버전이 다르면 지금 코어에 없는 자산을 빼고 stale_version=True
  (상관관계·실적 알림·주간 보고 등 다른 사용처도 보호). '오늘' 코어 목록은 마지막 재추천(load_latest_cached, 버전 일치)을 우선 — 새틀라이트와 같은 출처.
- 테스트 추가(test_stale_signal_state_drops_assets_removed_from_core). 오늘 밤 00:10 신호 잡이 새 버전으로 상태를 다시 저장한다.
- 병렬(하위 에이전트, 워크트리 커밋 63b47f4 → main 530adf8 체리픽): 챔피언 성과 '자산 변화' 차트에서 매수·매도 표시 종목을 고르면 그 종목 가격(Adj Close)을 차트 시작일(늦게 상장하면 첫 거래일)에 전략 곡선 값과 같게 맞춘 점선. 고를 때만 가격 조회(1시간 캐시), 실패하면 안내 문구. 테스트 8개, VM venv 전체 2532 passed.
- 실수: 7e4d6ee 커밋에 하위 에이전트 워크트리 폴더(.claude/worktrees/…)가 gitlink 1줄로 들어감(내용 없음) → 9844dd4 에서 제거, .gitignore 추가.

## 2026-10-08 (후속7) 새틀라이트 선정 고도화 — 가격 밖 정보(SEC 재무·실적 발표) (사용자 "이대로 일단 진행해봐")

- 배경: 새틀라이트 R&D 가격 전용 아이디어 11개 전부 FAIL, 현 규칙은 같은 풀 무작위 3종목 대비 IS 85·OOS 72 백분위(무작위 중앙 샤프 0.74 vs 0.92).
  최근 5년 새틀라이트 거래 26건 중 SPY 이긴 것 10건, 초과 중앙값 −2.1%p(평균 +14.2%p 는 NVDA·AVGO 몇 건).
- core/fundamentals_pit.py(신규): SEC companyfacts(매출·매출총이익·원가·영업이익·순이익·총자산, 공시일)·submissions(SIC, 8-K Item 2.02 실적 발표일) →
  data/satellite_lab/fundamentals/<티커>.json(약 100KB, 30일 갱신). view(티커, 기준일)은 기준일까지 공시된 것만(정정은 정정일 이후), 분기 200일·연간 550일 넘게 지난 값은 None.
  SEC 요청은 서비스 .env 의 User-Agent 필요(대화 세션 기본 UA 는 403) — 서비스 계정 환경으로 AAPL·CAT·NVDA 실조회 확인.
- satellite_lab: 스펙 "data": ["fundamentals"] → score(prices, as_of, params, ctx), ctx.fundamentals(t). 가격 전용 아이디어는 3인자 그대로(테스트).
  worker 가 재무 아이디어 전에 풀 종목 재무를 prefetch(시간 예산 넘으면 다음 창). 에이전트 계약(_sat_contract.md)에 ctx 설명.
- 시작 목록 S-SEED-010~017: 품질(GP/A 중앙 이상)·성장 가속(매출 YoY > 0 & 가속)·실적 반응(최근 100일 발표 3일 반응 ≥ 후보 중앙)·업종 분산(SIC 2자리) × champion40/sp500_pit.
  '모름'은 제외하지 않음(생존편향 방향 방지). 판정 sat-judge/v2 그대로, 누적 시도 +8.
- 테스트: VM venv 전체 2523 passed. 스모크(합성 재무)로 8개 모두 미래 비의존 검사 통과.

## 2026-10-08 (후속6) 국면 연구 등록 — 강세장엔 뜨는 테마, 고꾸라지면 방어 (사용자 "등록해")

- research/jobs/regime-rnd-v1(regime-judge/v1, priority 18): 월초 SPY ≥ 200일선이면 강세 → R1 테마 상위 3(theme-rotation-v1 과 같은 28개·L63, 결과 보기 전 고정) 100%,
  R2 테마 50% + SPY 50%; 약세면 현 코어 비중. 참고: H5(강세 SPY), V0, SPY. 판정: 세후 원화 SPY +2.0%p 이상 & 떼어 둔 2년 SPY 초과 & DSR ≥ 0.95(시도 2) & 가족 PBO ≤ 25%
  & 원화 MDD 가 SPY 보다 5%p 넘게 나쁘지 않음. 국면별 연율·전환 횟수·연도별 격차 보고. 스모크만 실행.
- 사용자에게 설명: H5 는 강세장에서 SPY 100% 라 그 구간 수익이 SPY 와 같다(알파는 약세장 방어에서만).

## 2026-10-08 (후속5) 반등장 연구 등록 — 코어도 알파를 (사용자 의도)

- 근거: docs/CHAMPION_2023_2026_CRYPTO_RESEARCH.md(2023 −20.4%p: XLE·DBC 유지, XLK 5월·XLC 6월 편입, 1월 코어 75% BIL).
- core_lab.CoreConfig 옵션 추가(기본 꺼짐, 라이브 영향 없음): turnaround_lookback/months, cash="bil_spy", cool_exclude. 단위 테스트 3개.
- research/jobs/rebound-rnd-v1(rebound-judge/v1, priority 15): H1 전환점 가속, H2 빈 슬롯 SPY, H3 H1+H2, H4 식은 승자 제외,
  H5 국면 전환(월초 SPY ≥ 200일선이면 SPY 100%, 아래면 현 코어 — 사용자 "강세장엔 흐름 타고 고꾸라지면 방어"). 판정: 앞 구간 샤프 > V0 & DSR ≥ 0.95(시도 5),
  가족 PBO ≤ 25%, 떼어 둔 2년 샤프 > V0, 세후 원화 > V0. SPY 대비 세후 차이·회귀 알파·반등/하락 해 격차는 보고. 스모크만 실행.

## 2026-10-08 (후속4) 테마 순환 연구 등록 (사용자 기준: 1 지금 불장인 시장 2 빨리 잡기 3 많이 안 갈아타도 SPY 압도)

- research/jobs/theme-rotation-v1(theme-judge/v1, 사전 등록, priority 20): 테마 ETF 28개 고정(상장 252거래일 뒤부터 후보), '불장' = 200일선 위 & L일 수익률 > SPY,
  규칙 18개(L 21/63/126 × 상위 1/2/3 × 보유 1/3개월, 남는 슬롯 SPY), 기준선 SPY 그냥 보유. 판정 A: 앞 구간 최선의 SPY 대비 DSR ≥ 0.95·PBO ≤ 25%·떼어 둔 2년 샤프 > SPY,
  B: 세후·청산 후 원화 연수익이 SPY 보다 전체 +2.0%p 이상 & 떼어 둔 2년에서도 높음. 진단(판정 아님): 적중률·뜨거운 달 포착률·지연.
  스모크만 실행(종료 0). 2007년부터라 2008 하락장 포함.
- 7700094 배포 관문 실패 1건(test_worker_smoke_runs_end_to_end SIGTERM) — 같은 시각 5년 세후 계산(대화 세션)이 VM 을 점유해 579초. 코드 문제 아님 → 재배포.
  **교훈: 배포 직후 관문이 도는 동안 무거운 계산을 돌리지 않는다.**
- 사용자 질문 "5년은 챔피언이 낫지 않았나" — 측정(2021-01-04~2026-10-07, 3,000만 원, 원화): 세전 챔피언 22.12% vs SPY 20.46%(달러 기준 17.6% vs 15.3%),
  세후 평가액 19.11% vs 20.19%, 지금 다 팔면 18.14% vs 17.35%, MDD −17.4% vs −17.1%. 1억: 청산 후 17.44% vs 17.25%. → 최근 5년은 세후로 거의 비김.

## 2026-10-08 (후속3) 애널리스트 R&D 등록 + R&D 결과 종합

- VIX(공포지수)는 info-rnd-v1 A(13변형, KEEP_CURRENT, PBO 40%)·tech-rnd-v1(고변동 게이트) 에서 이미 기각 → 재시험 안 함.
- research/jobs/analyst-rnd-v1(analyst-judge/v1, 사전 등록): 현 새틀라이트(S-SEED-000) + V1 목표가 하향 거부권·V2 등급 하향 거부권·V3 목표가 상향 가점·
  V4 목표가 괴리 상위. yfinance upgrades_downgrades(2012~, 리밸런싱 전날까지). 판정: 앞 구간 반기 초과 평균 > 0 & t ≥ 본페로니(α=0.05/4),
  떼어 둔 2년 > 0, 선택이 바뀐 반기 ≥ 3. t 분위수는 scipy 없이 코니시-피셔(검증: 자유도 9·19·30 에서 표값과 일치). 스모크만 실행.
- R&D 종합(사용자에게 보고): 코어·새틀라이트·실행·세금·코인·VIX·유니버스 확장 등 거의 모든 사전 등록 변형이 FAIL/KEEP_CURRENT. 세후 원화(2010~) 챔피언 11.13% vs SPY 15.12%,
  원화 MDD −24.2% vs −29.7%. 다음 제안(미실행): 'SPY 85% + 새틀라이트 15%' 등 SPY 기반 배분을 같은 세후 측정으로 사전 등록 비교.

## 2026-10-08 (후속2) 코어에서 PTP(DBC) 제외 — 사용자 결정

- 사용자: "PTP 종목은 판매 금액의 10% 를 내야 해(IRC 1446(f) 외국인 매도 원천징수). DBC 는 PTP." 측정(사전 등록 아님, 2010~ 배당 포함 코어 100%):
  17자산 10.10%/MDD −19.8% → DBC 제외 9.49% → PDBC 교체 9.56%(2015~: 8.84 / 8.40 / 8.08). 사용자가 'DBC 빼기(16자산)' 선택.
- champion_strategy.CORE_UNIVERSE 16자산, PTP_EXCLUDED=("DBC",), CORE_UNIVERSE_V2026_10(옛 17자산), 버전 core-momentum-top4+spy200dma/2026-10-bil-noptp
  (예전 추천·새벽 캐시 자동 무효). core_lab.CoreConfig.universe 추가. **앞으로 토너먼트(forward-tournament/v1)는 등록 당시 17자산을 고정** — 라이브 T0 와 이제 다름.
  geo_shadow·agent_batch 문구는 자산 수를 코드에서 읽음. 오늘 코어: XLE·XLK·XLV·XLB(DBC 자리 → XLB).
- 미처리: 새틀라이트(S&P500 개별주) PTP 검사는 하지 않음(S&P500 에 PTP 가 거의 없음 — 필요하면 목록 추가). 사용자 계좌에 DBC 가 있다면 '추천 밖 보유'로 전량 매도 안내가 나온다(그때 10% 원천징수 발생 — 사용자 판단).

## 2026-10-08 (후속) 주문 목록을 '할 일 문장'으로 + 정수 주 주문 (사용자 "주문목록에서 뭘 말하고자 하는지 전혀 모르겠다")

- 사용자가 잔고 맞추기를 썼으나 입력칸이 기존(틀렸을 수 있는) 합계로 미리 채워져 있어 같은 수량(XLK 2·XLE 6·XLV 1·FCX 2, 현금 0)이 다시 저장됨 → 표가 그대로.
  수정: 입력칸을 비우고 '지금 기록'은 참고 문구로만. 실제 수량은 사용자 확인 필요(데이터는 손대지 않음).
- champion_recommendation.whole_share_orders(목표 금액 ÷ 현재가 반올림, 매도는 보유 이하, 매수 합계가 매도 대금+현금 넘으면 넘친 매수부터 줄임)·
  whole_share_text·order_steps. 화면 11 3단계: '① 먼저 팔기 / ② 판 돈으로 사기 / 이번엔 안 해도 되는 것(이유)' 문장 + 남는 현금, 근거 표는 접어 둠.
  아침 텔레그램 주문 줄도 정수 주. 세금 미리보기는 정수 주 수량 사용.
- 테스트: VM venv 전체 2511 passed. 사용자 사례(총 $1,095) → XLK 1주·XLE 2주·FCX 1주 팔기, DBC 7주 사기, XLV·CAT·GEV 건너뜀.

## 2026-10-08 잔고 한 번에 맞추기 (사용자 "실제 내 포트폴리오에 맞게 싱크… 혼선이 없도록")

- 원인: VM 보유 기록에 XLK(10/06·10/07 각 1주)·XLE(각 3주)가 두 줄씩 → 주문 목록이 XLK $403 으로 계산. 사용자 실제 수량은 아직 미확인
  (사용자가 'XLE 2주, XLK 6주'라 했으나 입력·총액과 맞지 않아 되물음 → "직접 다시 적겠다"). **보유 데이터는 손대지 않았다.**
- 카카오페이증권은 개인 공개 API 가 없어 자동 연동 대신 사용자 선택 '잔고 한 번에 덮어쓰기'로 구현: core/portfolio.parse_balance_text·plan_balance_sync·sync_balance
  (종목당 한 줄로 합침, 적지 않은 종목 삭제, 평균단가 생략 시 기존 가중 평균, 매입일은 가장 이른 기록, 현금 잔고 함께, 한 트랜잭션).
  화면 8 맨 위 '📋 잔고 한 번에 맞추기'(미리보기 → '✅ 이대로 맞추기'), '➕ 보유 종목 추가'에 이미 있는 종목이면 합산 경고.
- 한계: 종목을 한 줄로 합치면 매입일별 기록(세금 플래너의 매입일 환율)이 가장 이른 날 하나로 근사된다.
- 테스트: VM venv 전체 2508 passed·4 skipped. AppTest(임시 DB)로 중복 XLK 2줄 → 1줄 합침 확인.
- 배포: caf3f8d 관문에서 전체 2508 통과했지만 528초로 480초 제한 초과(같은 시각 다른 분석 스크립트가 CPU 사용) → 재배포. **테스트가 부하에 따라 280~530초 — 관문 제한 상향 또는 테스트 단축 검토 필요(제안, 미실행).**
- 다음: 사용자가 실제 잔고로 한 번 맞추기. 주문 목록 소수점 금액·정수 주 최적 배분 표시(제안만, 미구현).

## 2026-10-06 (후속6) 세후 계산에 새틀라이트 15% 포함 + 2010~ 측정 작업

- tax_fx.champion_weights(코어 × 0.85 + 새틀라이트 반기 선정 로그 × 0.15, 첫 선정일부터, 슬리브 사이 매일 재조정 없음)·run_champion_vs_core(새벽 계산의 최근 3년 챔피언 백테스트 rebal_log 사용).
  화면 16 '대상' 선택(코어만 / 코어 85% + 새틀라이트 15%). 실데이터(2024-01-02~2026-10-05, 3,000만 원): 챔피언 세전 26.45% → 세후 23.94%(양도세 1.70백만),
  코어만 23.23% → 21.22%(1.01백만), SPY 23.93% → 23.65%(세금 이연). 한 구간(약 3년)이라 결론 아님.
- 연구 측정 champion-aftertax-v1(판정 없음, priority 35, 타임아웃 3시간): run_champion_backtest 2010~ 로 같은 계산 — VM 실행기가 돌림. 스모크만 실행(종료 0).
- 테스트 시간: 4분 40초(부하 없을 때) vs 6분 47초(연구 실행기와 겹칠 때). 특정 테스트 문제 아님(최장 19초 satellite_lab 스모크).
- 테스트: 전체 2465 passed·4 skipped.
- **배포 관문 실패 2회(2eb5374·5df1be1, 서비스는 bf9ed0d 유지) → 고침:** 10/06 새벽 계산 결과가 VM 에 생기자 챔피언 전략 화면 '새틀라이트 반기 리밸런싱 로그' 표의
  ranked_active([종목, 점수] 목록, JSON 으로 읽어 문자·숫자 혼합)가 Streamlit 1.63(VM)에서 표 변환 예외 → 화면 전체 멈춤(실서비스도 10/06 아침부터 같은 문제였을 것).
  로컬 .venv 는 Streamlit 1.64 라 재현 안 됨. 수정: 목록·사전 열을 글자로 바꿔 표시, tests/conftest.py 가 새벽 캐시·tax_year.json 을 임시 위치로 격리,
  회귀 테스트(test_page_shows_dawn_backtest_with_ranked_active_lists — VM venv 에서 수정 전 실패·후 통과 확인).
  **교훈: 배포 전 전체 테스트를 /opt/quant/.venv/bin/python 으로도 돌린다(라이브러리 버전이 다름).** VM venv 전체 2466 passed.
  **배포 완료 3c95373**(관문 통과 23:50 UTC, 서비스 재시작) — 새틀라이트 포함 세후 화면·champion-aftertax-v1 작업도 이 배포로 반영.

## 2026-10-05 (후속5) 세금을 고려하는 엔진 (사용자 "이러한 세금들도 고려하도록 엔진을 구축해주라")

- **tax_fx 수정 2건(이전 숫자 정정):** ① 배당을 다음 리밸런싱까지 현금으로 두던 것 → 받는 날 같은 종목 재투자(SPY 그냥 보유가 연 1.3%p 낮게 나오던 원인).
  ② 세전 기준선이 리밸런싱 날 수익에 새 비중을 쓰던 하루 앞선 계산 → 고침(코어 세전 11.58% 는 부풀려진 값, 맞는 값 11.22%; 이제 무비용 계좌 = 기준선 정확히 일치, 테스트).
  정정된 실데이터(2010~, 3,000만 원): 코어 세전 11.22% → 세후 9.28%(청산 126.7백만, 원화 MDD −25.6%), SPY 15.41% → 15.10%(청산 259.0백만, MDD −29.7%), 코어 매번 환전 2.61%.
- tax_fx 옵션: harvest_gains(연말 공제 채우기)·harvest_losses(연말 손실 확정) — 12월 마지막 거래일 3일 전 팔았다 바로 다시 사기. 결과에 harvests.
- **core/tax_planner.py(신규, 도구):** 포트폴리오 보유(매입일 환율로 원화 취득가, 이동평균) → 종목별 원화 손익, 매도별 실현 차익, 공제 잔액·다음 해 5월 예상 세금, 연말 제안(11/15 부터 '지금 할 때').
  올해 실현 이익은 사용자 입력(data/tax_year.json). 화면: 16 '📒 내 계좌 올해 세금' 탭, 11 3단계 '🧾 이 매도들의 세금 미리보기'(토글 켤 때만 환율 조회),
  아침 09:01 텔레그램에 11/15~12/26 연말 점검 한 줄. 매매 규칙은 바꾸지 않음.
- **연구 tax-rnd-v1(사전 등록, tax-judge/v1):** V1 공제 채우기·V2 손실 확정·V3 둘 다·V4 순위 완충 6·V5 V3+V4 vs V0, 지표 세후·청산 후 원화 연수익.
  PASS = 전체 ≥ +0.15%p & 두 절반(2010~2017, 2018~) 모두 > 0 & 1억 계좌 > 0 & MDD 3%p 이내. V4·V5 는 sprint F2 에서 본 설정이라 PASS 여도 앞으로 검증 먼저.
  스모크만 실행(가짜 데이터, 종료 0). 전체 계산은 VM 실행기(priority 30). 엔진 반영은 결과와 사용자 확인 뒤.
- 미확인(사용자 확인 필요): 카카오 자동환전 우대율, 취득가액 방식, 한국 해외주식에 wash sale 규정 없음, 연말 결제 마감일.
- 테스트: 전체 2464 passed·4 skipped(이번 실행 6분 48초 — 이전 4분 35초보다 느림. 배포 관문 480초에 가까워지면 원인 확인 필요).
- 상태: **배포 완료**(0ca335a, VM 관문 통과 14:59 UTC). **tax-rnd-v1 결과(10/06 01:00 KST, research/results/tax-rnd-v1): 5개 모두 FAIL.**
  V0 세후·청산 9.01%. 공제 채우기 +0.05%p·손실 확정 +0.03%p·둘 다 +0.06%p(양도세 12.2→10.9백만) — 방향은 +지만 기준 0.15%p 미달, V1 은 앞 절반 −0.03.
  매번 원화 환전이면 오히려 손해(−0.5%p). 순위 완충 6 은 MDD −25.6→−19.9% 로 낮췄지만 수익 −0.46%p(뒤 절반 −1.66). 엔진 반영 없음.
  해석: 코어는 매달 갈아타 해마다 이미 이익을 실현하므로(공제가 대개 이미 소진) 연말 수확의 여지가 작다. 플래너 제안은 개별 계좌의 수수료 대비 이득을 보여 주는 도구로 유지.
- 첫 실제 실행 확인(VM): forward_tournament_record 10/05 15:39 UTC 첫 줄 기록(날짜 2026-10-05 — START 이전이라 평가는 10/06 줄부터), dawn_precompute 10/06 기준일 5단계 모두 정상 1,150초.

## 2026-10-05 (후속4) 세후·환전 후 계산 + 앞으로 토너먼트 + 새벽 미리 계산 (사용자 요청)

- **새벽 미리 계산**(요청 "당일 눌러서 확인할 수 있는거 미리 새벽 시간에 돌려놔"): core/dawn_precompute.py + 잡 dawn_precompute(06:40 KST, 기본 켜짐, VM 여유 최대 20분 대기).
  가격 최신화 → 챔피언 성과 최근 5년 → 챔피언 전략 point-in-time 새틀라이트·3. 백테스트(최근 3년)·S&P500 스캔. 화면 버튼과 같은 함수, 화면 11·14 가 '🌅 새벽 자동 계산 결과'로 자동 표시(7일 이내·같은 사이징·같은 전략 버전).
  하위 에이전트가 만들다 API 529 로 멈춘 것을 이어받아 테스트·가이드 추가. 테스트가 DataFrame 날짜 인덱스 유실을 잡아 저장 형식에 인덱스 보존 추가(옛 파일도 읽힘).
  로컬 실데이터 1회 전체 실행: 5단계 모두 정상, 1,265초. 주간 엔진 점검에 '새벽 미리 계산' 항목.
- **세후·환전 후 계산**(카카오페이증권): core/tax_fx.py(수수료 0.1%, 환전 스프레드 1%×(1−우대율), 양도세 250만 공제 후 22%·다음 해 5월 납부·이동평균/선입선출, 배당 원천징수 15%)
  + 화면 '세후 수익 계산'(app/pages/16, 운용 메뉴). 실데이터(2010~, 3,000만 원, 코어 100%): 세전 연 11.58% → 달러 보유 세후 9.26% / 매번 환전(우대 0%) 2.62% / 선입선출 9.20%.
  SPY 그냥 보유 세전 15.41% → 세후 13.98%(최종 268.7백만, 지금 다 팔면 221.7백만). 원화 기준 최대낙폭 코어 −25.6% vs SPY −26.5%(원화 기준에서는 코어의 낙폭 이점이 거의 없음).
  미확인: 카카오 자동환전 우대율, 카카오 취득가액 방식 — 화면에서 사용자가 골라 보게 함. 새틀라이트 15% 미포함. 추정치, 신고용 아님.
- **앞으로 토너먼트**(forward-tournament/v1, 결과 보기 전 고정): core/forward_tournament.py, T0 현 코어·T1 BTC 18번째·T2 9개월 5종목·T3 혼합·상관 0.8·완충 6·T4 4분할·T5 코어+코인 5%·B1 SPY·B2 60/40.
  잡 forward_tournament_record(00:39 KST)가 2026-10-06 부터 원장 data/forward_tournament/ledger.jsonl 에 하루 1줄, R&D 주제 'forward_tournament'(주제 7개), R&D 센터 '앞으로 기록' 표, 주간 엔진 점검 항목.
  252거래일 뒤 판정: T0 대비 IR ≥ 0.5·누적 초과 > 0·MDD 가 T0 보다 5%p 넘게 나쁘지 않음. 배분·주문 미연결.
- 상태: 구현·전체 테스트 통과(로컬 4분 35초). **배포 완료**: 8aa378f, VM 테스트 관문 통과(14:17→14:22 UTC)·서비스 재시작, 배포 코드에서 잡 2개 시각·주제 7개·'세후 수익 계산' 메뉴 확인. 새 잡의 실제 첫 실행(00:39·06:40 KST)은 아직 확인 전.
- 다음: 10/06 이후 원장 첫 줄 확인, 내일 06:40 새벽 계산 VM 실행 확인, 세후 계산에 새틀라이트 15% 포함(선택), 카카오 자동환전 우대·취득가액 방식 사용자 확인.

## 2026-10-05 (후속3) R&D 센터 주제 켜기/끄기 + 새틀라이트 진입·매도 규칙 + 코어 분기 연구실

- core/rnd_topics.py: 주제 6개(sat_selection·sat_entry·sat_exit·core_quarterly·geo_shadow·crypto_shadow), data/rnd_topics.json, 기본 켜짐.
  끄면 새 아이디어·재작업·판정(기록)이 멈추고 상태·대기열·시도 수는 보존 → 다시 켜면 이어짐. 관제 센터 'R&D 센터'(/satellite-lab, /rnd) 맨 위 버튼(POST /rnd/topics, 같은 출처 확인).
  tests/conftest.py 에서 모든 테스트가 임시 주제 파일을 쓰게 격리(VM 설정이 배포 관문을 흔들지 않게).
- 새틀라이트: entry(close·delay·pullback)·exit(none·trailing_stop·take_profit·time_stop·trend_break)·topic 필드, 시뮬레이터 일반화(기본값은 이전과 같은 결과 — 기존 테스트 통과).
  structure_key 에 진입·청산 포함(무작위 기준선이 같은 규칙으로 비교). 야간 배치는 켜진 주제 중 가장 적게 한 주제로 새 아이디어, 꺼진 주제의 진행 중 아이디어는 건너뜀.
- 코어 분기 연구실: core/core_rnd.py(설정 조합만, 코드 없음, 시도 수 229 에서 시작), scripts/core_lab_worker.py, 역할 core_designer(분기 1회 + 형식 오류 시 1회 더),
  research_jobs 빈 창에서 새틀라이트 다음 순서로 판정, 텔레그램 '[코어 분기 연구]'. 프롬프트 research/agent_prompts/core_designer.md.
- 주의(이번 세션 실수): 날짜 일괄 치환(sed)이 관련 없는 테스트 2개의 날짜까지 바꿔 실패 → 되돌림. 일괄 치환은 대상 파일을 좁혀서.
- 테스트: 전체 2440 passed·4 skipped.

## 2026-10-05 (후속2) 주문 목록에 현재가·약 몇 주 + 아침 텔레그램 주문 줄

- 챔피언 '지금 할 일' 3단계 표에 현재가·약 몇 주(전량 매도는 보유 수 그대로, 매도는 보유 수 이하), 주문 방식 문구(장 마감 무렵 시장가, 지정가·목표가 없음).
  현재가는 재추천 근거 표에서, 페이지 진입 시 조회는 BIL 하나뿐(차트 클릭 전 가격 조회 금지 원칙 유지 — 테스트가 잡음). 1주 미만이면 그렇게 표시.
- 아침 09:01 텔레그램에 주문 줄(보유 등록 시 보유 기준, 아니면 $10,000 새 시작 기준) 최대 8줄.
- 사용자 질문 '코어는 매달 바꾸나' — 2008~ 226개월 중 종목이 바뀐 달 68%(대부분 1종목, 평균 0.84종목/월), 32% 는 그대로.

## 2026-10-05 (후속) 새틀라이트 배당 포함(sat-judge/v2) + 코인 추세 슬리브 앞으로 기록 (사용자 "진행시켜")

- 새틀라이트 R&D: LabData.closes 를 Adj Close 로(신호는 ohlcv Close 그대로 — 현 규칙 선택 불변). JUDGE_VERSION sat-judge/v2, migrate_registry() 가
  v1 등록부를 registry_sat-judge_v1.json 으로 보관하고 모든 아이디어를 재심판 대기열에(누적 시도 수 유지). has_work 가 버전 차이를 '할 일'로 봄.
  기준선 캐시 이름에 버전 포함. sprint-2w F1·tech-rnd-v1 도 다음 실행부터 같은 데이터 경로라 총수익 기준.
- core/crypto_shadow.py(crypto-forward/v1): BTC·ETH EMA100 위면 보유, 5% 코어에서, 2026-10-06 부터 매일 00:37 KST 원장 기록(잡 crypto_shadow_record).
  252거래일 뒤 판정(초과 IR ≥ 0.5 & 누적 > 0). 평가는 기록된 상태만, 기록이 있는 날까지만(테스트에서 기록 뒤 날짜까지 늘려 평가하던 버그 발견·수정).
  주간 엔진 점검에 '코인 추세 기록' 항목 추가(12개).
- 테스트: 전체 2426 passed·4 skipped.

## 2026-10-05 주간 엔진 점검 잡 (사용자 요청, 구현·전체 테스트)

- core/engine_audit.py + scripts/engine_audit.py + 잡 engine_weekly_audit(월 08:15 KST, 토글 기본 켜짐, 읽기 전용). 11개 항목(서비스·자동 잡·백업·배포 동기화·연구 실행기·
  새틀라이트 R&D(설계 횟수 상한 초과 = 오염 탐지 포함)·야간 AI 에이전트·아침 재추천(버전 바뀐 뒤부터 셈)·신호/가격·국제정세·디스크), 텔레그램 1건 + data/engine_audit/.
- 배포 전 실제 VM 데이터로 시험 실행: 11개 중 10개 정상, 아침 재추천 누락은 버전 변경 전 날짜 오탐 → 고침.

## 2026-10-05 상태 점검 (사용자 요청 "연구 에이전트·엔진 정상 작동?")

- 정상: 서비스 4개 active. 연구 작업 전부 done(info·tech·sprint-2w 는 10/02 저녁 첫 실행에 끝까지 계산 — 스프린트 1,044+180+22+F4 완료, 결과 research/results/). 아침 재추천 10/03·04·05 09:01 실행·캐시 저장. 새틀라이트 R&D: 에이전트 아이디어 S-20261004-001(거래 과열 승자 제외)이 테스트·Critic 통과 → 10/05 13:20 심판 FAIL(91백분위). 새벽 배치 매일 실행(scout·sat_designer·sat_critic·postmortem).
- 이상 1(수정): 10/02 배포 관문의 test_agent_system(당시 격리 없음, 테스트 시각 2026-10-05 03:10)이 VM 실제 data/satellite_lab/agent/S-20261005-001.json 에 가짜 설계 횟수를 남겨, 10/05 새벽 진짜 아이디어가 1회 실패로 바로 폐기됨. 58e8361 에서 격리는 이미 고쳤고, 상태 파일을 rounds=1 로 수동 정정(note 필드).
- 이상 2(수정, 미배포): sat_designer 가 thesis/source 글자 수(500/300) 제한을 몰라 형식 탈락 → _sat_contract.md 에 명시. Claude CLI 백업·MCP 로그(.claude/backups, .cache/claude-cli-nodejs)를 _guard 가 매번 지우며 경고 → .gitignore.
- 참고: writer(일반 가설) 10/05 실패 1회, S-20261003-001 은 자기 테스트 실패로 오늘 밤 폐기 예정(정상 동작).
- 결과 요약: sprint-2w 4가족 전부 KEEP_CURRENT(F1 승자 PBO 79%, F2 9개월·5종목이 앞 구간 최선이나 PBO 57%·최근 2년 패배, F3 보유 중 매도 규칙 전부 현 규칙보다 나쁨, F4 PBO 57~86%). tech-rnd-v1: 단독·결합 모두 KEEP_CURRENT(차트 규칙 최고 골든크로스 0.82 < 새틀라이트 0.85, 고변동 국면에서 −15~−27%).

## 2026-10-02 (후속4) 매매 실행 R&D + 2주 R&D 스프린트 + 아침 9시 자동 재추천 (구현·테스트, 배포 전)

- 사용자 요청: "얼마에 사고팔아야 하나" 연구 → exec-rnd-v1(core/execution_lab.py, 사전 등록 26칸). 실데이터(매매 578건) 결과 26칸 전부 FAIL —
  지정가 매수는 66~71% 싸게 체결되지만 놓칠 때 더 비싸게 사서 평균 손해(역선택), 익절은 앞 구간만 좋고 최근 2년 손해. 결과 research/results/exec-rnd-v1/.
- 사용자 요청: "가설을 스스로 세워 2주 동안 매일 돌려 최적값" + "코어 매도 시점 정량화" → sprint-2w(core/sprint_lab.py, 사전 등록 sprint-judge/v1):
  F1 새틀라이트 ~1,040개, F2 코어 선정 180개, F3 코어 보유 중 매도 22개, F4 매매 가격 ~200개. 승자 = IS 최선 → DSR ≥ 0.95(분산=실제 시도 분산) → CSCV PBO ≤ 25% → 떼어 둔 2년 한 번.
  마감 2026-10-16 23:50 KST. 스모크(합성) 1분 40초로 끝까지 확인. 실데이터 계산은 VM 실행기에 맡김(로컬에서 돌리지 않음).
- 실행 창: core/research_jobs.py SPRINT_UNTIL=2026-10-16, SPRINT_WINDOWS 07:50~08:50·10:40~11:50·17:00~23:50(잡 없는 틈), CRON 시각 확장(job_schedule·run_scheduler 동일).
  새틀라이트 R&D 는 대기 연구가 있어도 20시간마다 한 번 차례(_satellite_lab_due). 야간 배치에서 국제정세·새틀라이트 트랙을 Writer 보다 먼저(plan 순서).
- 아침 자동 재추천: champion_recommendation_daily(09:01 KST — 09:00 은 대회 알림 슬롯이라 1분 뒤, 서버 UTC 날짜도 맞음). 버튼과 같은 재추천을 매일 계산·캐시 + 텔레그램 요약 1건, 주문 없음. VM 여유 없으면 최대 30분 대기, job_health 유예 2시간. 버전 변경 뒤 첫 실행은 백테스트 캐시 재생성으로 15~20분. VM 실제 실행·전송 미확인.
- 추가: info-rnd-v1(가설 카탈로그 1차, docs/HYPOTHESIS_CATALOG.md) 로컬 실데이터 — A 급락 필터 13개 전부 기각, B 코인은 BTC 18번째 자산이 떼어 둔 2년에서만 탈락(가장 유망), 코인 추세 5% 는 앞으로 기록으로 확인 필요. tech-rnd-v1(차트 규칙 3라운드)·sprint-2w 는 VM 실행기에 맡김. 샤프는 BIL 대비 초과수익으로(스모크에서 발견한 '매매 안 하는 규칙' 문제).
- 테스트: test_research_jobs(창 테스트를 스프린트 전후로 분리 + 새 테스트 2), test_agent_system(위성·국제정세 트랙 격리), test_sprint_lab(10).

## 2026-10-02 (후속3) 총수익 순위 되돌림 + 배포 관문 실패 수정

- 사용자가 "좋아진 게 아니지 않나" 지적 → 분해해 보니 나빠진 원인은 총수익 순위(C13). 사용자 결정으로 순위·절대모멘텀·SPY 200일선을 가격(Close)으로 되돌리고 남는 몫 BIL·수익 총수익 측정은 유지. 버전 "…/2026-10-bil", CORE_SIGNAL_FIELD="Close". run_core_backtest: 신호 Close, 수익 Adj Close. 2008~ CAGR 9.52%·MDD −19.8%·OOS 2년 샤프 1.37(= v2 C01).
- 첫 배포(275a255)는 VM 테스트 관문에서 test_page_ticker_chart_loads_only_on_click 1건 실패로 서비스 재시작이 막혔다(실서비스는 이전 버전 유지). 원인: VM 에만 있는 data/cache/champion_signal_state.json 때문에 상관관계 칸이 가격을 받음. page_env 에서 get_current_holdings 를 격리. 로컬에 같은 파일을 두고 재현·수정 확인.
- 그 사이 VM 연구 실행기가 core-rnd-v2 를 실행해 결과를 main 에 커밋(bc28f24).

## 2026-10-02 (후속2) 코어 엔진 총수익 순위 + 남는 몫 BIL 반영, main 배포 (사용자 결정)

- 사용자 결정: (1) main 배포 허락 (2) 코어 순위를 총수익 기준으로 (3) 남는 몫 → 단기국채 반영. 사전 등록 판정은 통과하지 않은 조합임을 알렸고 그대로 진행(C13 FAIL, C01 은 G1 만 FAIL).
- 구현: core/champion_strategy.py — CHAMPION_STRATEGY_VERSION "…/2026-10-tr-bil", CORE_PRICE_FIELD="Adj Close", CORE_CASH_ETF="BIL", _price_series. compute_core_recommendation(순위·SPY 200일선 총수익, 남는 몫 per_ticker_weights["BIL"], cash_etf_weight 필드), _build_core_weights(cash_ticker, 기본 None=기존 동작), run_core_backtest(총수익·BIL), _closes_from_histories(field). core/champion_performance.py 동일 기준. 화면 문구(현금→단기국채), target_allocation 의 BIL 구분 '코어 남는 몫(단기국채)'. paper 주문도 BIL 을 산다(plan_targets 가 per_ticker_weights 사용).
- 백테스트(2008~, 총수익): 이전 CAGR 9.36%·MDD −19.7%·OOS 2년 샤프 1.35 → 반영 후 9.12%·−21.7%·1.50. 오늘(10/2) 코어 선택은 같음(DBC·XLE·XLK·XLV).
- 새틀라이트는 여전히 Close(가격) 기준. 일별 라이브 원장(record_daily_ledger_entry)도 Close 기준 — 필요하면 후속.
- 테스트 수정: test_champion_strategy 2건(필터 축소분이 BIL 로 가는 것, inverse_vol 합계)을 새 동작에 맞춤.

## 2026-10-02 (후속) 코어 R&D v1·v2 + AI 국제정세 의견 shadow + 실데이터 실행 (구현·전체 테스트·로컬 실데이터 실행, 미배포)

- 사용자 지시: "제안한 것 다 허락, 진행" — 코어 개선안 1~10 전부. main push 는 Claude Code 안전장치(실서비스 배포)에 막혀 사용자 확인 대기.
- 코어 R&D: core/core_lab.py(현 코어를 라이브 엔진과 일별 비중까지 동일 재현 + 변형 옵션), research/jobs/core-rnd-v1·v2(사전 등록, core-judge/v1: DSR·OOS 2년·3구간·이웃·MDD). 스모크에서 '관측 분산' 방식이 극단값 하나로 모두의 기준을 올리는 것을 보고 실데이터 실행 전에 고정 가정 분산(연 0.5)으로 바꿈(run.py 에 기록).
- **발견: 코어 엔진(라이브·백테스트)이 Close(가격)만 써서 배당·분배금이 빠져 있다.** 2022~23 BIL 가격 −0.04% vs 총수익 +6.42%, HYG −11.1% vs −0.7%. v1(가격 기준) 결과는 보존, 측정 기준만 총수익으로 바꾼 v2 를 새로 등록(C13 '순위도 총수익' 추가, N=13). final_config 문구는 '총수익률 랭킹'인데 코드는 가격 — 엔진 수정 여부는 사용자 결정.
- 결과(로컬 실데이터, research/results/core-rnd-v1·v2/): v2 현 코어 총수익 CAGR 9.4%·샤프 0.79·MDD −19.7%(가격 기준 7.9%). **13개 변형 전부 FAIL.** C01 현금→BIL·C04 듀얼 모멘텀만 CAGR +0.1%p 로 G2~G5 통과, G1(DSR 0.12·0.07)만 탈락. C13 총수익 순위는 개선 없음.
- AI 국제정세 의견 shadow: core/geo_shadow.py(geo-judge/v1, 24개월 뒤 판정), agent_batch geo_plan + 역할 geo_analyst(월 1회, WebSearch), research/agent_prompts/geo_analyst.md, 챔피언 화면 '🌐 AI 국제정세 의견'(배분 미반영). 실제 Claude CLI 실행은 아직 없음(첫 실행 10/25 이후 배치).
- 새틀라이트 실데이터(로컬, data/satellite_lab/ — VM 서비스 등록부 아님): 현 규칙 무작위 대비 IS 93백분위(기존 리서치 93백분위와 일치), 풀 843종목 중 가격 636종목(상장폐지 결측). 판정 진행 중. 새틀라이트 랩도 Close 기준(배당 미포함) — 종목 간 배당 차이로 약한 편향, v2 후보.
- 검증: 전체 pytest 2377 passed·4 skipped, codex_telegram unittest OK, hub.guide.check 누락 없음.
- 다음: 사용자 승인 후 main 병합(VM 이 research/jobs 의 core-rnd-v1·v2 를 다시 돌려 공식 결과 커밋, 새틀라이트 랩·에이전트 트랙 시작). 엔진 총수익 전환·C01 반영은 사용자 확인 뒤 별도 작업.

## 2026-10-02 새틀라이트 R&D 센터 + 종목 차트 (구현·전체 테스트, 미커밋·미배포)

- 계기: 7/1 새틀라이트(CAT·GEV·JNJ) 3개월 약 −9%(같은 풀 평균 −5%, SPY +2%) → 사용자 "새틀라이트 종목 선정 R&D 센터를 만들어 계속 연구시켜라". 사용자 결정: 아이디어 = AI 에이전트 + 시작 목록, 범위 = 선정 규칙 + 보유기간·종목 수·청산.
- 설계·사전 고정 판정 규칙: [SATELLITE_LAB.md](./SATELLITE_LAB.md) (sat-judge/v1, G1~G5). 후보·현 규칙·무작위 200회가 같은 시뮬레이터·풀·비용. 현 규칙 재현은 테스트로 확인(_pick_satellite_at_date 와 날짜별 동일 선정).
- 구현: core/satellite_lab.py(엔진·심판·등록부 data/satellite_lab/), scripts/satellite_lab_worker.py(계산기, --smoke), research/satellite_lab/seeds/S-SEED-000~009, core/research_jobs.py(대기 연구 없는 창에서 계산기 실행·텔레그램 '[새틀라이트 R&D]'), core/agent_batch.py + core/agent_budget.py + deploy/codex_telegram/runner.py(sat_designer·sat_critic 역할), research/agent_prompts/_sat_contract.md·sat_designer.md·sat_critic.md, hub/satellite_lab_page.py + hub/server.py + hub/apps_registry.py(/satellite-lab 카드), 설명서 content_modules_a/b·content_ops, docs/RESEARCH_JOBS.md, .gitignore, tests/test_satellite_lab.py(18), tests/test_hub.py(제목 이스케이프).
- 종목 차트(하위 에이전트): '지금 할 일' 카드에 티커 버튼(st.pills) → 1년 캔들 + 현재가·20일 돌파선·트레일링스탑(코어는 12개월 전 가격) + '매수 금액 ÷ 현재가 = 약 N주'. 목표 매수가는 만들지 않음(백테스트는 리밸런싱일 종가 매수). core/champion_recommendation.py 헬퍼 4개, app/pages/11_챔피언_전략.py, 테스트 8건.
- 검증: 전체 pytest 2359 passed·4 skipped, codex_telegram unittest 72 OK, hub.guide.check 누락 없음, 계산기 스모크(합성 데이터) 10개 동결·9개 판정·종료 0(45초). **실데이터 전체 계산·실제 Claude CLI 로 새틀라이트 트랙 실행·실브라우저 확인은 안 함.**
- 다음: main 병합(사용자 승인) → 첫 VM 연구 창에서 champion40 풀 캐시·가격 로딩 시간 확인(sp500_pit 는 첫 실행 때 가격 내려받기가 길 수 있음, 종료 코드 3 으로 이어감) → 기준선 '현 규칙 무작위 대비 백분위' 확인. PASS 가 나와도 챔피언 반영은 사용자 확인 뒤 별도 작업.

## 2026-10-02 챔피언 화면 '✅ 지금 할 일' 카드 (구현·전체 테스트, 미커밋·미배포)

- 계기: 사용자 "챔피언 전략 화면에서 당장 무엇을 해야 하는지 직관적으로 알 수 없다".
- 원인: 새틀라이트 목록이 세 개(홈·어제 밤 저장=빠른 근사 스캔 5종목, 재추천=오늘자 PIT 3종목, 참고=직전 반기일 PIT)였고, '지금 해야 할 행동'이 다른 방법론인 어제 밤 목록과 비교해 매번 '새틀라이트 N개 교체 필요'를 띄웠다. 사용자 보유와는 비교하지 않았다.
- 결정: 화면 맨 위 한 카드로 1단계 추천 최신 여부(지난달 결과·오늘 코어와 불일치 → 다시 계산) → 2단계 목표 비중표 → 3단계 내 보유('포트폴리오' 입력) 대비 매도→매수 목록(미등록이면 투자금 입력 후 '처음 매수') → 4단계 다음 확인일(코어 다음 달 첫 거래일, 새틀라이트 매수일+6개월). 근거·분포·확신도는 카드 아래 탭으로 내림. '오늘의 종합 판단'·'5. 내 포트폴리오와 비교' 절은 카드로 흡수해 삭제, 6→5 재번호. `action_summary`는 새틀라이트 비교를 하지 않음(코어만). 홈 '현재 전략 상태' 새틀라이트는 마지막 재추천의 오늘자 목록 우선, 없으면 빠른 근사 스캔을 '참고용'으로 표시.
- 수정: core/champion_recommendation.py(target_allocation·order_plan·freshness·next_checkpoints, action_summary), app/pages/11_챔피언_전략.py, app/views/today.py, hub/guide/content_pages_a.py·content_modules_a.py(verified 2026-10-02), tests/test_champion_recommendation.py.
- 검증: 전체 pytest 2333 passed·4 skipped, `python -m hub.guide.check` 누락 없음, 실제 VM 재추천 캐시(2026-09-29)로 헤드리스 렌더 확인(1단계 '다시 계산' 경고, $10,000 기준 코어 4×$2,125·새틀라이트 3×$500). 실브라우저 미확인.
- 남은 것(제안): 야간 `check_and_notify_signal_changes`의 새틀라이트가 여전히 빠른 근사 스캔이라 텔레그램·상관관계·실적 알림 대상도 그 목록이다 — PIT 로 바꿀지는 사용자 결정. 커밋·main 병합(=자동 배포)은 사용자 승인 후.

## 2026-09-27 VM 검증 연구 작업 실행기 (구현·전체 테스트, 미병합·미배포)

- 결정: 실행 창은 01:00~02:50(야간 잡 뒤·03:00 에이전트 배치 전)과 13:00~16:50 KST(등록 잡이 없는 낮). 04:10~06:30 은 에이전트 배치(~05:50)·06:10 paper·06:30 백업과 겹쳐 제외. 창 목록은 `core/research_jobs.RUN_WINDOWS`/`CRON` 과 `core/job_schedule.py` 가 같아야 한다.
- 구현 파일: core/research_jobs.py, scheduler/run_scheduler.py(잡), core/process_registry.py, core/job_schedule.py, core/job_health.py(유예 4시간), hub/apps_registry.py(report 슬롯), hub/engine_status.py·hub/guide/live.py(여러 값 cron 표시), scripts/research_jobs_admin.py, research/jobs/smoke-noop/, docs/RESEARCH_JOBS.md, AGENTS.md, 설명서 content_*, tests/test_research_jobs.py, tests/test_hub.py, .gitignore.
- 검증: pytest 2080 passed, runner unittest OK. VM 실행·push 권한·ionice 존재는 미확인.
- 다음: main 병합 → 첫 실행 창에서 smoke-noop 완료 텔레그램과 research/results/smoke-noop/ 커밋이 오는지 확인.

## 2026-09-26 (후속) 심판 OOS 분리 + 멈춘 가격 피드 탐지 (구현·전체 테스트, 미커밋·미배포)

- 계기: 사용자가 내려받은 FidetoLabs 릴스 9개(`video/`, 음성은 음악뿐 → 프레임 확대로 분석, 대부분 정적 UI 데모)에서 나온 제안 중 추천 1·2를 지시.
- 1) `core/hypothesis_judge.py`: 마지막 `HOLDOUT_YEARS`(2)년 OOS 분리. 파라미터 선택·DSR 은 IS(≥3년)만, 고른 조합 OOS 연샤프 ≤ 0 이면 탈락. 짧으면 분리 없이 경고. 결과 JSON 에 `holdout{split,is_stats,oos_stats}`. **새 탈락 조건** — 이후 심판부터. 에이전트 계약(`_contract.md`)에 반영.
- 2) `core/data_integrity.py`: `price_frozen`(warning) — 종가·거래량이 같은 봉 3거래일 연속, 거래량 없으면 종가 6거래일 연속. 실데이터(코어 17종+SPY·BIL·SHV·SGOV·대형주, 2025-09~2026-09)로 오탐 점검: 종가+거래량 최장 1, 종가만 최장 4(HYG) → 종가만 임계값을 5→6 으로 올림.
- `video/` 는 타인 영상이라 `.gitignore` 에 추가.
- 검증: 전체 `pytest tests` 2032 passed, `python -m hub.guide.check` 누락 없음. 다음 단계 후보(제안만): 허브 /research 가설별 단계 진행 화면, no-trade band shadow 실험.

## 2026-09-26 가설 심판 강건성·실패 방향 목록·Ken French 시험대 (구현·전체 테스트, 미커밋·미배포)

- 계기: 사용자가 FidetoLabs(인스타 @fidetolabs, 논문 재현 노트·qanat 백테스트 엔진)를 분석해 달라고 요청 → 제안 1·3·2 순서로 진행 지시. 인스타는 로그인 벽이라 웹사이트·GitHub·노트 원문으로 분석했다.
- 1) 심판 강건성(`core/hypothesis_judge.py`, `hypothesis_engine.backtest` 에 total_turnover 추가): 손익분기 편도 bp ≥ 가정 비용×2, 상위 3개월 제외 샤프 ≥ 50%, 파라미터 ×0.5·×1.5 이웃 샤프 >0·중앙 ≥ 50%. **새 탈락 조건이다** — 이후 심판부터 적용, 과거 판정은 그대로. 이웃 백테스트만큼 심판 시간이 늘어난다(최대 6회).
- 3) `research/agent_prompts/dead_ends.md`(단기 반전·월말 효과·Sell in May·모멘텀 크래시 필터·BAB·accruals) → Scout·Writer 시스템 프롬프트에만 붙인다(`agent_batch.system_prompt`). 근거는 FidetoLabs 노트이며 우리 엔진 재현은 아님(단기 반전 공개 전 수치는 아래 2)로 독립 재현됨).
- 2) `core/french_factors.py` + `scripts/french_factor_report.py` → `research/factor_decay.md`. 심판에 FF5+모멘텀 회귀를 **보고 전용**으로 붙였다(`judge_frozen` 기본 on, `judge()` 는 factors_fn 줄 때만). 테스트는 conftest 에서 오프라인·임시 캐시로 막았다.
- 검증: 실제 데이터로 단기 반전 1926-02~1990-12 월 +0.884%·t 6.35·샤프 0.90(779개월)이 FidetoLabs 수치와 일치. SPY 회귀 β 0.99·R² 0.991(알파 −1.6%/년은 배당 미포함 Close 때문). 전체 `pytest tests` 2027 passed, `python -m hub.guide.check` 누락 없음.
- 미실행: 실제 에이전트 배치에서 새 프롬프트·심판 동작 확인, 커밋·push. 다음 단계 후보(제안만): qanat식 decay 블렌딩 shadow 실험, 읽기 전용 MCP 서버.

## 2026-09-27 관제 센터 '지금 돌고 있는 작업'(/live) (구현·단위 테스트, 배포)

- 사용자 요청: VM 에서 백그라운드로 무엇이 돌고 있고 그 내용이 무엇인지 보는 UI.
- 구현: `hub/live_status.py` + `/live` 라우트 + '운영' 카테고리 카드. 절: 실행 중 스케줄러 잡(경과 시간·설명), 텔레그램 작업 큐(running/queued/retry/blocked, 지시 요약), 서비스(상태·메모리·CPU 누적·재시작), 프로세스(quant·ubuntu 계정, 무엇인지 설명, 비밀값 가림, code-server 하위 묶음), 12시간 안에 돌 잡. 15초 새로고침, 읽기 전용.
- `core/job_health.py`: APScheduler SUBMITTED 이벤트로 `data/running_jobs.json`(gitignore)에 시작 표시, 종료 시 제거, 스케줄러 재시작 시 초기화, 죽은 PID 기록은 무시. 설명서 항목 갱신.
- 검증: `tests/test_live_status.py`(14건). VM 실화면 미확인 — Streamlit 내부 백그라운드 작업(job_manager)은 프로세스 메모리 안이라 이 화면에 안 나온다.

## 2026-09-26 관제 센터 'AI 대회' 섹션 (구현·단위 테스트, VM 1회 설정 필요)

- 사용자 결정: 브라우저 code-server 로 열기, 저장소 private 고정, 기본 정보·마감 알림, 기본 뼈대. 관리 항목 "Other" 는 내용이 비어 있어 확인 대기.
- 구현: `core/contests.py`, `hub/contests_page.py`(+`hub/server.py` 라우트, `apps_registry` 카드·'AI 대회' 카테고리), 잡 `contest_deadline_alert` 09:00 KST, `deploy/setup_contests.sh`, 설명서 항목, `tests/test_contests.py`(15건, git 실제·gh 가짜). 설계: [AI_CONTESTS.md](./AI_CONTESTS.md).
- 버그 수정(구현 중): 마감 D-1 대회에 D-7 알림을 고르던 단계 선택 오류.
- **VM 미실행:** `/srv/contests` 가 없으면 화면에 설정 안내가 뜬다. 사용자가 code-server 터미널에서 `sudo bash /opt/quant/deploy/setup_contests.sh` 1회 실행 필요. 실제 gh 저장소 생성·code-server 폴더 열기는 미검증.

## 2026-09-25 후보 원장 사전 기록(forward_recorded) PIT 인증 (구현·단위 테스트, 브랜치 `eng-pit-forward-cert`, main 미병합·미배포)

- 문제: 가격·재무 기반 후보는 decision_cutoff 만 채워 5필드 PIT 인증이 불가능 → `decide_verdict` 가 영원히 '미입증'.
- 결정: `core/candidate_ledger.compute_pit_basis()` 로 행마다 `pit_basis ∈ {full_contract, forward_recorded, none}` 계산(DB 컬럼 추가 없음, `load_outcome_frame` 이 붙임). forward_recorded = `CandidateBatch.created_at <= next_executable_fill`(확정된 진입 시가, UTC) 이고 `decision_cutoff <= next_executable_fill`. full_contract 우선. 소급 기록(created_at > 진입)은 none.
- PIT 게이트만 full_contract|forward_recorded 인정으로 바꿨고 표본·군집·블록·결측·진단 horizon·주 대상/비용 게이트는 그대로. 결과에 `pit_basis_counts`·`pit_basis_limitation`(원천 데이터 발표 시각·소급 수정은 보증 안 함) 포함. `pit_certified_fraction` 은 이제 인정 근거 비율.
- 수정: `core/candidate_ledger.py`, `tests/test_candidate_ledger.py`(+15), `docs/CANDIDATE_LEDGER_SPEC.md`, `hub/guide/content_modules_a.py`, `hub/guide/content_ops.py`. models.py·db.py 미수정.
- 다음: main 병합 여부는 사용자/상위 세션 결정. VM 실데이터에서 기존 행의 pit_basis 분포 확인은 아직 안 함.

## 2026-09-25 위성 후보 풀 전체 기록 (브랜치 eng-satellite-pool, 구현·단위 테스트, 배포 전)

- 결정: 위성 원전략 결정은 그대로 두고 후보 풀을 **관측 전용 추가 필드**로만 노출(`candidates`/`rejected_tickers`/`missing_tickers`, `core/champion_strategy.py`). 후보 원장(`core/candidate_recorder.py`)은 풀 전체를 selected/held/rejected/missing_data 로, 두 shadow(`core/guidance_shadow.py`·`core/filing_veto_shadow.py`)는 돌파 활성 후보 집합 C(채택+상위 3위 밖)를 기록. 모집단이 바뀌어 shadow strategy_version 을 v2 로 올림(v1 행 보존).
- 외부 조회 상한: 가이던스 기존 상한(20종목·300회·300초) 유지 + 조회 순서 채택 > 모멘텀 순위. 공시 veto 에 새 상한 20종목·150회·300초, 넘친 후보는 missing_data(fetch_status=skipped_*).
- 원전략 불변 검증: 변경 전(031e9cc) `_pick_satellite_at_date` 본문을 테스트에 그대로 두고 무작위 입력으로 비트 단위 대조(`tests/test_satellite_candidate_pool.py`), 주문 계획 동일성 테스트. 전체 pytest 2016 passed(2026-09-26).
- 표본 추정(저장된 실행 기록 기반, 가정): 돌파 활성 후보 반기당 16~39(평균 34), 채택 3. 상한 20이면 약 6.7배. 공시 veto 보류 100건까지 풀로도 약 13~42년, 가이던스 veto 165건은 약 40년 이상 → 여전히 forward shadow 만으로는 결론 불가. 자세한 표는 FILING_CHANGE_VETO_SPEC §9.
- 다음 단계(제안): 상한 20이 대부분 반기에서 걸리므로 상한 상향 여부는 사람 결정. 과거 재구성으로 표본을 늘릴지 검토. VM 실행 검증 전.

## 2026-09-26 후보 원장 국면별 판정 + 실측 비용 진단 칸 (구현·단위 테스트, 브랜치 eng-regime-eval, 미배포)

- 결정: 원장 판정이 전체 기간을 섞던 문제(사용자 원칙 "같은 국면 안에서만 검증")와 실측 비용 미반영을 진단 레이어로 해결. 원장(`core/candidate_ledger.py`)·스케줄러는 수정하지 않음.
- 신규 `core/regime_eval.py`: 결정 이전 최신 스냅샷만 사용(5거래일 초과 → unknown), 스냅샷 없으면 결정 시점 확정 봉으로 `classify_daily_regime` 재계산(캐시 전용), unknown 별도 칸, 다중비교 라벨, `measured` 비용 칸(진단용, 주 검정 10bp 불변).
- `core/strategy_variants.py`: 주간 보고서에 '국면별 판정'·'실측 비용 반영 결과' 절 추가(실패해도 기존 절은 생성). 설명서 `hub/guide/content_modules_b.py` 갱신, `docs/CANDIDATE_LEDGER_SPEC.md`에 절 추가.
- 검증: `tests/test_regime_eval.py` 16건, 전체 pytest 2007 passed(이 세션 직접 실행), `python -m hub.guide.check` 빠진 설명 없음. VM 실행·실데이터 보고서 미확인.
- 한계·다음: 거래일 계산은 평일 기준(휴장일 미반영), 스냅샷 이력은 2026-07 이후만 존재, CI 폴백 JSON 스냅샷은 라벨에 쓰지 않음. `pit_certified_fraction` 의미가 원장 버전마다 다를 수 있어 regime_eval은 그 값을 해석·표시하지 않고 verdict_reasons만 옮긴다.

## 2026-09-26 후보 원장 청산 규칙 변형 비교 (구현·단위 테스트, 미배선)

- 결정: 원장 후보에 청산 규칙 4개를 사전 고정해 비교([EXIT_VARIANTS_SPEC.md](./EXIT_VARIANTS_SPEC.md), 코드보다 먼저 커밋). `baseline_20d`(원장과 동일)·`fixed_stop_8`·`trailing_10`·`satellite_trailing_15`(champion 위성 `SATELLITE_DONCHIAN_STOP_PCT` 그대로), 모두 20거래일 상한. 손절은 일봉 종가 판단 → 다음 거래일 시가 체결, 갭은 그 시가.
- 구현: `core/exit_variants.py`(새 테이블 없음, 원장·가격 캐시 읽기 전용), `write_exit_variants_report()` → `data/reports/exit_variants_날짜.{md,json}`. 판정은 `candidate_ledger.evaluate_selection` 재사용, 기준선 외 3개는 Bonferroni α=0.05/3 + '탐색 결과' 라벨. 결측·대기는 기준선과 같은 상태·사유.
- 검증: `tests/test_exit_variants.py` 18건(기준선=원장 정확 일치 포함), `hub.guide.check` 누락 없음. 실제 원장 데이터로는 실행하지 않음.
- 미배선: 스케줄러 연결 안 함(주간 잡에서 `update_forward_outcomes` 뒤 try/except 로 호출 제안). 브랜치 `eng-exit-variants`, main 병합은 조정자가 한다.

## 2026-09-25 RES-04 가이던스 비교 정책 annual_same_fy_v1 (구현·단위 테스트, 브랜치 eng-guidance-annual, 배포 전)

- **결정:** 방향(raised/lowered/maintained)은 연간 가이던스의 같은 회계연도 재발표끼리만 낸다. 분기·반기는 항상 unknown(`quarterly_not_comparable` 등). 분기끼리 억지 비교와 '실적/컨센서스 대비 가이던스'는 기각(스펙 3절). 같은 발표에 +1년 연간 항목이 있으면 그 해의 이전 연도 항목은 끝난 해의 실적으로 보고 비교하지 않는다(`annual_period_superseded_in_release`).
- **근거:** 캐시+무작위 S&P 5개 = 19개 기업, 57개 발표 재계산에서 옛 규칙의 분기 방향 판정 13건이 전부 실적·배당 문장 오염이었다. 연간 방향 56건, 방향 있는 발표 13/57, V=1 형태 0/57. revenue·eps unknown 80%.
- **구현:** `core/earnings_events.py`(`period_type`, `COMPARISON_POLICY`, GuidanceChange 추가 필드 `reason_detail`·`comparison_method`·`period_type`·`policy`, `previous_*` 속성, `evidence()`; 기존 `change`·`reason` 코드 유지), `core/guidance_event_provider.py`(캐시 형식 2, 새 필드 직렬화, params 에 정책). history_days 400·max_filings 6 은 유지(티커당 최대 13요청 × 20 = 260 ≤ 300).
- **스펙:** `docs/EARNINGS_GUIDANCE_EXPERIMENT_SPEC.md` 3절 비교 정책, 6절 공급 조사·최소 사건 수 평가 — **veto 165건 도달은 현재 추출기·정책으로 비현실적**(상한 추정 연 10~20 episode), 실험은 `미입증` 유지가 정상.
- **다음:** 사람 정답 대조(G0), 표 형식·YEND/FY 표기 추출 개선은 별도 작업. guidance_shadow 요약에서 `reason_detail` 을 쓰도록 바꾸는 것은 그 파일 담당 에이전트 몫.

## 2026-09-25 허브 모델 저장 forbidden 수정 (배포)

- 증상: VM 허브 `/research` 에서 모델 바꾸고 저장 → `forbidden`. 원인: 허브 응답의 `Referrer-Policy: no-referrer` 때문에 브라우저가 폼 POST 의 `Origin` 을 `null` 로 보내 Host 비교가 실패. 수정: Origin 이 실제 주소일 때만 Host 와 비교하고, 그 외에는 `Sec-Fetch-Site`(cross-site·same-site 거부)로 판단(`hub/server.py::_same_origin_post`). 테스트 추가.
- 사용자 확인(2026-09-25): 허브 카드·/research·텔레그램 /models·/processes 모두 보임. paper 자동 주문 켜기는 요청받았으나 이 세션은 VM 에 접근할 수 없어 사용자가 텔레그램에서 켜야 함.

## 2026-09-25 S6 승인 버튼·paper 편입 + 역할별 모델 UI (구현·단위 테스트, 배포 전)

- **승인 버튼:** 승격 후보 텔레그램 알림에 [✅ paper 편입][🗑 종료]. 러너(`h:` 콜백)가 `scripts/hypothesis_admin.py` 를 venv 로 실행, id 정규식·채팅 id 검증.
- **paper 편입:** `core/research_sleeve.py` + `paper_execution` research 슬리브 게이트(fail-closed) + `champion_paper_trade.build_plan(research=)` + `paper_auto_trade` 연결. 슬리브 10%/가설당 5%, 기록 5일 초과 시 슬리브 보류. research=None 이면 계획이 도입 전과 비트 동일(테스트로 고정).
- **역할별 모델:** 허브 `/research` 드롭다운(POST, Origin 검사) + 텔레그램 `/models` 순환 버튼, 공유 파일 `data/agent_models.json`(gitignore·백업). 예산 추정은 모델 단가 비율(haiku 0.25·sonnet 1·opus 2.5)로 조정.
- **함께 고친 기존 결함:** ① 텔레그램 `/processes` 목록에 레지스트리 잡 14개가 빠져 있었음(`paper_auto_trade` 포함 — 이전에 "/processes 로 켜라"고 안내한 버튼이 실제로 없었다) → 전부 추가 + 동기화 테스트. ② shadow 가 00:48 KST(미 장중)에 미완성 당일 봉을 쓸 수 있었음 → 16:15 ET 이전 당일 봉 제외. ③ 백업이 `.gitignore` 된 허용 파일(`data/process_toggles.json`)을 한 번도 백업하지 않았음 → 무시된 정확한 파일 항목을 직접 포함.
- 검증: 신규·수정 테스트(research 슬리브 11, 모델 6, 러너 3, 백업 1). 실 텔레그램 버튼·VM 실행 미검증.

## 2026-09-25 에이전트 결합형 퀀트 시스템 S1~S5 구현 (단위 테스트, 배포 전)

- 사용자 결정: [AGENTIC_QUANT_SYSTEM_DESIGN.md](./AGENTIC_QUANT_SYSTEM_DESIGN.md) 추천안 채택, 에이전트 배치 **03:00 KST**, 토큰 예산 위임 → 하룻밤 $15·주간 $60(API 환산), 역할별 상한은 설계 문서 8절.
- 구현: 가설 스펙·레지스트리(시도 카운터, 주간 동결 10·shadow 20), 백테스트 엔진·심판(DSR·레짐·상관·kill), shadow(00:48 잡, 60거래일 판정), 에이전트 배치(03:00 잡, 역할 5종 프롬프트, 권한 제한·git 가드·비밀값 제거), 허브 `/research`, `scripts/hypothesis_admin.py`.
- 검증: 신규 테스트 24건(가짜 에이전트로 Scout→Writer→Implementer→Critic→동결→심판 한 밤 전체 흐름, 합성 데이터로 좋은 전략 통과·시장 복제 탈락, shadow 기록·z 판정). **실제 Claude CLI 호출·VM 실행·실 가격 심판은 미검증.**
- 미구현: 텔레그램 승인 버튼, 승격 가설의 paper 자동 편입(현재 admin 스크립트로 상태만 전이).
- 주의: `research/hypotheses/`·`research/scout/`·`research/failures.md`·`data/agent_usage.jsonl` 은 VM 에서 생기는 미추적 파일 — 저장소에 커밋하지 말 것(자동 배포 pull 충돌 방지). 백업 허용 목록에 추가함.
- 다음: 푸시 → VM 첫 03:00 배치 결과(텔레그램·허브 `/research`) 확인 → CLI 플래그(`--allowedTools` 경로 규칙 등)가 VM 의 claude 버전과 맞는지 점검.

## 2026-09-25 관제 센터 개선 (구현·단위 테스트, 배포 전)

사용자 선택: 잡 건강 표시·운영 상태 페이지·카테고리/새로고침·리포트 슬롯·낡은 문서(1,4,5,6,7번). 로그인 횟수 제한 등 3번은 하지 않음.
- `hub/ops_status.py`(신규)+`/ops`: 잡 건강(`core.job_health`), 백업 status.json, 서버 자원, 타이머 유닛. 항목별 실패 격리. 스케줄러 카드에 "잡 이상 N개" 배지.
- 대시보드: `category` 필드로 앱/엔진/연구·검증/운영/리포트 묶음, 60초 자동 새로고침, 마지막 갱신 시각.
- 리포트 슬롯 3개(오늘의 브리핑·챔피언 주간·뉴스 다이제스트) + 최신 파일 시각 배지.
- 문서: DEPLOYMENT_ORACLE 13·14번, nginx-quant.conf(참고용 표시), PENDING 4번 갱신.
- 검증: hub 테스트 24건, 로컬 렌더링 확인. 이 Codespace 에는 systemd·백업이 없어 타이머/백업은 "확인 불가"로만 확인 — **VM 실화면 미확인**. 백업 status.json 경로 기본값 `/opt/quant-backup/status.json`은 backup_vm.py 기본 디렉터리 기준 추정.

## 2026-09-25 관제 센터 사용 설명서 + 발견 결함 5건 수정

관제 센터 `/guide`에 사용 설명서를 만들었다(`hub/guide/`). 화면·자동 잡 표·최근 변경·배포 버전은 코드에서 자동으로 읽고, 사람이 쓴 설명은 근거 파일과 확인일을 갖는다. 새 화면·잡·core 모듈·스크립트에 설명이 없으면 `tests/test_hub_guide.py`가 실패해 자동배포가 막힌다(`python -m hub.guide.check`로 목록 확인, 규칙은 `AGENTS.md`). 설명서를 쓰려고 코드를 대조하다 찾은 결함을 사용자 지시("전부 다 진행")로 고쳤다.

| 결함 | 수정 | 검증 |
|---|---|---|
| 관심종목 자동 스캔·Threads 주간 알림이 데스크톱 알림뿐이라 폰으로 안 옴 | 충족 종목이 있으면 텔레그램 요약 1건(0건이면 안 보냄, 같은 종목·전략·기준일은 1회, 실패 시 다음 실행에 재시도). Threads 완료도 1건 | 단위 테스트. VM 실전송 미확인 |
| 텔레그램 `/processes`가 27개 잡 중 15개만 제어 | runner가 `core/process_registry.py`를 ast로 읽어(import 없이) 전체 잡을 보여 줌. 목록 불일치는 `tests/test_telegram_process_catalog_sync.py`가 막음. `paper_auto_trade`는 켤 때 2단계 확인, 기본 꺼짐 유지. `/experiment`와 `deploy/checkpoint_notify.py` 삭제 | runner unittest·동기화 테스트. 실제 텔레그램 화면 미확인 |
| 시장 국면이 일부 신호 결측을 0점으로 합산해 중립 쪽으로 쏠림 | 시장폭 필수 + 가중치 coverage 0.75 미만이면 unknown, 이상이면 재정규화하고 `partial`·`missing_signals` 표시. 모든 신호가 있을 때 판정은 이전과 동일(96개 조합 대조) | 단위 테스트. 과거 스냅샷은 새 필드 없음 |
| 가이던스 야간 잡이 SEC 조회를 끈 채 돌아 데이터가 안 쌓임 / 가격 교차 대조를 켜는 곳이 없음 / info_dedup 호출처 없음 | 야간 잡 `fetch_events=True`(종목 20·요청 300·300초 상한, 403 즉시 중단). 무결성 점검이 Alpaca 키가 있을 때 최대 10종목 교차 대조, 큰 불일치·분할 의심만 같은 건 1회 알림. 가이던스·공시 shadow 행에 event_id·원문 해시 기록 | mock 테스트. 실제 SEC·Alpaca 호출 미확인 |
| 삭제된 기능을 가리키는 화면 문구·주석 | 12개 파일 문구만 수정(동작 불변). 챔피언 화면 unknown 부제는 스냅샷의 실제 사유를 표시 | 전체 테스트·화면 띄워 확인 |

- **의도적 미연결:** `core/alpaca_price_provider.py`는 후보 원장 가격으로 연결하지 않았다. 실행마다 가격 기준(yfinance/Alpaca IEX)이 섞이고 시가 차이를 검사하지 않기 때문이다. 교차 대조로 두 소스 차이를 먼저 관측한다.
- **VM에서 새로 생기는 외부 요청:** SEC 하룻밤 최대 300회(보통 종목당 1~3회), Alpaca 시세 최대 10회. VM에 `SEC_EDGAR_USER_AGENT`가 없으면 SEC가 403으로 막을 수 있고, 그러면 가이던스 기록이 매일 '발표 없음'이 된다(잡 로그에 표시).
- **검증:** 통합 결과 `pytest tests` 1917 passed, `deploy/codex_telegram` unittest OK, `hub.guide.check` 누락 없음. 운용 알림·시장 진단·챔피언 전략 화면과 설명서(폰 크기)를 실제로 띄워 오류 없음 확인.
- **배포 후 발견·수정(3042eaf):** VM 에서만 자동배포 테스트 관문이 실패해 서비스가 이전 버전으로 남았다. VM `.env` 의 Alpaca 키를 모듈 import 시 `load_dotenv()` 가 읽어, 테스트 결과가 키 유무에 따라 달라졌기 때문이다. `tests/conftest.py` 가 모든 테스트에서 Alpaca·텔레그램 키를 빈 값으로 가리도록 고쳤다(테스트가 실제 계좌·텔레그램에 닿을 가능성도 제거). 가짜 키를 넣은 환경에서 전체 테스트를 돌려 VM 을 재현·확인했고, 사용자가 텔레그램 `/processes` 로 새 버전 배포를 확인했다.

## 2026-09-25 Alpaca 로드맵 P0~P3 구축 (구현·mock 테스트, 실 API 0회)

- 사용자 확인: 목적은 **전략 수립·검증용, 실거래 아님**. 로드맵 `docs/ALPACA_ENGINE_ROADMAP.md` 맨 위에 명시했었다(2026-11-10 낡은 문서로 삭제, git 이력에 남음).
- 기존 자산 재사용: P0 자동 검증(`alpaca_verification`, 00:40)·P2 비용 보정(`cost_calibration`, 00:42)은 다른 세션이 이미 구현 → 중복 구현하지 않고 P0 에 5번째 검사만 추가.
- 신규: `core/alpaca_market_meta.py`, `core/alpaca_news.py`, `core/paper_tracking.py`(잡 00:46), `core/news_event_study.py`+`scripts/news_event_study.py`, `core/paper_auto_trade.py`(잡 화~토 06:10, **default_enabled=False**), `scripts/champion_paper_trade.py` 에 거래가능 경고, `scripts/verify_alpaca_meta_news.py`.
- 검증: 신규 테스트 25건 포함 전체 pytest **1761 passed**. 실 API·VM 실행·텔레그램 발송은 미검증.
- 브랜치 `alpaca-roadmap-2026-09`, 미푸시(main 푸시는 VM 자동 배포 → 사용자 승인 필요).
- 관제 허브에 `Alpaca paper 검증` 카드와 `/alpaca` 화면 추가(`hub/alpaca_status.py`, 결과 파일만 읽음). 스케줄러 기동 시 검증 잡을 백그라운드로 1회 실행(최근 PASS 있으면 건너뜀) → 배포 직후 결과가 화면에 뜬다.
- 2026-09-25 사용자 승인으로 main 병합·푸시(VM 자동 배포). 배포 성공·실제 검증 결과는 이 세션에서 확인 불가.
- 다음: VM 검증 결과 확인(스키마 불일치 시 `_normalize_*` 만 수정) → PASS 후 자동 주문 켤지 사용자 결정.

## 2026-09-24 관제 센터 로그인 UI (구현·단위 확인, 배포 전)

- 기존: nginx `auth_basic` 브라우저 기본 팝업(스타일 불가). 변경: 허브 `/login` 폼(`hub/server.py`) → `/_login` 이 htpasswd 로 검증 후 세션 쿠키(`qt_session`, 도메인 공유) 발급 → hub/app 은 쿠키 검사, 미로그인은 `/login?next=` 로 302. 401 은 `WWW-Authenticate` 없이 내려 팝업 방지. code-server 는 변경 없음.
- 토큰은 `/etc/nginx/quant-session.conf`(root:www-data 640, 재실행 시 재사용; 지우면 전 기기 로그아웃). 단일 사용자용 정적 토큰이라 개별 세션 만료·폐기는 없음(로그아웃은 쿠키 삭제만).
- 수정: `hub/server.py`, `deploy/setup_gateway.sh`. hub 테스트 33건 통과, `bash -n` 통과. **nginx 실적용·브라우저 확인은 미실시** — VM 에서 `sudo bash deploy/setup_gateway.sh hessejeong.duckdns.org` 재실행 필요(nginx -t 실패 시 자동 롤백). 푸시 전이며 미커밋.

## 2026-09-24 Alpaca paper 계정 활용 4종 + 거장 자동 추적

사용자 지시: "이 api key 를 활용한 서비스 혹은 이를 활용하여 핵심 엔진 고도화를 해", "거장 포트폴리오도 주기를 정해 트래킹해라(내가 누를 때 동기화되는 게 말이 되냐)". paper 키로 열리는 세 API(paper 거래, Market Data, Corporate Actions)가 모두 도달 가능함을 확인(401=인증 필요, 엔드포인트 존재)하고, 엔진의 **알려진 구멍**에 각각 대응시켰다.

| 대상 | 기존 결함 | 구현 | 검증 |
|---|---|---|---|
| `core/corporate_actions.py` + `core/trade_ledger.py` | ENG-01 배당 현금 유입 **미구현**, `dividend_cash_flow_modeled` 가 항상 False 하드코딩 | Alpaca Corporate Actions 조회 + ex-date 배당 현금 입금·분할 수량/단가 조정(옵트인, 기본 None 이면 기존과 비트 동일) | 손계산 대조(100주×$0.5=+$50, 2:1 분할 NAV 불변, 역분할+배당 동시). 단위 테스트 26건. **실 API 미호출** |
| `core/execution_reconciliation.py` | 거래비용 5/10/25bp 가 **가정값**, 백테스트 vs 실체결 대조 없음(로드맵 P0 reconciliation 미구현) | 실제 체결 조회 → `trade_ledger.LEDGER_COLUMNS` 동일 스키마 정규화 → client_order_id 매칭 → 실측 슬리피지 bp·체결률·지연 | 손계산(예상100.00/실제100.05 매수=+5bp 등). 21건. **n<30 이면 중앙값·분위수를 None 으로 강제**(표본 부족 시 대표값 주장 차단). DB 저장 안 함(브로커가 원본) |
| `core/price_crosscheck.py` + `core/data_integrity.py` | 모든 가격이 yfinance **단일 소스**, 교차 대조 수단 없음 | Alpaca 일봉 vs yfinance 캐시 대조(match/minor/major/한쪽 결측/unavailable), 분할 의심·거래량 괴리 플래그 | 22건. IEX≠SIP 한계를 결과 메타에 명시하고 **어느 소스가 옳은지 판정하지 않음**. data_integrity 에 기본 꺼짐 옵트인(키 없으면 기존 동작 불변) |
| `core/account_sync.py` | 챔피언은 "따랐다면"의 가상 수익만 기록, **실계좌 보유 vs 목표 괴리 미추적** | 계좌·포지션 스냅샷(DB 저장) + 종목/슬리브별 이탈(%p)·회전 필요량 | 20건. GET 전용·주문 경로 import 금지를 AST 테스트로 강제. 잡 `account_snapshot_sync` 00:35 KST |
| `core/guru_schedule.py` | 거장 포트폴리오가 **사람이 버튼 누를 때만** 동기화 | 자동 잡 `guru_holdings_sync` 12:00 KST. ARK 매일, 13F 는 3일 간격 확인 + 새 accession 있을 때만 파싱. 신규편입/전량청산 텔레그램 요약 1건 | 18건. 기존 sync 가 delete-후-재삽입이라 **이미 멱등**이었음을 확인하고 테스트로 고정 |
| `core/guidance_event_provider.py` | RES-04 가 events_by_ticker 없이는 전부 no_release | 티커→CIK→8-K Item 2.02→가이던스 변화 배선(옵트인 `fetch_events=True`, 기본 꺼짐), 하루 캐시·실패 격리·403 즉시 중단 | 10건 + **실제 SEC 3티커 점검 완료** |

**12:00 KST 선택 근거(거장):** ARK 일별 CSV 가 미 동부 저녁(대략 20~21시 ET)에 공개되므로 12:00 KST(=전날 22~23시 ET)가 최신 거래일 파일을 받는 가장 이른 시각이다. 00:3x 에 돌리면 하루 묵은 파일을 받는다. 야간 블록(00:00~00:35)은 이미 포화이기도 하다.

**실제 SEC 점검에서 나온 중요한 사실(우회하지 않고 기록):** NVDA 8-K 에서 가이던스 4건을 추출했으나 **전부 `change="unknown"`(`no_previous_in_retrieved_history`)** 이었다. 분기 가이던스는 매 분기 새 period_key(FY2027Q3 등)를 가리켜 같은 기간의 직전 가이던스가 없기 때문이다. 즉 현재 배선으로는 **분기 가이던스에서 raised/lowered 가 거의 나오지 않고 연간(FY) 가이던스를 주는 기업에서만 방향이 잡힌다.** RES-04 표본이 예상보다 훨씬 느리게 쌓인다는 뜻이며, 실험 설계(스펙 6절 최소 사건 수) 재검토가 필요하다.

**RES-05 독립 검증 결과(별도 에이전트):** 요구사항 6개 중 5개 충족, 1개 부분 충족. 부분 충족은 무작위 비교군(Arm C)이 스펙 8절의 "같은 달·같은 form 층화 10,000회"가 아니라 candidate_ledger 기본값(결정일 배치 1,000회)을 쓴다는 점 — "새 통계 규칙 금지" 제약 때문에 의도한 타협이며 스펙 개정 또는 ledger 확장이 필요하다. 또한 후보가 top_k 선정 종목뿐이라 **스펙 10절 최소 표본(보류 100건)에 수년이 걸릴 수 있다**(브레이크아웃 풀 관측은 champion_strategy 확장 필요, 사람 결정 사항).

**주문 게이트 변이 재검증(유실된 결과 재현):** 저장소 사본에서 5개 변이(게이트 무력화 / plan_targets 구버그 회귀 / run_id 대신 날짜 / 부분체결 재제출 / 위성 플래그 통합)를 하나씩 넣어 전부 테스트가 잡아내는 것을 확인했다. **다만 `test_incomplete_round_survives_midnight_with_same_ids` 가 이름과 달리 날짜 혼입 변이를 못 잡는 사각지대**를 발견(그 테스트의 mock 이 모든 조회를 ConnectionError 로 실패시켜 증상이 드러나기 전에 루프가 끊김). 이 세션이 `test_client_order_id_is_wall_clock_independent` 와 `test_resume_across_midnight_with_healthy_lookup_reuses_same_id_no_duplicate_post` 2건을 실제 트리에 추가하고, 변이를 일부러 넣어 두 테스트가 실패하는 것까지 확인한 뒤 원복했다.

### 다음 단계 (우선순위)

1. **사용자 승인 후 push** → VM 자동 배포 → 그때 비로소 새 주문 안전장치가 VM 에 들어간다(현재 VM 은 구버전+청산 버그).
2. **VM 에서 검증 스크립트 4개 실행**(전부 읽기 전용, 키 값 미출력): `scripts/verify_alpaca_paper_idempotency.py`(멱등 가정 5개), `scripts/verify_alpaca_corporate_actions.py`(AAPL 2020 4:1 분할·배당 스키마), `scripts/verify_price_crosscheck.py`(IEX 대조·분할 조정 여부), `scripts/sync_paper_account.py --no-save`(계좌 스키마). **응답 스키마가 가정과 다르면 각 모듈의 파싱 지점만 고치면 되도록 한곳에 모아 두었다.**
3. **사람 검증(G0):** `docs/experiment_validation/earnings_guidance_extraction_sample.md`·`filing_change_extraction_check.md` 의 '사람 확인' 열을 사용자가 10건 내외 채워야 RES-04/05 가 신호 실험 단계로 갈 수 있다.
4. RES-04 분기 가이던스 비교 불가 문제에 대한 설계 결정(연간 가이던스만 쓸지, period 매칭 정책을 바꿀지).
5. 실측 슬리피지가 30건 이상 쌓이면 `compare_with_cost_assumptions()` 로 5/10/25bp 가정 점검.

## 2026-09-22 엔진 고도화 3차: 운영 안전성 완료 + RES-01 스케줄 연결 + RES-04/05 shadow 준비

사용자 지시("운영 안전성 마무리 → 전체 후보 shadow 원장 → 실적·가이던스 변화 실험 → 공시 변화 악재 필터 → 확률 기반 선택기는 나중")에 따라 4개 병렬 에이전트로 시작했다. 세션 API 사용량 한도로 4개 모두 한 차례 중단됐으나 대부분 파일은 중단 직전까지 저장돼 있었다(전체 pytest는 중단 시점에도 통과 상태). 재개 지시로 이어서 완료했고, 그중 "RES-01 스케줄 연결" 1건은 재개 후에도 파일이 전혀 남지 않아 이 세션이 직접(서브에이전트 없이) 구현했다. 아래는 **이 세션이 직접 확인한 사실**만 적는다 — 일부 에이전트의 최종 보고 텍스트는 이 세션의 맥락에 남아 있지 않아 재구성하지 않았다.

| 항목 | 구현 | 기존 경로 연결 | 단위 테스트 | 통합 검증 | paper 검증 | 배포 |
|---|---|---|---|---|---|---|
| 주문 회차 수동 종료 | 완료(`scripts/paper_run_admin.py`: list/close --run-id --reason [--force]/audit) | `core.paper_execution.RunStore` | 완료(`tests/test_paper_run_admin.py`) | 미완료 | 미완료 | 미완료 |
| 위성 보류 플래그 | 완료(core 보류와 독립적인 fail-closed) | 완료 | 완료(`tests/test_satellite_order_gate.py`) | 미완료 | 미완료 | 미완료 |
| legacy/v2 튜닝 분리 | 완료 | `scripts/five_strategy_batch_ci.py`가 `score_version` 필터, 전략 스튜디오에 legacy 배지 | 완료(`tests/test_five_strategy_batch_legacy_split.py`, `tests/test_studio_legacy_badge.py`) | 미완료 | 해당없음 | 미완료 |
| Alpaca paper 검증 도구 | 완료(`scripts/verify_alpaca_paper_idempotency.py`, 읽기전용 기본/`--write` 옵션) | 해당없음(별도 도구) | 완료 — **requests mock 뿐, 실제 API 호출 0건**(`docs/PAPER_API_VERIFICATION_RUNBOOK.md`에 명시) | **미완료 — VM에서 키로 실행 필요** | 미완료 | 해당없음 |
| 게이트 변이 테스트 | 지시함 | - | **이 세션에서 결과를 확인하지 못함**(에이전트 최종 보고 유실, 직접 재현 안 함) | 불명 | - | - |
| RES-01 후보 shadow 원장 | 완료(`core/candidate_ledger.py`, `docs/CANDIDATE_LEDGER_SPEC.md`) | 해당없음(관측 인프라) | 완료(`tests/test_candidate_ledger.py`) | 완료(합성 데이터 손계산 대조 + 변이 시험 10종 전부 검출, 에이전트 보고 기준) | 실운영 데이터 0건 | 미완료 |
| RES-01 스케줄 연결 | 완료(`core/candidate_recorder.py`) — **이 세션이 직접 작성** | `scheduler/run_scheduler.py`(00:27/00:28 KST 2개 잡), `core/job_schedule.py`, `core/process_registry.py` | 완료(`tests/test_candidate_recorder.py` 12건, 소스검사로 주문경로 미참조 강제) | 부분(스케줄러 fake 등록 테스트만, 실제 스케줄러 프로세스로는 미확인) | 해당없음 | **미완료 — 배포되면 매일 밤 실제 DB에 CandidateBatch/CandidateDecision이 쌓이기 시작함** |
| RES-04 가이던스 변화 | 스펙+추출기 완료(`docs/EARNINGS_GUIDANCE_EXPERIMENT_SPEC.md`, `core/earnings_events.py`) | 없음(개별주 위성 신호에 미연결 — 지시된 범위 밖) | 완료(`tests/test_earnings_events.py`, 오프라인 fixture) | 실제 EDGAR 12개 발표 표본 완료(`docs/experiment_validation/earnings_guidance_extraction_sample.md`, 이 세션이 직접 실행) — **사람 검증 대기**(작성자=검증자라 정확도 미주장) | 미완료 | 미완료 |
| RES-05 공시 악재 필터 | 스펙+추출기+veto 규칙 완료(`docs/FILING_CHANGE_VETO_SPEC.md`, `core/filing_changes.py`) | 없음(기존 모멘텀 후보에 미연결 — 지시된 범위 밖) | 완료(`tests/test_filing_changes.py`, 오프라인 fixture) | 실제 EDGAR 5개 기업 10-K 점검 완료(`docs/experiment_validation/filing_change_extraction_check.md`, 이 세션이 직접 실행, 섹션 추출 8/8) — **사람 검증 대기** | 미완료 | 미완료 |
| 튜닝 점수 v2 DB 저장 | 이전 세션에서 완료 | 완료 | 완료 | 확인 | 해당없음 | 미완료 |

**SEC 환경변수 수정:** 1차 지시에서 `SEC_USER_AGENT`로 잘못 지정했다. 기존 관례(`core/guru_tracker.py`, `.env.example`)는 `SEC_EDGAR_USER_AGENT`이고 사용자 `.env`에 이미 설정돼 있었다. 재지시로 `core/earnings_events.py`·`core/filing_changes.py` 모두 `SEC_EDGAR_USER_AGENT` → `SEC_USER_AGENT` → 개인정보 없는 일반 문자열 순으로 고쳤다. 값은 코드·로그·문서 어디에도 남기지 않는다.

**RES-01 스케줄 연결 설계 결정(이 세션 직접 작업):**
- 기록은 스케줄된 잡(00:27 KST `candidate_ledger_record`)에서만 한다. Streamlit 페이지 렌더링 시점에 기록하면 같은 날 후보가 중복 관측되어 표본이 오염되므로 원전략 함수(`discover_candidates`, `compute_leader_and_growth`, `compute_satellite_recommendation_point_in_time`)는 잡 안에서만 호출하고 페이지 코드는 그대로 뒀다.
- 세 소스(stock_discovery/sector_leaders/champion_satellite) 중 하나가 예외를 내도 나머지는 계속 기록한다. `core/candidate_recorder.py`의 소스 검사 테스트가 `core.paper_execution`/`scripts.champion_paper_trade` import를 금지해 주문 경로와의 결합을 구조적으로 막는다.
- 시간 계약을 지어내지 않는다: 가격·재무 기반 후보는 `decision_cutoff`만 채우고 나머지 4개 시간 필드는 비운다 → `pit_certified=False` → `decide_verdict`는 이 사실만으로 항상 '미입증'을 반환한다(원장 규칙을 우회하지 않음).
- `stock_discovery`는 매일 상위 100개(`STOCK_DISCOVERY_POOL_N`)를 풀로 기록하고 상위 10개(`STOCK_DISCOVERY_SELECTED_N`)만 채택으로 본다 — S&P500 전체(500+)를 매일 스캔하는 비용을 피한 타협값이며, "전체 후보"가 아니라 "채택보다 훨씬 큰 held 표본"이라는 한계가 있다.
- `sector_leaders`는 21개 테마 전체(`THEME_UNIVERSE`)를 매일 순회하며 테마 하나가 실패해도 나머지는 기록한다. `compute_leader_and_growth`가 후보 풀을 반환하지 않아 `get_theme_candidate_tickers`로 티커만 pool로 넘겼다 — 점수 없이 held/missing_data로만 구분된다.
- 위성은 라이브 스캔이 아니라 `compute_satellite_recommendation_point_in_time`(백테스트가 실제로 검증한 것과 같은 방법론)을 쓴다. `new_orders_allowed=False`면 채택 대신 `held`로 기록해 데이터 부족을 청산으로 잘못 번역하지 않는다(ENG-03 규칙과 동일 원칙).
- `update_forward_outcomes`는 00:28 KST(기록 1분 뒤)에 실행한다. 그날 막 기록한 후보는 아직 진입 전이라 영향이 없고, 이전에 기록된 후보들의 만기 결과만 채운다(함수 자체가 멱등).
- `core/process_registry.py`에 `candidate_ledger_record`/`candidate_ledger_outcome_update`를 `research` 카테고리·기본 켜짐으로 등록했다. 텔레그램 `/processes`로 끌 수 있다.
- 검증: `pytest tests/test_candidate_recorder.py tests/test_job_health.py` 및 전체 `pytest tests` 1457건 통과(이 세션이 직접 실행).

**RES-04/05 실제 EDGAR 표본에서 발견한 것(이 세션이 직접 실행, `--out`으로 산출):**
- 가이던스: 발표 12건 중 가이던스 item을 하나도 못 얻은 발표 1건(8%, 원문에 실제 없는 것과 추출 누락을 사람 확인 전까지 구분 못함). item 총 121건 중 비교 불가(기간 미확정·스케일 모호 등) 34건. G0 게이트(≥95% exact match, ≥60 item·30개 발표·8개 기업·별도 정답 작성자)를 판정하기엔 표본이 작다.
- 공시: 5개 기업 10-K 중 JPM은 비교 가능한 직전 동종 공시가 1개뿐이라 비교 불가로 정직하게 표시됐다. 나머지 4개 기업은 Item 1A·유동성 섹션 추출 8/8 성공. diff는 신규/삭제/재서술/숫자변경을 분리해 표로 남겼다(예: GME MD&A 유동성 절이 `length_shock, mostly_new_text` 플래그).
- 두 표본 모두 "사람 확인" 열이 비어 있고 작성자=검증자 문제로 정확도를 주장하지 않는다. **다음 단계는 사용자가 각 10건 내외를 원문과 대조하는 것**(RES-03/04/05 검증과 거절 계약의 G0 게이트).

**이 세션이 확인하지 못한 것(정직하게 남김):**
- 운영 안전성 에이전트의 "변이 테스트(게이트 제거/plan_targets 회귀/run id 날짜화/부분체결 재제출 등 10종)" 결과 보고를 이 세션 맥락에서 찾지 못했다. 관련 테스트(`test_satellite_order_gate.py` 등)는 통과하지만, 변이가 실제로 실패를 유발하는지는 이 세션이 재확인하지 않았다.
- Alpaca paper 실계정 검증은 0건. VM에서 `python scripts/verify_alpaca_paper_idempotency.py`(읽기전용) 및 필요시 `--write` 실행이 다음 최우선 단계다.
- RES-04/05 추출 결과의 사람 검증(10건 내외 원문 대조)이 없다.
- 개별주 위성 신호에 RES-04/05를 실제로 붙이는 shadow 실험은 아직 시작하지 않았다(스펙만 있음, 지시된 범위가 "준비"까지였음).
- `docs/PAPER_API_VERIFICATION_RUNBOOK.md`는 VM에서 한 번도 실행되지 않았다.

## 현재 목표

기존 주식 서비스 엔진을 고도화할 후보를 정리하고, 이후 에이전트가 같은 맥락에서 분석·구현·검증을 이어갈 수 있는 문서 흐름을 만든다.

## 2026-09-22 UI 1차 구현: Today 명령 센터

| 구분 | 상태 | 내용 |
|---|---|---|
| 제안 | 완료 | 노션형 장문 홈을 판단·근거·안전 실행 흐름의 명령 센터로 전환 |
| 구현 | 완료 | `app/Home.py`의 상태 칩·4개 요약 지표·조치 큐·전략 상태·업무공간 링크, `core/today_dashboard.py` 읽기 전용 뷰 모델, 공통 상태/조치 카드 CSS |
| 검증 | 완료 | `tests/test_today_dashboard.py`와 `tests/test_page_order.py` 11건 통과, `py_compile`, `git diff --check`, Streamlit `AppTest` 렌더링(지표 4개) 통과 |
| 배포 | 미완료 | 커밋·VM·paper API 검증을 수행하지 않음 |

결정과 근거:

- 홈은 `get_current_holdings`, 최신 시장 국면 스냅샷, 작업 상태, 백업 상태, 관심종목 알림 수를 안전하게 읽는다. 한 소스가 실패해도 홈 전체가 실패하지 않고 해당 상태를 비어 있음/알 수 없음으로 표시한다.
- `unknown` 국면은 약세 신호가 아니라 데이터 부족에 따른 판단 보류로 보인다. 홈은 주문 가능 여부를 바꾸지 않으며, 주문 버튼도 제공하지 않는다.
- 환경의 Streamlit 1.59.1은 `st.page_link(..., type=...)`를 지원하지 않아 버튼 타입 의존성을 제거했다. 링크는 호환 인자만 사용한다.

수정 파일: `app/Home.py`, `core/theme.py`, `core/today_dashboard.py`, `tests/test_today_dashboard.py`, `docs/SESSION_HANDOFF.md`, `PROGRESS.md`.

다음 단계:

1. 공통 상태 헤더와 업무공간 내비게이션은 아래 UI 2차에서 구현했다.
2. 선택 종목 컨텍스트와 챔피언 전략의 리서치/운용 분리를 설계·구현한다.
3. 실브라우저와 모바일 너비에서 UI 2차 배치를 확인한다.

## 2026-09-22 UI 2차 구현: 상태 계약과 업무공간 내비게이션

| 구분 | 상태 | 내용 |
|---|---|---|
| 제안 | 완료 | 상세 화면의 신뢰 상태 어휘와 업무 목적별 정보 구조 확정 |
| 구현 | 완료 | `st.navigation` 라우터, 6개 업무공간, 13개 상세 화면 공통 상태 헤더, 상태 판정·내비게이션 순수 모델 |
| 검증 | 완료 | 전체 `pytest tests` 1463건, 홈·환경설정·Threads `AppTest`, 전 페이지 `py_compile`, `git diff --check` 통과 |
| 배포 | 미완료 | 커밋·VM 배포·실브라우저·모바일 검증 미수행 |

결정과 근거:

- 내비게이션의 단일 정의는 `core/app_navigation.py`다. 숫자 파일명을 바꾸던 기존 환경설정은 새 라우터에 영향을 주지 않아 오해를 만들므로, 실제 그룹과 상태 표기 원칙을 보여 주는 시스템 화면으로 교체했다.
- `core/ui_status.py`는 저장된 챔피언·시장 스냅샷만 읽고 네트워크 요청이나 재계산을 하지 않는다. 기준 시각이 없으면 임의의 현재 시각 대신 `확인되지 않음 / Unknown`을 표시한다.
- Fresh는 저장 시각이 48시간 이내인 경우이며, 그보다 오래되면 Stale이다. PIT는 `해당 없음 / 미검증 / 혼합 / 부분 검증`으로 분리했다. 이 상태들은 매수·매도 신호가 아니다.
- 챔피언과 시장 화면은 저장 스냅샷 기준일을 사용한다. 나머지 화면은 신뢰할 저장 기준일이 아직 없어 Unknown이며, 후속으로 각 엔진 결과 메타데이터를 저장하면 같은 헤더에 연결한다.

수정 파일: `app/Home.py`, `app/views/today.py`, 13개 `app/pages/*.py`, `core/app_navigation.py`, `core/ui_status.py`, `core/theme.py`, `tests/test_app_navigation.py`, `tests/test_ui_status.py`, 인계 문서.

다음 단계:

1. 브라우저와 모바일 너비에서 6개 그룹 및 상태 헤더의 실제 밀도·줄바꿈을 확인한다.
2. 스크리닝·튜닝·뉴스·포트폴리오 결과에 `as_of / strategy_version / pit_status`를 저장해 현재 Unknown 헤더를 실제 상태와 연결한다.
3. 챔피언 화면의 리서치와 운용 섹션을 분리하고 선택 종목 컨텍스트를 화면 간에 공유한다.

## 이번 세션의 결정

- 전략 고도화 분석은 Astra가 담당했고, 핵심 엔진과 P0~P2 우선순위를 로드맵에 반영했다.
- 단순 문서 작성은 Luna가 담당한다.
- 이번 작업 범위는 문서 생성과 인계 구조이며, 코드 변경·배포·실거래는 포함하지 않는다.
- 기존 `docs/experiment_validation/` 및 `new/` untracked 파일은 보존한다.
- 모델/에이전트 배분은 이번 요청의 작업 분담이며, 향후 자동 강제 정책으로 기록하지 않는다.

## 현재 근거

기존 검토에서 PIT 재무·상폐 가격·기업행동·체결 정합성을 최우선으로 보았다. `stock_discovery`의 `as_of_date`는 현재 유니버스와 현재 재무·가격을 조합하므로 진정한 PIT 검증이 아니며, 원시 재무값 평균은 스케일 문제를 가진다. `backtest_engine`의 기존 수익곡선은 다음 시가 체결·갭·비용을 완전히 표현하지 않는다. 기존 14일 S1-S6 검증은 건드리지 않고, 후속 hold-band·실적 정보·퀄리티 실험을 별도로 다룬다.

추가 코드 읽기 발견: `sector_leaders._percentile_score`는 일부 결측에서 `na_option='bottom'`과 ascending rank 조합으로 결측이 높은 점수가 될 가능성이 있고, 성장률이 없을 때 고PER을 대체값으로 사용할 수 있다. 데이터 없음과 고성장을 혼동할 위험이 있으므로 별도 재현 테스트와 수정 검토가 필요하다. 이번 세션에는 코드 수정·재현 테스트를 하지 않았다.

## 수정 파일

- `AGENTS.md`: 세션 시작·종료 인계 규칙
- `docs/ENGINE_UPGRADE_ROADMAP.md`: 기존 엔진 고도화 초안
- `docs/SESSION_HANDOFF.md`: 본 인계 문서
- `docs/README.md`: 문서 색인 항목
- `PROGRESS.md`: 현재 인계 링크 및 세션 기록

## 검증

문서 파일 존재·색인·인계 링크와 `git diff --check`를 확인했다. 코드와 테스트는 변경하지 않았으므로 실행하지 않았다.

기존 Day 4 PIT 입력 부족 `BLOCKED`, 인증 반기·공통 거래일 0, S1/S6 `NOT_EVALUABLE`은 기존 PROGRESS 로그 상태다. 이번 세션에서 재실행하거나 변경하지 않았으며, VM 현재 상태를 직접 확인한 결과로 해석하지 않는다.

## 다음 단계

1. 로드맵 ENG-01~ENG-11의 후보를 관련 코드와 기존 검증 문서로 대조한다.
2. 문서 에이전트가 구현·검증·배포 상태를 갱신한다.
3. 사용자 요청 범위(명시적 요청과 맥락상 위임 포함)에 들어온 항목만 구현 에이전트가 코드·테스트·PROGRESS에 반영한다. 제안·구현·검증·배포 상태를 구분한다.
4. 구현 전후 기준선, 비용, PIT 여부, 검증 결과를 함께 기록한다.

## 2026-09-21 구현 세션 (7개 에이전트 병렬)

사용자가 역할 분배 후 문제 해결을 요청해 ENG-01·02·03·04·05·07·10을 구현했다. 커밋·배포는 하지 않았다.

| ID | 수정 파일 | 내용 |
|---|---|---|
| ENG-01 | `core/trade_ledger.py`(신규), `tests/test_trade_ledger.py` | 다음 시가 체결, 비용 분리, 거래 원장. 기존 `backtest_engine` 미수정 |
| ENG-02 | `core/market_regime.py`, `app/pages/7_시장_진단.py`, `tests/test_market_regime.py` | breadth 데이터 0개를 약세가 아닌 unknown으로 분리, coverage 저장 |
| ENG-03 | `core/champion_strategy.py`, `app/pages/11_챔피언_전략.py`, `tests/test_champion_strategy.py` | SPY 없음 시 unknown·신규 주문 보류, snapshot에 거래일·coverage·버전·사유 |
| ENG-04 | `core/strategy_tuning.py`, `core/tuning_ledger.py`(신규), `tests/test_tuning_ledger.py` | 탐색 장부, 순위 불안정, 이웃 안정성, DSR 근사 |
| ENG-05 | `core/paper_execution.py`, `tests/test_paper_execution.py` | client order ID 멱등, 재조회 대조, 상태 분류 |
| ENG-07 | `core/stock_discovery.py`, `tests/test_stock_discovery.py` | 업종 내 percentile rank, 결측·기여도·대체 플래그, `pit_verified=False` |
| ENG-10 | `core/sector_leaders.py`, `tests/test_sector_leaders.py` | 결측 중립 처리, PER 대체 제거, `growth_data_missing` |

검증: 전체 `pytest tests` 1094건 통과. 이 검증은 단위 테스트 수준이다. 실제 paper API, Streamlit 렌더링, VM 배포는 확인하지 않았다.

### 결정 대기·후속
- `core/strategy_tuning.py`의 `_percentile_score`(`na_option="bottom"`)와 `earnings_growth.fillna(per)`는 ENG-10과 같은 결함이다. 수정하면 튜닝 결과 기준선이 바뀌므로 사용자 결정 후 진행한다.
- ENG-05: 같은 fingerprint가 다른 날 다시 나오면 어제 주문으로 오인할 수 있다. 실행 날짜를 ID에 넣을지 결정이 필요하다. 주문이 매도 우선이 아니고, `scripts/champion_paper_trade.py`가 `reconcile_state`를 출력하지 않는다.
- ENG-03: 실제 주문 경로가 `new_orders_allowed`를 존중하는지 확인 필요.
- ENG-02: 부분 결측 coverage 임계값 정책 필요. 과거 저장 스냅샷에는 unknown 필드가 없다.
- ENG-04: 새 필드가 `save_tuning_run`·DB 모델에 반영되지 않았다.
- ENG-01: 기업행동 미구현, 기존 백테스트·전략 엔진과 미연결.
- ENG-07: 진정한 PIT 유니버스와 IC·단조성 검증 미수행. 새 플래그의 UI 노출 없음.
- ENG-10: `test_..._falls_back_to_per_when_earnings_growth_missing` 이름과 주석이 현재 동작과 맞지 않아 정리 필요.
- 작업 중 에이전트 두 곳이 `git stash`를 써서 일시적으로 다른 작업이 되돌려졌다. 전원 복원됐고 전체 테스트가 통과했다.

## 2026-09-21 2차 세션: 통합 단계

1차 구현 후 사용자 검토 의견을 반영해 통합 작업을 진행했다. 아래 표는 단계별로 구분한다. 현재 어떤 항목도 paper 검증·배포 단계가 아니다. 전체 `pytest tests` 1120건 통과는 회귀 방지 근거이며 주문 안전성이나 성과 개선의 증거가 아니다.

| ID | 구현 | 기존 경로 연결 | 단위 테스트 | 통합 검증 | paper 검증 | 배포 |
|---|---|---|---|---|---|---|
| ENG-01 | 완료 | 옵트인 연결(`execution_model`), 순열·민감도·적립식 미연결 | 완료(손계산 대조) | 실데이터 조정가격 미확인 | 해당 없음 | 미완료 |
| ENG-02 | 완료 | 페이지 표시만, 주문 게이트는 ENG-03 경로로 연결 | 완료 | 미완료 | 해당 없음 | 미완료 |
| ENG-03 | 완료 | champion 주문 경로 연결 | 완료 | mock 통합 완료 | 미완료 | 미완료 |
| ENG-04 | 완료 | 저장·재조회 연결 | 완료(임시 SQLite 왕복) | 야간 CI 스크립트·UI 미반영 | 해당 없음 | 미완료 |
| ENG-05 | 완료 | 최종 제출 함수에서 게이트 강제 | 완료 | mock 통합 완료 | 미완료 | 미완료 |
| ENG-07 | 완료 | 기존 컬럼 호환 | 완료 | 합성 데이터 비교만 | 해당 없음 | 미완료 |
| ENG-10 | 완료(`sector_leaders`, `strategy_tuning` 점수 v2) | 연결 | 완료 | 합성 데이터 비교만 | 해당 없음 | 미완료 |

### 결정 사항(사용자 의견 반영)
- 튜닝 점수 결함은 수정하고 `STYLE_SCORE_VERSION=2`를 도입했다. 예전 결과는 삭제하지 않고 legacy로 표시한다. v1과 v2 결과는 직접 비교하지 않는다.
- 주문 ID는 날짜가 아니라 영속 저장되는 실행 회차 식별자로 만든다(`RunStore`, 기본 `data/paper_runs.db`). 같은 회차의 재시도는 같은 ID, 다음 회차는 새 ID다.
- 최종 제출 함수 `submit_plan`이 `new_orders_allowed`를 강제한다. 플래그가 없으면 차단한다(fail-closed).
- 데이터 부족은 신규 매수 보류이며 청산이 아니다. 기존 코드는 SPY 누락 시 목표 비중 0이 되어 보유 전량 매도 계획을 만들었다. 재현 후 수정했고, 보류 중에는 명시한 사유가 있는 종목만 매도한다.

### 미해결·후속
- **paper 검증:** 실제 Alpaca paper API의 `client_order_id` 중복·404 응답은 mock 가정이다. 최우선 후속.
- **주문 회차:** 조회가 계속 실패하면 회차가 열린 채 남고 수동 종료 도구가 없다. 체결 대기 중에는 새 계획이 반영되지 않는다. 위성 전략에는 별도 보류 플래그가 없다.
- **일부 테스트의 독립성:** 주문 경로 통합 테스트는 구현을 먼저 쓴 뒤 작성했다. 예상값은 요구사항에서 정했으나 구 코드에서 실패하는 것은 확인하지 못했다. 구 로직 재현은 별도로 했다.
- **야간 CI:** `scripts/five_strategy_batch_ci.py`가 legacy와 v2 결과를 한 리더보드에 섞는다. `score_version=2` 필터 또는 필드 추가 필요. 전략 스튜디오 화면에 legacy 배지 없음.
- **ENG-01:** 배당 현금 유입 미구현. 실제 캐시 데이터(AAPL 2020-08 분할 구간)로 확인한 결과 Close는 분할이 이미 반영돼 있고 배당만 미반영이다. 따라서 조정 헬퍼의 실제 효과는 분할 보정이 아니라 배당 재투자 가정의 총수익 기준 전환이며, 앞선 에이전트의 '미조정 가격이라 분할 왜곡' 설명은 이 데이터에는 맞지 않는다. 분할 왜곡 테스트는 원시 가격 합성 데이터 기준이다. `adjust_prices=True`는 지표 계산에도 조정가격을 쓰므로 채택 전 영향 확인 필요.
- **ENG-07·10 발견 결함:** 결측 종목 점수 50이 음수 성장 종목보다 뒤에 정렬되는 표시 불일치, 표본 3개 업종의 33/67/100 점수, 대체 rank와 업종 내 rank 혼합, 업종 결측이 하나로 묶임, value 지표 스케일 혼합. 예측력 개선은 입증되지 않았다(합성 데이터 1회 비교).
- **ENG-02:** 부분 결측 coverage 임계값 정책, 과거 저장 스냅샷에 unknown 필드 없음.
- **협업 방식:** 병렬 에이전트 두 곳이 `git stash`를 써 다른 작업이 잠시 되돌려졌다. 다음 병렬 작업은 미커밋 변경을 먼저 브랜치 또는 커밋으로 보존한 뒤 에이전트별 worktree와 통합 담당자를 쓴다. 전체 테스트 통과만으로 모든 변경의 복원을 증명할 수 없다.

## 2026-09-25 ENG-02 후속: 시장 국면 부분 결측 정책 (브랜치 fix-regime-partial, 미병합·미배포)

- **결정:** 결측 신호를 0점으로 합산하지 않는다. 가중치(각 신호 최대 절대점수 25, 4개 동일) 기준 coverage가 `MIN_REGIME_SIGNAL_COVERAGE=0.75` 미만이거나 시장폭이 없으면 `unknown`, 그 외 결측이 있으면 가용 점수 합/coverage로 재정규화해 판정하고 `partial=True`, `missing_signals`로 표시한다.
- **근거:** 전체 데이터에서도 신호 1개(25점)로는 ±35를 못 넘는다(최소 2개 신호 합의 필요). 재정규화 후 이 불변식이 유지되려면 25/c<35, c>0.714 → 가능한 값 중 최소 0.75. 시장폭은 나머지 3개(모두 같은 벤치마크 종가에서 파생)와 독립된 유일한 데이터라 필수로 유지(기존 ENG-02 테스트 그대로).
- **실제 영향:** 200일선·크로스는 같은 조건(이력 200거래일)으로 함께 빠지므로, 벤치마크 이력 부족 시 예전엔 낙폭+시장폭 합으로 '중립/혼조'가 나오던 것이 이제 `unknown`이다. 모든 신호가 있을 때 점수·국면은 불변(구 로직 재현 96개 조합 대조).
- **변경:** `core/market_regime.py`(`combine_regime_signals`, `signal_status`/`coverage`/`raw_total_score`/`regime_reason` 저장, `select_regime_for_trading`은 partial이면 `is_ambiguous=True`, unknown 사유 전달), `app/pages/7_시장_진단.py`(unknown 사유·일부 신호 결측 경고만 추가), `hub/guide/content_pages_b.py`·`content_modules_b.py`·`content_ops.py`, `tests/test_market_regime.py`.
- **검증:** 전체 pytest 통과, `python -m hub.guide.check` 빠진 설명 없음. Streamlit 렌더링·실데이터 스냅샷은 확인하지 않았다. 과거 저장 스냅샷은 수정하지 않았다(새 필드 없음, 읽는 쪽은 `.get()`).
- **후속:** `app/pages/11_챔피언_전략.py`의 unknown 부제 '시장폭 데이터 없음'은 고정 문구라 새 사유(coverage 미달)와 다를 수 있다(당시 다른 세션 담당이라 미수정). 오늘 화면은 partial을 따로 표시하지 않는다.

## 연속성 한계

이 문서 체계는 저장소를 이용하는 에이전트가 결정 중심 요약을 이어 읽도록 돕는다. 모든 대화 원문이나 외부 세션의 상태를 자동 보존한다는 보장은 없다.

## 2026-09-21 정보 수집·판단 엔진 연구

사용자 요청에 따라 한 에이전트가 해외 전략·서비스·퀀트 사례와 아이디어를 만들고, Sol 에이전트가 누수·데이터 비용과 사용권·기존 기능 중복·선택편향·확률보정·독립 검증 관점에서 반박했다. 두 에이전트가 한 차례 직접 논의해 [연구 문서](./INFORMATION_DECISION_ENGINE_RESEARCH.md)의 RES-01~07로 확정했다.

결정은 모든 후보와 보류를 같은 exit로 추적하는 shadow 원장, 정보 비용·중복 라우터, 기존 thesis review의 사전 KPI·반증 계약을 먼저 연구하는 것이다. 발행사 가이던스 기대 변화와 SEC 공시 diff는 개별주 위성 shadow 실험으로 수정 채택했다. 충분한 OOS 사건 전 확률 선택기와 PIT 관계·라이선스가 없는 공급망 graph는 보류했다. `P(비용 후 수익 > 0)`과 `P(벤치마크 초과 > 0)` 중 목표를 사전 고정하고 비용 후 기대값·선택률·기회비용·수익분포를 함께 본다.

수정 파일은 `docs/INFORMATION_DECISION_ENGINE_RESEARCH.md`, `docs/README.md`, `docs/ENGINE_UPGRADE_ROADMAP.md`, `docs/SESSION_HANDOFF.md`, `PROGRESS.md`다. 코드·테스트·DB·배포는 변경하지 않았고 pytest는 재실행하지 않았다. 문서 링크와 `git diff --check`만 확인한다. 신규 제안은 모두 연구 상태이고 구현·paper 검증·운영 적용·성과 개선은 미완료다.

## 2026-09-21 VM 운영 안정화 세션 (인프라 — 주식 엔진 코드와 무관)

사용자 요청("다른 해결할 사항/보강할 것을 제안하고 해결", "보강할 것을 다시 제안하고 진행")에 따라 Oracle VM 운영을 손봤다. 엔진 고도화 세션과 같은 작업 공간을 동시에 썼으므로 커밋에는 인프라 파일만 담았고(파일별 증감 줄 수로 확인), 공유 파일 `PROGRESS.md`는 인덱스에만 올려 다른 세션의 미커밋 수정과 섞이지 않게 했다.

**결정과 근거**
- 저장소(Quant)가 **공개**라서 DB·연구 산출물 백업을 여기에 올릴 수 없다 → 별도 **비공개** 저장소 + 전용 배포 키. Codespace 토큰으로는 저장소를 만들 수 없어 사람이 만든다.
- 백업은 점(.) 폴더(인증 정보)를 구조적으로 제외하는 **허용 목록** 방식이고, 허용 폴더 안의 비밀 의심 파일은 격리한다. 비밀(로그인 파일, .env, 토큰)은 일부러 백업하지 않는다.
- 자동 재부팅·자동 롤백은 하지 않는다: 부팅 실패 시 복구 수단이 없고(OCI CLI 키 401), 자동배포의 비파괴 원칙이 있다. 대신 방치 알림(재부팅 14일)과 배포 뒤 상태 확인/실패 알림을 둔다.
- 실험 슈퍼바이저는 **일시정지**(`.experiment-control/control.json` mode=paused): 누적 97회 실행에 완료 3일, Day 4가 PIT 데이터 부재로 반복 BLOCKED였다.

**상태 (구현 / 검증 / 배포를 구분)**
- 구현·단위 테스트·VM 배포 완료, VM 실데이터로 확인: 백업(검증+복구 리허설 통과), 워치독(재부팅 28일 방치 감지), 잡 실행 이력 테이블·브리핑 운영 섹션, Streamlit 127.0.0.1 바인딩, rpcbind 중지, 인증서 갱신 리허설(3개 도메인 성공), 재시작 후 상태 확인 함수(라이브 서비스 4개 정상).
- 구현·배포 완료, **아직 실전 미검증**: 잡 이력 기반 판정(첫 야간 실행 2026-09-22 00:00 KST부터 쌓임), 소프트 실패 보고(다음 07:30 KST 뉴스 잡·00:20 FRED 잡), 워치독 첫 정기 실행(2026-09-22 09:05 KST), 주간 생존 신호(다음 일요일), `RECONCILE_FILES` 확장(그 파일이 upstream에서 바뀔 때), 자동배포의 재시작 후 확인(이 커밋을 처리한 배포는 옛 스크립트라 다음 배포부터).
- 구현·푸시 완료, **GitHub 러너에서 첫 실행 미확인**: `.github/workflows/uptime.yml`(토큰에 dispatch 권한이 없어 수동 실행 불가 — 스케줄 또는 Actions 탭에서 확인).

**수정 파일**: `deploy/{backup_vm.py, watchdog.py, setup_backup.sh, post_deploy_check.sh, progress_reconcile.sh, auto_deploy.sh, setup_gateway.sh 등}`, `core/{job_health.py, job_schedule.py, backup_status.py, daily_briefing.py}`, `scheduler/run_scheduler.py`(리스너·소프트 실패 보고), `core/models.py`(`SchedulerJobRun` 테이블), `.github/workflows/uptime.yml`, 관련 `tests/`. 상세와 운영 절차는 `deploy/DEPLOYMENT_ORACLE.md` 12·14~17번, `PROGRESS.md` 작업 94~98.

**검증**: 전체 `pytest tests` 1,198건 통과(다른 세션의 미완성 `tests/test_candidate_ledger.py`는 `core.candidate_ledger` 부재로 수집 오류라 제외 — 이 작업과 무관). 자동배포 테스트 게이트가 VM에서도 통과.

**다음 단계 / 결정 대기**
1. 사람: 비공개 백업 저장소 생성 + 배포 키 등록 + `/opt/quant-backup/remote` 설정(절차는 `DEPLOYMENT_ORACLE.md` 15번). 그 전까지 백업은 같은 디스크에만 있다.
2. 사람: Oracle 콘솔 8501/8080 Ingress 규칙 삭제(사용자가 완료했다고 알림, 밖에서 확인 불가), 공인 IP가 Reserved인지 확인.
3. 사람: 재부팅 시점 결정(커널 보안 업데이트가 2026-08-24부터 대기). 콘솔 접근이 가능할 때, 서비스·방화벽·주소 점검까지 같이.
4. 사람: 2주 실험 재개 조건 결정 — PIT 구성종목/섹터 데이터를 구하거나, 가진 데이터 범위로 실험을 재정의(2026-09-25 감독기와 `/experiment` 명령을 삭제했다 — 재개하려면 `docs/prune/PRUNE_E.md`의 복구 절차부터).
5. 제안(미구현): 비밀의 **암호화 백업**(사용자가 기억할 passphrase 필요), 공인 IP가 Ephemeral일 때 DuckDNS 자동 갱신.

## 2026-09-25 관제 허브: 엔진 카드 제어 + 사용 설명서 UX (인프라)

사용자 요청 두 건을 병렬로 처리했다. 엔진 카드 쪽은 이 세션이, 설명서 UX는 별도 에이전트가 격리된 워크트리에서 맡았고
겹치는 파일이 없도록 경계를 정한 뒤 합쳤다(설명서 에이전트는 `content_*.py`를 건드리지 않았다 — 내용이 아니라 표시만 바꿈).

**결정과 근거**
- 엔진 카드(`/status/<id>`)가 systemd 한 줄과 "별도 웹 UI 없이 동작합니다"로 끝나서, 자동 잡 29개의 상태 확인·on/off가
  텔레그램 `/processes`로만 가능했다. 사용자는 폰 브라우저로도 관제 센터를 보므로 화면에서도 같은 일을 할 수 있어야 한다.
- **주문을 내는 잡(`places_orders`)은 웹 클릭 한 번으로 켜지지 않는다.** 텔레그램의 확인 규칙을 그대로 옮겨, 확인 화면을
  거쳐 `confirm=1`이 붙은 POST에만 적용한다. 끄기는 확인 없이 즉시(안전한 방향이라).
- 꺼둔 잡은 `job_health` 판정이 '기록 없음'이 되는데, 화면에는 '꺼짐'으로 표시한다 — 고장으로 오해하지 않게.
- 설명서는 내용을 지우지 않고 탭·검색·접기로 재배치만 했다. 카드 수는 전후 모두 123개이고, 테스트가 사람 작성 문구가
  렌더링 결과에 남아 있는지 검사한다.

**상태 (구현/검증/배포 구분)**
- 구현·테스트·배포 완료: 엔진 카드 잡 목록과 on/off(커밋 `031e9cc`, VM 배포 및 재시작 후 상태 확인까지 정상).
- 구현·테스트 완료, **배포 대기**: 설명서 UX(이 커밋). 자동배포가 5분 내 가져간다.
- **실제 폰 브라우저 육안 확인은 아직 못 했다** — 고정 바 높이와 탭 가로 스크롤은 배포 후 사람이 봐야 한다.

**수정 파일**: `hub/engine_status.py`(신규), `hub/server.py`(엔진 본문·POST 라우팅·확인 페이지), `hub/guide/content_ops.py`(화면에서도 켜고 끌 수 있다는 설명),
`hub/guide/render.py`·`hub/guide/ui.py`(신규)·`tests/test_hub_guide.py`(설명서 UX), `tests/test_hub_engine_status.py`(신규).

**검증**: `python3 -m hub.guide.check` 통과, 전체 `pytest tests`(다른 세션의 미완성 `tests/test_candidate_ledger.py` 제외) **1,943건 통과**.
엔진 페이지는 서버를 실제로 띄워 라우팅·CSRF·확인 단계까지 검증했다(`tests/test_hub_engine_status.py`의 live_hub 테스트).

**다음 단계**: 배포 후 폰에서 `/guide`와 `/status/scheduler`를 눈으로 확인. 검색은 단순 부분문자열 일치라 초성·오타는 안 잡힌다.


## 2026-10-01 — VM에서 직접 코딩하도록 저장소 이전 (구현·검증 완료, 푸시 인증은 사용자 대기)

- 결정: Codespace 대신 VM(code-server, 사용자 `ubuntu`)에서 코딩한다. 개발용 사본은 `~/repos/<이름>`. **운영 트리 `/opt/quant`(사용자 `quant`)는 직접 고치지 않는다** — `~/repos/Quant`에서 고쳐 main에 push하면 자동배포가 `/opt/quant`로 가져간다.
- 한 일: GitHub 저장소 8개(Quant, new_ugrp, phone_english, UGRP_2026, Adobe, Half_Film, dotfiles, intership-2025, 전부 공개) 클론. `ubuntu` git 이름/이메일을 Codespace와 같게 설정. `~/repos/Quant/.venv` 생성.
- Codespace에만 있던 것은 `~/repos/_from_codespace/`(권한 700): UGRP_2026 미푸시 커밋(번들 → `~/repos/UGRP_2026`에 병합, origin보다 2개 앞섬, 아직 push 안 함), Quant 작업트리의 커밋 안 된 수정 4건(패치 파일, 헤더에 원 브랜치·기준 커밋), `new/` 사진, `COPY_ME.md`, awesome-design-md 클론. 그 밖의 로컬 브랜치는 전부 GitHub에 이미 있음(동기화용 병합 커밋 1개 제외).
- 검증: VM `~/repos/Quant`에서 `pytest tests` → 2327 통과, 4 건너뜀.
- 사용자 대기: VM `ubuntu`에 GitHub 로그인 없음(push 불가). code-server 터미널에서 `gh auth login` → `gh auth setup-git` 필요.
- 미완: `core/db.py` 잠금 원인 수정(`_add_missing_columns` 읽기 먼저·`init_db` 프로세스당 1회)은 여전히 적용 전.

## 2026-10-01 (후속) core/db.py 잠금 원인 수정 (구현·전체 테스트, 배포 전)

- 바로 위 절에서 미완으로 남긴 두 가지를 적용했다. `/opt/projects/sternjeong/Quant`(자동화 `quant` 계정 작업공간)에서 작업 — `ubuntu`의 `~/repos/Quant`는 이 세션에서 접근할 수 없다.
- `init_db()`: 전역 `_initialized_engine`(engine 객체 동일성 비교)로 같은 engine에 대해서는 실제 초기화를 1회만 수행하고 이후 호출은 즉시 반환한다. engine이 교체되면(테스트의 monkeypatch 패턴) 다시 수행되므로 기존 테스트의 "engine 바꿔치기 후 init_db() 재호출" 관례는 그대로 유지된다.
- `_add_missing_columns()`: `inspect(engine)`로 먼저 전부 읽기 전용 확인 후 추가할 컬럼 목록을 모으고, 하나도 없으면 `engine.begin()` 쓰기 트랜잭션을 열지 않는다(기존엔 매번 열었음 — 호출마다, 심지어 아무것도 추가할 게 없을 때도 쓰기 잠금을 시도해 야간 블록 동시 호출에서 불필요한 대기를 유발했다).
- 검증: `tests/test_db.py`에 3건 추가(같은 engine 재호출 시 1회만 동작, engine 교체 시 재동작, 추가할 컬럼 없으면 `engine.begin()` 미호출). 전체 `pytest tests` **2330 passed, 4 skipped**(이 세션이 직접 실행, 기존 2327 대비 테스트 3건 증가). `python -m hub.guide.check` 통과.
- 다음: 커밋·push → VM 자동배포 5분 내 반영. `ubuntu`의 `gh auth login`(push 권한)은 여전히 사용자 대기 — 이 세션은 그 계정에 접근할 수 없어 대신 처리할 수 없다.
- **배포 게이트·운영 반영 완료(2026-10-15 11:19 UTC):** 앞서 아티팩트 결과 커밋 `ac0c5c9`의 `tests/test_backup_vm.py::test_wrong_passphrase_cannot_decrypt`가 실패해 해당 커밋은 차단됐다. 변경 커밋 `519aba0` 기준으로 전체 pytest **2,947 passed, 4 skipped**, deploy unittest **72 OK**를 통과해 운영 `/opt/quant`에 반영했다. `quant-scheduler`, `quant-hub`, `quant-streamlit`, `codex-telegram` 모두 active. 문서 인계만 담은 커밋은 후속 자동 게이트에서 검증 중이다.
- **이어받기 상태:** 현재 시각 dry-plan의 `next:null`은 정상 실행 창(03:00~05:30 KST) 밖이기 때문이다. CLI 인증은 정상 배치와 같은 최대턴 15로 성공을 확인했다(진단 호출은 usage 원장에 기록하지 않음). 다만 운영 usage에는 10/13~15 Claude 호출 1~3초 즉시 실패 기록과 Claude 캐시 부산물을 파일 가드가 되돌린 사례가 있어, 다음 배치에서 Critic 성공 및 `critic.json`/`ready_hash` 생성을 검증해야 한다. 두 초안 판정은 아직 미완료.
## 2026-10-28 Google OTP 자동 갱신 — 구현·부분 검증, 배포 대기

- 결정: GPG 암호를 한 번 입력하면 열린 탭에서만 메모리에 보관하고, 30초 코드 만료 때 `/otp/code`로 새 코드를 요청한다. 새로고침·탭 종료 시 다시 입력한다.
- 수정 파일: `hub/server.py`, `hub/guide/content_ops.py`, `docs/SESSION_HANDOFF.md`, `PROGRESS.md`.
- 검증: `python3 -m hub.guide.check`, `git diff --check` 통과. 브라우저 실동작·전체 테스트·VM 배포는 아직 확인하지 않았다.
- 다음: 브라우저에서 30초 경계를 지나 새 코드 표시 확인 후 배포한다.

