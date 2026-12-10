---
name: omp-orch
description: Antigravity CLI에서 /omp-orch on, off, status로 현재 대화의 OMP 위임 모드를 제어한다. 켜져 있으면 일반 작업도 Herdr Desktop 하단의 omp-max 작업자에게 맡기고 Antigravity가 검증한다.
---

# OMP 위임 모드

이 스킬에서 메인은 Antigravity다. 모드는 **이 대화에서만** 유지한다. 새 대화의 기본값은 off. 다른 대화나 터미널에서 모드를 가져오지 않는다.

- `/omp-orch` 또는 `/omp-orch status`: 현재 모드와 마지막으로 사용한 페인을 보고한다. 페인을 열거나 작업을 보내지 않는다.
- `/omp-orch on`: 이후 일반 작업 요청도 별도 접두어 없이 아래 절차로 처리한다. 반복 호출은 작업자를 만들지 않는다.
- `/omp-orch off`: 즉시 이후 위임을 끄고 아래의 선택적 페인 정리 절차를 따른다. `off` 자체는 종료 동의가 아니다.
- 모드 확인·설정과 단순 대화에는 작업자를 만들지 않는다. 작업자에서 다시 위임하지 않는다. 모드를 기억하기 위해 사용자 설정이나 프로젝트 파일을 고치지 않는다.

## off에서만 페인 정리

1. 아래 위임 절차 1~2단계와 같은 호출 환경·프로젝트·프로필 확인 및 판별기를 사용하되, 페인을 새로 열거나 작업을 보내지 않는다. `open`이면 정리할 대상 없이 종료한다. `hold`이거나 조회가 실패하면 그대로 둔다.
2. `inspect`이면 `hc read`로 작업·승인 대기·미전송 입력이 없는 빈 프롬프트인지 확인한다. 다른 작업자가 사용 중이거나 상태가 불분명하면 그대로 둔다. 적합하면 현재 프로젝트 경로, pane·terminal ID, OMP 프로세스 PID를 기록한다. **“프로젝트 <경로>의 OMP 페인 <pane> (<terminal>)을 닫을까요? 닫으면 실행 중인 OMP가 종료됩니다. 기본은 유지입니다.”**라고 사용자에게 묻고 답을 기다린다. 거절·취소·무응답이면 닫지 않는다.
3. 그 대상에 대해 명시적으로 동의한 경우에만 목록과 `hc get`·`hc read`를 새로 조회한다. 페인·터미널·프로세스 PID·프로젝트·프로필이 동일하고 여전히 유일한 유휴 후보일 때만 `herdr-app do pane.close "$(jq -n --arg p "$pane" '{pane:$p}')"`를 한 번 실행한다. 대상이나 상태가 바뀌면 승인은 무효다. 다른 페인으로 대체하거나 강제 종료하지 않는다. 목록에서 해당 페인이 사라졌을 때만 종료 완료를 보고한다.

## 작업 한 건 위임

1. 현재 작업 디렉터리에서 실행한다. `HC_TERMINAL_ID`가 비어 있거나 `HC_TERMINAL_SOCKET`이 소켓이 아니면 중단한다. `herdr-app ls`의 `spaces[].tabs[].terminals[]`에서 `terminal`이 `HC_TERMINAL_ID`인 항목 하나를 찾아 그 `pane`을 부모로 쓴다. Antigravity 본체인지 확인하고, `hc get "$HC_TERMINAL_ID"`의 실행 인자가 `agy-worker` 또는 `samja-worker`인 위임 페인이면 중단한다. 포커스된 페인으로 대체하지 않는다. 이미 맡긴 작업이 있으면 새 작업자를 겹쳐 열지 않는다. 사용자 환경의 동시 작업자 한도와 저장소 지침도 지킨다.
2. 새 위임마다 현재 로컬 머신의 Herdr OMP 페인(`app == "omp"`, 다른 탭 포함)을 조회한다. 각 터미널의 `hc get` 결과를 배열로 모아 아래 판별기에 전달한다. 조회 실패를 빈 목록으로 처리하지 않는다. 프로젝트는 터미널 시작 위치인 `cwd`나 탭 이름이 아니라 **실행 중인 `foreground.cwd`**로 비교한다. 경로가 심볼릭 링크면 먼저 물리 경로로 정규화한다. `config`는 `zsh -ic 'alias omp-max'`에서 확인한 실제 설정 파일의 절대 경로다.

   ```sh
   jq --arg cwd "$(pwd -P)" --arg config "$config" -f "$HOME/.gemini/antigravity-cli/skills/omp-orch/select-pane.jq"
   ```

   - `inspect`: `hc read`로 입력 가능한 빈 프롬프트인지 확인한다. 작업·승인 대기·사용자가 작성 중인 입력·다른 작업자에게 위임된 세션이면 보내지 않는다. 안전하면 **기존 터미널로 4단계**에 간다. 사용자가 직접 띄운 페인도 같은 조건이면 재사용한다.
   - `hold`: 이유를 알리고 중단한다. 작업 중인 페인에 끼어들거나 대신 새 세션을 열지 않는다.
   - `open`: 같은 프로젝트에 Herdr 밖에서 실행 중인 OMP도 없는지 확인한다. 중복 여부가 불명확하면 중단한다. 없을 때만 3단계를 실행한다.
3. 확인한 부모 페인 아래에 `omp-max -c`를 실행한다. `pane.split` 응답의 `pane`과 `terminal`을 함께 기록한다.

   ```sh
   args=$(jq -n --arg p "$parent" --arg cwd "$(pwd -P)" '{pane:$p,direction:"down",argv:["/bin/zsh","-ic","cd -- \"$1\" && omp-max -c","omp-orch-worker",$cwd]}') && herdr-app do pane.split "$args"
   ```

4. 전달 직전 `herdr-app ls`와 `hc get "$terminal"`로 같은 pane·terminal 쌍, OMP 프로필·프로젝트·입력 가능 상태를 다시 확인한다. 새 페인은 시작이 끝날 때까지 기다린다. Antigravity에서만 나눈 결정·목표·수정 범위·완료 기준·재위임 금지를 요약해 `hc send "$terminal" "$task"`로 전달한다. 로그인·신뢰·권한 승인은 사용자가 직접 한다.
5. `hc wait "$terminal"` 뒤 `hc read "$terminal"`로 완료와 승인 대기를 구분한다. 타임아웃은 완료가 아니다. Antigravity가 실제 변경과 검사 결과(조사는 근거)를 확인하고 보고한다. **작업 성공·실패만으로는 페인을 닫지 않는다.** 다음 위임에서 다시 식별하고, 사용자가 닫은 페인을 마지막 ID만으로 재사용하지 않는다.
