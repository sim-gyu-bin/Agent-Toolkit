---
name: claude
description: 사용자가 /claude로 지정한 작업만 Herdr Desktop 하단 페인의 Claude Code에 위임하고 OMP가 결과를 검증한다.
---

# Claude Code 작업자

1. `/claude [모델 강도] 작업`을 명시한 경우만 실행한다. 기본은 **opus high**. `opus` 또는 `sonnet`으로 시작하면 바로 다음 단어까지 모델 지정이며 `low`, `medium`, `high` 중 하나를 요구한다. 작업 누락·지원하지 않는 지정은 실행하지 않고 사용법을 알려준다. 다른 모델이나 내부 작업자로 대체하지 않는다.
2. 메인의 유효 실행 프로필·역할 및 작업자 수 제한을 확인한다. 대상 프로젝트 디렉터리에서 `python3 "${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}/skills/claude/launch.py"`를 실행한다. 명시한 모델과 강도만 별도 인자로 추가한다. 작업 본문을 셸 명령으로 실행하지 않는다. 반환된 `pane`, `terminal`, `model`, `effort`를 보관한다. 다른 사용자 터미널에서 호출 환경을 빌려오지 않는다.
3. `hc get <terminal>`과 `hc read <terminal>`로 실행 인자·실제 모델·준비 화면을 확인한 후에만 작업을 전달한다. 계정 제한·모델 불일치·CLI 오류면 중단한다. 로그인·약관·신뢰·도구 승인과 질문은 사용자에게 맡긴다. 자동 승인 옵션은 사용하지 않는다.
4. `hc send <terminal> <작업 지시>`에서 지시는 단일 리터럴 인자로 전달한다. 목표·읽기/수정 허용 경로·프로젝트 규칙·금지 작업·완료 기준을 명시한다. 재위임·비밀 열람·커밋·푸시·테스트·빌드는 맡기지 않는다. `hc wait <terminal> --timeout 120`과 `hc read <terminal> --lines 120`으로 해당 작업의 최종 응답을 회수한다. 초기 idle·시간 초과·승인 대기는 완료가 아니다.
5. OMP가 소스 근거나 변경분을 대조하고 관련 검증을 직접 실행한다. 검증 성공 후 `herdr-app ls`에서 반환된 페인·터미널의 짝과 Claude 점유 상태를 확인하고 그 페인만 `herdr-app do pane.close --pane <pane>`로 닫는다. 실패·승인 대기·점유자 변경·유지 요청 시 보존한다. 기존 부모 페인은 건드리지 않는다.
