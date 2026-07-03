import { useEffect, useState, useCallback } from 'react'

const API = import.meta.env.VITE_API_BASE || ''

const SOURCE = {
  solar:     { c: '#f5c518', label: 'Solar' },
  grid:      { c: '#36d399', label: 'Grid' },
  battery:   { c: '#38bdf8', label: 'Battery buffer' },
  generator: { c: '#f87171', label: 'Generator' },
}
const naira = (n) => 'NGN ' + Math.round(n || 0).toLocaleString()
const hourLabel = (h) => String(h).padStart(2, '0') + ':00'

export default function App() {
  const [data, setData] = useState(null)
  const [err, setErr] = useState(null)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [asking, setAsking] = useState(false)

  const load = useCallback(async () => {
    try {
      const r = await fetch(`${API}/state`)
      setData(await r.json())
      setErr(null)
    } catch (e) {
      setErr('Cannot reach the API. Check VITE_API_BASE.')
    }
  }, [])

  useEffect(() => {
    load()
    const t = setInterval(load, 2500)
    return () => clearInterval(t)
  }, [load])

  const ask = async (q) => {
    const query = (q ?? question).trim()
    if (!query) return
    setAsking(true); setAnswer('')
    try {
      const r = await fetch(`${API}/advisor`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: query }),
      })
      const j = await r.json()
      setAnswer(j.answer || j.error || 'No response.')
    } catch (e) {
      setAnswer('Advisor unavailable — check the API and Bedrock access.')
    }
    setAsking(false)
  }

  const cmp = data?.comparison || {}
  const stations = data?.stations || []
  const hour = data?.hour ?? 0

  return (
    <div className="app">
      <div className="bg-grid" />
      <header className="topbar">
        <div className="brand">
          <span className="logo">RE<span className="flux">FLUX</span></span>
          <span className="tag">Know when the power drops — before it does.</span>
        </div>
        <div className="clock">
          <span className="live"><i /> LIVE</span>
          <span className="time">{hourLabel(hour)} WAT</span>
        </div>
      </header>

      {err && <div className="error">{err}</div>}

      <section className="hero">
        <div className="hero-main">
          <div className="hero-label">Saved today vs a naive grid-then-diesel operator</div>
          <div className="hero-figure">{naira(cmp.cost_saved)}</div>
          <div className="hero-sub">{cmp.savings_pct ?? 0}% lower energy cost across the network</div>
        </div>
        <div className="hero-stats">
          <Stat label="REFLUX uptime" value={`${cmp.reflux_uptime ?? 0}%`} good />
          <Stat label="Baseline uptime" value={`${cmp.baseline_uptime ?? 0}%`} />
          <Stat label="REFLUX cost" value={naira(cmp.reflux_cost)} good />
          <Stat label="Baseline cost" value={naira(cmp.baseline_cost)} />
        </div>
      </section>

      <section className="stations">
        {stations.map((s) => <StationCard key={s.id} s={s} hour={hour} />)}
        {stations.length === 0 && !err && <div className="loading">Connecting to the network…</div>}
      </section>

      <section className="advisor">
        <div className="advisor-head">
          <h2>Ask REFLUX</h2>
          <span className="powered">Amazon Bedrock · Claude</span>
        </div>
        <div className="chips">
          {[
            'What should I focus on right now, and why?',
            'Where am I at risk tonight?',
            'Why avoid the generator?',
          ].map((q) => (
            <button key={q} className="chip" onClick={() => { setQuestion(q); ask(q) }}>{q}</button>
          ))}
        </div>
        <div className="ask-row">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && ask()}
            placeholder="Ask about the network…"
          />
          <button className="ask-btn" onClick={() => ask()} disabled={asking}>
            {asking ? 'Thinking…' : 'Ask'}
          </button>
        </div>
        {answer && <div className="answer">{answer}</div>}
      </section>

      <footer className="foot">REFLUX · AI energy intelligence for EV operators · Built on AWS</footer>
    </div>
  )
}

function Stat({ label, value, good }) {
  return (
    <div className={'stat' + (good ? ' good' : '')}>
      <div className="stat-val">{value}</div>
      <div className="stat-lbl">{label}</div>
    </div>
  )
}

function StationCard({ s, hour }) {
  const c = s.current || {}
  const src = SOURCE[c.source] || { c: '#888', label: c.source }
  const down = c.grid_status === 'down'
  const onBackup = c.source === 'battery' || c.source === 'generator'
  return (
    <div className={'card' + (onBackup ? ' alert' : '')} style={{ '--src': src.c }}>
      <div className="card-top">
        <div className="card-name">{s.name}</div>
        <div className={'grid-badge ' + (down ? 'down' : 'up')}>
          {down ? 'GRID DOWN' : 'GRID UP'}
        </div>
      </div>

      <div className="source-chip" style={{ background: src.c }}>
        ON {src.label.toUpperCase()}
      </div>
      <div className="reason">{c.reason}</div>

      <div className="metrics">
        <Metric label="Demand" value={`${c.demand_kw ?? 0} kW`} />
        <Metric label="Solar" value={`${c.solar_kw ?? 0} kW`} />
      </div>

      <div className="batt">
        <div className="batt-head">
          <span>Battery buffer</span><span>{c.battery_soc ?? 0}%</span>
        </div>
        <div className="batt-bar"><div className="batt-fill" style={{ width: `${c.battery_soc ?? 0}%` }} /></div>
      </div>

      <Strip plan={s.plan || []} hour={hour} />
    </div>
  )
}

function Metric({ label, value }) {
  return <div className="metric"><div className="m-val">{value}</div><div className="m-lbl">{label}</div></div>
}

function Strip({ plan, hour }) {
  const max = Math.max(1, ...plan.map((p) => p.demand_kw || 0))
  return (
    <div className="strip">
      <div className="strip-bars">
        {plan.map((p) => {
          const col = (SOURCE[p.source] || {}).c || '#555'
          const h = 10 + 90 * ((p.demand_kw || 0) / max)
          return (
            <div
              key={p.hour}
              className={'sbar' + (p.hour === hour ? ' now' : '')}
              style={{ height: `${h}%`, background: col }}
              title={`${hourLabel(p.hour)} · ${p.source} · ${p.demand_kw}kW`}
            />
          )
        })}
      </div>
      <div className="strip-axis"><span>00:00</span><span>24h energy-source plan</span><span>23:00</span></div>
    </div>
  )
}
