// 외부 소켓은 읽기 전용이다. 감독 지시는 현재 요청의 내부 이벤트에서만 생성한다.
import { supervisor } from './supervision.ts';
import { createServer } from 'node:net';
import { mkdirSync, lstatSync } from 'node:fs';

export default function worker(pi) {
  const terminal = process.env.HC_TERMINAL_ID;
  if (!/^t[0-9a-z]+$/.test(terminal ?? '') || process.env.OMP_HERDR_WORKER !== '1') return;
  const policy = JSON.parse(process.env.OMP_ORCH_POLICY);
  const expected = process.env.OMP_ORCH_REQUEST;
  const dir = `/tmp/omp-orch-${process.getuid()}`;
  let server, request, answer, monitor;
  pi.on('session_start', (_, ctx) => {
    if (ctx.mode !== 'tui' || ctx.agent.kind !== 'main' || server) return;
    mkdirSync(dir, { recursive: true, mode: 0o700 });
    const st = lstatSync(dir);
    if (!st.isDirectory() || st.uid !== process.getuid() || (st.mode & 0o077)) throw Error('위임 소켓 권한 오류');
    const session = ctx.sessionManager.getSessionId();
    server = createServer(socket => {
      socket.on('error', () => {});
      socket.setTimeout(2000, () => socket.destroy());
      const has_editor_input = ctx.ui.getEditorText().length > 0;
      const idle = ctx.isIdle() && !ctx.hasPendingMessages() && !has_editor_input
        && !ctx.getPendingToolApprovals().length && !ctx.getPendingPlanReview()
        && ctx.getAsyncJobSnapshot()?.running.length === 0 && ctx.sessionManager.getSessionId() === session;
      socket.end(JSON.stringify({ session, idle, has_editor_input, request, answer, supervision: monitor?.state }) + '\n');
    });
    server.on('error', e => ctx.ui.notify(`위임 소켓: ${e.message}`, 'warning'));
    server.listen(`${dir}/${terminal}-${process.pid}.sock`);
    server.unref();
  });
  pi.on('before_agent_start', e => {
    if (!server) return;
    // hc send는 발신자 태그로 본문을 감쌀 수 있다. 실행기가 발급한 요청만 감시한다.
    request = e.prompt.match(/\[omp-orch:([a-f0-9]{32})\]/)?.[1];
    answer = undefined;
    monitor = request && request === expected ? supervisor(pi, policy, dir) : undefined;
  });
  pi.on('tool_call', (e, ctx) => monitor?.before(e, ctx));
  pi.on('tool_result', (e, ctx) => monitor?.after(e, ctx));
  pi.on('agent_end', e => {
    if (!monitor || e.willContinue || monitor.state.phase !== 'watching') return;
    const last = e.messages.at(-1);
    if (last?.role === 'assistant' && last.stopReason === 'stop') {
      answer = last.content.filter(c => c.type === 'text').map(c => c.text).join('\n').trim();
      monitor.state.phase = 'settled';
    }
  });
  pi.on('session_shutdown', () => server?.close());
}
