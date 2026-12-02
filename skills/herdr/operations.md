# 페인 작업 실행

## 대상 확인과 생성

필요한 CLI 문법은 `herdr --help`, `herdr agent`, `herdr pane`, `herdr integration`에서 확인한다. 인자 없는 `herdr`는 TUI이므로 탐색에 쓰지 않는다. 변경 명령을 인자 없이 시험하지 않는다.

```bash
herdr pane current --current
herdr pane layout --current
herdr integration status
herdr pane split --current --direction right --cwd "$PWD" --env OMP_HERDR_WORKER=1 --no-focus
```

- 기본 위치는 현재 탭·작업 디렉터리다. 다른 workspace·tab·worktree는 사용자 요청이 있을 때만 만든다. 넓은 페인은 오른쪽, 좁거나 세로로 긴 페인은 아래로 나눈다.
- `--current`는 호출 페인이다. 생략 시 사용자 포커스가 선택될 수 있으므로 명시적인 대상을 사용한다.
- split 결과의 `.result.pane.pane_id`를 기록한다. ID는 불투명 핸들이며 예제나 순서로 추측하지 않는다. 이동하면 반환된 새 ID 또는 살아 있는 작업자 이름으로 갱신한다.
- 새 페인이 빈 대화형 셸인지 확인하고 시작한다. 기존 프로세스에 명령을 덮어 보내지 않는다.
- OMP 작업자 페인은 `--env OMP_HERDR_WORKER=1`로 생성한다. 이 표시는 모델·인증·세션 선택이 아니라 메인 실행 별칭의 제목 덮어쓰기를 차단하는 용도다. 메인 페인에는 설정하지 않는다.

## 시작과 이름 지정

### 실행 모드 확인 게이트

1. 현재 메인 프로세스의 실행 인자에서 `--config`와 명시적 옵션을 확인하고 기본 설정·overlay·프로젝트 설정의 역할 및 `task.agentModelOverrides`로 작업자의 모델·추론을 결정한다. 환경 변수 부재나 페인 제목만으로 기본 모드라고 판단하지 않는다. 확인 불가·충돌이면 작업자를 실행하지 않는다.
2. 아래 `<mode-args>`에는 해당 모드의 overlay 경로를 전달한다. 기본 Sol·auto 예시는 다른 모드에 적용하지 않는다. 모델·추론 값은 YAML에서 확인하며 이 문서에 복제하지 않는다.
3. `agent start`의 반환 `argv`와 필요 시 실제 프로세스 인자를 기대한 설정 경로·모델·추론과 대조한다. 일치한 뒤에만 `agent prompt`로 작업을 전달한다. 불일치는 같은 모드로 바로잡고, 임의 모델 대체·fallback이나 승인 우회를 하지 않는다.


```bash
herdr pane rename <returned-pane-id> "역할 · 작업 요약"
herdr agent start <worker-name> --kind omp --pane <returned-pane-id> -- <mode-args> --model <selected-model> --thinking <selected-level> <role-and-tool-args>
herdr agent rename <returned-pane-id> <worker-name>
herdr agent list
```

- 자리표시자는 실제 응답·전역 모델 정책과 해당 실행의 유효 YAML 설정으로 치환한다. OMP 인자는 `omp --help`로 확인한다. 기본 `omp`의 `<mode-args>`는 생략하며 `task`·`scout`·`task-high`·`reviewer`·`security-reviewer`의 Sol 작업자는 `--thinking auto`로 실행해 Jev가 추론 수준을 판정하게 한다. 역할이 고위험이라는 이유로 메인이 `--thinking xhigh`를 고정하지 않는다. 기계적 수정의 Luna 작업자는 승인된 low를 유지한다. `omp-max`·DeepSeek·Claude 별칭은 공통 AGENTS의 해당 모드 정책과 현재 overlay 경로·모델·추론을 따르며 기본 모드의 auto를 임의로 덮어씌우지 않는다. 모든 모드는 기본 프로필을 사용하고 별도 named profile은 전달하지 않는다. 상속된 `OMP_PROFILE`·`PI_PROFILE`·`PI_CODING_AGENT_DIR`이 이전 named profile을 가리키면 먼저 올바른 실행 환경을 구성한다. 별도 새 세션으로 실행하며 `--continue`·`--resume`으로 메인 세션을 복제하지 않는다.
- 전문 역할·관련 프로젝트 제약·수정 범위·승인 경계는 `--append-system-prompt`와 작업 지시에 명시한다. 읽기 전용 조사에는 `--tools read,grep,glob --no-lsp`처럼 도구도 제한한다. 승인 설정은 완화하지 않는다.
- 페인 제목은 `"조사 · 차량 권한 검토"`처럼 어떤 일을 하는지 한글로 지정한다. `omp`·`omp-ds`·`omp-cc` 등 실행 별칭 표시는 메인에만 사용하고 작업자 제목에는 붙이지 않는다. 작업자 이름은 별개인 중복 없는 `[a-z][a-z0-9_-]{0,31}` 제어 식별자다. `pane rename`은 화면 제목, `agent rename`은 작업자 접근 이름이며 서로 대체하지 않는다. 시작·작업자 등록 후 페인 `label`이 지정한 작업 제목인지 확인하고 다르면 `pane rename`으로 복원한다. 기존 사용자 페인은 바꾸지 않는다.
- 담당 작업이 바뀌면 제목부터 갱신한다. 이름을 변경하면 성공 응답을 추적 정보와 이후 호출에 반영한다.
- start 성공은 해당 페인에서 OMP 입력 준비를 감지한 상태다. 오류·시간 초과를 성공으로 취급하지 않는다.

## 전달과 결과 회수

```bash
herdr agent prompt <worker-name> "<목표·범위·계약·완료 기준>"
herdr agent wait <worker-name> --timeout 120000
herdr agent get <worker-name>
herdr agent read <worker-name> --source recent-unwrapped --lines 120
```

독립 작업은 모두 시작해 프롬프트를 전달한 뒤 기다린다. 의존성이 없는 작업을 하나씩 완료시켜 직렬화하지 않는다. 이미 작업 중인 작업자에게 새 일을 겹쳐 보내지 않는다.

`wait`·`prompt --wait`는 프롬프트별 결과 ID가 아니라 작업자의 상태를 기다린다. 기본 종료 상태는 `idle`, `done`, `blocked`이며 완료 여부는 결과로 확인한다. 내부 task의 자동 결과 전달이나 작업자 ID가 생긴다고 가정하지 않는다. 승인·질문 대기는 사용자에게 전달한다.

## 일반 명령과 정리

일반 셸 작업은 `herdr pane run <created-pane-id> "<command>"`, 출력 관찰은 `herdr pane wait-output <created-pane-id> --match "<expected-output>" --timeout 120000`을 사용한다. 후자는 기존 출력도 검사하므로 이전 성공 문자열을 새 실행의 증거로 쓰지 않는다. 장기 프로세스는 상위 하네스의 감독 도구 정책을 따른다.

중단이 필요하면 실제 대상·상태 확인 후 `herdr agent send-keys <worker-name> esc` 또는 `ctrl+c`를 사용한다.

결과와 실제 산출물을 검증한 뒤, 자신이 만든 페인의 점유자가 바뀌지 않았는지 확인하고 `herdr pane close <created-pane-id>`로 정리한다. 파일·데이터 삭제가 수반되면 전역 삭제 승인 정책을 먼저 따른다. 실패한 페인은 원인·출력 확보 전까지 보존한다. 기존 사용자 페인·탭·workspace·세션이나 Herdr 서버는 임의로 종료하지 않는다.
