# 대화형 zsh에서 source한다. 인자: 프로젝트, 메인, 일반 작업자, 고위험 작업자.
() {
  emulate -L zsh
  (( $# == 4 )) || return 2
  local cwd=$1 spec model effort ids
  local config=${${(%):-%x}:A:h:h:h:h}/models.json
  ids=$(jq -er '.codex | [.astra, .sol] | if all(.[]; type == "string" and test("^[A-Za-z0-9][A-Za-z0-9._-]*$")) then join(" ") else error("Astra/Sol 모델 ID 오류") end' "$config") || return 2
  local -a roles
  shift
  for spec in "$@"; do
    model=${spec%%:*}; effort=${spec#*:}
    case $effort in low|medium|high|xhigh) ;; *) return 2 ;; esac
    case $model in
      astra) roles+=("openai-codex/${ids%% *}:${effort}") ;;
      sol)   roles+=("openai-codex/${ids#* }:${effort}") ;;
      *) return 2 ;;
    esac
  done
  cd -- "$cwd" || return 1
  (( $+aliases[omp-max] )) || { print -u2 'omp-max 별칭 없음'; return 1; }
  omp-max -c --model "${roles[1]%:*}" --thinking "${roles[1]##*:}" --config =(printf 'task:\n  agentModelOverrides:\n    task: "%s"\n    scout: "%s"\n    sonic: "%s"\n    task-high: "%s"\n    reviewer: "%s"\n    security-reviewer: "%s"\n' "$roles[2]" "$roles[2]" "$roles[2]" "$roles[3]" "$roles[3]" "$roles[3]")
} "$@"
