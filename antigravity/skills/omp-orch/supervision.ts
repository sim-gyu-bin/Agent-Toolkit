import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { lstatSync, realpathSync } from 'node:fs';
import { dirname, basename, join, resolve, sep, relative, isAbsolute } from 'node:path';
import { promisify } from 'node:util';

const run = promisify(execFile);
const advice = {
  failure: '같은 도구 요청이 반복 실패했습니다. 같은 명령을 재시도하지 말고 원인과 전제부터 확인하세요.',
  search: '같은 탐색을 반복했습니다. 이미 확보한 근거를 재사용하고 누락된 정보만 다른 방법으로 확인하세요.',
};

// 새 파일도 가장 가까운 기존 부모까지 실제 경로로 검사한다. 끊어진 링크는 허용하지 않는다.
function canonical(path, cwd) {
  if (!path || path.includes('\0') || path.startsWith('~') || path.includes('://')) return null;
  let parent = resolve(cwd, path);
  const missing = [];
  try {
    while (!lstatSync(parent, { throwIfNoEntry: false })) {
      missing.unshift(basename(parent));
      parent = dirname(parent);
    }
    return join(realpathSync(parent), ...missing);
  } catch { return null; }
}

function editPaths(input) {
  const patch = typeof input === 'string' ? input : input?.patch ?? input?.input;
  if (typeof patch !== 'string') return [input?.path];
  return Array.from(patch.matchAll(/^(?:@@:open |\*\*\* (?:Add File|Update File|Move to): )(.+)$/gm), m => m[1].trim());
}

// 서브의 작업 트리가 별도 디렉터리라면 허용 경로도 그 트리로 한정한다.
export function workerPolicy(policy, agent, cwd) {
  const writable = ['task', 'task-high', 'sonic'].includes(agent.name);
  const assigned = writable && !policy.read_only ? policy.worker_allow?.[agent.id] : null;
  const allow = [];
  for (const root of assigned ?? []) {
    if (!policy.allow.some(parent => root === parent || root.startsWith(parent + sep))) continue;
    const suffix = relative(policy.project, root);
    if (isAbsolute(suffix) || suffix === '..' || suffix.startsWith('..' + sep)) continue;
    const local = resolve(cwd, suffix);
    if (agent.name === 'sonic' && lstatSync(local, { throwIfNoEntry: false })?.isDirectory()) continue;
    allow.push(local);
  }
  return { level: policy.level, cwd, allow, exact: agent.name === 'sonic', read_only: !allow.length };
}

