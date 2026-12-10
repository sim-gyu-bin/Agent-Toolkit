# 입력: 로컬 OMP 페인별 hc get 응답 배열. cwd/config는 호출자가 절대 경로로 전달한다.
map(select(.foreground.cwd == $cwd or (.foreground.cwd // "") == "")) as $matches
| if ($matches | length) == 0 then {action:"open"}
  elif ($matches | length) != 1 then {action:"hold", reason:"후보가 여러 개임"}
  else $matches[0] as $p | ($p.foreground.argv // []) as $args
  | if $p.foreground.cwd != $cwd or $p.foreground.name != "omp" or ($p.address // "") == "" then {action:"hold", reason:"프로젝트 또는 터미널 식별 불가"}
    elif ([$args | range(0;length) as $i | select(.[$i] == "--config") | .[$i+1]] != [$config]) then {action:"hold", reason:"omp-max 프로필 불일치"}
    elif ($p.status.state == "working") then {action:"hold", reason:"작업 중"}
    else {action:"inspect", terminal:$p.address} end
  end
