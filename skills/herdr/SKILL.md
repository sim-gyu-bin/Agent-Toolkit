---
name: herdr
description: Herdr의 OMP 작업자 관리와 Desktop CLI 스킬의 호출 환경을 구분한다. 기존 herdr 명령은 HERDR_ENV=1 필수.
---

# Herdr 작업자 관리

위임 여부·모델·동시 작업자 수·승인·보고는 `~/.omp/agent/AGENTS.md`의 공통 정책을 따른다. 이 스킬은 페인 실행 절차만 다룬다.

먼저 `printenv HERDR_ENV HERDR_WORKSPACE_ID HERDR_TAB_ID HERDR_PANE_ID HC_TERMINAL_ID`로 호출 환경을 확인한다. 두 제품의 식별자를 혼용하거나 환경 변수를 임의로 설정하지 않는다. 외부에서 사용자의 Herdr 세션을 대신 제어하지 않는다.

- **기존 `herdr`로 OMP 작업자 관리:** `HERDR_ENV=1` 필수. 아래 `operations.md`와 `troubleshooting.md`를 따른다. Desktop 변수를 대신 쓰지 않는다.
- **Herdr Desktop의 `/agy`, `/claude`, `/codex`, `/samja`:** `herdr-app`과 `hc`를 쓰는 별도 경로다. 각 전용 스킬과 `workers.py`의 호출자 검증을 따른다. `HC_TERMINAL_ID`는 페인 ID가 아니다. 사용자 소유 소켓·현재 OMP 프로세스·실제 창의 단일 페인 매핑이 모두 일치해야 한다. `HERDR_ENV`나 현재 포커스만으로 대상을 정하지 않는다. 검증 실패 시 중지한다.

- 생성·실행·전달·회수·정리: [operations.md](operations.md)
- 시간 초과·상태 불명·출력 누락·CLI 오류가 발생한 경우에만: [troubleshooting.md](troubleshooting.md)

필요한 명령의 도움말만 확인하며 설치된 CLI 문법을 우선한다. 공식 참고: https://github.com/herdrdev/herdr/blob/master/skills/herdr/SKILL.md 및 `herdr --skill`.
