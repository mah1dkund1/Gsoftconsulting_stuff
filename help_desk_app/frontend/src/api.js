// All communication with the backend goes through this file.
// Access token: kept in memory only (lost on page reload, which is the safer choice).
// Refresh token: kept in sessionStorage so a reload can log back in, but it dies with the tab.

// dev: the Vite proxy strips /api. Production: the API serves this app, so paths are used as they are.
const BASE = import.meta.env.DEV ? '/api' : ''
const REFRESH_KEY = 'helpdesk.refreshToken'

let accessToken = null
let refreshInFlight = null // shared promise: several 401s at once cause only one refresh call
let onSessionExpired = () => {}

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function setSessionExpiredHandler(handler) {
  onSessionExpired = handler
}

export function hasStoredSession() {
  return Boolean(sessionStorage.getItem(REFRESH_KEY))
}

function storeTokens(pair) {
  accessToken = pair.access_token
  sessionStorage.setItem(REFRESH_KEY, pair.refresh_token)
}

function clearTokens() {
  accessToken = null
  sessionStorage.removeItem(REFRESH_KEY)
}

// Turns the API's error body into one readable sentence.
export function errorMessage(status, body) {
  if (status === 429) return 'Too many attempts. Please wait a minute and try again.'
  const detail = body && body.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail.length > 0) {
    // 422 validation errors: [{ loc: ['body', 'password'], msg: '...' }]
    const first = detail[0]
    const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : null
    return field ? `${field}: ${first.msg}` : first.msg
  }
  return `Request failed (${status})`
}

async function send(path, { method = 'GET', body, auth = true } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`
  return fetch(`${BASE}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
}

async function refreshTokens() {
  const refreshToken = sessionStorage.getItem(REFRESH_KEY)
  if (!refreshToken) return false
  try {
    const res = await send('/auth/refresh', {
      method: 'POST',
      body: { refresh_token: refreshToken },
      auth: false,
    })
    if (!res.ok) {
      clearTokens()
      return false
    }
    storeTokens(await res.json())
    return true
  } catch {
    // network failure: keep the tokens, the user can retry
    return false
  }
}

function refreshOnce() {
  if (!refreshInFlight) {
    refreshInFlight = refreshTokens().finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

async function parse(res) {
  if (res.status === 204) return null
  const text = await res.text()
  const body = text ? JSON.parse(text) : null
  if (!res.ok) throw new ApiError(res.status, errorMessage(res.status, body))
  return body
}

export async function request(path, options = {}) {
  const auth = options.auth !== false

  // after a page reload there is no access token yet, so get one before the first call
  if (auth && !accessToken && hasStoredSession()) {
    await refreshOnce()
  }

  let res = await send(path, options)

  if (res.status === 401 && auth) {
    const refreshed = hasStoredSession() ? await refreshOnce() : false
    if (refreshed) {
      res = await send(path, options)
    }
    if (res.status === 401) {
      clearTokens()
      onSessionExpired()
    }
  }
  return parse(res)
}

// ---- endpoints --------------------------------------------------------------------------

export async function signup(email, password) {
  return request('/auth/signup', { method: 'POST', body: { email, password }, auth: false })
}

export async function login(email, password) {
  const pair = await request('/auth/login', { method: 'POST', body: { email, password }, auth: false })
  storeTokens(pair)
}

export async function logout() {
  const refreshToken = sessionStorage.getItem(REFRESH_KEY)
  clearTokens()
  if (refreshToken) {
    try {
      await send('/auth/logout', { method: 'POST', body: { refresh_token: refreshToken }, auth: false })
    } catch {
      // already logged out locally; the server-side revoke is best effort
    }
  }
}

export const me = () => request('/users/me')

export const listTickets = (limit = 20, offset = 0) => request(`/tickets?limit=${limit}&offset=${offset}`)
export const getTicket = (id) => request(`/tickets/${id}`)
export const getEvents = (id) => request(`/tickets/${id}/events`)
export const createTicket = (customer_id, issue) =>
  request('/tickets', { method: 'POST', body: { customer_id, issue } })
export const resolveTicket = (id) => request(`/tickets/${id}/resolve`, { method: 'POST' })
export const serveTicket = (id, agent_id) =>
  request(`/tickets/${id}/serve`, { method: 'POST', body: { agent_id } })

export const teamStats = () => request('/admin/team-stats')
export const runIntake = () => request('/admin/intake/run', { method: 'POST' })
