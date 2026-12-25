import {download,Markdown,reportText} from './Reports'
import {useState} from 'react'
import {elapsed,number,title,type Span,type Trace,type Data} from './model'
import {Icon,Panel,Empty,Chart} from './ui'

export type Preview={agent_id:string;trace_id:string;text:string}
export type ModelChoice={provider:'ollama'|'gemini'|'claude'|'grok';model:string}
export type ModelPlan=Record<string,ModelChoice>
export type Health={message?:string;model:string;status:string;active?:string;preview?:Preview;local_ready?:boolean;models?:ModelChoice[]}
const templates=[
  'Generate a startup launch plan',
  'Design a software feature',
  'Analyze a product requirement',
  'Create a project implementation plan'
]

export type Failure={agent:string;kind:'timeout'|'execution'}
export const guidedTask='Design a release checklist for a two-person startup. Include three acceptance criteria.'
const roles=['orchestrator','research','planning','coding','verification','reporting']
export function Composer({health,close,submit,pending}:{health?:Health;close:()=>void;submit:(task:string,key:string,failure?:Failure,plan?:ModelPlan,cloudAcknowledged?:boolean)=>void;pending:boolean}){
  const [agent,choose]=useState('')
  const [kind,select]=useState<Failure['kind']>('execution')
  const [task,setTask]=useState('')
  const [key,renew]=useState(()=>crypto.randomUUID())
  const [mode,setMode]=useState<'same'|'individual'>('same')
  const [common,setCommon]=useState('')
  const [assigned,setAssigned]=useState<Record<string,string>>({})
  const [ack,setAck]=useState(false)
  const choices:ModelChoice[]=health?.models??(health?.status==='ready'?[{provider:'ollama',model:health.model}]:[])
  const id=(choice:ModelChoice)=>JSON.stringify(choice)
  const defaultChoice=choices[0]?id(choices[0]):''
  const defaultSelection=common||defaultChoice
  const choiceFor=(role:string)=>choices.find(c=>id(c)===(mode==='individual'?(assigned[role]||defaultSelection):defaultSelection))
  const allSelected=roles.every(role=>!!choiceFor(role))
  const cloud=roles.some(role=>choiceFor(role)?.provider!==undefined&&choiceFor(role)?.provider!=='ollama')
  function changed(){setAck(false);renew(crypto.randomUUID())}
  function edit(value:string){setTask(value);renew(crypto.randomUUID())}
  const options=choices.map(c=><option key={id(c)} value={id(c)}>{title(c.provider)} · {c.model}</option>)
  const selectModel=(value:string,onChange:(value:string)=>void,label:string)=><select aria-label={label} value={value} onChange={e=>{onChange(e.target.value);changed()}}>
    {!choices.length&&<option value="">No configured model available</option>}
    {!!value&&!choices.some(c=>id(c)===value)&&<option value={value} disabled>Selected model is no longer available</option>}
    {options}
  </select>
  return <form className="composer" onSubmit={e=>{e.preventDefault();if(task.trim()&&allSelected&&(!cloud||ack))submit(task.trim(),key,agent?{agent,kind}:undefined,Object.fromEntries(roles.map(role=>[role,choiceFor(role)!])),ack)}}>
    <div className="dialog-title"><Icon name="network"/><h2>New workflow</h2><button type="button" aria-label="Close" className="icon-button" onClick={close}><Icon name="close"/></button></div>
    <p className="muted">Six sequential agents · {choices.length} approved model{choices.length===1?'':'s'}</p>
    <div className="templates">{templates.map((t,i)=><button type="button" key={t} onClick={()=>edit(t)}><Icon name={['bolt','layers','search','traces'][i]}/>{t}</button>)}</div>
    <label>Task and supporting context
      <textarea autoFocus required maxLength={1400} value={task} onChange={e=>edit(e.target.value)} placeholder="Design a release checklist for a two-person team…"/>
    </label>
    <fieldset className="model-config">
      <legend>Model selection</legend>
      <label>Execution mode
        <select aria-label="Execution mode" value={mode} onChange={e=>{setMode(e.target.value as 'same'|'individual');changed()}}>
          <option value="same">Same model for all agents</option>
          <option value="individual">Different model per agent</option>
        </select>
      </label>
      <label>{mode==='same'?'Provider and model':'Default provider and model'}
        {selectModel(defaultSelection,setCommon,'Provider and model')}
      </label>
      {mode==='individual'&&<div className="agent-model-grid">{roles.map(role=><label key={role}>{title(role)}
        {selectModel(assigned[role]||defaultSelection,v=>setAssigned(prev=>({...prev,[role]:v})),title(role)+' model')}
      </label>)}</div>}
      {cloud&&<label className="cloud-ack"><input type="checkbox" checked={ack} onChange={e=>{setAck(e.target.checked);renew(crypto.randomUUID())}}/>
        <span>I understand that each workflow attempt may incur charges for up to six calls. The task and relevant upstream outputs are sent to the selected providers. Provider billing is not shown here.</span>
      </label>}
      {!choices.length&&<p className="amber" role="status">{health?.message||'No ready local model or owner-enabled cloud model. Ask the workspace operator to configure access.'}</p>}
      <p className="muted">Only configured, approved models are listed. The selection is saved with the run and preserved on selective retry.</p>
    </fieldset>
    <div className="fault-config">
      <label>Controlled failure<select value={agent} onChange={e=>{choose(e.target.value);renew(crypto.randomUUID())}}>
        <option value="">No failure</option>{roles.map(role=><option key={role} value={role}>{title(role)}</option>)}
      </select></label>
      <label>Failure type<select disabled={!agent} value={kind} onChange={e=>{select(e.target.value as Failure['kind']);renew(crypto.randomUUID())}}>
        <option value="execution">Execution error</option><option value="timeout">Timeout</option>
      </select></label>
    </div>
    {agent&&<p className="amber">Injected after {title(agent)} generates its answer. {kind==='timeout'&&'No real deadline expires.'}</p>}
    <p className="muted">Saved in your workspace. Leave out secrets. Research uses only supplied context. Generated code is never run.</p>
    <div className="actions"><span className="mono">{task.length} / 1400</span>
      <button className="primary" disabled={!task.trim()||pending||!allSelected||(cloud&&!ack)}><Icon name="play"/>Launch workflow</button>
    </div>
  </form>
}

