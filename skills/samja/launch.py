"""OMP 아래에 독립 조사용 CLI 세 개를 나란히 연다."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import time


def capture(*argv):
    return subprocess.check_output(argv, text=True, timeout=30)


def workers():
    agy = shutil.which('agy') or str(Path.home() / '.local/bin/agy')
    models = json.loads((Path(__file__).resolve().parents[2] / 'models.json').read_text())
    neon = models['agy']['neon'] + '-high'
    if neon not in {line.partition('\t')[0] for line in capture(agy, 'models').splitlines()}:
        sys.exit('Neon High 사용 불가: 페인을 열지 않습니다.')
    claude = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'claude/launch.py'))['executable']()
    codex = shutil.which('codex')
    if not codex:
        sys.exit('PATH에서 codex를 찾을 수 없습니다.')
    return [('agy', [agy, '--model', neon, '--mode', 'plan']),
            ('claude', [claude, '--model', models['claude']['opus'], '--effort', 'high', '--tools', 'Read,Grep,Glob']),
            ('codex', [codex, '--model', models['codex']['astra'], '-c', 'model_reasoning_effort="high"', '--sandbox', 'read-only'])]


def action(command, **args):
    return json.loads(capture('herdr-app', 'do', command, json.dumps(args)))


def widths(terminals, verify, ready):
    deadline = time.monotonic() + 3
    while True:
        cols = [verify(t)['cols'] for t in terminals]
        if ready(cols):
            return cols
        if time.monotonic() >= deadline:
            sys.exit('페인 너비 변경을 확인하지 못했습니다. 작업을 전달하지 마세요.')
        time.sleep(0.05)


def prepare_thirds(source, panes, terminals, verify):
    # 표시되지 않은 탭은 hc에서 실제 너비 대신 초기 PTY 크기(예: 120열)를 반환한다.
    action('pane.focus', pane=source)
    parent = os.environ['HC_TERMINAL_ID']
    _, left, right = widths([parent, *terminals], verify,
                            lambda c: abs(c[0] - sum(c[1:])) <= 6)
    # 오른쪽 절반을 다시 반으로 가르기 전에 왼쪽을 전체의 1/3로 줄인다.
    target = round((left + right - 1) / 3)
    cell_px = 8.0
    for _ in range(5):
        diff = left - target
        if not diff:
            return
        px = max(1, round(abs(diff) * cell_px))
        action('pane.resize', pane=panes[1 if diff > 0 else 0],
               direction='left' if diff > 0 else 'right', px=px)
        new_left, _ = widths(terminals, verify, lambda c: c[0] != left)
        cell_px = px / abs(new_left - left)
        left = new_left
    if left != target:
        sys.exit('세 작업자 너비를 맞출 수 없습니다. 창 크기를 확인하세요.')


def launch(source, commands, split, verify):
    target = source
    panes, terminals = [], []
    for index, (name, cmd) in enumerate(commands):
        argv = ['/bin/sh', '-c', 'cd "$1" && shift && exec "$@"', 'samja-worker', os.getcwd(), *cmd]
        result = split(dict(pane=target, direction='right' if index else 'down', argv=argv))
        pane, terminal = result['pane'], result['terminal']
        print(json.dumps(dict(worker=name, pane=pane, terminal=terminal)), flush=True)
        if pane in (source, target) or verify(terminal)['argv'] != argv:
            sys.exit('작업자 식별 실패. 기록한 페인을 보존하고 중복 실행하지 마세요.')
        target = pane
        panes.append(pane)
        terminals.append(terminal)
        if index == 1:
            prepare_thirds(source, panes, terminals, verify)
    action('pane.focus', pane=source)
    widths(terminals, verify, lambda c: max(c) - min(c) <= 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='작업자와 실행 환경만 확인')
    args = parser.parse_args()
    parent = os.getenv('HC_TERMINAL_ID')
    if not parent or not Path(os.getenv('HC_TERMINAL_SOCKET', '')).is_socket():
        sys.exit('Herdr Desktop 내부에서만 실행할 수 있습니다.')
    with open(__file__, 'rb') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        tabs = [tab for s in json.loads(capture('herdr-app', 'ls'))['spaces'] for tab in s['tabs']]
        sources = [t['pane'] for tab in tabs for t in tab['terminals'] if t.get('terminal') == parent]
        if len(sources) != 1:
            sys.exit('호출 페인을 식별할 수 없습니다.')
        for t in json.loads(capture('hc', 'ls'))['terminals']:
            if t['address'] == parent or t['state'] != 'live':
                continue
            info = json.loads(capture('hc', 'get', t['address']))
            argv = info.get('argv') or []
            if (argv[3:4] in (['samja-worker'], ['agy-worker'], ['claude-worker']) or info.get('parent') == parent
                    or (argv and Path(argv[0]).name == 'codex' and '--cd' in argv)):
                sys.exit(f"기존 작업자가 있습니다: {t['address']}. 페인을 열지 않습니다.")
        commands = workers()
        if args.check:
            print(json.dumps(commands))
            return
        launch(sources[0], commands,
               lambda req: json.loads(capture('herdr-app', 'do', 'pane.split', json.dumps(req))),
               lambda tid: json.loads(capture('hc', 'get', tid)))


if __name__ == '__main__':
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
