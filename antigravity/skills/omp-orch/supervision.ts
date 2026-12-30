import { createHash } from 'node:crypto';
import { lstatSync, realpathSync } from 'node:fs';
import { dirname, basename, join, resolve, sep, relative, isAbsolute } from 'node:path';

const strategies = {
  locate: '예상 위치를 추측하지 말고 선언이나 호출부에서 실제 위치를 먼저 확인하세요.',
  narrow: '이미 얻은 근거를 재사용하고 남은 가설 하나만 더 좁은 범위에서 확인하세요.',
  verify: '실패 전제와 기대 결과를 작은 읽기 전용 확인으로 대조하세요.',
  change: '같은 요청을 반복하지 말고 다른 근거 또는 다른 도구로 접근하세요.',
};
const goals = ['research', 'debug', 'implement', 'verify', 'review', 'design'];
const tools = ['read', 'grep', 'find', 'glob', 'bash', 'shell', 'edit', 'write', 'apply_patch', 'ast_edit', 'lsp', 'task', 'eval'];
const categories = ['missing', 'permission', 'timeout', 'conflict', 'failure', 'search'];
const stages = ['explore', 'modify', 'execute', 'inspect'];

// 서브 소켓에서도 원문·임의 필드가 검토 프롬프트로 넘어가지 않게 다시 제한한다.
export function reviewContext(data) {
  if (!data || !['failure', 'search'].includes(data.signal) || !categories.includes(data.category)
      || !goals.includes(data.goal) || !stages.includes(data.stage)
      || !Number.isSafeInteger(data.count) || data.count < 1
      || !Number.isSafeInteger(data.corrections) || data.corrections < 0
      || !Array.isArray(data.recent) || typeof data.progress !== 'boolean') return null;
  const { signal, count, goal, stage, category, progress, corrections } = data;
  const recent = data.recent.slice(-5).map(tool => tools.includes(tool) ? tool : 'other');
  return { signal, count, goal, stage, recent, category, progress, corrections };
}

function failureType(event) {
  const text = event.content?.find?.(part => part.type === 'text')?.text ?? '';
  if (/EACCES|EPERM|permission denied|권한 거부/i.test(text)) return 'permission';
  if (/ENOENT|no such file|파일을 찾을 수 없/i.test(text)) return 'missing';
  if (/ETIMEDOUT|timed? out|시간 초과/i.test(text)) return 'timeout';
  if (/conflict|did not match|충돌/i.test(text)) return 'conflict';
  return 'failure';
}

function advice(context, strategy) {
  const tool = context.recent.at(-1);
  const hint = {
    missing: '경로를 찾지 못했습니다.', permission: '권한이 거부됐습니다. 우회 없이 필요한 승인을 보고하세요.',
    timeout: '제한 시간 초과입니다. 실행 여부가 불명확한 작업을 재실행하지 마세요.',
    conflict: '기존 내용과 충돌합니다. 최신 상태를 먼저 확인하세요.',
    failure: '동일 요청이 실패했습니다.', search: '동일 탐색이 반복됐습니다.',
  }[context.category];
  return `${context.goal} · ${context.stage} · ${tool} ${context.count}회: ${hint} ${strategies[strategy]} 기존 권한과 작업 범위를 유지하세요.`;
}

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
  return { level: policy.level, goal: policy.goal, cwd, allow, exact: agent.name === 'sonic', read_only: !allow.length };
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