export function output(span?:Span){
  if(!span?.output)return ''
  try{return JSON.parse(span.output)?.text||''}catch{return ''}
}

export function Inference({span}:{span:Span}){
  const meta=span.inference
  return <>{meta?.provider&&<><dt>Provider</dt><dd>{title(meta.provider)}</dd></>}{meta?.model&&<><dt>Model</dt><dd>{meta.model}</dd></>}<dt>First output</dt><dd>{meta?.ttft_ms!=null?elapsed(meta.ttft_ms):'—'}</dd>
    <dt>Model load</dt><dd>{meta?.load_duration!=null?elapsed(Math.round(meta.load_duration/1e6)):'—'}</dd>
    <dt>Generation</dt><dd>{meta?.tokens_per_second!=null?meta.tokens_per_second+' tok/s':'—'}</dd>
    {meta?.cloud_unpriced&&<><dt>Cloud cost</dt><dd>Unpriced · check provider billing</dd></>}{meta?.stop_reason&&<><dt>Stop reason</dt><dd>{meta.stop_reason}</dd></>}</>
}

export function Result({trace,preview}:{trace:Trace;preview?:Preview}){
  const span=trace.spans.at(-1)
  if(!span)return null
  const live=span.status==='running'
  const text=live?(preview?.trace_id===span.trace_id&&preview.agent_id===span.agent_id?preview.text:''):output(span)
  const incomplete=trace.spans.some(s=>['length','max_tokens','limit'].includes(s.inference?.stop_reason||'')||s.inference?.category==='truncated')
  const final=!incomplete&&span.agent_id==='reporting'&&span.status==='success'
  const save=()=>download('report-'+span.trace_id+'.md','text/markdown',reportText(trace,text))
  return <Panel className="result" action={final&&text?<button className="control" onClick={save}>Export Markdown</button>:undefined} title={incomplete?'Incomplete output':final?'Final generated result':title(span.agent_id)+(live?' · live output':' · last step')} sub={incomplete?'Generation limit reached. This attempt cannot supply a complete report.':(final?'No truncation detected · task fulfillment unvalidated · ':'')+span.trace_id}>
    {final&&text?<Markdown text={text}/>:<pre>{incomplete?'Launch a fresh workflow or retry a failed step.':text||span.error_message||'Waiting for first output…'}</pre>}
  </Panel>
}

export function LocalAnalytics({data}:{data:Data}){
  const m=data.inference!
  const values=[
    ['Prompt',number(m.prompt)],['Generated',number(m.generated)],['Reported tokens',number(data.metrics.tokens)],
    ['Timed agent work',m.timed?elapsed(m.duration):'—'],['Generation',m.speed==null?'—':m.speed+' t/s'],['External API',m.cloud_unpriced?'Unpriced':'$0']
  ]
  return <>
    <div className="metrics">{values.map(([name,value],i)=><div key={name} className="metric"><span className="metric-label">{name}</span><div className="metric-value">{i<3&&(!m.timed||m.missing>0&&data.metrics.tokens===0)?'—':value}</div></div>)}</div>
    <p className="muted">{m.cloud_unpriced?'Managed workflows include cloud calls. Provider billing is unavailable.':'Local inference · Hardware and electricity are excluded.'} {m.missing>0&&m.missing+' ended spans lack complete token reports. Totals include available counts only.'}</p>
    <div className="overview-grid">
      <Panel title="Reported tokens by agent" sub="Input and output combined">{data.by_agent.length?data.by_agent.map(a=><div key={a.id} className="list-row"><strong className="list-main">{title(a.id)}</strong><meter aria-label={a.id+' tokens'} value={a.tokens} max={Math.max(1,data.metrics.tokens)}/>{a.count} ended · {number(a.tokens)} reported</div>):<Empty/>}</Panel>
      <Panel title="Reported token trend"><Chart data={data.series} kind="tokens"/></Panel>
      <Panel title="Workflow attempts" sub="Open the trace to inspect load time, first output and generation speed">{data.by_workflow.length?data.by_workflow.map(g=><a key={g.id} className="list-row" href={'#traces/'+g.id}><span className="list-main">{data.workflows?.find(w=>w.id===g.id)?.label||g.id}<small>{g.id}</small></span>{number(g.tokens)} reported · {elapsed(g.latency)}</a>):<Empty/>}</Panel>
      <Panel title="Latency" sub="Measured span duration"><div className="detail-body">P50 {m.timed?elapsed(data.p50!):'—'} · P95 {m.timed?elapsed(data.p95!):'—'}</div></Panel>
    </div>
  </>
}
