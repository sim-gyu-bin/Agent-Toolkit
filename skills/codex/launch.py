"""Herdr Desktop 호출 페인 아래에 새 Codex CLI를 실행한다."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys


def capture(*argv):
    return subprocess.check_output(argv, text=True, timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', nargs='*', metavar='모델·강도')
    parser.add_argument('--check', action='store_true', help='실행 인자를 확인하고 분할하지 않음')
    args = parser.parse_args()
    selection = args.selection
    if not selection:
        models = json.loads((Path(__file__).resolve().parents[2] / 'models.json').read_text())
        selection = (models['codex']['astra'], 'high')
    if len(selection) != 2:
        parser.error('모델과 강도를 함께 지정하세요.')
    model, effort = selection
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', model) or effort not in ('low', 'medium', 'high', 'xhigh'):
        parser.error('모델 ID와 low, medium, high, xhigh 중 하나를 지정하세요.')
    options = ['--model', model, '-c', f'model_reasoning_effort="{effort}"']
    parent = os.environ.get('HC_TERMINAL_ID')
    if not parent or not Path(os.environ.get('HC_TERMINAL_SOCKET', '')).is_socket():
        sys.exit('Herdr Desktop 내부에서만 실행할 수 있습니다.')
    src = [t['pane'] for s in json.loads(capture('herdr-app', 'ls'))['spaces']
           for tab in s['tabs'] for t in tab['terminals'] if t.get('terminal') == parent and t.get('pane')]
    if len(src) != 1:
        sys.exit('호출 터미널의 페인을 하나로 식별할 수 없습니다.')
    cli = shutil.which('codex')
    if not cli:
        sys.exit('PATH에서 codex를 찾을 수 없습니다.')
    argv = [cli, '--cd', os.getcwd(), *options]
    if args.check:
        print(json.dumps(argv))
        return
    session = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'herdr/workers.py'))['WorkerSession']()
    result, argv = session.split(src[0], 'codex', argv)
    pane, terminal = result['pane'], result['terminal']
    if not pane or not terminal or pane == src[0] or terminal == parent or json.loads(capture('hc', 'get', terminal))['argv'] != argv:
        sys.exit('작업자 식별 또는 실행 인자 불일치. 작업을 전달하거나 중복 실행하지 마세요.')
    print(json.dumps(dict(pane=pane, terminal=terminal, argv=argv)))


if __name__ == '__main__':
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
