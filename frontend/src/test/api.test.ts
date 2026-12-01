import { describe, it, expect, vi, beforeEach } from 'vitest'

describe('api (smoke)', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('health returns parsed JSON', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ status: 'ok', version: '0.3.21' }),
    })
    vi.stubGlobal('fetch', fetchMock)
    const { api } = await import('../lib/api')
    const r = await api.health()
    expect(r.status).toBe('ok')
    expect(fetchMock).toHaveBeenCalledWith('/api/health', expect.any(Object))
  })
})
