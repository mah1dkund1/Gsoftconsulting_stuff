export async function extractTasks(notes) {
  let response
  try {
    response = await fetch('/extract', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ notes }),
    })
  } catch {
    throw new Error('Could not reach the server. Is it running?')
  }

  const body = await response.json().catch(() => null)
  if (response.ok && body) return body.tasks

  // our own errors have a text `detail`; FastAPI's validation errors have a list
  const detail = body?.detail
  if (typeof detail === 'string') throw new Error(detail)
  if (Array.isArray(detail) && detail.length > 0) throw new Error(detail[0].msg)
  throw new Error(`Request failed (${response.status})`)
}
