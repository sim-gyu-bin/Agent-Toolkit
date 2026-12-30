// OMP 서브 세션은 다른 스레드에 있을 수 있다. 요청별 비공개 소켓으로 상태와 검토 신호만 교환한다.
import { createConnection, createServer } from 'node:net';
import { reviewBudget } from './review.ts';
import { reviewContext } from './supervision.ts';

function receive(socket, handle) {
  let line = '';
  socket.setEncoding('utf8');
  socket.on('data', chunk => {
    line += chunk;
    if (line.length > 4096) return socket.destroy();
    if (!line.endsWith('\n')) return;
    socket.pause();
    try { handle(JSON.parse(line)); }
    catch { socket.destroy(); }
  });
}

export function childChannel(path, agent) {
  function send(payload) {
    const { promise, resolve, reject } = Promise.withResolvers();
    const socket = createConnection(path);
    socket.setTimeout(150000, () => socket.destroy());
    socket.once('error', reject);
    socket.once('close', () => reject(Error('감독 연결 종료')));
    receive(socket, value => { resolve(value); socket.destroy(); });
    socket.write(JSON.stringify({ id: agent.id, name: agent.name, ...payload }) + '\n');
    return promise;
  }
  return {
    publish: state => send({ state }),
    review: context => send({ context }),
  };
}

export function coordinator(policy, dir) {
  const budget = reviewBudget(policy.level, dir);
  const agents = new Map();
  const server = createServer(socket => {
    socket.setTimeout(150000, () => socket.destroy());
    socket.on('error', () => socket.destroy());
    receive(socket, ({ id, name, state, context }) => {
      const reply = value => socket.end(JSON.stringify(value) + '\n');
      if (!id || typeof id !== 'string' || typeof name !== 'string') return socket.destroy();
      const current = agents.get(id);
      if (current?.phase === 'held') return reply(state ? 'HOLD' : { action: 'HOLD' });
      if (state) {
        agents.set(id, { id, name, phase: state.phase, reason: state.reason,
          interventions: state.interventions, reviews: state.reviews, corrections: state.corrections,
          correction: state.correction, repeat_after_steer: state.repeat_after_steer });
        return reply('OK');
      }
      const safe = reviewContext(context);
      if (!current || !safe) return socket.destroy();
      current.phase = 'reviewing';
      budget.review(safe).then(reply, () => reply({ action: 'HOLD', error: 'other' }));
    });
  });
  function summary(main, first_response_ms) {
    const children = [...agents.values()];
    const held = children.find(child => child.phase === 'held');
    const interventions = children.reduce((n, child) => n + child.interventions, main.interventions);
    const phase = held ? 'held' : main.phase;
    const reason = held ? `${held.id}: ${held.reason}` : main.reason;
    return { ...budget.stats, first_response_ms, phase, reason, interventions, agents: children,
      correction: main.correction, corrections: main.corrections, repeat_after_steer: main.repeat_after_steer };
  }
  return { server, review: budget.review, summary };
}
