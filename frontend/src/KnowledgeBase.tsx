import { useState } from 'react'
import { Activity, ArrowRight, BookOpen, Braces, Database, Link as LinkIcon, Network, ShieldCheck } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { questions, topics } from './knowledge'

const stack = [
  ['01 / UI', 'React + TypeScript', 'Workspace, evidence and approvals'],
  ['02 / Host', 'FastAPI + Pydantic', 'Typed API and message contracts'],
  ['03 / Protocol', 'Official MCP SDK', 'Tools, claim resource and prompt'],
  ['04 / Workflow', 'LangChain + LangGraph', 'Fixed correlated read path'],
  ['05 / State', 'PostgreSQL', 'Requests, approvals and audit'],
  ['06 / Observe', 'OpenTelemetry', 'Local spans and counters'],
]

function RpcDiagram() {
  return <div className="rpc-diagram" aria-label="JSON-RPC request and response correlation">
    <article><span>REQUEST / JSON-RPC 2.0</span><strong>id: claim-intake-41</strong><small>method + object params</small></article>
    <ArrowRight size={20} />
    <article className="rpc-gate"><ShieldCheck size={19} /><strong>Validate envelope</strong><small>version · ID · params</small></article>
    <ArrowRight size={20} />
    <article><span>RESPONSE / SAME ID</span><strong>result OR error</strong><small>trace correlation preserved</small></article>
  </div>
}

export function KnowledgeBase() {
  const { topicId = 'about' } = useParams()
  const topic = topics.find((item) => item.id === topicId)
  if (!topic) return <section className="page"><h1>Topic not found</h1><Link to="/knowledge/about">About this Project</Link></section>
  return <section className="page knowledge-page">
    <header className="page-heading"><p className="eyebrow">KNOWLEDGE BASE / CHAPTER 05</p><h1>{topic.title}</h1><p>{topic.subtitle}</p></header>
    <nav className="knowledge-tabs" aria-label="Knowledge Base topics">{topics.map((item) => <Link className={item.id === topic.id ? 'selected' : ''} key={item.id} to={`/knowledge/${item.id}`}>{item.title}</Link>)}</nav>
    {topic.id === 'about' && <><div className="about-banner"><div><p className="eyebrow">CLAIMS INTAKE / CORRELATED MESSAGES</p><h2>Every message has a place.<br /><em>Every decision has a trail.</em></h2><p>Validate envelopes and preserve IDs across policy, evidence and claim context.</p></div><div className="claims-hero-art"><div className="message-envelope"><b>JSON-RPC 2.0</b><span>id: intake-41</span><i>params ✓</i></div><div className="message-envelope envelope-two"><b>MCP response</b><span>correlation ✓</span><i>result / error</i></div></div></div><div className="metric-strip"><div><strong>2.0</strong><span>JSON-RPC envelope</span></div><div><strong>3</strong><span>scoped read tools</span></div><div><strong>0</strong><span>external submissions</span></div></div></>}
    {topic.id === 'architecture' && <><div className="callout"><ShieldCheck size={20} /><p><strong>Message boundary:</strong> JSON-RPC IDs correlate a response to a request; API trace IDs correlate events. Neither grants claim access or approval.</p></div><RpcDiagram /></>}
    {topic.id === 'workflow' && <div className="workflow-infographic">{['Policy lookup', 'Evidence checklist', 'Claim status'].map((step, index) => <div className="workflow-step" key={step}><span>0{index + 1}</span><strong>{step}</strong><small>Read-only MCP request</small></div>)}<div className="workflow-output"><Activity size={18} /><strong>Correlated triage summary</strong><span>No coverage decision / no submission</span></div></div>}
    {topic.id === 'code' && <div className="code-flow"><span>React</span><b>→</b><span>api.py</span><b>→</b><span>claims_agent.py</span><b>→</b><span>mcp_adapter.py</span><b>→</b><span>claims_mcp.py</span><b>→</b><span>store.py</span></div>}
    {topic.id === 'tools' && <><ol className="architecture-map">{stack.map(([step, title, note]) => <li key={step}><span className="architecture-icon"><Network size={18} /></span><small>{step}</small><strong>{title}</strong><span>{note}</span></li>)}</ol><p className="tool-version"><Database size={16} /> Python pins in <code>backend/requirements.lock</code>; UI pins in <code>frontend/package-lock.json</code>.</p></>}
    {topic.id === 'glossary' && <div className="glossary-banner"><BookOpen size={23} /><div><strong>Message IDs are not trace IDs</strong><p>JSON-RPC IDs correlate request/reply envelopes. Correlation IDs group service logs, events and audit records. Keep both.</p></div></div>}
    {topic.id === 'api' && <div className="callout"><Braces size={20} /><p>FastAPI generates the shared contract used by this explorer and Swagger. The JSON-RPC validation route checks envelope shape only; it does not dispatch an MCP method.</p><Link className="inline-link" to="/api">Open API Explorer</Link><a className="inline-link" href="/docs" target="_blank" rel="noreferrer">Open Swagger UI</a></div>}
    <div className="fact-grid">{topic.facts.map((fact, index) => <article className="fact-item" key={fact.question}><span className="fact-index">{String(index + 1).padStart(2, '0')}</span><div><h2>{fact.question}</h2><p><strong>{fact.answer}</strong></p><p className="muted">{fact.explanation}</p></div></article>)}</div>
    {topic.id === 'code' && <article className="source-boundary"><h2>Implementation ownership</h2><p><code>claims_agent.py</code> owns fixed read orchestration; <code>claims_mcp.py</code> owns capabilities; <code>jsonrpc.py</code> validates envelopes; <code>store.py</code> owns local drafts and audit.</p><Link to="/jsonrpc">Open JSON-RPC lab <ArrowRight size={15} /></Link><Link to="/history"><LinkIcon size={15} />Open claim history</Link></article>}
    <Link className="quiz-cta" to="/quiz">Check My Understanding <span>7 questions for this topic →</span></Link>
  </section>
}

