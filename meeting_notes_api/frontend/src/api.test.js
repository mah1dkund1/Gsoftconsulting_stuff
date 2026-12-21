import { afterEach, describe, expect, it, vi } from 'vitest'
import { extractTasks } from './api.js'

const answer = (status, body) => vi.stubGlobal('fetch', async () => new Response(JSON.stringify(body), { status }))

afterEach(() => vi.unstubAllGlobals())

describe('extractTasks', () => {
  it('returns the tasks', async () => {
    const tasks = [{ title: 'Write docs', assignee: 'Sara', due: null }]
    answer(200, { tasks })
    await expect(extractTasks('notes')).resolves.toEqual(tasks)
  })

  it("shows the API's error message", async () => {
    answer(504, { error: 'provider_timeout', detail: 'The language model took too long to answer.' })
    await expect(extractTasks('notes')).rejects.toThrow('took too long')
  })

  it('reads a validation error', async () => {
    answer(422, { detail: [{ msg: 'String should have at least 1 character' }] })
    await expect(extractTasks('')).rejects.toThrow('at least 1 character')
  })

  it('copes with a reply that is not JSON', async () => {
    vi.stubGlobal('fetch', async () => new Response('Internal Server Error', { status: 500 }))
    await expect(extractTasks('notes')).rejects.toThrow('Request failed (500)')
  })

  it('explains a network failure', async () => {
    vi.stubGlobal('fetch', async () => {
      throw new TypeError('failed to fetch')
    })
    await expect(extractTasks('notes')).rejects.toThrow('Could not reach the server')
  })
})
