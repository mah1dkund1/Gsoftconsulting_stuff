import { beforeEach, describe, expect, it, vi } from 'vitest'

// minimal stand-in for the browser's sessionStorage
function installSessionStorage() {
  const store = new Map()
  globalThis.sessionStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => store.set(k, String(v)),
    removeItem: (k) => store.delete(k),
  }
}

const json = (status, body) =>
  new Response(body === null ? null : JSON.stringify(body), { status })

let api
let fetchMock

beforeEach(async () => {
  installSessionStorage()
  fetchMock = vi.fn()
  globalThis.fetch = fetchMock
  vi.resetModules() // fresh module state (tokens) for every test
  api = await import('../api.js')
})

describe('api client', () => {
  it('sends the access token after login', async () => {
    fetchMock
      .mockResolvedValueOnce(json(200, { access_token: 'A1', refresh_token: 'R1' }))
      .mockResolvedValueOnce(json(200, { id: 1, email: 'a@b.com', role: 'member' }))
    await api.login('a@b.com', 'password123')
    await api.me()
    expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe('Bearer A1')
  })

  it('refreshes once on 401 and retries with the new token', async () => {
    fetchMock
      .mockResolvedValueOnce(json(200, { access_token: 'A1', refresh_token: 'R1' })) // login
      .mockResolvedValueOnce(json(401, { detail: 'Invalid or missing credentials' })) // expired
      .mockResolvedValueOnce(json(200, { access_token: 'A2', refresh_token: 'R2' })) // refresh
      .mockResolvedValueOnce(json(200, { id: 1, email: 'a@b.com', role: 'member' })) // retry
    await api.login('a@b.com', 'password123')
    const user = await api.me()
    expect(user.email).toBe('a@b.com')
    expect(fetchMock.mock.calls[2][0]).toBe('/api/auth/refresh')
    expect(fetchMock.mock.calls[3][1].headers.Authorization).toBe('Bearer A2')
    expect(sessionStorage.getItem('helpdesk.refreshToken')).toBe('R2')
  })

  it('uses one refresh call for parallel 401s', async () => {
    fetchMock.mockResolvedValueOnce(json(200, { access_token: 'A1', refresh_token: 'R1' }))
    await api.login('a@b.com', 'password123')

    let refreshCalls = 0
    fetchMock.mockImplementation(async (url, init) => {
      if (url === '/api/auth/refresh') {
        refreshCalls += 1
        return json(200, { access_token: 'A2', refresh_token: 'R2' })
      }
      return init.headers.Authorization === 'Bearer A2' ? json(200, []) : json(401, { detail: 'x' })
    })
    await Promise.all([api.listTickets(), api.listTickets(20, 20), api.teamStats()])
    expect(refreshCalls).toBe(1)
  })

  it('logs out locally when the refresh token is rejected', async () => {
    const expired = vi.fn()
    api.setSessionExpiredHandler(expired)
    fetchMock
      .mockResolvedValueOnce(json(200, { access_token: 'A1', refresh_token: 'R1' }))
      .mockResolvedValueOnce(json(401, { detail: 'x' })) // request
      .mockResolvedValueOnce(json(401, { detail: 'x' })) // refresh rejected
    await api.login('a@b.com', 'password123')
    await expect(api.me()).rejects.toMatchObject({ status: 401 })
    expect(expired).toHaveBeenCalledOnce()
    expect(api.hasStoredSession()).toBe(false)
  })

  it('does not try to refresh when login itself returns 401', async () => {
    fetchMock.mockResolvedValueOnce(json(401, { detail: 'Invalid or missing credentials' }))
    await expect(api.login('a@b.com', 'wrong')).rejects.toThrow('Invalid or missing credentials')
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('turns 422 and 429 responses into readable messages', () => {
    expect(
      api.errorMessage(422, { detail: [{ loc: ['body', 'password'], msg: 'String should have at least 8 characters' }] }),
    ).toBe('password: String should have at least 8 characters')
    expect(api.errorMessage(429, null)).toMatch(/Too many attempts/)
    expect(api.errorMessage(500, null)).toBe('Request failed (500)')
  })

  it('returns null for 204 responses', async () => {
    fetchMock
      .mockResolvedValueOnce(json(200, { access_token: 'A1', refresh_token: 'R1' }))
      .mockResolvedValueOnce(json(204, null))
    await api.login('a@b.com', 'password123')
    expect(await api.resolveTicket(5)).toBeNull()
  })
})
