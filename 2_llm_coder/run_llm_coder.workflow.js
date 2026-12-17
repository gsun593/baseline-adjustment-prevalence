export const meta = {
  name: 'llm-second-coder-scaleup',
  description: 'Blind LLM second coder: one agent per trial codes baseline adjustment from SAP/docs/publications',
  phases: [{ title: 'Code', detail: 'one blind agent per trial, writes data/llm_coder/out/<NCT>.json' }],
}
// args: { root: absolute path of analysis/prevalence/, ncts: the NCT numbers to code, in llm_order
//         (data/llm_coder/sample.csv) }. The scale-up run passed llm_order 51-295.
const ROOT = args.root.replace(/\/?$/, '/')
const BRIEF = ROOT + '2_llm_coder/agent_brief.md'
const SCHEMA = {
  type: 'object',
  properties: {
    nct: { type: 'string' },
    code: { type: 'string', enum: ['ADJ', 'UNADJ', 'UNCLEAR', 'NO_METHODS', 'DESCRIPTIVE', 'EXCLUDE'] },
    confidence: { type: 'string' },
    source: { type: 'string' },
    json_written: { type: 'boolean' },
  },
  required: ['nct', 'code', 'json_written'],
}
phase('Code')
const ncts = args.ncts
const res = await pipeline(ncts, (nct, _o, i) =>
  agent(
    `Your trial is ${nct}. Read and follow ${BRIEF} exactly (substitute ${nct} for <NCT> and ${ROOT} for <ROOT>). ` +
    `Write the full JSON object to ${ROOT}data/llm_coder/out/${nct}.json as the brief says (§5). ` +
    `Then return only the short summary: nct, code, confidence, source, and json_written = true once the file is written.`,
    { label: `${51 + i} ${nct}`, phase: 'Code', schema: SCHEMA, agentType: 'general-purpose' }
  )
)
const done = res.filter(Boolean)
const failed = ncts.filter((n, i) => !res[i])
const counts = {}
done.forEach(r => { counts[r.code] = (counts[r.code] || 0) + 1 })
log(`coded ${done.length}/${ncts.length}; failed ${failed.length}`)
return { counts, failed, notWritten: done.filter(r => !r.json_written).map(r => r.nct) }
