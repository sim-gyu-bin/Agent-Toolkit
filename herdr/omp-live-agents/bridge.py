import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

root = Path('/tmp') / f'herdr-omp-{os.getuid()}'

def request(path, payload):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(1.5)
        sock.connect(str(path))
        sock.sendall(json.dumps(payload).encode() + b'\n')
        with sock.makefile('rb') as stream:
            return json.loads(stream.readline(256 * 1024))

if sys.argv[1] == 'list':
    wanted = set(sys.argv[2:]); result = {}
    for path in root.glob('t*-*.sock'):
        match = re.fullmatch(r'(t[0-9a-z]+)-(\d+)\.sock', path.name)
        if not match or match[1] not in wanted:
            continue
        try:
            state = request(path, {'op':'list'})
        except (OSError, ValueError):
            continue
        if 'rows' in state:
            result[match[1]] = dict(state, pid=int(match[2]))
    print(json.dumps(result))
else:
    term, pid, session, target = sys.argv[2:]
    assert re.fullmatch(r't[0-9a-z]+', term) and pid.isdecimal()
    fg = json.loads(subprocess.check_output([str(Path.home()/'.local/bin/hc'), 'get', term], timeout=2))['foreground']
    if str(fg['pid']) != pid or fg['name'] != 'omp':
        sys.exit('페인의 OMP 프로세스가 변경됐습니다.')
    reply = request(root / f'{term}-{pid}.sock', {'op':'focus','session':session,'id':json.loads(target)})
    if not reply.get('ok'):
        sys.exit(reply.get('error','포커스를 확인하지 못했습니다.'))
