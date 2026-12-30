import {elapsed,type Incident} from './model'

const checks:Record<string,string>={
  timeout:'Compare queue wait, model load and first output before increasing the deadline.',
  missing_model:'Compare the assigned tag with ollama list on the runner. Confirm that the model is installed locally.',
  offline:'Check the runner’s connection to its local inference service before retrying.',
  provider:'Check the provider status and request limit for this timestamp.',
  invalid_output:'Compare the response structure with the expected schema before changing the prompt.',
  truncated:'Check the generation limit and output length. Shorten the requested answer before raising the limit.',
  restart:'Review service restarts and deployment events at the recorded time.',
  budget:'Compare the estimated cost with your spending limit. A cost alert alone does not indicate a failed run.',
  dependency:'Inspect the first upstream error before retrying dependent steps.'
}

export function Diagnosis({item,history}:{item:Incident;history:Incident[]}){
  const evidence=item.evidence
  const category=item.category
  const injected=category.startsWith('injected')
  const local=evidence?.source==='local'
  const same=history.filter(i=>i.category===category&&i.agent_id===item.agent_id)
  const traces=new Set(same.map(i=>i.trace_id)).size
  const ratio=evidence?.median_ms&&evidence.duration_ms!=null?evidence.duration_ms/evidence.median_ms:null
  const advice=injected&&local?'Controlled test. Disable failure injection before validating a normal run.':
    !local?'Verify this category against the original trace and its timestamp.':
    checks[category]??'Check the failed span and runner logs at the recorded time. The category alone cannot establish a cause.'
  return <section className="diagnostic" aria-label="Incident evidence">
    <strong>{evidence?.source==='demo'?'Simulation':local?'Local execution':'Reported telemetry'} · {category.replaceAll('_',' ')}</strong>
    <div className="impact-strip">
      <div><small>Span duration</small><strong>{elapsed(evidence?.duration_ms??null)}</strong></div>
      <div><small>Prior median</small><strong>{elapsed(evidence?.median_ms??null)}</strong></div>
      <div><small>Matching traces</small><strong>{traces}</strong></div>
    </div>
    <p>{evidence?.median_ms!=null?(ratio!=null?ratio.toFixed(2)+'× the median. ':'')+'Based on '+evidence.samples+' earlier successful spans for this agent. Tasks and models may differ.':'At least three earlier successful spans in the loaded window are needed for comparison.'} Matches count distinct traces for this agent and category in loaded incidents.</p>
    <b>Next check</b><p>{item.recovery_id?'Inspect the successful retry and verify its output.':advice}</p>
  </section>
}
