"""프로젝트나 탭 대신 OMP 대화 단위로 Herdr 작업자를 구분한다."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess


class WorkerSession:
    def __init__(self):
        self.terminal = os.getenv('HC_TERMINAL_ID')
        self.session = os.getenv('PI_SESSION_ID')
        if not self.terminal or not self.session:
            raise SystemExit('현재 Herdr 터미널과 OMP 세션을 확인할 수 없습니다.')
        self._check_desktop()
        self.key = hashlib.sha256(self.session.encode()).hexdigest()
        self.tag = 'omp-session:' + self.key

    def _check_desktop(self):
        endpoint = Path(os.getenv('HC_TERMINAL_SOCKET', ''))
        if (not endpoint.is_socket() or endpoint.stat().st_uid != os.getuid()
                or endpoint.parent.stat().st_uid != os.getuid() or endpoint.parent.stat().st_mode & 0o077):
            raise SystemExit('현재 사용자 전용 Herdr Core 소켓이 아닙니다.')
        info = json.loads(subprocess.check_output(['hc', 'get', self.terminal, '--json'], timeout=10))
        fg = info.get('foreground') or {}
        if (info.get('address') != self.terminal or info.get('state') != 'live'
                or (info.get('status') or {}).get('app') != 'omp' or fg.get('name') != 'omp'
                or not fg.get('pid')):
            raise SystemExit('현재 터미널의 OMP 전면 프로세스를 확인할 수 없습니다.')
        # 셸을 거쳐 실행해도 실제 호출 계보에 있는 OMP만 허용한다.
        pid = os.getppid()
        while pid > 1 and pid != fg['pid']:
            pid = int(subprocess.check_output(['ps', '-p', str(pid), '-o', 'ppid='], timeout=3))
        if pid <= 1:
            raise SystemExit('호출 프로세스와 Herdr Desktop의 OMP가 다릅니다.')
        window = json.loads(subprocess.check_output(['herdr-app', 'ls'], timeout=10))
        panes = [t.get('pane') for space in window['spaces'] for tab in space['tabs']
                 for t in tab['terminals'] if t.get('terminal') == self.terminal]
        if len(panes) != 1 or not panes[0]:
            raise SystemExit('현재 터미널과 연결된 Desktop 페인을 하나로 식별할 수 없습니다.')
        self.pane = panes[0]

    @contextmanager
    def lock(self):
        directory = Path.home() / 'Library/Caches/Agent-Toolkit/locks'
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (directory / self.key).open('a') as file:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit('현재 OMP 세션에서 다른 위임을 처리 중입니다.') from None
            yield

    def argv(self, kind, command):
        return ['/bin/sh', '-c', 'cd "$1" && shift 2 && exec "$@"', kind + '-worker',
                os.getcwd(), self.tag, *command]

    def owns(self, info):
        argv = info.get('argv') or []
        if len(argv) > 5 and argv[3] in ('agy-worker', 'claude-worker', 'codex-worker', 'samja-worker') and argv[5].startswith('omp-session:'):
            return argv[5] == self.tag
        # hc run으로 만든 자식은 Desktop 분할과 달리 부모 터미널을 제공한다.
        return info.get('parent') == self.terminal

    def internal_count(self, pid):
        path = Path(f'/tmp/herdr-omp-{os.getuid()}/{self.terminal}-{pid}.sock')
        # 트리 모드가 없는 설치에서는 OMP 의장이 내부 작업자 수를 직접 확인한다.
        if not path.exists():
            return 0
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(2)
            sock.connect(str(path))
            sock.sendall(b'{"op":"list"}\n')
            with sock.makefile('rb') as stream:
                state = json.loads(stream.readline())
        if state.get('session') != self.session:
            raise SystemExit('OMP 세션이 변경되어 작업자 수를 확인할 수 없습니다.')
        return len(state['rows'])

    def check(self, count):
        def get(term):
            return json.loads(subprocess.check_output(['hc', 'get', term], timeout=10))

        parent = get(self.terminal)
        if (parent.get('status') or {}).get('app') != 'omp' or parent['foreground']['name'] != 'omp':
            raise SystemExit('OMP 메인에서만 위임할 수 있습니다.')
        terminals = json.loads(subprocess.check_output(['hc', 'ls', '--json'], timeout=10))['terminals']
        live = [t['address'] for t in terminals if t['state'] == 'live' and t['address'] != self.terminal and '/' not in t['address']]
        with ThreadPoolExecutor(max_workers=8) as pool:
            workers = [info for info in pool.map(get, live) if self.owns(info)]
        self.check_capacity(count, workers, self.internal_count(parent['foreground']['pid']))

    @staticmethod
    def check_capacity(count, workers, internal):
        if any((w.get('status') or {}).get('state') == 'blocked' for w in workers):
            raise SystemExit('현재 OMP 세션에 승인 대기 중인 작업자가 있습니다.')
        if len(workers) + count > (3 if count == 3 else 2) or len(workers) + internal + count > 3:
            raise SystemExit('현재 OMP 세션의 작업자 한도를 초과합니다.')

    def split(self, pane, kind, command):
        if pane != self.pane:
            raise SystemExit('호출 페인이 변경되었습니다.')
        argv = self.argv(kind, command)
        with self.lock():
            self.check(1)
            request = json.dumps(dict(pane=pane, direction='down', argv=argv))
            result = json.loads(subprocess.check_output(['herdr-app', 'do', 'pane.split', request], timeout=30))
            return result, argv
