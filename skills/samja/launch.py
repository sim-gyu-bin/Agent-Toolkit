"""삼자대질의 사전 검사 및 하단 1:1:1 레이아웃."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path.home() / 'Library/Caches/Agent-Toolkit/samja'
PARENT = os.getenv('HC_TERMINAL_ID')
NAMES = ('agy', 'claude', 'codex')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def capture(*args, timeout=30):
    return subprocess.check_output(args, text=True, timeout=timeout)


def hc(*args, timeout=30):
    return json.loads(capture('hc', *args, '--json', timeout=timeout))


def get(term):
    return hc('get', term)


def action(command, **args):
    return json.loads(capture('herdr-app', 'do', command, json.dumps(args)))


def panes():
    return [t for s in json.loads(capture('herdr-app', 'ls'))['spaces']
            for tab in s['tabs'] for t in tab['terminals']]


def emit(**data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


def ms(start):
    return round((time.monotonic() - start) * 1000)


def commands():
    models = json.loads((ROOT / 'models.json').read_text())
    agy = shutil.which('agy') or str(Path.home() / '.local/bin/agy')
    claude = runpy.run_path(str(ROOT / 'skills/claude/launch.py'))['executable']()
    codex = shutil.which('codex')
    require(codex, 'PATH에서 codex를 찾을 수 없습니다.')
    return {'agy': [agy, '--model', models['agy']['neon'] + '-high', '--mode', 'plan'],
            'claude': [claude, '--model', models['claude']['opus'], '--effort', 'high', '--tools', 'Read,Grep,Glob'],
            'codex': [codex, '--no-daemon', '--model', models['codex']['astra'], '-c',
                      'model_reasoning_effort="high"', '--sandbox', 'read-only']}


def check_neon(cmd, refresh):
    exe, _, model = cmd[:3]
    binary = Path(exe).resolve()
    key = hashlib.sha256(f'{binary}:{binary.stat().st_mtime_ns}:{model}'.encode()).hexdigest()
    stamp = CACHE / f'neon-{key}'
    if not refresh and stamp.exists() and 0 <= time.time() - stamp.stat().st_mtime < 300:
        return 'hit'
    require(any(line.partition('\t')[0] == model for line in capture(exe, 'models').splitlines()),
            f'{model} 사용 불가: 페인을 열지 않습니다.')
    stamp.touch(mode=0o600)
    return 'miss'


def check_workers():
    live = [t['address'] for t in hc('ls')['terminals'] if t['address'] != PARENT and t['state'] == 'live']
    with ThreadPoolExecutor(max_workers=8) as pool:
        for info in pool.map(get, live):
            argv = info.get('argv') or []
            if (argv[3:4] in (['samja-worker'], ['agy-worker'], ['claude-worker']) or info.get('parent') == PARENT
                    or (argv and Path(argv[0]).name == 'codex' and '--cd' in argv)
                    or any(a.endswith('/omp-orch/launch.zsh') for a in argv[:3])
                    or (info.get('status') or {}).get('state') == 'blocked'):
                raise RuntimeError(f"기존 작업자 또는 승인 대기: {info['address']}. 페인을 열지 않습니다.")


def preflight(refresh):
    cmds = commands()
    with ThreadPoolExecutor(max_workers=2) as pool:
        models = pool.submit(check_neon, cmds['agy'], refresh)
        workers = pool.submit(check_workers)
        sources = [t['pane'] for t in panes() if t.get('terminal') == PARENT and t.get('pane')]
        require(len(sources) == 1, '호출 페인을 식별할 수 없습니다.')
        workers.result()
        return sources[0], cmds, models.result()


def widths(terminals, ready):
    deadline = time.monotonic() + 3
    with ThreadPoolExecutor(max_workers=len(terminals)) as pool:
        while True:
            cols = [info['cols'] for info in pool.map(get, terminals)]
            if ready(cols):
                return cols
            require(time.monotonic() < deadline, '페인 너비 변경 확인 실패')
            time.sleep(0.05)


def prepare_thirds(source, ids, terminals):
    # 숨은 탭은 초기 PTY 크기를 반환하므로 실제 표시한 뒤 측정한다.
    action('pane.focus', pane=source)
    _, left, right = widths([PARENT, *terminals], lambda c: abs(c[0] - sum(c[1:])) <= 6)
    target = round((left + right - 1) / 3)
    cell_px = 8.0
    for _ in range(5):
        diff = left - target
        if not diff:
            return
        px = max(1, round(abs(diff) * cell_px))
        action('pane.resize', pane=ids[1 if diff > 0 else 0],
               direction='left' if diff > 0 else 'right', px=px)
        new_left, _ = widths(terminals, lambda c: c[0] != left)
        cell_px = px / abs(new_left - left)
        left = new_left
    require(left == target, '세 작업자 너비 조정 실패')


def launch(source, cmds, run, ready):
    start = time.monotonic()
    ids, terminals, futures = [], [], {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, cmd in cmds.items():
            argv = ['/bin/sh', '-c', 'cd "$1" && shift 2 && exec "$@"', 'samja-worker', os.getcwd(), run, *cmd]
            result = action('pane.split', pane=ids[-1] if ids else source,
                            direction='right' if ids else 'down', argv=argv)
            pane, term = result['pane'], result['terminal']
            emit(worker=name, pane=pane, terminal=term)
            require(pane and term and pane not in [source, *ids] and term not in [PARENT, *terminals], '페인 식별 실패')
            require(get(term)['argv'] == argv, '실행 인자 불일치')
            ids.append(pane)
            terminals.append(term)
            futures[name] = pool.submit(ready, name, pane, term, argv, time.monotonic())
            if len(ids) == 2:
                prepare_thirds(source, ids, terminals)
        action('pane.focus', pane=source)
        widths(terminals, lambda c: max(c) - min(c) <= 1)
        layout = ms(start)
        return {name: f.result() for name, f in futures.items()}, layout
