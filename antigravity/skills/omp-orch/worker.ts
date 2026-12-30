// 기존 상태 소켓은 읽기 전용이다. 서브의 감독 통신은 이번 위임의 별도 채널만 사용한다.
import { supervisor, workerPolicy } from './supervision.ts';
import { childChannel, coordinator } from './review-channel.ts';
import { createConnection, createServer } from 'node:net';
import { mkdirSync, lstatSync, realpathSync } from 'node:fs';

export default function worker(pi) {
  const terminal = process.env.HC_TERMINAL_ID;
  const expected = process.env.OMP_ORCH_REQUEST;
  if (!/^t[0-9a-z]+$/.test(terminal ?? '') || process.env.OMP_HERDR_WORKER !== '1' || !/^[a-f0-9]{32}$/.test(expected ?? '')) return;
  const policy = JSON.parse(process.env.OMP_ORCH_POLICY);
  const dir = `/tmp/omp-orch-${process.getuid()}`;
  const channel = `${dir}/review-${expected}.sock`;
  let server, hub, child, monitor, request, answer, started, firstResponse = null;
  let firstTool = null, elapsed = null;

  pi.on('session_start', (_, ctx) => {
    if (ctx.mode !== 'tui' || ctx.agent.kind !== 'main' || server) return;
    mkdirSync(dir, { recursive: true, mode: 0o700 });
    const st = lstatSync(dir);
    if (!st.isDirectory() || st.uid !== process.getuid() || (st.mode & 0o077)) throw Error('위임 소켓 권한 오류');
    const session = ctx.sessionManager.getSessionId();
    hub = coordinator(policy, dir);
    server = createServer(socket => {
      socket.on('error', () => socket.destroy());
      socket.setTimeout(10000, () => socket.destroy());
      const has_editor_input = ctx.ui.getEditorText().length > 0;
      const idle = ctx.isIdle() && !ctx.hasPendingMessages() && !has_editor_input
        && !ctx.getPendingToolApprovals().length && !ctx.getPendingPlanReview()
        && ctx.getAsyncJobSnapshot()?.running.length === 0 && ctx.sessionManager.getSessionId() === session;
      const supervision = monitor && { ...hub.summary(monitor.state, firstResponse),
        first_tool_ms: firstTool, task_ms: elapsed };
      socket.end(JSON.stringify({ session, idle, has_editor_input, request, answer, supervision }) + '\n');
    });
    const warn = e => ctx.ui.notify(`위임 소켓: ${e.message}`, 'warning');
    hub.server.on('error', warn);
    server.on('error', warn);
    hub.server.listen(channel, () => {
      server.listen(`${dir}/${terminal}-${process.pid}.sock`, () => {
        const ready = createConnection({ host: '127.0.0.1', port: policy.ready_port });
        ready.on('error', warn);
        ready.end(JSON.stringify({ request: expected, terminal, pid: process.pid, session }) + '\n');
      });
    });
    server.unref();
    hub.server.unref();
  });

  // 작업자 스레드에서는 TUI가 없고 session_start 없이 재개될 수도 있다.
  async function bindChild(ctx) {
    const channelClient = childChannel(channel, ctx.agent);
    const scope = workerPolicy(policy, ctx.agent, realpathSync(ctx.cwd));
    const local = supervisor(pi, scope, channelClient.review, channelClient.publish);
    if (await channelClient.publish(local.state) !== 'OK') throw Error('보류된 서브 작업자');
    monitor = local;
    return channelClient;
  }
  pi.on('before_agent_start', (e, ctx) => {
    if (ctx.agent.kind === 'sub') {
      child ??= bindChild(ctx);
      return child.then(() => undefined);
    }
    if (!server) return;
    request = e.prompt.match(/\[omp-orch:([a-f0-9]{32})\]/)?.[1];
    answer = undefined;
    started = performance.now();
    firstResponse = null;
    firstTool = elapsed = null;
    monitor = request === expected ? supervisor(pi, policy, hub.review) : undefined;
  });
  pi.on('message_update', (event, ctx) => {
    if (server && monitor && firstResponse === null && ctx.agent.kind === 'main'
        && event.message.role === 'assistant' && event.assistantMessageEvent.type.endsWith('_delta')) {
      firstResponse = Math.round(performance.now() - started);
    }
  });
  pi.on('tool_call', async (e, ctx) => {
    if (server && monitor && firstTool === null && ctx.agent.kind === 'main') {
      firstTool = Math.round(performance.now() - started);
    }
    if (ctx.agent.kind === 'sub' && !server) {
      try { await (child ??= bindChild(ctx)); }
      catch {
        ctx.abort();
        return { block: true, reason: '서브 감독 연결 실패' };
      }
    }
    return monitor?.before(e, ctx);
  });
  pi.on('tool_result', (e, ctx) => monitor?.after(e, ctx));
  pi.on('agent_end', async e => {
    if (!monitor || e.willContinue || monitor.state.phase !== 'watching') return;
    if (child) {
      await (await child).publish({ ...monitor.state, phase: 'settled' });
      return;
    }
    const last = e.messages.at(-1);
    if (last?.role === 'assistant' && last.stopReason === 'stop') {
      answer = last.content.filter(c => c.type === 'text').map(c => c.text).join('\n').trim();
      elapsed = Math.round(performance.now() - started);
      monitor.state.phase = 'settled';
    }
  });
  pi.on('session_shutdown', () => {
    server?.close();
    hub?.server.close();
  });
}
