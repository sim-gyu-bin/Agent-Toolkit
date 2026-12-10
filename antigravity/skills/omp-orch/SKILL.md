---
name: omp-orch
description: Antigravity CLI에서 /omp-orch on, off, status로 현재 대화의 OMP 위임 모드를 제어한다. 켜져 있으면 일반 작업도 Herdr Desktop 하단의 omp-max 작업자에게 맡기고 Antigravity가 검증한다.
---

# OMP 위임 모드

이 스킬에서 메인은 Antigravity다. 모드는 **이 대화에서만** 유지한다. 새 대화의 기본값은 off. 다른 대화나 터미널에서 모드를 가져오지 않는다.

- `/omp-orch` 또는 `/omp-orch status`: 현재 모드와 마지막으로 사용한 페인을 보고한다. 페인을 열거나 작업을 보내지 않는다.
- `/omp-orch on`: 이후 일반 작업 요청도 별도 접두어 없이 아래 절차로 처리한다. 반복 호출은 작업자를 만들지 않는다.
- `/omp-orch off`: 이후 위임을 즉시 끈다. 진행 중인 작업을 중단하거나 기존 사용자 페인을 닫지 않는다.
- 모드 확인·설정과 단순 대화에는 작업자를 만들지 않는다. 작업자에서 다시 위임하지 않는다. 모드를 기억하기 위해 사용자 설정이나 프로젝트 파일을 고치지 않는다.

## 작업별 실행 옵션

Antigravity가 매번 OMP 메인, 일반 서브(`task`, `scout`, `sonic`), 고위험 서브(`task-high`, `reviewer`, `security-reviewer`)를 독립적으로 선택한다. 각 값은 `sol:medium`, `astra:high`처럼 모델(`sol` 또는 `astra`)과 추론 강도(`low`, `medium`, `high`, `xhigh`)를 지정한다. 사용자 명시값이 우선이다. 일반 작업은 메인·일반 서브 `sol:medium`, 고위험 서브 `astra:high`를 기준으로 하되 인증·데이터 변경·복합 디버깅은 메인도 `astra:high`를 우선한다.

단순 작업은 서브 없이 처리한다. 독립적으로 나눌 필요가 있을 때만 허용하는 서브 이름·모델·범위·인원수를 위임 메시지에 명시한다. OMP는 실행 인자와 유효 역할 매핑을 먼저 확인하며, 지정 외 역할·모델 대체·서브의 재위임은 허용하지 않는다. 실행기는 이번 프로세스에만 적용되는 임시 오버레이를 사용한다. 사용자 설정 파일은 편집하지 않는다.

## 작업 한 건 위임

1. 현재 작업 디렉터리에서 실행한다. `HC_TERMINAL_ID`가 비어 있거나 `HC_TERMINAL_SOCKET`이 소켓이 아니면 중단한다. `herdr-app ls`의 `spaces[].tabs[].terminals[]`에서 `terminal`이 `HC_TERMINAL_ID`인 항목 하나를 찾아 그 `pane`을 부모로 쓴다. Antigravity 본체인지 확인하고, `hc get "$HC_TERMINAL_ID"`의 실행 인자가 `agy-worker` 또는 `samja-worker`인 위임 페인이면 중단한다. 포커스된 페인으로 대체하지 않는다. 이미 맡긴 작업이 있으면 새 작업자를 겹쳐 열지 않는다. 사용자 환경의 동시 작업자 한도와 저장소 지침도 지킨다.
2. 로컬 Herdr OMP 터미널의 `hc get` 결과를 모아 `select-pane.jq`에 `--arg cwd "$(pwd -P)"`로 전달한다. `foreground.cwd`는 물리 경로로 정규화한다. 조회 실패·`hold`이면 중단한다. Herdr 밖에서도 같은 프로젝트의 OMP가 실행 중이면 `-c` 중복 재개를 피하기 위해 중단한다. **기존 페인은 유휴여도 재사용하거나 대신 닫지 않는다.**
3. 매번 새 하단 페인을 연다. 아래 변수 `main`, `general`, `review`에 선택한 값을 넣는다. 예: `main=astra:high`, `general=sol:medium`, `review=astra:high`. 반환된 pane·terminal 쌍을 이번 작업에 기록한다.

   ```sh
   args=$(jq -n --arg p "$parent" --arg cwd "$(pwd -P)" --arg m "$main" --arg g "$general" --arg r "$review" '{pane:$p,direction:"down",argv:["/bin/zsh","-ic","source \"$HOME/.gemini/antigravity-cli/skills/omp-orch/launch.zsh\" \"$@\"","omp-orch-worker",$cwd,$m,$g,$r]}') && herdr-app do pane.split "$args"
   ```

4. `herdr-app ls`와 `hc get "$terminal"`로 새 pane·terminal 쌍, 실행 중인 OMP의 PID·프로젝트·모델·실행 옵션을 확인하고 PID를 기록한다. 준비된 뒤 Antigravity에서 나눈 결정·목표·수정 범위·서브 사용 여부·완료 기준을 `hc send --wait "$terminal" "$task"`로 한 번만 전달한다. 전송 후 턴을 끝내지 않는다.
5. 대기 결과에 따라 위임을 마무리한다.
   - 완료: `hc read "$terminal"`로 이번 요청의 최종 답을 읽는다. Antigravity가 실제 변경과 검사 결과(조사는 근거)를 확인한 후 사용자에게 보고한다.
   - 타임아웃: 완료도 전송 실패도 아니다. **재전송하지 말고** 다음 도구 호출에서 `hc wait "$terminal"`로 같은 작업을 계속 기다린다. 대기 중 메시지가 오면 먼저 처리하고, 작업이 남았으면 대기를 이어간다.
   - `not_started`·승인 대기·오류·예상 밖 종료: `hc get "$terminal"`과 `hc read "$terminal"`로 실제 상태를 확인한다. 실행 중이면 대기하고, 사용자 조치가 필요하면 이유를 알린다. 자동 재전송하거나 승인을 대신하지 않는다.

6. 매 작업이 끝나면 성공·최종 실패 모두 결과와 검사 근거를 회수한 뒤 **이번에 만든 페인만** 정리한다. `herdr-app ls`, `hc get`, `hc read`로 저장된 pane·terminal·PID가 같고 OMP가 유휴이며 사용자 입력이나 진행 중인 서브가 없음을 재확인한 뒤 `herdr-app do pane.close "$(jq -n --arg p "$pane" '{pane:$p}')"`를 실행한다. 목록에서 사라진 것을 확인하고 결과를 보고한다. 타임아웃·승인 대기는 작업 종료가 아니다. 소유권이나 상태가 불명확하면 닫지 말고 이유를 알린다.
