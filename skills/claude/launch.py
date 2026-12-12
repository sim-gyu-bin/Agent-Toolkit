"""호출한 Herdr Desktop 페인 아래에 Claude Code를 실행한다."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def capture(*argv):
    return subprocess.check_output(argv, text=True, timeout=30)


def executable():
    configured = os.environ.get('CLAUDE_CLI_PATH')
    if configured:
        path = Path(configured).expanduser()
        if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
            sys.exit('CLAUDE_CLI_PATH에 실행 가능한 절대 경로를 지정하세요.')
        return str(path)
    found = shutil.which('claude')
    if found:
        return found
    local = Path.home() / '.local/bin/claude'
    if local.is_file() and os.access(local, os.X_OK):
        return str(local)
    nvm = Path(os.environ.get('NVM_DIR', Path.home() / '.nvm'))
    candidates = [p for p in nvm.glob('versions/node/*/bin/claude') if p.is_file() and os.access(p, os.X_OK)]
    if len(candidates) == 1:
        return str(candidates[0])
    sys.exit('Claude CLI를 하나로 식별할 수 없습니다. CLAUDE_CLI_PATH를 지정하세요.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', nargs='*', metavar='모델·강도')
    parser.add_argument('--check', action='store_true', help='페인을 열지 않고 실행 준비 확인')
    args = parser.parse_args()
    if args.selection and len(args.selection) != 2:
        parser.error('모델과 강도를 함께 지정하세요. 예: sonnet medium')
    model, effort = args.selection or ('opus', 'high')
    if model not in ('opus', 'sonnet') or effort not in ('low', 'medium', 'high'):
        parser.error('지원 조합: opus|sonnet + low|medium|high')
    model = json.loads((Path(__file__).resolve().parents[2] / 'models.json').read_text())['claude'][model]
    parent = os.environ.get('HC_TERMINAL_ID')
    if not parent or not Path(os.environ.get('HC_TERMINAL_SOCKET', '')).is_socket():
        sys.exit('Herdr Desktop 내부에서만 실행할 수 있습니다.')
    panes = [t['pane'] for s in json.loads(capture('herdr-app', 'ls'))['spaces']
             for tab in s['tabs'] for t in tab['terminals'] if t.get('terminal') == parent and t.get('pane')]
    if len(panes) != 1:
        sys.exit('호출 터미널의 페인을 하나로 식별할 수 없습니다.')
    cli = executable()
    help_text = capture(cli, '--help')
    if '--model <model>' not in help_text or '--effort <level>' not in help_text:
        sys.exit('이 Claude Code 버전은 모델·강도 지정을 지원하지 않습니다.')
    if args.check:
        print(model, effort)
        return
    argv = ['/bin/sh', '-c', 'cd "$1" && shift && exec "$@"', 'claude-worker', os.getcwd(),
            cli, '--model', model, '--effort', effort]
    request = dict(pane=panes[0], direction='down', argv=argv)
    result = json.loads(capture('herdr-app', 'do', 'pane.split', json.dumps(request)))
    pane, terminal = result['pane'], result['terminal']
    if not pane or not terminal or pane == panes[0] or terminal == parent or json.loads(capture('hc', 'get', terminal))['argv'] != argv:
        sys.exit('작업자 식별 또는 실행 인자 불일치. 중복 실행하거나 작업을 전달하지 마세요.')
    print(json.dumps(dict(pane=pane, terminal=terminal, model=model, effort=effort)))


if __name__ == '__main__':
    try:
        main()
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
