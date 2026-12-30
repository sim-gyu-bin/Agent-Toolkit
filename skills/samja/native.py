"""전용 App Server는 이 페인의 Codex TUI와 수명을 같이한다."""
import os
from pathlib import Path
import subprocess
import sys
import time


def supervise(parent, exe, address):
    os.setsid()
    with open(os.devnull, 'r+b') as null:
        for fd in (0, 1, 2):
            os.dup2(null.fileno(), fd)
    proc = subprocess.Popen([exe, 'app-server', '--listen', 'unix://' + address,
                             '-c', 'sandbox_mode="read-only"', '-c', 'model_reasoning_effort="high"'])
    path = Path(address)
    try:
        while os.getppid() == parent and proc.poll() is None:
            time.sleep(0.35)
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if path.is_socket():
            path.unlink()


def main(address, exe, model):
    if os.path.lexists(address):
        sys.exit('이미 사용 중인 서버 경로입니다.')
    parent = os.getpid()
    pid = os.fork()
    if not pid:
        supervise(parent, exe, address)
        return
    deadline = time.monotonic() + 25
    while not Path(address).is_socket():
        if os.waitpid(pid, os.WNOHANG)[0] or time.monotonic() >= deadline:
            sys.exit('Codex App Server 준비 실패')
        time.sleep(0.05)
    os.execv(exe, [exe, '--remote', 'unix://' + address, '--model', model, '--sandbox', 'read-only'])


if __name__ == '__main__':
    main(*sys.argv[1:])
