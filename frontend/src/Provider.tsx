import {requestApi} from './session'
import {useState} from 'react'
import {ProviderMark} from './ProviderMark'
import {Panel} from './ui'

type Result = {answer:string,trace:string,inputs:number,outputs:number,ms:number}

export function Provider({name}:{name:string}){
  const coding=name==='Codex'
  const [model,setModel]=useState('')
  const [task,setTask]=useState('')
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  const [result,setResult]=useState<Result>()
  async function request(run:boolean){
    setBusy(true)
    if(run)setResult(undefined)
    setMessage(run?'Running '+name+'…':'Checking configuration…')
    try{
      const res=await requestApi('/api/'+name.toLowerCase()+'/'+(run?'launch':'health'),run?{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({task})
      }:{},false)
      const data=await res.json()
      if(!res.ok) setMessage(typeof data.detail==='string'?data.detail:'Request failed.')
      else if(run){setResult(data);setMessage('Completed · See External telemetry → Traces')}
      else {setModel(data.model);setMessage(data.status+(data.busy?' · Busy':''))}
    }catch{setMessage('Connection lost. Check Traces before trying again.')}
    finally{setBusy(false)}
  }
  return <Panel title={<><ProviderMark name={name}/>{coding?"OpenAI Codex":name}</>} sub={model||(coding?"Coding task · Read-only":"Cloud inference · Server credentials")} action={
    <button className="link" disabled={busy} onClick={()=>request(false)}>Check configuration →</button>}>
    <div className="inset">
      <p>Your prompt goes to {name}. Leave out secrets. API usage may incur charges.</p>
      <textarea style={{width:'100%',padding:12,color:'inherit',background:'transparent',border:'1px solid var(--line)',borderRadius:4}}
        rows={5} aria-label={name+" task"} maxLength={12000} disabled={busy} value={task}
        placeholder={coding?"Paste a function and ask for tests.":"Enter a task for "+name}
        onChange={e=>setTask(e.target.value)}/>
      <button className="primary" disabled={busy||!task.trim()} onClick={()=>request(true)}>Run {name}</button>
      <p role="status">{message}</p>
      {result&&<><p>{result.ms} ms · {result.inputs||"—"} in · {result.outputs||"—"} out · {result.trace}</p>
        <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere'}}>{result.answer}</pre></>}
    </div>
  </Panel>
}