export function risk(event, policy) {
  const { toolName: name, input } = event;
  if (['bash', 'shell'].includes(name)) {
    const cmd = input.command ?? '';
    if (/(?:^|[;&|\n(])\s*(?:sudo\s+)?(?:\/\S*\/)?(?:rm|rmdir|unlink|trash|git\s+(?:clean|reset\s+--hard|rm)|find\b[^;\n]*\s-delete)\b/i.test(cmd)
        || /(?:^|[;'"`\n])\s*(?:(?:drop|truncate)\s+table|delete\s+from)\b/i.test(cmd)) return '삭제·초기화 명령 확인 필요';
    if (policy.read_only && /(?:^|[;&|\n(])\s*(?:mv|cp|touch|mkdir|tee|sed\s+-i|git\s+(?:add|commit|push))\b|(?:^|[^2&])>\s*(?![&>])[^\s]/.test(cmd.replace(/2?>\s*\/dev\/null\b/g, ''))) return '읽기 전용 범위에서 변경 명령 감지';
    return;
  }
  if (['delete', 'remove', 'move'].includes(name)) return '삭제·이동 확인 필요';
  if (!['write', 'edit', 'apply_patch', 'ast_edit'].includes(name)) return;
  if (policy.read_only) return '읽기 전용 범위에서 변경 요청';
  if (/^\*\*\* Delete File:/m.test(typeof input === 'string' ? input : input.patch ?? input.input ?? '')) return '파일 삭제 확인 필요';
  const paths = editPaths(input);
  if (!paths.length) return '수정 경로 미확인';
  for (const value of paths) {
    const path = typeof value === 'string' && canonical(value, policy.cwd ?? process.cwd());
    if (!path || !policy.allow.some(root => path === root || (!policy.exact && path.startsWith(root + sep)))) return '수정 허용 범위 이탈 또는 경로 미확인';
  }
}

// 모델에는 명령·경로·출력·대화가 아닌 집계된 신호만 전달한다. 자유 형식 응답은 실행하지 않는다.
async function decide(signal, count, dir) {
  const prompt = `OMP 감독. 신호=${signal}, 동일 요청 발생 횟수=${count}. failure는 동일 도구 요청의 반복 실패, search는 변경 없이 동일 탐색 반복이다. 반복을 끊고 접근을 바꿔야 하면 STEER, 정상 탐색이면 CONTINUE, 사람 확인이 필요하면 HOLD 중 한 단어만 출력. 도구·파일 접근·재위임 금지.`;
  const env = { ...process.env };
  for (const key of Object.keys(env)) if (/^(HC_|HERDR_|OMP_ORCH_|OMP_HERDR_)/.test(key)) delete env[key];
  const { stdout } = await run('agy', ['--model', 'gemini-4-neon-medium', '--mode', 'plan', '--print-timeout', '40s', '-p', prompt],
    { cwd: dir, env, timeout: 45000, maxBuffer: 65536 });
  return stdout.trim();
}

// 검토 호출 예약은 await 전에 끝낸다. 모든 스레드가 같은 메인 큐에 요청한다.
export function reviewBudget(level, dir, judge = decide) {
  const limit = { fast: 0, standard: 2, strict: 3 }[level];
  const stats = { reviews: 0, pending: 0, supervision_ms: 0 };
  let tail = Promise.resolve();
  function review(signal, count) {
    if (stats.reviews >= limit) return Promise.resolve('LIMIT');
    stats.reviews++;
    stats.pending++;
    const result = tail.then(async () => {
      const start = performance.now();
      try { return await judge(signal, count, dir); }
      finally {
        stats.supervision_ms += Math.round(performance.now() - start);
        stats.pending--;
      }
    });
    tail = result.then(() => {}, () => {});
    return result;
  }
  return { stats, review };
}

export function supervisor(pi, policy, review, publish = () => {}) {
  const state = { phase: 'watching', interventions: 0, reason: '', reviews: 0 };
  const counts = new Map();
  const seen = new Set();
  const strict = policy.level === 'strict';
  async function hold(reason, ctx) {
    if (state.phase === 'held') return;
    state.phase = 'held';
    state.interventions++;
    state.reason = reason;
    try {
      if (ctx.hasUI) ctx.ui.notify(`감독 보류: ${reason}`, 'warning');
      await publish(state);
    } finally {
      ctx.abort();
    }
  }
  async function before(event, ctx) {
    const reason = risk(event, policy);
    if (reason) {
      try { await hold(reason, ctx); }
      catch { return { block: true, reason }; }
    }
    if (state.phase === 'held') return { block: true, reason: state.reason };
  }
  async function after(event, ctx) {
    if (policy.level === 'fast' || state.phase !== 'watching') return;
    const search = ['read', 'grep', 'find', 'glob'].includes(event.toolName);
    if (!event.isError && !search) { counts.clear(); return; }
    const signal = event.isError ? 'failure' : 'search';
    const args = { ...event.input };
    delete args.i;
    const key = createHash('sha256').update(JSON.stringify([signal, event.toolName, args])).digest('hex');
    const count = (counts.get(key) ?? 0) + 1;
    counts.set(key, count);
    const threshold = event.isError ? (strict ? 2 : 3) : (strict ? 3 : 5);
    if (count < threshold) return;
    if (seen.has(key)) {
      if (count >= threshold * 2 && event.isError) return hold('교정 후에도 동일 요청 반복 실패', ctx);
      return;
    }
    seen.add(key);
    state.phase = 'reviewing';
    if (ctx.hasUI) ctx.ui.notify('반복 작업 감지: Neon 검토 중', 'info');
    let decision;
    try { decision = await review(signal, count); }
    catch { return hold('Neon 검토 실패 또는 시간 초과', ctx); }
    if (state.phase !== 'reviewing') return;
    if (decision === 'LIMIT') {
      if (event.isError) return hold('검토 한도 이후 반복 실패', ctx);
      state.phase = 'watching';
      await publish(state);
      return;
    }
    state.reviews++;
    if (decision === 'STEER') {
      if (ctx.isIdle() || ctx.hasPendingMessages() || (ctx.hasUI && ctx.ui.getEditorText()) || ctx.getPendingToolApprovals().length || ctx.getPendingPlanReview()) {
        return hold('입력·승인 또는 작업 상태 변경으로 교정 중지', ctx);
      }
      try {
        await pi.sendUserMessage(advice[signal], { deliverAs: 'steer', attribution: 'agent' });
      } catch {
        return hold('교정 지시 전달 실패', ctx);
      }
      state.interventions++;
      state.reason = advice[signal];
    } else if (decision !== 'CONTINUE') {
      return hold('Neon 검토 결과 확인 필요', ctx);
    }
    state.phase = 'watching';
    await publish(state);
  }
  return { state, before, after };
}