export function CheckMyUnderstanding() {
  const [topicId, setTopicId] = useState(topics[0].id)
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [graded, setGraded] = useState(false)
  const topic = topics.find((item) => item.id === topicId) ?? topics[0]
  const quiz = questions(topic)
  const score = quiz.filter((item) => answers[item.id] === item.answer).length
  return <section className="page quiz-page"><header className="page-heading"><p className="eyebrow">7 TOPICS / 49 QUESTIONS</p><h1>Check My Understanding</h1><p>Seven authored questions per topic. Review the answer explanations before resetting.</p></header>
    <div className="topic-picker" role="group" aria-label="Quiz topic">{topics.map((item) => <button type="button" className={topicId === item.id ? 'selected' : ''} aria-pressed={topicId === item.id} key={item.id} onClick={() => { setTopicId(item.id); setAnswers({}); setGraded(false) }}>{item.title}<small>7 questions</small></button>)}</div>
    <form onSubmit={(event) => { event.preventDefault(); setGraded(true) }}>{graded && <div className="score-banner" role="status">Score: {score} / {quiz.length}. Review each explanation.</div>}{quiz.map((item, index) => <fieldset className="quiz-question" key={item.id}><legend><span>Q{index + 1}</span>{item.prompt}</legend>{item.options.map((option, optionIndex) => <label className={`quiz-option ${graded && optionIndex === item.answer ? 'correct' : ''}`} key={`${item.id}-${optionIndex}`}><input type="radio" name={item.id} required disabled={graded} checked={answers[item.id] === optionIndex} onChange={() => setAnswers((current) => ({ ...current, [item.id]: optionIndex }))} />{option}</label>)}{graded && <p className="quiz-explanation">{item.explanation}</p>}</fieldset>)}{!graded ? <button className="primary-button" disabled={Object.keys(answers).length !== quiz.length}>Check answers</button> : <button type="button" className="quiet-button" onClick={() => { setAnswers({}); setGraded(false) }}>Reset questions</button>}</form>
  </section>
}
