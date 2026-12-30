# Agent Toolkit

제가 [OMP(Oh My Pi)](https://github.com/can1357/oh-my-pi)에서 쓰는 스킬을 모아 둔 개인용 저장소입니다. 제 작업 방식과 OMP 환경을 기준으로 작성했습니다. 다른 도구와의 호환성은 보장하지 않으니, 필요한 부분만 가져가서 본인 환경에 맞게 다듬어 쓰세요.

- [commit-message](skills/commit-message/SKILL.md): 제가 쓰는 한국어 커밋 메시지 형식입니다.
- [herdr](skills/herdr/SKILL.md): Herdr 페인에서 OMP 작업자를 실행하고 관리하는 절차입니다.
- [idea](skills/idea/SKILL.md): `/idea`로 개인 아이디어 목록을 보고 `/idea 저장`이나 “아이디어 회의 저장해 줘”로 논의를 정리합니다.

## 전역 지침 공유

[OMP 지침](omp/AGENTS.md)과 [Antigravity 지침](antigravity/GEMINI.md)은 모든 프로젝트에 영향을 줍니다. 내용을 검토한 뒤 저장소 루트에서 필요한 항목만 연결하세요. 기존 파일이나 링크는 덮어쓰지 않습니다. 이미 지침이 있다면 먼저 별도로 보관하고 필요한 내용을 합치세요.

```sh
root="$(pwd -P)"
omp_home="${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}"
agy_skills="$HOME/.gemini/antigravity-cli/skills"
mkdir -p "$omp_home/skills" "$agy_skills"
link_missing() {
  if test ! -e "$2" && test ! -L "$2"; then
    ln -s "$root/$1" "$2"
  fi
}
link_missing skills/commit-message "$omp_home/skills/commit-message"
link_missing skills/commit-message "$agy_skills/commit-message"
link_missing omp/AGENTS.md "$omp_home/AGENTS.md"
link_missing antigravity/GEMINI.md "$HOME/.gemini/GEMINI.md"
```

두 CLI는 같은 커밋 스킬을 참조합니다. 링크된 지침을 수정하면 저장소 파일이 바뀌므로 개인 경로나 인증 정보는 넣지 마세요. 모델 프로필, 인증 정보, 세션 기록은 이 연결에 포함되지 않습니다.

## 아이디어 차고 `/idea`

기본 대상은 `~/Desktop/project/Idea-Garage`에 클론한 별도 저장소입니다. 첫 저장 시 색인과 필요한 문서만 만듭니다. 커밋·푸시는 별도로 요청하세요. Agent-Toolkit 루트에서 스킬과 [명령](omp/commands/idea.md)을 연결한 뒤 OMP를 새로 여세요.

```sh
home="${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}"
mkdir -p "$home/skills" "$home/commands"
test ! -e "$home/skills/idea" && test ! -L "$home/skills/idea" && ln -s "$(pwd -P)/skills/idea" "$home/skills/idea"
test ! -e "$home/commands/idea.md" && test ! -L "$home/commands/idea.md" && ln -s "$(pwd -P)/omp/commands/idea.md" "$home/commands/idea.md"
```

## Herdr Agents 패널에 OMP 서브 트리 표시

[omp-live-agents](herdr/omp-live-agents)는 작업 중이거나 승인을 기다리는 로컬 OMP 서브를 부모 아래에 표시합니다. 자식 이름을 누르면 OMP 내장 서브 화면으로, 부모 이름을 누르면 메인으로 돌아갑니다. 화살표로 접고 펼칠 수 있고, 승인 대기 중에는 자동으로 펼쳐집니다. 종료된 서브는 사라집니다. 상태 조회에 모델을 호출하지 않습니다.

macOS의 Herdr Desktop 0.1.21 기본 `sheet-side`와 OMP 19.4.11 TUI 기준입니다. OMP 내부 화면 API를 사용하므로 버전이 다르면 호환성을 확인하세요. `/usr/bin/python3`, `~/.local/bin/hc`, `patch`가 필요합니다. 기존 모드와 확장이 없는 경우만 저장소 루트에서 다음을 실행하세요.

```sh
(
  set -e
  src="$PWD/herdr/omp-live-agents"
  mods="${HERDR_APP_HOME:-$HOME/.config/herdr-app}/mods"
  dest="$mods/omp-live-agents"
  ext="${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}/extensions/herdr-omp-live-tree.ts"
  test ! -e "$ext" && test ! -L "$ext" || exit 1
  patch --dry-run -F 0 -d "$mods/sheet-side" -p1 < "$src/tree.patch"
  mkdir "$dest"
  cp -R "$mods/sheet-side/." "$dest/"
  patch -F 0 -d "$dest" -p1 < "$src/tree.patch"
  cp "$src/bridge.py" "$src/omp-bridge.ts" "$dest/"
  herdr-app check "$dest"
  mkdir -p "$(dirname "$ext")"
  ln -s "$dest/omp-bridge.ts" "$ext"
)
```

활성 레이아웃 JSON을 백업한 뒤 `props.part`가 `agents`인 항목의 `mod`만 `sheet-side`에서 `omp-live-agents`로 바꾸세요. 다른 패널은 그대로 둡니다. Herdr 안의 OMP에서 `/restart` 후 서브를 실행하면 약 2.5초 내에 표시됩니다. 원복하려면 해당 항목을 `sheet-side`로 되돌리고 위에서 만든 확장 링크만 확장 폴더 밖으로 옮긴 다음 OMP를 재시작하세요.

## 위임 모델 설정

저장소 루트의 [models.json](models.json)에서 모델 ID를 관리합니다. 저장소 전체를 유지하고 아래처럼 스킬 폴더를 심볼릭 링크로 연결하세요. 값을 바꾸면 다음 위임부터 적용됩니다. 실행 중인 세션과 OMP 자체 프로필은 변경하지 않습니다.

- `codex.astra`는 `/codex` 기본값과 `/samja`에서 사용합니다. `/omp-orch`는 읽기 전용 탐색(`scout`)에 `codex.luna` High를 고정하고 나머지 역할에는 `codex.astra` 또는 `codex.sol`을 선택합니다.
- `/claude`와 `/samja`의 Claude Code는 `claude.opus`에 `opus`를 두면 CLI가 버전을 선택합니다. `/claude sonnet`은 `claude.sonnet`을 사용합니다.
- `/agy`와 `/samja`의 Antigravity는 `agy models`에 나오는 ID에서 강도 접미사를 뺀 값을 `agy`에 지정합니다. 추론 강도는 각 스킬에서 정합니다.

OMP에서 Claude 5.6을 쓰려면 로컬 프로필의 `modelRoles`에서 해당 역할의 모델을 `anthropic/claude-opus-5-6` 또는 `anthropic/claude-sonnet-5-6`으로 지정하고 기존 추론 강도 접미사는 유지하세요. OMP에 등록된 모델이 Antigravity에도 있는 것은 아닙니다. `agy models`에 원하는 버전과 강도가 표시될 때만 `agy.opus`와 `agy.sonnet`을 각각 변경하세요.

## Antigravity에서 OMP에 위임 (`/omp-orch`)

[`omp-orch`](antigravity/skills/omp-orch/SKILL.md)는 `/agy`와 반대로 Antigravity에서 OMP에 위임합니다. `/omp-orch on` 상태에서 매 작업마다 하단 페인을 새로 열고 같은 프로젝트의 `omp-max -c`로 최근 OMP 대화를 이어갑니다. 같은 프로젝트에 OMP가 이미 실행 중이면 중복 재개하지 않습니다.

다른 프로젝트에서는 여러 Antigravity 세션이 동시에 `/omp-orch`를 시작할 수 있습니다. 같은 프로젝트는 `-c`가 같은 대화를 선택할 수 있으므로 한 번에 한 세션만 시작합니다. 다른 OMP 세션의 `/samja`와는 병행할 수 있습니다.

`/omp-orch on`, `/omp-orch off`, `/omp-orch status`는 현재 Antigravity 대화에만 적용됩니다. 새 대화는 OFF이며 같은 대화를 `agy -c`로 다시 열면 이전 상태가 유지됩니다. 설치 전에 대화로만 설정했던 ON은 처음 한 번 다시 켜세요. 상태와 마지막 페인 정보는 `~/Library/Application Support/Agent-Toolkit/omp-orch.sqlite3`에 보관합니다. 대화 ID를 특정할 수 없으면 위임하지 않습니다.

Antigravity가 [실행기](antigravity/skills/omp-orch/orch.py)를 한 번 호출하면 페인 생성부터 답변 회수와 정리까지 처리합니다. OMP가 상태 조회를 받을 준비가 되면 로컬로 한 번 알립니다. 실행기는 이 알림만으로 입력하지 않고 요청·페인 소유권·세션과 입력 상태를 확인한 뒤 작업을 한 번만 보냅니다. 시간 초과 시 출력된 `resume` 값으로 대기만 이어갑니다. 사용자가 입력 중이거나 승인·서브 작업이 남으면 페인을 보존합니다.

준비가 느리면 `ready_ms`에서 사전 검사(`preflight_ms`), 분할(`split_ms`), 분할 요청부터 준비 통지(`startup_ms`), 입력 확인(`ready_check_ms`)을 구분합니다. 실행 중에는 `send_wait_ms`와 `supervision`의 첫 응답·첫 도구·최종 응답 시간(`first_response_ms`, `first_tool_ms`, `task_ms`), 감독 대기·실행 누계(`review_queue_ms`, `supervision_ms`)를 비교합니다. `result_socket_ms`는 결과 조회, `cleanup_ms`는 완료 감지부터 회수 확인까지입니다. 단위는 밀리초이며 겹치는 구간은 합산하지 않습니다.

Herdr가 시작 중이고 아무것도 입력하지 않았다고 명시한 경우에만 소유권·턴·입력 상태 등을 다시 확인하고 최대 4회 재시도합니다. `send_retries`로 횟수를 확인합니다. 전송 여부가 불확실하면 재전송하지 않습니다. `recovery`와 `recovery_action`에 따라 승인 대기·미전송·시간 초과·보류를 구분하세요.

ON에서도 “이번엔 니가 직접 해”라고 하면 Antigravity가 그 작업만 직접 맡고 다음 요청부터 다시 위임합니다. “니가 조사하고 OMP가 구현해”처럼 단계를 나눌 수도 있습니다.

기존 Herdr 하단 페인과 OMP TUI를 그대로 쓰면서 작업마다 감독 방식과 범위를 말로 정할 수 있습니다. Antigravity가 목표·허용 범위·금지 사항·검증 기준을 정리하고 이번 위임에만 실행기 옵션을 적용합니다.

- “이번엔 꼼꼼하게”는 `--supervision strict`, “빠르게”는 `--supervision fast`입니다. 기본은 `standard`입니다. `fast`는 중간 검토 모델 없이 필수 안전 검사만 하고, 최종 검증은 그대로 합니다.
- “`src/ui`와 `README.md`만 고쳐 줘”는 `--allow 'src/ui' --allow 'README.md'`입니다. 수정 범위는 기본적으로 프로젝트 루트이며 더 좁게 지정하면 해당 파일·디렉터리마다 상대 또는 절대 경로를 전달합니다. “수정 없이 조사만”은 `--allow` 대신 `--read-only`를 씁니다.
- “설계까지만 하고 확인받아”는 `--checkpoint '설계'`입니다. 설계만 맡기고 답변을 회수해 검증한 뒤 Antigravity가 사용자에게 확인합니다. 승인 전에는 다음 작업을 위임하지 않습니다. “이번 페인은 남겨 줘”는 별도 옵션 `--keep-pane`입니다.

독립적으로 나눌 작업은 Antigravity가 서브별 이름과 수정 범위를 미리 정합니다. 예를 들어 “화면은 `src/ui` 안에서, 안내는 `README.md`만 따로 고쳐 줘”라면 다음처럼 나눕니다.

```sh
--allow 'src/ui' --allow 'README.md' \
  --worker-allow 'UiPanel=src/ui' --worker-allow 'UsageGuide=README.md'
```

OMP는 `task`에 `UiPanel`, `sonic`에 `UsageGuide`처럼 사전 배정한 이름을 그대로 사용합니다. 이름은 대문자로 시작하는 영문 CamelCase 32자 이내로 정하며 `Main`은 제외합니다. 한 명에게 여러 경로를 줄 때도 `--worker-allow ID=경로`를 반복합니다. `task`·`task-high`는 지정한 파일이나 디렉터리, `sonic`은 지정한 개별 파일만 수정합니다. 전체 허용 범위를 벗어날 수 없으며, 별도 배정이 없는 서브와 `scout`·`reviewer`·`security-reviewer`는 읽기 전용입니다.

OMP 메인과 서브의 구조화된 파일 변경과 명백히 파괴적인 명령을 실행 전에 검사합니다. 임의 셸 명령이나 간접 실행까지 격리하는 샌드박스는 아닙니다. 위험한 요청은 해당 작업자에게서 차단합니다. 한 서브가 보류돼도 다른 작업자는 계속하며, 종료 시 미해결 보류가 있으면 페인을 남깁니다. 권한 부여와 삭제는 대신 승인하지 않습니다.

Antigravity가 요청에 맞게 `--goal`을 선택합니다. 예를 들어 “로그인 지연 원인만 조사해”는 `--goal debug --read-only`입니다. 같은 파일 읽기가 반복되면 로컬에서 탐색 범위를 좁히도록 안내할 수 있습니다. 그 외 반복 문제는 Neon Medium이 목표 분류·최근 도구 종류·실패 유형·진척 등만 보고 교정 전략을 선택합니다. 검토 프롬프트에 명령·경로·작업 원문을 넣지 않습니다.

메인과 모든 서브가 검토 호출 한도를 공유합니다(`standard` 2회, `strict` 3회, `fast` 0회, 동시 1회). 일시 통신 오류의 재시도도 이 한도 안에서만 한 번 허용합니다. 사용량 소진 시 같은 위임에서 추가 호출을 중지하고, 제공된 경우에만 초기화까지 남은 초를 표시합니다. `supervision.correction`과 `supervision.agents`에서 교정 전달·접근 변경·기존 실패 해소·재반복을 구분합니다. `pending`은 진행 또는 대기 중인 검토 수이며 보류는 `phase: held`입니다. [감독과 복구 기준](antigravity/skills/omp-orch/SKILL.md)을 참고하세요.

정상 진행 중에는 감독 보고를 생략합니다. 개입하면 사유·횟수·해결 여부를 알리고, 확인하지 못한 결과나 회수하지 못한 답변, 남은 페인과 그 이유를 구분해 보고합니다. 보류 시 상태를 수동으로 확인하며 임의로 종료하거나 재전송하지 않습니다. `--resume`은 기존 답변을 기다리는 용도입니다.

신규 UI나 전면 개편은 Antigravity가 내장 이미지 생성기로 시안을 준비합니다. 제공한 이미지가 있으면 우선 사용하고, “시안부터 보여줘”라고 하면 선택 전까지 구현하지 않습니다. “시안 없이 바로 구현해”나 단순 여백 수정에는 생성 단계를 생략합니다. 실행기의 `--design`은 페인을 열기 전에 이미지 파일을 검사합니다. OMP는 시안을 읽고 구현하고, Antigravity가 실제 화면과 비교합니다.

OMP 자동완성은 그대로 유지합니다. 화면에 보이는 제안이 아니라 편집기의 실제 입력 유무(`has_editor_input`)로 미전송 입력을 구분합니다. 입력 내용 자체는 전달하지 않습니다.

페인이 닫혔다고 작업이 통과한 것은 아닙니다. Antigravity가 요청과 실제 결과를 직접 대조합니다. 단순 변경은 적용 위치와 값, 기능 수정은 호출부와 회귀 테스트, 인증·결제·데이터 변경은 권한과 실패 시 복구까지 확인합니다. 충분한 검사는 반복하지 않고, 근거가 있는 결함만 범위를 좁혀 다시 위임합니다. 확인하지 못한 항목은 완료와 구분해 보고합니다.

Antigravity는 작업마다 메인·일반 서브(`task`, `sonic`)·고위험 서브의 Sol/Astra 모델과 추론 강도를 따로 선택합니다. 예: “메인은 Astra high, 일반 서브는 Sol medium으로”. 단순 작업에는 서브를 만들지 않으며 전역 프로필도 바꾸지 않습니다. 결과를 회수하면 보존 요청이 없고 안전하게 정리할 수 있을 때만 이번에 만든 페인을 닫습니다. 페인의 주인이 불분명하면 유지합니다. `/omp-orch status`는 상태 확인, `/omp-orch off`는 이후 위임 중지입니다.

macOS의 Herdr Desktop, `hc`, `herdr-app`, `jq`, `lsof`, Python 3, OMP 19.7.0 기준입니다. `zsh -fi`에서 `omp`에 `~/.omp/agent/config-omp-max.yml`, `-c`, 선택한 모델·강도와 역할 설정을 직접 전달합니다. `.zshrc`의 다른 별칭이나 초기화는 실행하지 않습니다. MCP·LSP 설정은 그대로 사용합니다. 저장소 루트에서 Antigravity CLI 전용 전역 스킬로 연결한 뒤 새 CLI에서 `/skills`로 확인하세요.

```sh
dir="$HOME/.gemini/antigravity-cli/skills"
mkdir -p "$dir"
test ! -e "$dir/omp-orch" && test ! -L "$dir/omp-orch" && ln -s "$(pwd -P)/antigravity/skills/omp-orch" "$dir/omp-orch"
```

재개할 때 모드를 자동으로 알리려면 [Antigravity CLI 훅](https://antigravity.google/docs/hooks)(1.5.31에서 구성)의 `~/.gemini/config/hooks.json`에 아래 항목을 병합하고 CLI를 다시 여세요. 기존 훅을 덮어쓰지 마세요. `/hooks`에서 등록 여부를 확인할 수 있습니다. 훅은 대화 본문을 저장하지 않으며, 상태 변경이나 CLI 재실행 시에만 알립니다.

```json
{
  "omp-orch": {
    "PreInvocation": [
      {
        "type": "command",
        "command": "exec python3 -I -B \"$HOME/.gemini/antigravity-cli/skills/omp-orch/mode.py\"",
        "timeout": 3
      }
    ]
  }
}
```

## Antigravity 상태줄

`omp-orch` 스킬을 위 안내대로 연결한 뒤 `~/.gemini/antigravity-cli/settings.json`의 `statusLine`에 다음 설정을 병합하세요. 경로는 저장소의 실제 절대 경로로 바꾸고, `antigravity/statusline/`의 `statusline.py`와 `statusline_token_meter.py`는 같은 폴더에 두세요.

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 -B /absolute/path/Agent-Toolkit/antigravity/statusline/statusline.py",
    "enabled": true,
    "stack_with_default": true
  }
}
```

기본 상태줄 아래에 현재 대화의 위임 상태, 생성 속도(`tok/s`), 컨텍스트 사용량을 오른쪽 정렬로 표시합니다. 초록색 `● omp-orch ON`은 위임 활성화, 회색 `○ omp-orch OFF`는 비활성화입니다. 상태를 읽지 못하면 `? omp-orch`로 표시합니다. 폭이 좁으면 상태 기호만 남기고, 기호도 들어가지 않으면 속도와 컨텍스트를 우선합니다.

## Antigravity 위임 (Herdr Desktop)

`/agy 로그인 흐름 조사해줘`는 현재 OMP 페인 아래에 새 페인을 열고 **Gemini Neon High**로 작업을 위임합니다. `/agy opus high 이 변경 리뷰해줘`처럼 모델·강도를 함께 지정할 수 있습니다. 별칭은 `neon`, `carbon`, `hydrogen`, `opus`, `sonnet`이며 실제 계정의 `agy models` 목록에 없는 조합은 실행하지 않습니다. OMP가 결과를 검증하며 로그인·신뢰 승인은 사용자가 직접 합니다.

Herdr Desktop(`herdr-app`, `hc`), 로그인된 `agy`, Python 3가 필요합니다. 저장소 루트에서 아래 두 링크를 만든 뒤 OMP를 새로 열어 사용하세요. 기존 파일은 덮어쓰지 않습니다.

```sh
home=${PI_CODING_AGENT_DIR:-"$HOME/.omp/agent"}
mkdir -p "$home/skills" "$home/commands"
test ! -e "$home/skills/agy" && ln -s "$(pwd -P)/skills/agy" "$home/skills/agy"
test ! -e "$home/commands/agy.md" && ln -s "$(pwd -P)/omp/commands/agy.md" "$home/commands/agy.md"
```

## Claude Code 위임 (Herdr Desktop)

`/claude`는 Antigravity를 거치지 않고 **Claude Code**를 현재 OMP 페인 아래에서 실행합니다. 기본은 **Opus High**입니다.

- `/claude 이 변경의 회귀 위험을 리뷰해줘` — Opus High로 검토합니다.
- `/claude sonnet medium 로그인 흐름을 읽고 설명해줘` — 이 작업만 Sonnet Medium을 사용합니다.

형식은 `/claude [모델 강도] 작업`입니다. 모델(`opus`, `sonnet`)과 강도(`low`, `medium`, `high`)는 둘 다 생략하거나 함께 지정하세요. 로그인·폴더 신뢰·도구 승인은 직접 진행합니다. OMP는 결과를 검증한 뒤 작업자 페인만 닫습니다. 실패하거나 승인을 기다리는 페인은 보존합니다.

Herdr Desktop, Python 3, `--model`과 `--effort`를 지원하는 Claude Code가 필요합니다. CLI를 찾지 못하거나 NVM에 여러 버전이 있으면 `CLAUDE_CLI_PATH`에 사용할 실행 파일의 절대 경로를 지정하세요. 다른 기기에서는 저장소 루트에서 아래처럼 등록한 뒤 OMP를 새로 여세요.

```sh
home=${PI_CODING_AGENT_DIR:-"$HOME/.omp/agent"}
mkdir -p "$home/skills" "$home/commands"
test ! -e "$home/skills/claude" && ln -s "$(pwd -P)/skills/claude" "$home/skills/claude"
test ! -e "$home/commands/claude.md" && ln -s "$(pwd -P)/omp/commands/claude.md" "$home/commands/claude.md"
```

## Codex CLI 위임 (Herdr Desktop)

`/codex 이 변경을 읽고 리뷰해줘`는 현재 OMP 페인 아래에 Codex CLI를 열고 **Astra High**로 작업을 위임합니다. `/codex gpt-모델ID medium 로그인 흐름을 설명해줘`처럼 이번 작업만 다르게 지정할 수 있습니다. 다른 모델 ID는 `/codex --model 모델ID 강도 작업` 형식으로 지정하세요. OMP가 결과를 검증한 후 자신이 만든 페인만 닫습니다. 로그인·신뢰·승인은 사용자가 진행합니다.

Herdr Desktop, Python 3, `PATH`에서 실행 가능한 `codex`가 필요합니다. 다른 기기에서는 저장소 루트에서 아래처럼 등록하고 OMP를 새로 여세요.

```sh
home=${PI_CODING_AGENT_DIR:-"$HOME/.omp/agent"}
mkdir -p "$home/skills" "$home/commands"
test ! -e "$home/skills/codex" && ln -s "$(pwd -P)/skills/codex" "$home/skills/codex"
test ! -e "$home/commands/codex.md" && ln -s "$(pwd -P)/omp/commands/codex.md" "$home/commands/codex.md"
```

## 삼자대질 `/samja` (Herdr Desktop)

`/samja 최근 로그인 지연의 원인을 조사해줘`처럼 질문 하나를 전달합니다. OMP는 상단에 두고 하단은 **1:1:1**로 나눕니다. 왼쪽부터 Antigravity(Neon High), Claude Code(Opus High), Codex(Astra High)입니다. 터미널 너비를 정수 열로 환산할 때 최대 1열 차이가 날 수 있습니다. 세 CLI는 코드를 수정하지 않고 같은 질문을 독립 조사합니다. OMP는 다수결 대신 소스 근거와 반례를 확인해 다음 작업을 결정합니다.

| 사용 예시 | OMP가 진행하는 방식 |
|---|---|
| `/samja 로그인 지연의 원인을 찾아줘` | 기본. 먼저 받은 답부터 근거를 확인하고, 세 초안이 모이면 결론을 바꿀 쟁점만 다시 묻습니다. |
| `/samja 빠르게 이 변경이 필요한지 봐줘` | 세 초안은 그대로 받고 결정적인 확인만 합니다. |
| `/samja 심층 캐시 갱신 설계를 검토해줘` | 가장 강한 대안과 비교하고, 잠정 결론을 반박하게 한 뒤 관련 작업자에게 최종안까지 검증받습니다. |

OMP도 자신의 가설과 세 모델이 공유한 전제를 의심합니다. 예를 들어 세 모델이 모두 캐시 문제라고 해도 만료 시점과 실제 지연 시점이 일치하는지 확인합니다. 독립적인 반론은 동시에 묻고, 새 근거가 나오면 원 주장자에게 입장을 유지할지 바꿀지 다시 묻습니다. 고위험 결정이나 `반대 입장에서도 검토해줘` 요청은 의견이 일치해도 반대 검토를 거칩니다.

정해진 횟수만큼 토론하지 않습니다. 핵심 반론이 해소되거나 새 근거가 없거나 추가 조사의 실익이 작으면 끝냅니다. 최종 답은 **권장 행동 · 확인한 근거 · 남은 중대한 반론 · 판단이 바뀔 조건**입니다. 근거가 부족하면 가설을 가를 가장 작은 확인 방법을 제안합니다.

작업자 수는 OMP 대화별로 셉니다. 평소에는 한 세션에서 Herdr 작업자 최대 2명, 내부 작업자를 포함해 총 3명입니다. `/samja`는 현재 세션의 작업자와 승인 대기가 없고 3페인 예외가 허용된 경우에만 세 자리를 모두 사용합니다. 같은 프로젝트의 다른 OMP 세션에서도 별도로 `/samja`를 실행할 수 있습니다. 다른 세션의 승인 대기는 내 실행을 막지 않습니다.

세 CLI를 준비하고 저장소 루트에서 `skills/samja`와 `omp/commands/samja.md`를 다른 명령과 같은 이름·위치로 전역 연결한 뒤 OMP를 새로 여세요. `/agy`, `/claude`, `/codex`, `/samja`는 공통 [작업자 관리 모듈](skills/herdr/workers.py)을 사용합니다. 트리 모드가 있으면 실행기도 현재 세션의 내부 작업자 수를 확인합니다. 기존 페인을 닫거나 승인 화면을 대신 처리하지 않습니다.

[삼자 실행기](skills/samja/samja.py)는 `start` 한 번으로 세 초안을 병렬 요청하고 답이 도착하는 순서대로 출력합니다. `discuss RUN`은 작업자별 질문을 JSON 객체로 받아 기존 페인에 병렬 전달합니다. 한 명에게만 물을 때는 `discuss RUN claude`처럼 본문만 전달할 수도 있습니다. `wait RUN`은 재전송 없이 미회수 답변만 기다립니다. [진행 지침과 예시](skills/samja/SKILL.md)를 참고하세요.

하단은 **각 CLI의 원래 대화형 화면**입니다. Claude는 실행별 훅, Antigravity는 [삼자대질 훅](skills/samja/hooks.py), Codex는 해당 페인 전용 App Server를 사용합니다. Python 3.10 이상과 `uv`가 필요합니다. 첫 사용 시 `uv`가 격리 환경에 `websockets==15.0.1`을 준비합니다. 공개 TCP 포트는 열지 않습니다. Codex는 화면 안정화와 서버 연결을 확인한 뒤 전송합니다. Herdr가 시작 중이라 **아무것도 입력하지 않았다고 명시한 경우**에만 제한적으로 다시 시도합니다.

Antigravity는 `python3 -B skills/samja/hooks.py config`로 출력한 `samja` 항목만 `~/.gemini/config/hooks.json`의 최상위에 추가하세요. 기존 설정을 덮어쓰지 마세요. 미등록 시 Neon의 훅 감독은 사용할 수 없습니다. 일반 대화에서는 훅이 대화 데이터를 전달하지 않습니다.

진행 중 `status RUN`으로 상태를 보고 `steer RUN 작업자 TOKEN`에 정정 지시를 표준 입력으로 전달할 수 있습니다. Codex는 같은 요청의 활성 턴을 대조한 뒤 즉시 전달하고, Neon·Claude는 다음 지원 훅에 예약합니다. 예약은 반영 확정이 아닙니다. 전달되지 않았다면 완료 후 `discuss`로 질문합니다.

검증이 끝나면 `close RUN`이 세 페인을 역순으로 정리합니다. 질문에 `결론 내고 페인 남겨줘`를 붙이면 유지합니다. 미회수 답변·승인 대기·작업자 변경이 있으면 닫지 않습니다.

`preflight_ms`는 사전 검사, `layout_ms`는 배치, `ready_ms`는 각 페인의 준비, `response_ms`는 각 요청의 전송부터 회수, `debate_ms`는 후속 질문 묶음별 마지막 답변 회수까지의 경과 시간 합계, `cleanup_ms`는 정리, `total_ms`는 OMP 판단과 대기를 포함한 총 경과 시간입니다. 병렬 구간은 겹치므로 더하지 않습니다. Antigravity 모델 확인 결과는 5분간 재사용합니다. 계정 변경 직후에는 `python3 -B skills/samja/samja.py check --refresh`로 페인을 열지 않고 다시 확인하세요. 실행기는 `~/Library/Caches/Agent-Toolkit/samja`에 확인 시각과 복구용 실행 정보만 보관하며 질문·답변·화면은 저장하지 않습니다.

## 프로젝트 Wiki (OMP)

[llm-wiki](skills/llm-wiki/SKILL.md)는 프로젝트 문서를 조회(Query)·기록(Ingest)·대조(Lint)하는 스킬입니다. 전역 등록 대신 필요한 프로젝트에만 설치하세요. 대상 프로젝트 루트에 `.omp/skills/llm-wiki/`가 없다면 이 저장소의 `skills/llm-wiki/` 폴더를 그 위치에 복사합니다. 이미 같은 이름의 스킬이 있으면 덮어쓰지 말고 기존 규칙을 유지하세요.

대상 프로젝트에서 OMP를 열어 `/skill:llm-wiki Query 이 기능의 검증 근거를 찾아줘`처럼 호출합니다. Wiki가 없어도 조회할 수 있으며, 조회만으로 문서를 생성하지 않습니다.

## pstack 명령 (OMP)

[Lauren Tan의 pstack](https://github.com/cursor/plugins/tree/main/pstack)을 참고한 한국어 이식판입니다. 원본 전체나 공식 OMP 플러그인은 아닙니다. 기본 대화에는 적용하지 않고, 명령 뒤에 작업을 적을 때만 사용합니다.

| 명령 | 용도 |
|---|---|
| `/poteto-mode` | 메인이 요청에 맞는 조사·수정·검증 절차를 선택 |
| `/why` | 커밋·PR에서 결정 이유를 찾아 추론과 구분 |
| `/blast-radius` | 변경이 닿는 소비자와 안전을 좌우하는 가정 검증 |
| `/arena` | 같은 문제에 대한 독립 답안을 공통 기준으로 비교 |
| `/swarm` | 서로 다른 범위를 나눠 조사하고 결과 통합 |
| `/interrogate` | 변경점의 반례를 찾고 확인된 결함과 미검증 우려 구분 |

예: `/why 이 기본값은 언제, 왜 바뀌었나?` 또는 `/arena 캐시 무효화 설계 두 가지를 비교해줘`.

다른 Mac에서는 저장소 루트에서 다음을 실행한 뒤 OMP를 새로 시작하세요. 기존 이름이 하나라도 있으면 아무 항목도 연결하지 않습니다.

```sh
(
  set -eu
  root=$(pwd -P)
  home=${PI_CODING_AGENT_DIR:-"$HOME/.omp/agent"}
  for name in poteto-mode why blast-radius arena swarm interrogate; do
    for path in "$home/skills/pstack-$name" "$home/commands/$name.md"; do
      if [ -e "$path" ] || [ -L "$path" ]; then echo "이미 존재: $path" >&2; exit 1; fi
    done
    test -f "$root/skills/pstack-$name/SKILL.md"
    test -f "$root/omp/commands/$name.md"
  done
  mkdir -p "$home/skills" "$home/commands"
  for name in poteto-mode why blast-radius arena swarm interrogate; do
    ln -s "$root/skills/pstack-$name" "$home/skills/pstack-$name"
    ln -s "$root/omp/commands/$name.md" "$home/commands/$name.md"
  done
)
```

연결된 경로는 같은 작업 사본을 가리킵니다. 다른 기기에 변경 사항을 보내거나 받을 때는 Git 커밋·푸시 또는 풀을 별도로 실행합니다. [pstack 원본 라이선스](licenses/pstack-MIT.txt).
