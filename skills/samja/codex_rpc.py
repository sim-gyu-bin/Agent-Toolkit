"""삼자대질 전용 Codex TUI의 상태 조회와 진행 중인 턴 개입."""
import json
import re
import sys
from time import monotonic

from websockets.exceptions import WebSocketException
from websockets.sync.client import unix_connect


class RpcError(Exception):
    pass


def _rpc(ws, method, **params):
    # 요청은 한 번에 하나만 보낸다. 알림과 서버 측 요청은 TUI에 맡긴다.
    ws.send(json.dumps({'id': method, 'method': method, 'params': params}))
    deadline = monotonic() + 10
    while True:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        message = json.loads(ws.recv(timeout=remaining))
        if 'method' in message or message.get('id') != method:
            continue
        if 'error' in message:
            raise RpcError(f'Codex {method} 요청이 거부됐습니다.')
        return message['result']


def _read_thread(ws, thread_id, turns):
    thread = _rpc(ws, 'thread/read', threadId=thread_id, includeTurns=turns)['thread']
    if thread['id'] != thread_id:
        raise RpcError('조회한 Codex 대화 ID가 일치하지 않습니다.')
    return thread


def _status(ws, token, final=False):
    loaded = _rpc(ws, 'thread/loaded/list')
    if loaded.get('nextCursor') is not None:
        raise RpcError('Codex 대화를 하나로 특정할 수 없습니다.')
    # TUI가 함께 여는 임시 스레드는 includeTurns를 지원하지 않는다.
    target = None
    for thread_id in loaded['data']:
        if _read_thread(ws, thread_id, False).get('ephemeral') is True:
            continue
        if target is not None:
            raise RpcError('Codex 대화를 하나로 특정할 수 없습니다.')
        target = thread_id
    if target is None:
        if token or final:
            raise RpcError('요청을 확인할 Codex 대화가 없습니다.')
        return {'active': False, 'thread': None, 'turn': None, 'phase': ''}

    thread = _read_thread(ws, target, True)
    turns = thread['turns']
    current = turns[-1] if turns else None
    if any(turn is not current and turn['status'] == 'inProgress' for turn in turns):
        raise RpcError('진행 중인 Codex 턴을 특정할 수 없습니다.')
    active = (thread['status']['type'] == 'active' and current is not None
              and current['status'] == 'inProgress')
    items = current['items'] if current else []
    if token and not any(
        f'BEGIN{token}' in part['text']
        for item in items if item['type'] == 'userMessage'
        for part in item['content'] if part['type'] == 'text'
    ):
        raise RpcError('마지막 Codex 턴의 사용자 메시지에서 요청 토큰을 찾지 못했습니다.')
    if final:
        if not token or not current or current['status'] != 'completed' or current.get('error'):
            raise RpcError('정상 완료된 요청이 아닙니다.')
        for item in reversed(items):
            if item['type'] == 'agentMessage' and item.get('phase') != 'commentary':
                return {'answer': item['text']}
        raise RpcError('Codex 최종 답변이 없습니다.')
    return {'active': active, 'thread': thread['id'], 'turn': current['id'] if active else None,
            'phase': items[-1]['type'] if items else ''}


def _run(path, request):
    if not isinstance(request, dict) or request.get('op') not in ('status', 'steer', 'answer'):
        raise RpcError('op에 status, answer 또는 steer를 지정하세요.')
    token = request.get('token')
    if 'token' in request and not (isinstance(token, str) and re.fullmatch(r'[0-9a-fA-F]{8}', token)):
        raise RpcError('token은 8자리 16진수 문자열이어야 합니다.')
    if request['op'] == 'steer':
        for key in ('thread', 'turn', 'text'):
            if not isinstance(request.get(key), str) or not request[key].strip():
                raise RpcError(f'개입 요청에 {key} 문자열이 필요합니다.')

    with unix_connect(path, open_timeout=5, close_timeout=2, max_size=None) as ws:
        _rpc(ws, 'initialize', capabilities=None,
             clientInfo={'name': 'samja', 'title': '삼자대질', 'version': '1.0'})
        ws.send(json.dumps({'method': 'initialized'}))
        status = _status(ws, token, request['op'] == 'answer')
        if request['op'] != 'steer':
            return status
        if (not status['active'] or status['thread'] != request['thread']
                or status['turn'] != request['turn']):
            raise RpcError('지정한 Codex 대화와 턴이 현재 진행 중인 대상과 다릅니다.')
        result = _rpc(ws, 'turn/steer', threadId=request['thread'], expectedTurnId=request['turn'],
                      input=[{'type': 'text', 'text': request['text'], 'text_elements': []}])
        if result.get('turnId') != request['turn']:
            raise RpcError('지정한 Codex 턴의 개입 수락을 확인하지 못했습니다.')
        return {'accepted': True, 'thread': request['thread'], 'turn': request['turn']}


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Codex 앱 서버의 유닉스 소켓 경로를 지정하세요.')
    try:
        request = json.loads(sys.stdin.readline())
    except ValueError:
        sys.exit('요청을 한 줄의 JSON으로 입력하세요.')
    try:
        print(json.dumps(_run(sys.argv[1], request)))
    except RpcError as exc:
        sys.exit(str(exc))
    except TimeoutError:
        sys.exit('Codex 앱 서버 응답 시간이 초과됐습니다.')
    except (OSError, WebSocketException):
        sys.exit('Codex 앱 서버와 통신하지 못했습니다.')
    except (ValueError, KeyError, TypeError, AttributeError):
        sys.exit('Codex 앱 서버 응답 형식이 올바르지 않습니다.')
