import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { checkHealth } from './health'
import { Ingestion } from './Ingestion'
import './style.css'

function Workspace() {
  const [attempt, refresh] = useState(0)
  const [status, setStatus] = useState<'Checking' | 'Online' | 'Unavailable'>('Checking')
  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 5000)
    let active = true
    checkHealth(controller.signal)
      .then(() => { if (active) setStatus('Online') })
      .catch(() => { if (active) setStatus('Unavailable') })
      .finally(() => window.clearTimeout(timer))
    return () => { active = false; window.clearTimeout(timer); controller.abort() }
  }, [attempt])

  return <main className="mx-auto max-w-4xl px-6">
    <header><strong>RepoMind</strong><a href="/api/docs">API reference ↗</a></header>
    <section><h1>Workspace overview</h1><p>Check your connection to the repository intelligence API.</p>
    <article><div><h2>RepoMind API</h2><code>GET /api/v1/health</code></div>
    <span role="status" data-state={status}>{status}</span>
    <button disabled={status === 'Checking'} onClick={() => {
      setStatus('Checking')
      refresh(value => value + 1)
    }}>Check again</button></article></section>
    <Ingestion />
  </main>
}
createRoot(document.getElementById('root')!).render(<Workspace />)
