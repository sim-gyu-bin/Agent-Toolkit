// 이 위임에서 생성된 답변만 읽는다. 입력·승인·종료 요청을 받는 API는 없다.
import { createServer } from 'node:net';
import { mkdirSync, lstatSync } from 'node:fs';

export default function worker(pi) {
  const terminal = process.env.HC_TERMINAL_ID;
  if (!/^t[0-9a-z]+$/.test(terminal ?? '') || process.env.OMP_HERDR_WORKER !== '1') return;
  let server, request, answer;
  pi.on('session_start', (_, ctx) => {
    if (ctx.mode !== 'tui' || ctx.agent.kind !== 'main' || server) return;
    const dir = `/tmp/omp-orch-${process.getuid()}`;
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
      socket.end(JSON.stringify({ session, idle, has_editor_input, request, answer }) + '\n');
    });
    server.on('error', e => ctx.ui.notify(`위임 소켓: ${e.message}`, 'warning'));
    server.listen(`${dir}/${terminal}-${process.pid}.sock`);
    server.unref();
  });
  pi.on('before_agent_start', e => {
    request = e.prompt.match(/\[omp-orch:([a-f0-9]{32})\]/)?.[1];
    answer = undefined;
  });
  pi.on('agent_end', e => {
    if (!request || e.willContinue) return;
    const last = e.messages.at(-1);
    if (last?.role === 'assistant' && last.stopReason === 'stop') {
      answer = last.content.filter(c => c.type === 'text').map(c => c.text).join('\n').trim();
    }
  });
  pi.on('session_shutdown', () => server?.close());
}
