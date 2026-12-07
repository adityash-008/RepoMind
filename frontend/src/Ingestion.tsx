import { useEffect, useState, type FormEvent } from 'react'

const api = '/api/v1/repositories'

type Job = { id: string; url: string; state: string; progress: number; error: string | null }
type Summary = {
  commit_sha: string; file_count: number; lines: number; skipped_count: number
  languages: Record<string, number>; frameworks: string[]; duration_seconds: number
  static_analysis?: { parsed_files: number; syntax_error_files: string[]; truncated: boolean; counts: Record<string, number> }
}

async function read<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}))
    throw new Error(typeof problem.detail === 'string' ? problem.detail :
      'Enter a public repository URL in the form https://github.com/owner/repository.')
  }
  return response.json()
}

export function Ingestion() {
  const [url, setUrl] = useState('')
  const [id, setId] = useState(new URLSearchParams(location.search).get('analysis'))
  const [job, setJob] = useState<Job | null>(null)
  const [summary, setSummary] = useState<Summary | null>(null)
  const [message, setMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!id) return
    const controller = new AbortController()
    const endpoint = api + '/' + encodeURIComponent(id)
    let stream: EventSource | undefined
    const refresh = async () => {
      const detail = await read<Job & { summary: Summary | null }>(
        await fetch(endpoint, { signal: controller.signal }))
      if (controller.signal.aborted) return
      setJob(detail)
      setSummary(detail.summary)
      setMessage('')
      return detail
    }
    const fail = (error: Error) => { if (!controller.signal.aborted) setMessage(error.message) }
    refresh().then(detail => {
      if (!detail || ['completed', 'failed'].includes(detail.state)) return
      stream = new EventSource(endpoint + '/events')
      stream.onmessage = event => {
        const update: Job = JSON.parse(event.data)
        setMessage('')
        setJob(update)
        if (['completed', 'failed'].includes(update.state)) {
          stream?.close()
          refresh().catch(fail)
        }
      }
      stream.onerror = () => setMessage('Reconnecting to analysis progress…')
    }).catch(fail)
    return () => { controller.abort(); stream?.close() }
  }, [id])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSubmitting(true)
    setMessage('')
    try {
      const next = await read<Job>(await fetch(api + '/analyze', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: url.trim() }),
      }))
      setJob(next)
      setSummary(null)
      setId(next.id)
      const address = new URL(location.href)
      address.searchParams.set('analysis', next.id)
      history.replaceState(null, '', address)
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'Submission failed.')
    } finally {
      setSubmitting(false)
    }
  }

  return <section className="ingestion"><h2>Analyze a repository</h2>
    <form onSubmit={submit}><label htmlFor="repo-url">Public GitHub URL</label>
      <div><input id="repo-url" type="url" required maxLength={256} value={url}
        placeholder="https://github.com/owner/repository"
        onChange={event => setUrl(event.target.value)} />
      <button disabled={submitting}>{submitting ? 'Submitting…' : 'Analyze'}</button></div>
    </form>
    {message && <p role="status">{message}</p>}
    {job && <div className="analysis-result">
      <h3>{job.url}</h3><p role="status">{job.state} · {job.progress}%</p>
      <progress max={100} value={job.progress} aria-label="Analysis progress" />
      {job.error && <p role="alert">{job.error}</p>}
      {summary && <dl>
        <dt>Commit</dt><dd><code>{summary.commit_sha}</code></dd>
        <dt>Inventory</dt><dd>{summary.file_count} files · {summary.lines} lines · {summary.skipped_count} excluded</dd>
        <dt>Languages by file count</dt><dd>{Object.entries(summary.languages).map(([name, n]) => name + ' (' + n + ')').join(', ') || 'None detected'}</dd>
        <dt>Frameworks</dt><dd>{summary.frameworks.join(', ') || 'None detected'}</dd>
        <dt>Processing time</dt><dd>{summary.duration_seconds} seconds</dd>
        {summary.static_analysis && <>
          <dt>Static analysis</dt><dd>{summary.static_analysis.parsed_files} files parsed
            {summary.static_analysis.syntax_error_files.length > 0 && ' · ' + summary.static_analysis.syntax_error_files.length + ' files with syntax errors'}
            {summary.static_analysis.truncated && ' · finding limit reached'}
          </dd>
          <dt>Source evidence</dt><dd>
            {Object.entries(summary.static_analysis.counts).map(([kind, count]) =>
              <a className="mr-3" key={kind} href={api + '/' + job.id + '/findings?kind=' + kind}>{kind} ({count})</a>)}
            {Object.keys(summary.static_analysis.counts).length === 0 && 'No findings'}
          </dd>
        </>}
      </dl>}
    </div>}
  </section>
}
