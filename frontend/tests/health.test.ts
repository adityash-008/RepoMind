import { afterEach, expect, it, vi } from 'vitest'
import { checkHealth } from '../src/health'

afterEach(() => vi.unstubAllGlobals())

it.each([
  [200, { service: 'repomind-api', status: 'ok' }, true],
  [503, { service: 'repomind-api', status: 'ok' }, false],
  [200, { status: 'ok' }, false],
])('checks the API contract (%i, %j)', async (status, body, healthy) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json(body, { status })))
  const result = checkHealth(new AbortController().signal)
  if (healthy) await expect(result).resolves.toBeUndefined()
  else await expect(result).rejects.toThrow()
})
