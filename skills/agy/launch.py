"""Herdr Desktop의 호출 페인 아래에 지정한 모델의 Antigravity를 연다."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


ALIASES = {"neon": "gemini-4-neon", "carbon": "gemini-4-carbon",
           "hydrogen": "gemini-4-hydrogen", "opus": "claude-opus-5-5",
           "sonnet": "claude-sonnet-5-5"}


def capture(*args):
    return subprocess.check_output(args, text=True, timeout=30)


def panes():
    return [term for space in json.loads(capture("herdr-app", "ls"))["spaces"]
            for tab in space["tabs"] for term in tab["terminals"]]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("alias", nargs="?", default="carbon", choices=ALIASES)
    p.add_argument("effort", nargs="?", default="high",
                   choices=("low", "medium", "high", "xhigh", "max"))
    p.add_argument("--check", action="store_true", help="모델·호출 페인만 확인")
    args = p.parse_args()
    parent = os.getenv("HC_TERMINAL_ID")
    if not parent or not Path(os.getenv("HC_TERMINAL_SOCKET", "")).is_socket():
        sys.exit("Herdr Desktop 내부에서만 실행할 수 있습니다.")
    sources = [t for t in panes() if t.get("terminal") == parent and t.get("pane")]
    if len(sources) != 1:
        sys.exit("호출 터미널과 일치하는 고유 페인이 없습니다.")
    agy = shutil.which("agy") or str(Path.home() / ".local/bin/agy")
    model = f"{ALIASES[args.alias]}-{args.effort}"
    available = [line.partition("\t")[0] for line in capture(agy, "models").splitlines()]
    if model not in available:
        choices = [m for m in available if m.startswith(ALIASES[args.alias] + "-")]
        sys.exit(f"사용할 수 없는 모델: {model}. 가능한 값: {', '.join(choices) or '없음'}")
    if args.check:
        print(model)
        return
    argv = ["/bin/sh", "-c", 'cd "$1" && exec "$2" --model "$3"', "agy-worker",
            os.getcwd(), agy, model]
    request = {"pane": sources[0]["pane"], "direction": "down", "argv": argv}
    result = json.loads(capture("herdr-app", "do", "pane.split", json.dumps(request)))
    pane, terminal = result.get("pane"), result.get("terminal")
    if not pane or not terminal or pane == sources[0]["pane"] or terminal == parent:
        sys.exit(f"새 작업자 식별 실패: {result}. 중복 실행하지 마세요.")
    if json.loads(capture("hc", "get", terminal)).get("argv") != argv:
        sys.exit(f"작업자 실행 인자 불일치: {terminal}. 작업을 전달하지 마세요.")
    print(json.dumps({"pane": pane, "terminal": terminal, "model": model}))


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
