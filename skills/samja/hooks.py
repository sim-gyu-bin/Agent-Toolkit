"""삼자대질 실행에만 연결하는 원본 TUI 훅. 본문과 도구 인자는 저장하지 않는다."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import shlex
import socket
import socketserver
import subprocess
import sys
import threading

HERE = Path(__file__).resolve().parent


def endpoint(run, name):
    if not re.fullmatch('[0-9a-f]{24}', run):
        raise ValueError('실행 ID 오류')
    root = Path(f'/tmp/samja-{os.getuid()}')
    root.mkdir(mode=0o700, exist_ok=True)
    st = root.lstat()
    if root.is_symlink() or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise RuntimeError('감독 소켓 경로 권한 오류')
    return root / f'{run}-{name}.sock'


def commands(run, cmds):
    env = ['/usr/bin/env', 'SAMJA_RUN=' + run]
    command = shlex.join([sys.executable, '-B', str(HERE / 'hooks.py'), 'claude'])
    hooks = {key: [{'hooks': [{'type': 'command', 'command': command, 'timeout': 5}]}]
             for key in ('UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'Stop')}
    codex = cmds['codex']
    return {'agy': [*env, *cmds['agy'], '--no-server'],
            'claude': [*env, *cmds['claude'], '--settings', json.dumps({'hooks': hooks})],
            'codex': [sys.executable, '-B', str(HERE / 'native.py'), str(endpoint(run, 'codex')),
                      codex[0], codex[codex.index('--model') + 1]]}


UV = ['uv', 'run', '--no-project', '--with', 'websockets==15.0.1', 'python', '-B']


def check_runtime():
    subprocess.run([*UV, '-c', 'from websockets.sync.client import unix_connect'], check=True, timeout=30)


def rpc(run, **msg):
    cmd = [*UV, str(HERE / 'codex_rpc.py'), str(endpoint(run, 'codex'))]
    result = subprocess.run(cmd, input=json.dumps(msg), capture_output=True, text=True, timeout=12)
    if result.returncode:
        raise RuntimeError('Codex RPC 확인 실패: ' + result.stderr.strip()[-180:])
    return json.loads(result.stdout)


def send(run, **msg):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(3)
        sock.connect(str(endpoint(run, 'hooks')))
        sock.sendall((json.dumps(msg) + '\n').encode())
        with sock.makefile('rb') as stream:
            return json.loads(stream.readline())


def hook(name):
    run = os.getenv('SAMJA_RUN', '')
    if not run:
        return {}
    event = json.load(sys.stdin)
    agy = name == 'agy'
    kind = event.get('hookEventName' if agy else 'hook_event_name')
    if event.get('agent_id') or (agy and event.get('rootConversationId', event.get('conversationId')) != event.get('conversationId')):
        return {}
    prompt = event.get('lastUserInput' if agy else 'prompt') or ''
    marker = re.search(r'BEGIN([0-9a-f]{8})(?![0-9a-f])', prompt)
    tool = (event.get('toolCall') or {}).get('name') if agy else event.get('tool_name')
    result = send(run, worker=name, op='hook', kind=kind, term=os.getenv('HC_TERMINAL_ID'),
                  token=marker[1] if marker else None, tool=tool,
                  session=event.get('conversationId' if agy else 'session_id'),
                  answer=event.get('last_assistant_message') if kind == 'Stop' else None,
                  reason=event.get('terminationReason'), idle=event.get('fullyIdle', True))
    text = result.get('instruction')
    if not text:
        return {}
    if agy:
        if kind == 'Stop':
            return {'decision': 'continue', 'reason': text}
        return {'injectSteps': [{'systemMessage': {'systemMessage': text}}]}
    if kind == 'Stop':
        return {'decision': 'block', 'reason': text}
    return {'hookSpecificOutput': {'hookEventName': kind, 'additionalContext': text}}


@contextmanager
def listen(state, emit):
    path = endpoint(state['run'], 'hooks')
    pending = {n: w['pending']['token'] for n, w in state['workers'].items() if 'pending' in w}
    status = {n: {'phase': '전송 대기', 'tools': 0} for n in pending}
    queues, sessions, answers = {}, {}, {}

    def route(msg):
        name = msg['worker']
        if name not in pending:
            return {}
        token = pending[name]
        data = status[name]
        if msg['op'] != 'hook':
            if msg.get('token') != token:
                return {}
            if msg['op'] == 'steer':
                if name in queues or data['phase'] == 'Stop':
                    return {'accepted': False}
                queues[name] = msg['text']
                return {'accepted': True}
            return dict(**data, queued=name in queues)
        if msg['term'] != state['workers'][name]['term'] or not msg['session']:
            return {}
        kind = msg['kind']
        if msg['token'] == token:
            sessions[name] = msg['session']
        elif msg['token'] or kind == 'UserPromptSubmit':
            sessions.pop(name, None)
        if sessions.get(name) != msg['session']:
            return {}
        if kind == 'PreToolUse':
            data['tools'] += 1
        data['phase'] = kind
        if kind == 'Stop' and msg['answer']:
            answers[name] = msg['answer']
        tool = msg.get('tool') or ''
        if kind != 'PostToolUse':
            emit(worker=name, progress=kind, tool=tool[:80], tools=data['tools'], token=token)
        if kind == 'Stop' and (not msg['idle'] or msg['reason'] not in (None, 'NO_TOOL_CALL')):
            return {}
        if name in queues and kind in ('PostToolUse', 'PreInvocation', 'Stop'):
            if name == 'agy' and kind == 'PostToolUse':
                return {}
            answers.pop(name, None)
            emit(worker=name, progress='추가 지시 전달', token=token)
            return {'instruction': queues.pop(name)}
        return {}

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(3)
            try:
                result = route(json.loads(self.rfile.readline(4 << 20)))
                self.wfile.write((json.dumps(result) + '\n').encode())
            except (ValueError, KeyError, OSError, TypeError):
                return

    with socketserver.UnixStreamServer(str(path), Handler) as server:
        inode = path.stat().st_ino
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        try:
            yield answers
        finally:
            server.shutdown()
            thread.join()
            if path.exists() and path.stat().st_ino == inode:
                path.unlink()
            for name in queues:
                emit(worker=name, warning='추가 지시가 전달되지 않았습니다. 후속 질문 필요')


if __name__ == '__main__':
    if sys.argv[1:] == ['config']:
        command = 'if [ -n "$SAMJA_RUN" ]; then exec python3 -I -B "$HOME/.omp/agent/skills/samja/hooks.py" agy; else echo \'{}\'; fi'
        handler = {'type': 'command', 'command': command, 'timeout': 5}
        print(json.dumps({'samja': {'PreInvocation': [handler], 'Stop': [handler],
                                   'PreToolUse': [{'matcher': '*', 'hooks': [handler]}]}}, indent=2))
        sys.exit(0)
    try:
        print(json.dumps(hook(sys.argv[1])))
    except (OSError, ValueError, KeyError, TypeError):
        print('{}')
