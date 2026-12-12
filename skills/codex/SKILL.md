---
name: codex
description: 사용자가 /codex로 요청한 작업만 Herdr Desktop 하단 페인의 Codex CLI에 위임하고 OMP가 결과를 검증한다.
---

# Codex CLI 작업자

1. `/codex 작업`은 모델 인자 없이 실행해 `models.json`의 `codex.astra`와 `high`를 사용한다. `/codex gpt-모델ID 강도 작업`은 이번 세션만 지정한다. 첫 단어가 `gpt-`로 시작하면 모델로 처리하고 바로 다음 단어로 `low`, `medium`, `high`, `xhigh` 중 하나를 요구한다. 다른 모델 ID는 `/codex --model 모델ID 강도 작업`으로 지정한다. 작업이 비어 있거나 지정이 불완전하거나 모델을 사용할 수 없으면 멈춘다. 일반 대화에서는 실행하지 않는다.
2. 메인의 유효 실행 프로필·역할과 작업자 수 제한을 확인한다. 대상 프로젝트 루트에서 `python3 "${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}/skills/codex/launch.py"`를 실행한다. 명시한 경우에만 모델 ID와 강도를 위치 인자로 전달한다. 작업 본문은 셸 인자로 넘기지 않는다. 실행기는 자신의 Desktop 페인만 분할한다. 환경을 위조하거나 외부 셸에서 다른 사용자의 창을 제어하지 않는다.
3. 반환된 `pane`, `terminal`, `argv`를 기록한다. `hc get <terminal>` 및 `hc read <terminal>`로 실행 위치·실제 모델과 추론·입력 준비를 확인한 뒤에만 전달한다. 로그인·신뢰·승인·한도 문제는 사용자에게 알린다. 승인 우회·샌드박스 완화·다른 모델 대체 금지.
4. `hc send <terminal> <지시>`의 지시는 단일 리터럴 인자로 전달한다. 목표, 허용 파일, 수정 여부, 프로젝트 제약, 완료 기준을 명시한다. 비밀 열람·재위임·커밋·푸시·빌드·테스트는 맡기지 않는다. `hc wait <terminal> --timeout 120`과 `hc read <terminal> --lines 120`으로 최종 응답을 회수한다. 초기 idle·승인 대기·시간 초과는 완료가 아니다.
5. OMP가 소스 근거 또는 변경분을 확인하고 필요한 검증을 직접 실행한다. 성공하면 `herdr-app ls`에서 자신이 만든 페인·터미널의 짝과 점유자를 확인하고 `herdr-app do pane.close --pane <pane>`로 해당 페인만 닫는다. 실패·승인 대기·유지 요청·점유자 변경이면 닫지 않는다.
