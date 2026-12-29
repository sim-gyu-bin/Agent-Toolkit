# -f는 .zshrc를 건너뛰고 -i는 OMP가 별도 전면 프로세스 그룹을 갖도록 한다.
emulate -L zsh
# 마지막 인자는 대기 재개 시 호출자와 작업을 식별한다.
(( $# == 9 )) || exit 2
cd -- "$1" || exit 1
export PATH="$2" OMP_HERDR_WORKER=1 OMP_ORCH_POLICY="$8" OMP_ORCH_REQUEST="${9##*:}"
[[ -o monitor ]] || exit 1
# 임시 역할 설정은 OMP가 종료될 때까지 이 셸이 유지한다.
"$3" --config "$4" -c --model "$5" --thinking "$6" \
  --config =(print -r -- "$7") --extension "${0:A:h}/worker.ts"
