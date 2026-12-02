---
name: herdr
description: Herdr 내부에서 OMP 페인 작업자를 위임·관리할 때 사용한다. HERDR_ENV=1 필수.
---

# Herdr 작업자 관리

위임 여부·모델·동시 작업자 수·승인·보고는 `~/.omp/agent/AGENTS.md`의 공통 정책을 따른다. 이 스킬은 페인 실행 절차만 다룬다.

먼저 `printenv HERDR_ENV HERDR_WORKSPACE_ID HERDR_TAB_ID HERDR_PANE_ID`로 호출 환경을 확인한다. `HERDR_ENV=1`일 때만 페인을 제어한다. 외부에서 사용자의 Herdr 세션을 대신 제어하지 않는다.

- 생성·실행·전달·회수·정리: [operations.md](operations.md)
- 시간 초과·상태 불명·출력 누락·CLI 오류가 발생한 경우에만: [troubleshooting.md](troubleshooting.md)

필요한 명령의 도움말만 확인하며 설치된 CLI 문법을 우선한다. 공식 참고: https://github.com/herdrdev/herdr/blob/master/skills/herdr/SKILL.md 및 `herdr --skill`.
