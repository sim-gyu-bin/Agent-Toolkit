"""Output-only statusline rate; time is seconds, counters are cumulative."""
import fcntl
import hashlib
import json
import math
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def session_cache(provider, session):
    # Store only counters, timing and display metadata. Never cache transcript text.
    root = Path(tempfile.gettempdir()) / f'statusline-meter-{os.getuid()}'
    root.mkdir(mode=0o700, exist_ok=True)
    key = hashlib.sha256(session.encode()).hexdigest()
    path = root / f'{provider}-{key}.json'
    with path.open('a+', encoding='utf8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        raw = f.read()
        try:
            state = json.loads(raw) if raw else {}
        except ValueError:
            state = {}
        yield state
        result = json.dumps(state, separators=(',', ':'))
        if raw != result:
            f.seek(0)
            f.truncate()
            f.write(result)
            f.flush()


def add_interval(state, tokens, seconds):
    if tokens <= 0 or seconds < 0.1:
        return
    buckets = state.get('buckets')
    if not buckets:
        scale = max(1, 200 / tokens, 4 / seconds)
        buckets = [[tokens * scale, seconds * scale] for _ in range(3)]
    else:
        for bucket, half in zip(buckets, (5, 20, 80)):
            exponent = -math.log(2) * seconds / half
            effective = -math.expm1(exponent) * half / math.log(2)
            decay = math.exp(exponent)
            bucket[0] = bucket[0] * decay + tokens / seconds * effective
            bucket[1] = bucket[1] * decay + effective
    state['buckets'] = buckets
    if buckets[-1][0] >= 200 and buckets[-1][1] >= 4:
        state['rate'] = sum(b[0] for b in buckets) / sum(b[1] for b in buckets)


def sample(state, total, active, now):
    if type(total) is not int or total < 0:
        state.pop('last', None)
        return state.get('rate')
    last = state.get('last')
    if last is None or total < last[0] or now < last[1]:
        if last is not None:
            state.clear()
        state['last'] = [total, now, active]
    else:
        base, start, was_active = last
        dt = now - start
        if was_active and total > base and (dt >= 1 or not active):
            add_interval(state, total - base, dt)
            state['last'] = [total, now, active]
        elif not was_active or not active:
            state['last'] = [total, now, active]
    return state.get('rate')
