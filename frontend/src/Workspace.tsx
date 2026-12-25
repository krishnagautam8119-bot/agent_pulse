import {ProviderMark} from './ProviderMark'
import {brand} from './brand'
import {Provider} from "./Provider"
import {standalone} from './session'
import {useState} from 'react'
import {elapsed,fullTime,number,title,type Data,type Workflow} from './model'
import {Copy,Badge,Empty,Icon,Panel,AgentIcon} from './ui'

export function outcome(w:Workflow){return w.incomplete&&w.status==='success'?'incomplete':w.status}
export function AgentList({data,short=false}:{data:Data;short?:boolean}){
  return <Panel title="Agent reliability" sub="Successful spans / completed spans" action={short?<a href="#agents" className="link">All agents <Icon name="arrow" size={14}/></a>:undefined}>
    {!data.agents.length?<Empty>No agents have reported in this environment.</Empty>:data.agents.slice(0,short?6:undefined).map(a=>{
      const stats=a.stats
      const fraction=stats?1-stats.failed/stats.count:null
      return <details key={a.id} className="reliability">
        <summary><AgentIcon id={a.id} size={16}/><strong>{a.name}</strong>
          {!short&&<small className="role-caption">{a.role} · {stats?.count??0} ended</small>}
          {!short&&<Badge status={a.status}/>}
          <div className="rail"><i style={{width:(fraction||0)*100+'%'}}/></div>
          <span>{fraction===null?'—':(fraction*100).toFixed(1)+'%'}</span><Icon name="chevron" size={13}/></summary>
        <div className="inset">{a.role}
          {stats?<p>{stats.count-stats.failed} / {stats.count} successful · {number(stats.tokens)} reported tokens · {elapsed(stats.latency)} cumulative latency</p>:<p>No completed spans.</p>}
          <a className="link" href={'#traces/search/'+encodeURIComponent(a.id)}>Find related spans →</a>
        </div>
      </details>
    })}
  </Panel>
}
export function Workflows({data,inspect}:{data:Data;inspect?:(id:string)=>void}){
  const [q,search]=useState('')
  const [status,filter]=useState('all')
  const [limit,expand]=useState(50)
  const totals=new Map(data.by_workflow.map(group=>[group.id,group]))
  const rows=data.workflows.filter(w=>(w.label+' '+w.trace_id).toLowerCase().includes(q.toLowerCase())&&(status==='all'||outcome(w)===status))
  return <Panel title={inspect?'Workflow history':'Recent workflows'} action={inspect?<div className="actions">
    <input className="control" placeholder="Task or trace ID" aria-label="Search workflows" value={q} onChange={e=>search(e.target.value)}/>
    <select aria-label="Workflow outcome" className="control" value={status} onChange={e=>filter(e.target.value)}>
      {['all','running','success','failed','cancelled','incomplete'].map(s=><option key={s} value={s}>{title(s)}</option>)}
    </select></div>:<a className="link" href="#workflows">All workflows →</a>}>
    {!rows.length?<Empty>No matching workflows. Try a wider time range or clear the search.</Empty>:<div className="table-scroll" tabIndex={0} role="region" aria-label="Workflow history"><table>
      <thead><tr><th>Workflow</th><th>Outcome</th><th>Started</th><th>Reported tokens</th>{inspect&&<th>Agent time</th>}{inspect&&<th>Inspect</th>}</tr></thead>
      <tbody>{rows.slice(0,inspect?limit:6).map(w=>{
        const stats=totals.get(w.id)
        return <tr key={w.id}><td><a className="task-link" href={'#traces/'+encodeURIComponent(w.trace_id)}>{w.label}</a>{inspect&&<details className="run-details"><summary>Execution details</summary><p>Scenario · {w.scenario||w.environment}</p><p>{stats?stats.count+' spans · '+stats.failed+' failed':'No ended spans'}</p><a className="link" href={'#traces/'+encodeURIComponent(w.trace_id)}>View waterfall →</a></details>}<small className="mono">{w.retry_of?'↳ Retry · ':''}{w.trace_id}</small></td><td><Badge status={outcome(w)}/></td><td>{fullTime(w.created_at)}</td><td>{stats?number(stats.tokens):'—'}</td>
          {inspect&&<td>{stats?elapsed(stats.latency):'—'}</td>}{inspect&&<td><div className="actions"><button className="link" onClick={()=>inspect(w.trace_id)}>Network</button><a className="link" href={'#replay/'+encodeURIComponent(w.trace_id)}>Replay</a></div></td>}
        </tr>
      })}</tbody>
    </table></div>}
    {inspect&&rows.length>limit&&<button className="control" onClick={()=>expand(limit+50)}>Show more workflows ({rows.length-limit} remaining)</button>}
  </Panel>
}

export function Integrations({preferred}:{preferred?:string}){
  const command='python3 -m scripts.send_telemetry --url '+location.origin
  return <div className="integrations">
     {!standalone&&<div className="panel detail-body" style={{gridColumn:'1 / -1'}}><strong>Connect a provider</strong><p>Real runs require workspace owner approval. Check configuration before sending a task. Completed cloud runs appear in External telemetry. Use Simulation to practice without API charges.</p></div>}
     {['Codex','Gemini','Claude','Perplexity','Grok'].sort((a,b)=>Number(b.toLowerCase()===preferred)-Number(a.toLowerCase()===preferred)).map(name=><Provider key={name} name={name}/>)}
    <Panel title={<><ProviderMark name="Ollama"/>Ollama</>} sub="Local AI · loopback only" action={<span>Choose Managed AI to check the model</span>}>
      <div className="inset"><p>Ollama must run on the {brand.name} server. Ask the operator to install the model, then select Managed AI (Local AI in standalone).</p><Copy value="ollama pull qwen3:4b" label="model command"/><pre>ollama pull qwen3:4b{'\n'}ollama list</pre>Use AGENTPULSE_MODEL in .env to choose another installed local tag. Restart {brand.name} after changing it.</div>
    </Panel>
    <Panel title="Python SDK" sub="External telemetry · HTTP" action={<a href="/docs" className="link">API reference →</a>}>
      <div className="inset"><p>This example writes a synthetic trace to your selected server. Run it from the project root. { !standalone && 'First supply your short-lived user access token through AGENTPULSE_ACCESS_TOKEN in the sending process. Never use a provider key.' } Open External telemetry → Traces to inspect the events.</p><Copy value={command} label="example command"/><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere"}}>{command}</pre><dl><dt>Ingest</dt><dd>POST {location.origin}/api/telemetry</dd><dt>Stream</dt><dd>{location.protocol==='https:'?'wss':'ws'}://{location.host}/ws</dd></dl></div>
    </Panel>
  </div>
}
