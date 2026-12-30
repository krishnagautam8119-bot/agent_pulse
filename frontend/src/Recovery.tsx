import {useEffect,useState} from 'react'
import {order,recoveryEvidence} from './recoveryEvidence'
import {elapsed,fullTime,number,title,type Environment} from './model'
import {Badge,Empty,Panel} from './ui'
import {download} from './Reports'

type Attempt={id:string;started:string;ended:string|null;duration_ms:number|null;tokens:number|null;partial:boolean;incomplete:boolean;status:string;calls:number}
export type RecordRow={diagnosis?:{category:string;action:string}|null;states?:Record<string,string>;failure?:string;executed?:string[];output_complete?:boolean;comparable?:boolean;original:Attempt;failed:Attempt;retry:Attempt;baseline:Attempt|null;chain:Attempt[];agent:string;avoided:number|null;reused:Record<string,string>;work_ms:number|null;end_to_end_ms:number|null;label:string;model:string|null;tokens:number|null;partial:boolean}
export type Results={complete_outputs:number;incomplete_outputs:number;comparable:number;items:RecordRow[];successes:number;completed:number}

export function difference(r:RecordRow){
  const b=r.baseline, t=r.retry
  if(!b||!r.comparable||!r.output_complete||t.status!=='success'||b.status!=='success'||
     b.incomplete||t.incomplete||b.duration_ms==null||t.duration_ms==null)return null
  return {ms:b.duration_ms-t.duration_ms,
    tokens:b.partial===false&&t.partial===false&&b.tokens!=null&&t.tokens!=null?b.tokens-t.tokens:null}
}

function Savings({row}:{row:RecordRow}){
  const [rate,setRate]=useState('')
  const delta=difference(row)
  if(!delta)return null
  const valid=rate.trim()!==''&&Number.isFinite(Number(rate))&&Number(rate)>=0&&Number(rate)<=1000000
  const amount=valid&&delta.tokens!=null?Math.abs(delta.tokens)*Number(rate)/1e6:null
  const cost=amount==null?'—':amount>0&&amount<0.000001?'<$0.000001':amount.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:6})
  return <section className="retry-value" aria-label="Retry comparison">
    <strong>{row.model?'Retry versus full run':'Simulated retry versus full run'}</strong>
    <div className="impact-strip">
      <div><small>Execution time</small><strong>{delta.ms===0?'Same':elapsed(Math.abs(delta.ms))+(delta.ms>0?' faster':' slower')}</strong></div>
      <div><small>Tokens</small><strong>{delta.tokens==null?'Unknown':delta.tokens===0?'Same':number(Math.abs(delta.tokens))+(delta.tokens>0?' fewer':' more')}</strong></div>
      <div aria-live="polite"><small>Estimated cost difference</small><strong>{cost}{amount&&delta.tokens!=null?(delta.tokens>0?' less':' more'):''}</strong></div>
    </div>
    {delta.tokens==null?<p>Complete token counts are required for a cost estimate.</p>:<label>Blended USD per million tokens
      <input type="number" inputMode="decimal" min="0" max="1000000" step="any" placeholder="Enter rate" value={rate} onChange={e=>setRate(e.target.value)}/>
    </label>}
    {rate&&!valid&&<small role="alert">Enter a rate from 0 to 1,000,000.</small>}
    <p>One earlier full run compared with this retry alone. Excludes prior failed attempts and waiting. The estimate applies one hypothetical rate to all tokens, including across models. Actual bills may differ.</p>
  </section>
}

