#!/usr/bin/env python3
"""agy 기본 상태줄 아래에 대화별 OMP 위임 상태, 토큰 속도, 컨텍스트 사용량을 표시한다."""

import fcntl
import json
import os
import re
import shutil
import sqlite3
import struct
import sys
import termios
import time
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
from statusline_token_meter import sample, session_cache

RESET = "\033[0m"
C_SLATE = "\033[38;2;116;121;161m"
C_RATE_LIVE = "\033[38;2;130;205;240m"
C_ORCH_ON = "\033[38;2;158;206;106m"
C_WARN = "\033[38;2;245;194;107m"
C_DANGER = "\033[38;2;248;113;113m"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def format_orch(sid):
    if not sid:
        return f"{C_SLATE}○ omp-orch OFF{RESET}"
    skill = Path.home() / ".gemini/antigravity-cli/skills/omp-orch"
    try:
        if not (skill / "mode.py").is_file():
            raise FileNotFoundError
        sys.path.insert(0, str(skill))
        try:
            from mode import conversation_key, mode
        finally:
            sys.path.pop(0)
        enabled = mode(conversation_key(sid))["mode"] == "on"
    except (OSError, ValueError, ImportError, sqlite3.Error):
        return f"{C_WARN}? omp-orch{RESET}"
    if enabled:
        return f"{C_ORCH_ON}● omp-orch ON{RESET}"
    return f"{C_SLATE}○ omp-orch OFF{RESET}"


def fmt_tokens(value):
    try:
        n = float(value or 0)
    except (TypeError, ValueError):
        return "0"
    if n >= 1_000_000:
        m = n / 1_000_000
        return f"{int(round(m))}M" if abs(m - round(m)) < 0.05 else f"{m:.1f}M"
    if n >= 100_000:
        return f"{int(round(n / 1_000))}K"
    if n >= 1_000:
        k = n / 1_000
        return f"{int(round(k))}K" if abs(k - round(k)) < 0.05 else f"{k:.1f}K"
    return str(int(round(n)))


def display_width(text):
    plain = ANSI_RE.sub("", text)
    width = 0
    for ch in plain:
        width += 2 if unicodedata.east_asian_width(ch) in ("F", "W") else 1
    return width


def get_terminal_columns(data):
    for candidate in (
        data.get("terminal_width"),
        data.get("width"),
        data.get("columns"),
        (data.get("terminal") or {}).get("width") if isinstance(data.get("terminal"), dict) else None,
        (data.get("terminal") or {}).get("columns") if isinstance(data.get("terminal"), dict) else None,
        os.environ.get("COLUMNS"),
    ):
        if candidate:
            try:
                cols = int(candidate)
                if cols > 0:
                    return cols
            except (TypeError, ValueError):
                pass

    try:
        fd = os.open("/dev/tty", os.O_RDONLY)
        try:
            packed = fcntl.ioctl(fd, termios.TIOCGWINSZ, b"\x00" * 8)
            _rows, cols = struct.unpack("hh", packed[:4])
            if cols > 0:
                return cols
        finally:
            os.close(fd)
    except OSError:
        pass

    cols = shutil.get_terminal_size(fallback=(0, 0)).columns
    return cols if cols > 0 else 0


def update_token_rate(sid, total_out, is_working):
    if not sid:
        return None
    with session_cache("agy", sid) as state:
        return sample(state, total_out, is_working, time.monotonic())


def format_context_usage(ctx_tok, win_size, used_pct):
    if used_pct is not None and win_size:
        text = f"{float(used_pct):.1f}% ({fmt_tokens(ctx_tok)}/{fmt_tokens(win_size)})"
    elif used_pct is not None:
        text = f"{float(used_pct):.1f}% ({fmt_tokens(ctx_tok)})"
    elif win_size:
        text = f"{fmt_tokens(ctx_tok)}/{fmt_tokens(win_size)}"
    else:
        text = f"{fmt_tokens(ctx_tok)} tok"

    if used_pct is not None:
        pct_val = float(used_pct)
        if pct_val >= 90.0:
            return f"{C_DANGER}{text}{RESET}"
        if pct_val >= 70.0:
            return f"{C_WARN}{text}{RESET}"
    return text


def build_status(data):
    cw = data.get("context_window") or {}
    win_size = cw.get("context_window_size") or 0
    used_pct = cw.get("used_percentage")

    current = cw.get("current_usage") or {}
    cur_in = (
        (current.get("input_tokens") or 0)
        + (current.get("cache_creation_input_tokens") or 0)
        + (current.get("cache_read_input_tokens") or 0)
    )
    in_tok = cw.get("total_input_tokens") or 0
    total_out = cw.get("total_output_tokens")

    if used_pct is not None and win_size:
        ctx_tok = round((float(used_pct) / 100.0) * win_size)
    elif cur_in:
        ctx_tok = cur_in
    else:
        ctx_tok = in_tok

    if used_pct is None and win_size and ctx_tok:
        used_pct = (ctx_tok / win_size) * 100.0

    agent_state = str(data.get("agent_state") or "").lower()
    is_working = agent_state in ("working", "running", "streaming", "thinking")
    sid = data.get("conversation_id") or data.get("session_id")
    rate = update_token_rate(sid, total_out, is_working)

    line = format_context_usage(ctx_tok, win_size, used_pct)
    if rate is not None:
        rate_str = f"{rate:.1f} tok/s"
        if is_working:
            rate_str = f"{C_RATE_LIVE}{rate_str}{RESET}"
        line = f"{rate_str} {C_SLATE}·{RESET} {line}"

    cols = get_terminal_columns(data)
    badge = format_orch(sid)
    if cols > 0 and display_width(badge) + 3 + display_width(line) > cols:
        badge = badge.split(" omp-orch")[0] + RESET
    if cols <= 0 or display_width(badge) + 3 + display_width(line) <= cols:
        line = f"{badge} {C_SLATE}·{RESET} {line}"
    if cols > 0:
        pad = max(0, cols - display_width(line))
        if pad > 0:
            line = f"{RESET}{' ' * pad}{line}"
    return line


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            data = {}
        print(build_status(data))
    except Exception:
        print("0 tok")


if __name__ == "__main__":
    main()