export function supervisor(pi, policy, review, publish = () => {}) {
  const state = { phase: 'watching', interventions: 0, reason: '', reviews: 0,
    corrections: 0, correction: 'none', repeat_after_steer: 0 };
  const counts = new Map();
  const seen = new Set();
  const recent = [];
  const strict = policy.level === 'strict';
  let target, lastRead;
  let progress = false;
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
    const tool = event.toolName;
    const search = ['read', 'grep', 'find', 'glob'].includes(tool);
    const stage = search ? 'explore' : ['write', 'edit', 'apply_patch', 'ast_edit'].includes(tool)
      ? 'modify' : ['bash', 'shell'].includes(tool) ? 'execute' : 'inspect';
    recent.push(tool);
    if (recent.length > 5) recent.shift();
    const args = { ...event.input };
    delete args.i;
    const key = createHash('sha256').update(JSON.stringify([tool, args])).digest('hex');
    const signal = event.isError ? 'failure' : 'search';
    const bucket = signal + key;
    const threshold = event.isError ? (strict ? 2 : 3) : (strict ? 3 : 5);
    if (target) {
      if (target.key === key && (event.isError || target.signal === 'search')) {
        state.repeat_after_steer++;
        state.correction = 'repeated';
        if (state.repeat_after_steer >= target.threshold) return hold('교정 뒤에도 동일 요청 반복. 근거 확인 필요', ctx);
        await publish(state);
        return;
      }
      if (!event.isError && (target.key === key || state.correction !== 'changed')) {
        // 다른 요청의 성공은 접근 변경일 뿐, 원래 실패가 해소됐다는 증거는 아니다.
        state.correction = target.key === key ? 'recovered' : 'changed';
        if (state.correction === 'recovered') target = undefined;
        await publish(state);
      }
    }
    if (!event.isError && !search) {
      progress = true;
      counts.clear();
      seen.clear();
      lastRead = undefined;
      return;
    }
    const count = (counts.get(bucket) ?? 0) + 1;
    counts.set(bucket, count);
    const repeatedRead = tool === 'read' && !event.isError && key === lastRead;
    lastRead = tool === 'read' && !event.isError ? key : undefined;
    if (count < threshold) return;
    if (seen.has(bucket)) {
      if (event.isError && count >= threshold * 2) return hold('동일 요청 반복 실패', ctx);
      return;
    }
    seen.add(bucket);
    const context = reviewContext({ signal, count, goal: policy.goal ?? (policy.read_only ? 'research' : 'implement'),
      stage, recent, category: event.isError ? failureType(event) : 'search', progress, corrections: state.corrections });
    if (!context) return hold('감독 맥락 확인 실패', ctx);
    progress = false;
    state.phase = 'reviewing';
    let decision;
    if (repeatedRead) {
      decision = { action: 'STEER', strategy: 'narrow' };
    } else {
      if (ctx.hasUI) ctx.ui.notify('반복 작업 감지: Neon 검토 중', 'info');
      try { decision = await review(context); }
      catch { return hold('감독 채널 연결 실패. 작업자 상태 확인 필요', ctx); }
    }
    if (state.phase !== 'reviewing') return;
    if (decision.action === 'LIMIT') {
      if (event.isError) return hold('검토 한도 이후 반복 실패', ctx);
    } else {
      if (!repeatedRead) state.reviews++;
      if (decision.action === 'STEER' && Object.hasOwn(strategies, decision.strategy)) {
        if (ctx.isIdle() || ctx.hasPendingMessages() || (ctx.hasUI && ctx.ui.getEditorText()) || ctx.getPendingToolApprovals().length || ctx.getPendingPlanReview()) {
          return hold('입력·승인 또는 작업 상태 변경으로 교정 중지', ctx);
        }
        const instruction = advice(context, decision.strategy);
        try {
          await pi.sendUserMessage(instruction, { deliverAs: 'steer', attribution: 'agent' });
        } catch {
          return hold('교정 지시 전달 실패', ctx);
        }
        target = { key, signal, threshold };
        state.corrections++;
        state.interventions++;
        state.correction = 'sent';
        state.repeat_after_steer = 0;
        state.reason = instruction;
      } else if (decision.action !== 'CONTINUE') {
        const reason = { quota: 'Neon 사용량 한도 소진', timeout: 'Neon 검토 시간 초과',
          transient: 'Neon 일시 통신 장애', auth: 'Neon 인증 확인 필요',
          invalid_response: 'Neon 검토 응답 형식 오류', other: 'Neon 검토 실패' }[decision.error];
        return hold(reason ?? 'Neon 검토 결과 확인 필요', ctx);
      }
    }
    state.phase = 'watching';
    await publish(state);
  }
  return { state, before, after };
}