export function csv(items:RecordRow[],env:Environment){
  const rows=items.map(r=>[env,r.model,r.original.id,r.original.started,r.original.duration_ms,r.failed.id,r.failed.duration_ms,
    r.retry.id,r.retry.started,r.retry.ended,r.retry.status,r.retry.incomplete,r.retry.duration_ms,r.end_to_end_ms,r.work_ms,r.avoided,
    Object.entries(r.reused).map(([k,v])=>k+'='+v).join(' '),r.failed.tokens,r.retry.tokens,r.tokens,r.partial,r.baseline?.id,r.baseline?.duration_ms,r.baseline?.tokens,r.output_complete,r.comparable,difference(r)?.ms,difference(r)?.tokens,r.diagnosis?.category])
  const header='environment,model,original_id,original_start,original_ms,failed_id,failed_ms,retry_id,retry_start,retry_end,status,incomplete,retry_ms,end_to_end_ms,work_ms,calls_avoided,reused_sources,failed_tokens,retry_tokens,chain_tokens,partial_tokens,baseline_id,baseline_ms,baseline_tokens,complete_output,comparable,baseline_minus_retry_ms,baseline_minus_retry_tokens,failure_category'
  return [header,...rows.map(row=>row.map(v=>{
    const s=String(v??'').replaceAll('"','""')
    return '"'+(/^[\s=+@-]/.test(s)?"'":'')+s+'"'
  }).join(','))].join('\r\n')
}
function usage(a:{tokens:number|null;partial:boolean}){
  return number(a.tokens)+(a.partial?' · partial':'')
}
function AttemptRow({a,label,max}:{a:Attempt;label:string;max:number}){
  return <a href={'#traces/'+encodeURIComponent(a.id)} className="attempt">
    <div><b>{label}</b><small>{a.id} ↗</small></div>
    <div className="measure"><i style={{width:(a.duration_ms??0)/max*100+'%'}}/></div>
    <span>{elapsed(a.duration_ms)}</span><span>{usage(a)} tok</span>
    <span><Badge status={a.status}/>{a.incomplete&&<small>Incomplete output</small>}</span>
  </a>
}
const stateLabel:Record<string,string>={success:'Re-executed successfully',failed:'Failed',blocked:'Blocked',reused:'Reused ↗',running:'Running',cancelled:'Cancelled',not_executed:'Not executed'}
export function RecoveryPath({row:r}:{row:RecordRow}){
  return <div className="recovery-path">
    {[false,true].map(selective=><div className="path-row" key={String(selective)}>
      <strong>{selective?'Selective recovery':'Full restart'}<small>{selective?'Recorded attempt':'Reference path'}</small></strong>
      {order.map(agent=>{
        const reused=selective&&r.reused[agent]
        const state=r.states?.[agent]??(reused?'reused':'unknown')
        return <a key={agent} className={selective?state:''} href={selective?'#traces/'+(reused||r.retry.id):r.baseline?'#traces/'+r.baseline.id:undefined}>
          {title(agent)}<small>{selective?stateLabel[state]||'Unknown':'Required'}</small>
        </a>
      })}
    </div>)}
  </div>
}
export function Comparison({row:r}:{row:RecordRow}){
  const max=Math.max(1,r.baseline?.duration_ms||0,...r.chain.map(a=>a.duration_ms||0))
  return <div className="compare">
    <div className="readout"><strong>{title(r.agent)} · {r.model||'Simulation'}</strong>
      {r.avoided!=null&&<b className="operative">{r.avoided} of {order.length} calls avoided during retry</b>}
      <span>{elapsed(r.work_ms)} combined execution</span><span>{elapsed(r.end_to_end_ms)} incl. waits</span>
      <span>{usage(r)} tokens across attempts</span></div>
    <div className="impact-strip">{[['Original failure',r.original.duration_ms],['Selective retry',r.retry.duration_ms],['Between attempts',r.end_to_end_ms!=null&&r.work_ms!=null?Math.max(0,r.end_to_end_ms-r.work_ms):null],['End to end',r.end_to_end_ms]].map(([label,value])=><div key={label}><small>{label}</small><strong>{elapsed(value as number|null)}</strong></div>)}</div>
    <small>Between attempts includes operator waiting and scheduling.</small>
    <Savings key={r.retry.id} row={r}/>
    <RecoveryPath row={r}/>
    {r.failure&&<p className="red">Recorded failure · {r.failure}</p>}
    {r.diagnosis&&<p><b>Incident · {title(r.diagnosis.category)}</b> — {r.diagnosis.action}</p>}
    <p>Execution · {title(r.retry.status)}　Output · {r.output_complete==null?'Unknown':r.output_complete?'No truncation detected':'Incomplete'} · Task fulfillment unvalidated　Benchmark · {r.comparable==null?'Unknown':r.comparable?'Eligible':'Unavailable'}</p>
    {r.chain.map((a,i)=><AttemptRow key={a.id} a={a} label={!i?'Original failure':a.id===r.retry.id?'Recovery':'Failed retry'} max={max}/>)}
    {r.baseline&&r.comparable?<><AttemptRow a={r.baseline} label="Full execution" max={max}/><p>Single-run comparison · same {r.model?'task and model':'simulation label'} · {fullTime(r.baseline.started)}. Benchmark excluded from totals.</p></>:<p>No matching complete comparison available.</p>}
    {!!Object.keys(r.reused).length&&<div className="actions">Reused outputs {Object.entries(r.reused).map(([agent,id])=><a className="control" key={agent} href={'#traces/'+id}>{title(agent)} ↗</a>)}</div>}
  </div>
}
export function Recovery({env,minutes,revision,id,compact=false}:{compact?:boolean;env:Environment;minutes:number;revision:number;id?:string}){
  const [data,set]=useState<Results>()
  const [error,fail]=useState('')
  useEffect(()=>{
    if(env==='external')return
    const ctrl=new AbortController()
    recoveryEvidence(env,minutes,id,ctrl.signal)
      .then(v=>{if(ctrl.signal.aborted)return;set(v);fail('')},e=>{if(!ctrl.signal.aborted)fail(e.message)})
    return ()=>ctrl.abort()
  },[env,minutes,revision,id])
  if(env==='external')return compact?null:<Empty>External telemetry has no managed retry lineage.</Empty>
  if(error)return <div className="error" role="alert">{error}</div>
  if(!data)return <Empty>Loading recovery traces…</Empty>
  const {items,successes,completed}=data
  if(compact)return <a className="recovery-line" href="#recovery"><strong>↳ Selective recovery</strong>
    {items.length?<span>{successes} / {completed} executions succeeded · {data.complete_outputs??'Unknown'} untruncated outputs{env==='local'?' · '+(items.every(r=>r.avoided!=null)?items.reduce((n,r)=>n+r.avoided!,0):'Unknown')+' calls avoided':''}</span>:<span>No retries in range</span>}<span className="link">View recovery →</span></a>
  if(!items.length)return <Panel title="No retries in this range"><div className="recovery-start">
      <ol>{['Inspect the failed step','Retry the workflow','Compare both attempts'].map((label,index)=><li key={label}><b>0{index+1}</b>{label}</li>)}</ol>
      <p>{env==='demo'?'Launch a workflow, inject a failure while it runs and choose Retry. The simulation shows the two attempts here.':'Open Agent Network and retry a failed workflow to compare attempts.'}</p>
      <a className="link" href="#network">Open Agent Network →</a></div></Panel>
  const save=()=>download('recovery-'+env+'-'+items[0].retry.id+'.csv','text/csv',csv(items,env))
  const exportButton=<button className="control" onClick={save}>Export CSV</button>
  if(id){
    const exact=items.find(r=>r.retry.id===id)
    return <Panel title="Recovery comparison" action={exportButton}>
      {(exact?[exact]:items).map(row=><Comparison key={row.retry.id} row={row}/>)}
    </Panel>
  }
  const avoided=items.some(r=>r.avoided==null)?'Unknown':items.reduce((n,r)=>n+r.avoided!,0)
  return <>
    <Panel title="Selective recovery" sub="By retry start time · cancelled and active attempts excluded from success rate" action={exportButton}>
      <div className="recovery-kpis">
        <div><small>Execution success</small><b>{completed?(100*successes/completed).toFixed(1)+'%':'—'}</b></div>
        <div><small>Untruncated outputs / successes</small><b>{data.complete_outputs??'Unknown'} / {successes}</b></div>
        <div><small>{env==='local'?'Upstream calls avoided':'Simulated retries'}</small><b>{env==='local'?avoided:items.length}</b></div>
      </div>
      <p className="inset muted">Execution outcomes · {successes} succeeded / {completed} ended　 Incomplete outputs after success · {data.incomplete_outputs??'Unknown'}　 Comparable runs · {data.comparable??'Unknown'}</p>
    </Panel>
    {items.map((r,i)=><details className="panel cluster" key={r.retry.id} open={i===0}>
      <summary><strong>{r.label}</strong><small>{fullTime(r.retry.started)}</small><Badge status={r.retry.status}/>{r.retry.status==='success'&&r.output_complete===false&&<small>Incomplete output</small>}</summary>
      <Comparison row={r}/>
    </details>)}
  </>
}
