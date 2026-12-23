"""Antigravity 대화별 위임 상태. 훅의 입력 본문과 대화 원문은 저장하지 않는다."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import uuid

CLI = Path.home() / '.gemini/antigravity-cli'
DB = Path.home() / 'Library/Application Support/Agent-Toolkit/omp-orch.sqlite3'


def conversation_key(value):
    return hashlib.sha256(uuid.UUID(value).bytes).hexdigest()


def active_key(pid):
    # 터미널·프로젝트·최근 파일 대신 해당 agy 프로세스가 연 대화만 선택한다.
    output = subprocess.check_output(['lsof', '-nP', '-p', str(pid), '-Fn'], text=True, timeout=5)
    locks = {Path(line[1:]).stem for line in output.splitlines()
             if line.startswith(f'n{CLI}/presence/') and line.endswith('.lock')}
    if len(locks) != 1:
        raise RuntimeError('활성 Antigravity 대화를 하나로 식별하지 못했습니다. 위임하지 않습니다.')
    return conversation_key(locks.pop())


def connect():
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=2)
    db.execute('''CREATE TABLE IF NOT EXISTS modes (
        id TEXT PRIMARY KEY, enabled INTEGER NOT NULL, pane TEXT, notified TEXT
    )''')
    return db


def mode(key, action='status'):
    if action not in ('on', 'off', 'status'):
        raise ValueError('on, off, status 중 하나를 지정하세요.')
    if action == 'status':
        if not DB.exists():
            return {'mode': 'off', 'last_pane': None}
        # 상태줄 갱신은 DB를 만들거나 쓰기 잠금을 기다리지 않는다.
        connection = sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True, timeout=0)
    else:
        connection = connect()
    with connection as db:
        if action != 'status':
            db.execute('''INSERT INTO modes(id, enabled) VALUES (?, ?)
                          ON CONFLICT(id) DO UPDATE SET enabled=excluded.enabled, notified=NULL
                          WHERE enabled != excluded.enabled''', (key, action == 'on'))
        row = db.execute('SELECT enabled, pane FROM modes WHERE id=?', (key,)).fetchone()
    return {'mode': 'on' if row and row[0] else 'off', 'last_pane': row[1] if row else None}


def require_on(key):
    if mode(key)['mode'] != 'on':
        raise RuntimeError('현재 대화는 OFF입니다. /omp-orch on으로 먼저 켜세요.')


def remember_pane(key, pane):
    with connect() as db:
        db.execute('UPDATE modes SET pane=? WHERE id=?', (pane, key))


def reminder(event):
    conversation = event.get('conversationId')
    if (event.get('hookEventName') != 'PreInvocation' or not conversation
            or event.get('rootConversationId') != conversation
            or not event.get('transcriptPath', '').startswith(f'{CLI}/brain/{conversation}/')
            or not DB.exists()):
        return {}
    key = conversation_key(conversation)
    with connect() as db:
        row = db.execute('SELECT enabled, notified FROM modes WHERE id=?', (key,)).fetchone()
        if not row:
            return {}
        # hooks.json의 exec로 중간 셸 없이 호출된다. 재실행 또는 모드 변경 때만 알린다.
        pid = str(os.getppid())
        if row[1] == pid:
            return {}
        db.execute('UPDATE modes SET notified=? WHERE id=?', (pid, key))
    message = ('현재 대화의 /omp-orch 모드는 ON입니다. omp-orch 스킬을 읽고 매 요청마다 담당자를 판단하세요. '
               '사용자가 직접 맡긴 단계는 Antigravity가 수행하고 ON은 유지하세요. '
               'UI 시안은 Antigravity가 준비하고, 나머지 일반 작업만 OMP에 위임하세요. '
               '모드 변경·조회와 단순 대화에는 위임하지 마세요.' if row[0] else
               '현재 대화의 /omp-orch 모드는 OFF입니다. 사용자가 명시적으로 켜기 전에는 위임하지 마세요.')
    return {'injectSteps': [{'systemMessage': {'systemMessage': message}}]}


if __name__ == '__main__':
    print(json.dumps(reminder(json.load(sys.stdin)), ensure_ascii=False))
