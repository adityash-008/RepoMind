export async function checkHealth(signal: AbortSignal): Promise<void> {
  const response = await fetch('/api/v1/health', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('Health request failed')
  const data = await response.json()
  if (data?.service !== 'repomind-api' || data?.status !== 'ok') {
    throw new Error('Unexpected health response')
  }
}
