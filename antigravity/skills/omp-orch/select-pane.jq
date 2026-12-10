# 입력: 로컬 OMP 페인별 hc get 응답 배열. 기존 세션은 유휴여도 재개하지 않는다.
if any(.[]; (.foreground.cwd // "") == "" or .foreground.cwd == $cwd)
then {action:"hold", reason:"같은 프로젝트의 OMP가 있거나 작업 경로를 식별할 수 없음"}
else {action:"open"} end
