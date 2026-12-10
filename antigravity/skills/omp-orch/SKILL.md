---
name: omp-orch
description: Antigravity CLI에서 /omp-orch on, off, status로 현재 대화의 OMP 위임 모드를 제어한다. 켜져 있으면 일반 작업도 Herdr Desktop 하단의 omp-max 작업자에게 맡기고 Antigravity가 검증한다.
---

# OMP 위임 모드

이 스킬에서 메인은 Antigravity다. 모드는 **이 대화에서만** 유지한다. 새 대화의 기본값은 off. 다른 대화나 터미널에서 모드를 가져오지 않는다.

- `/omp-orch` 또는 `/omp-orch status`: 현재 모드와 이 대화가 생성한 활성 작업자의 유무를 보고한다. 아무것도 실행하지 않는다.
- `/omp-orch on`: 이후 일반 작업 요청도 별도 접두어 없이 아래 절차로 처리한다. 반복 호출은 작업자를 만들지 않는다.
- `/omp-orch off`: 이후 요청은 Antigravity가 직접 처리한다. 진행 중인 작업을 중단하거나 페인을 닫지 않는다.
- 모드 확인·설정과 단순 대화에는 작업자를 만들지 않는다. 작업자에서 다시 위임하지 않는다. 모드를 기억하기 위해 사용자 설정이나 프로젝트 파일을 고치지 않는다.

## 작업 한 건 위임

1. 현재 작업 디렉터리에서 실행한다. `HC_TERMINAL_ID`가 비어 있거나 `HC_TERMINAL_SOCKET`이 소켓이 아니면 중단한다. `herdr-app ls`의 `spaces[].tabs[].terminals[]`에서 `terminal`이 `HC_TERMINAL_ID`인 항목 하나를 찾아 그 `pane`을 부모로 쓴다. Antigravity 본체인지 확인하고, `hc get "$HC_TERMINAL_ID"`의 실행 인자가 `agy-worker` 또는 `samja-worker`인 위임 페인이면 중단한다. 포커스된 페인으로 대체하지 않는다. 이미 맡긴 작업이 있으면 새 작업자를 겹쳐 열지 않는다. 사용자 환경의 동시 작업자 한도와 저장소 지침도 지킨다.
2. `zsh -ic 'alias omp-max'`로 사용자 프로필을 확인한다. 프로젝트의 최근 OMP 세션을 이어받기 위해 첫 위임과 후속 위임 모두 사용자가 직접 OMP를 실행하는 **같은 프로젝트 디렉터리**에서 `omp-max -c`를 실행한다. 기본 `omp`로 대체하지 않는다. 페인을 열기 전 Herdr의 터미널 목록과 로컬 OMP 프로세스의 작업 디렉터리를 확인한다. 같은 디렉터리에 실행 중인 OMP가 있거나 중복 여부가 불분명하면 중단하고 알린다. 사용자의 기존 세션에 메시지를 보내거나 대신 종료하지 않는다.
3. 아래 예시에서 `parent`는 위에서 확인한 부모 페인이다. 사용자 요청을 셸 명령에 보간하지 않는다. `pane.split` 응답의 `pane`과 `terminal`을 함께 기록한다.

   ```sh
   args=$(jq -n --arg p "$parent" --arg cwd "$(pwd -P)" '{pane:$p,direction:"down",argv:["/bin/zsh","-ic","cd -- \"$1\" && omp-max -c","omp-orch-worker",$cwd]}') && herdr-app do pane.split "$args"
   ```

4. `hc get "$terminal"`과 `hc read "$terminal"`로 생성된 OMP가 준비되었는지 확인한다. Antigravity에서만 나눈 관련 결정·현재 상태와 목표·수정 허용 범위·완료 기준·재위임 금지를 하나의 메시지로 요약해 `hc send "$terminal" "$task"`로 전달한다. 로그인·신뢰·권한 승인은 사용자가 직접 한다. 타임아웃을 완료로 취급하지 않는다.
5. `hc wait "$terminal"` 뒤 `hc read "$terminal"`로 결과 또는 승인 대기를 구분한다. Antigravity가 실제 변경과 관련 검사 결과를 확인한다. 조사라면 근거를 대조한다. 실패·승인 대기·검증 불가 시 페인을 유지하고 이유를 알린다.
6. 성공 시 `herdr-app ls`로 **이번에 생성한 pane과 terminal이 아직 같은 쌍**인지 확인하고, `hc get`으로 해당 작업자임을 재확인한 뒤에만 `herdr-app do pane.close "$(jq -n --arg p "$pane" '{pane:$p}')"`로 정리한다. 다른 페인을 닫지 않는다. 최종 보고에는 결과와 실제 검증을 구분한다.
