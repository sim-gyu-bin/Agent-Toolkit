# Agent Toolkit

제가 [OMP(Oh My Pi)](https://github.com/can1357/oh-my-pi)에서 쓰는 스킬을 모아 둔 개인용 저장소입니다. 제 작업 방식과 OMP 환경을 기준으로 작성했습니다. 다른 도구와의 호환성은 보장하지 않으니, 필요한 부분만 가져가서 본인 환경에 맞게 다듬어 쓰세요.

- [commit-message](skills/commit-message/SKILL.md): 제가 쓰는 한국어 커밋 메시지 형식입니다.
- [herdr](skills/herdr/SKILL.md): Herdr 페인에서 OMP 작업자를 실행하고 관리하는 절차입니다.

## Antigravity에서 OMP에 위임 (`/omp-orch`)

[`omp-orch`](antigravity/skills/omp-orch/SKILL.md)는 `/agy`와 반대로 Antigravity에서 OMP에 위임합니다. `/omp-orch on`을 입력하면 다음 작업부터 **같은 프로젝트에서 입력 대기 중인 `omp-max` 페인**을 재사용합니다. 없을 때만 하단 페인에 `omp-max -c`를 실행합니다. 다른 프로젝트의 페인은 건드리지 않고, 같은 프로젝트의 후보가 여럿이거나 작업 중이면 중복 실행하지 않습니다.

Antigravity는 작업을 보낼 때 `hc send --wait`로 해당 OMP 턴을 기다립니다. 대기 시간이 지나도 작업을 다시 보내지 않고 대기만 이어가며, 완료되면 페인에서 답을 읽어 보고합니다.

Antigravity는 결과를 검증하고 **작업이 끝나도 페인을 열어 둡니다.** `/omp-orch status`는 상태를 확인합니다. `/omp-orch off`는 위임을 즉시 끄고, 같은 프로젝트에 정리 가능한 유휴 `omp-max` 페인이 하나 있으면 닫을지 묻습니다. 명시적으로 동의해야 닫습니다. 거절하거나 응답하지 않으면 페인은 유지됩니다. 새 대화의 기본값은 off입니다. 페인을 닫은 뒤에도 같은 폴더에서 `omp-max -c`로 최근 OMP 대화를 재개할 수 있습니다.

Herdr Desktop, `hc`, `herdr-app`, `jq`, 대화형 zsh에서 동작하는 `omp-max`가 필요합니다. 저장소 루트에서 Antigravity CLI 전용 전역 스킬로 연결한 뒤 새 CLI에서 `/skills`로 확인하세요.

```sh
dir="$HOME/.gemini/antigravity-cli/skills"
mkdir -p "$dir"
test ! -e "$dir/omp-orch" && test ! -L "$dir/omp-orch" && ln -s "$(pwd -P)/antigravity/skills/omp-orch" "$dir/omp-orch"
```

## Antigravity 위임 (Herdr Desktop)

`/agy 로그인 흐름 조사해줘`는 현재 OMP 페인 아래에 새 페인을 열고 **Gemini 4 Neon High**로 작업을 위임합니다. `/agy opus high 이 변경 리뷰해줘`처럼 모델·강도를 함께 지정할 수 있습니다. 별칭은 `neon`, `carbon`, `hydrogen`, `opus`, `sonnet`이며 실제 계정의 `agy models` 목록에 없는 조합은 실행하지 않습니다. OMP가 결과를 검증하며 로그인·신뢰 승인은 사용자가 직접 합니다.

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

`/codex 이 변경을 읽고 리뷰해줘`는 현재 OMP 페인 아래에 Codex CLI를 열고 **GPT-6.2 Astra High**로 작업을 위임합니다. `/codex gpt-6.2-astra medium 로그인 흐름을 설명해줘`처럼 이번 작업만 다르게 지정할 수 있습니다. 다른 모델 ID는 `/codex --model 모델ID 강도 작업` 형식으로 지정하세요. OMP가 결과를 검증한 후 자신이 만든 페인만 닫습니다. 로그인·신뢰·승인은 사용자가 진행합니다.

Herdr Desktop, Python 3, `PATH`에서 실행 가능한 `codex`가 필요합니다. 다른 기기에서는 저장소 루트에서 아래처럼 등록하고 OMP를 새로 여세요.

```sh
home=${PI_CODING_AGENT_DIR:-"$HOME/.omp/agent"}
mkdir -p "$home/skills" "$home/commands"
test ! -e "$home/skills/codex" && ln -s "$(pwd -P)/skills/codex" "$home/skills/codex"
test ! -e "$home/commands/codex.md" && ln -s "$(pwd -P)/omp/commands/codex.md" "$home/commands/codex.md"
```

## 삼자대질 `/samja` (Herdr Desktop)

`/samja 최근 로그인 지연의 원인을 조사해줘`처럼 질문 하나를 전달합니다. OMP는 상단에 두고 하단은 **1:1:1**로 나눕니다. 왼쪽부터 Antigravity(Neon High), Claude Code(Opus High), Codex(Astra High)입니다. 터미널 너비를 정수 열로 환산할 때 최대 1열 차이가 날 수 있습니다. 세 CLI는 코드를 수정하지 않고 같은 질문을 독립 조사합니다. OMP는 다수결 대신 소스 근거와 반례를 확인해 다음 작업을 결정합니다.

권장 행동이 같으면 근거만 확인하고 끝냅니다. 행동이 갈리면 OMP가 먼저 작은 검사로 가를 수 있는지 보고, 필요한 경우에만 쟁점 하나를 골라 관련된 두 모델 사이에 반박과 응답을 중계합니다. 라운드 수를 정하거나 합의를 강요하지 않습니다. 최종 답은 **권장 행동 하나 · 선택 근거 · 판단이 바뀔 조건**입니다. 증거가 부족하면 다음에 무엇을 확인할지 권합니다.

세 CLI를 모두 준비하고 다른 작업자가 없는 상태에서 사용하세요. 작업자 수 정책이 2명이라면 `/samja` 전용 예외를 먼저 승인해야 합니다. 기존 페인을 닫거나 승인 화면을 대신 처리하지 않습니다. 저장소 루트에서 `skills/samja`와 `omp/commands/samja.md`를 다른 명령과 같은 이름·위치로 전역 연결한 뒤 OMP를 새로 여세요.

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
