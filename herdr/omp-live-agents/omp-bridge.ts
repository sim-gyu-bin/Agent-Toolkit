// OMP 19.4.11: the SDK exports the TUI class, not its active instance.
// Observe its first view lookup, then immediately restore the original getter.
import { createServer } from 'node:net';
import { mkdirSync, lstatSync } from 'node:fs';

export default function bridge(pi) {
  const term = process.env.HC_TERMINAL_ID;
  if (!/^t[0-9a-z]+$/.test(term ?? '')) return;
  let dispose;
  pi.on('session_start', (_event, ctx) => {
    if (ctx.mode !== 'tui' || ctx.agent.kind !== 'main' || dispose) return;
    const proto = pi.pi?.InteractiveMode?.prototype;
    const original = proto && Object.getOwnPropertyDescriptor(proto,'viewSession');
    if (!original?.configurable || !original.get || typeof proto.focusAgentSession !== 'function') return;
    let host, server;
    const live = new Map();
    const off = [];
    const session = ctx.sessionManager.getSessionId();
    function restore() {
      if (Object.getOwnPropertyDescriptor(proto,'viewSession')?.get === capture)
        Object.defineProperty(proto,'viewSession',original);
    }
    function capture() {
      if (this.sessionManager.getSessionId() === session) {
        restore(); host = this;
        const buses = new Set([host.eventBus, host.subagentEventBus].filter(Boolean));
        for (const bus of buses) {
          off.push(bus.on('task:subagent:lifecycle', e => {
            if (e.status === 'started') live.set(e.id, {id:e.id, role:e.agent, status:'working'});
            else live.delete(e.id);
          }));
          off.push(bus.on('task:subagent:progress', e => {
            const p=e.progress, row=live.get(p.id);
            if (row) row.status = p.currentTool === 'ask' || p.currentTool === 'request_user_input' ? 'blocked' : 'working';
          }));
        }
        try { listen(); } catch (e) { ctx.ui.notify(String(e), 'warning'); }
      }
      return original.get.call(this);
    }
    function listen() {
      const dir = `/tmp/herdr-omp-${process.getuid()}`;
      mkdirSync(dir,{mode:0o700,recursive:true});
      const st=lstatSync(dir);
      if (!st.isDirectory() || st.uid!==process.getuid() || (st.mode & 0o077)) throw Error('OMP 브리지 경로 권한 오류');
      server=createServer(socket=>{
        socket.setTimeout(2000,()=>socket.destroy()); socket.on('error',()=>{});
        let text=''; socket.setEncoding('utf8'); socket.on('data',async chunk=>{
          text+=chunk; if(text.length>2048) return socket.destroy();
          if(!text.includes('\n')) return; socket.removeAllListeners('data');
          try {
            const q=JSON.parse(text); if(host.sessionManager.getSessionId()!==session || host.collabGuest) throw Error('세션 변경');
            if(q.op==='list') socket.end(JSON.stringify({session,view:host.focusedAgentId??null,rows:[...live.values()]})+'\n');
            else if(q.op==='focus' && q.session===session && (q.id===null || live.has(q.id))) {
              if(host.approvalOwnsComposer || host.shell.overlays.open() || host.composer.text().trim()) throw Error('대화상자 또는 작성 중인 입력이 있습니다');
              if(q.id===null) await host.unfocusSession(); else await host.focusAgentSession(q.id);
              if((host.focusedAgentId??null)!==q.id) throw Error('포커스를 확인하지 못했습니다');
              socket.end('{"ok":true}\n');
            } else throw Error('작업이 종료되었거나 세션이 바뀌었습니다');
          } catch(e) { socket.end(JSON.stringify({error:String(e.message??e)})+'\n'); }
        });
      });
      server.on('error', e=>ctx.ui.notify(`OMP 브리지: ${e.code}`, 'warning'));
      server.listen(`${dir}/${term}-${process.pid}.sock`); server.unref();
    }
    Object.defineProperty(proto,'viewSession',{...original,get:capture});
    dispose=()=>{restore(); for(const f of off) f(); server?.close(); dispose=undefined;};
  });
  pi.on('session_shutdown',()=>dispose?.());
}
