import { useState } from 'react'
import { extractTasks } from './api.js'

const EXAMPLES = {
  'Two tasks': "ok so ahmar you take the login bug, needs to be done by friday. and sara can you do the docs whenever you're free",
  'Release planning':
    'We will release the new version on Monday. Before that, Bilal will test the payment page and Ayesha will email all customers.',
  'Nothing to do': 'we talked about lunch options and the weather, nothing to action',
}

export default function App() {
  const [notes, setNotes] = useState('')
  const [tasks, setTasks] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  function changeNotes(text) {
    setNotes(text)
    setTasks(null) // old results would not match the new text
    setError(null)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setBusy(true)
    setTasks(null)
    setError(null)
    try {
      setTasks(await extractTasks(notes))
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main>
      <h1>Meeting notes to tasks</h1>
      <p className="muted">Paste your notes and get the tasks, who has each one and when it is due.</p>

      <form className="card" onSubmit={handleSubmit}>
        <div className="examples">
          <span className="muted">Try an example:</span>
          {Object.entries(EXAMPLES).map(([name, text]) => (
            <button type="button" className="chip" key={name} disabled={busy} onClick={() => changeNotes(text)}>
              {name}
            </button>
          ))}
        </div>
        <label htmlFor="notes">Meeting notes</label>
        <textarea
          id="notes"
          rows={7}
          maxLength={20000}
          value={notes}
          disabled={busy}
          onChange={(e) => changeNotes(e.target.value)}
        />
        <button className="primary" type="submit" disabled={busy || !notes.trim()}>
          {busy ? 'Extracting...' : 'Extract tasks'}
        </button>
      </form>

      <div aria-live="polite">
        {busy && <p className="muted">Waiting for the model. A local model can take 15 seconds or more the first time.</p>}
        {error && <p className="error">{error}</p>}
        {tasks && tasks.length === 0 && <p className="card">No tasks found in these notes.</p>}
        {tasks && tasks.length > 0 && (
          <div className="card">
            <h2>
              {tasks.length} {tasks.length === 1 ? 'task' : 'tasks'}
            </h2>
            <table>
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Assignee</th>
                  <th>Due</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((task, i) => (
                  <tr key={i}>
                    <td>{task.title}</td>
                    <td>{task.assignee ?? <span className="muted">Not stated</span>}</td>
                    <td>{task.due ?? <span className="muted">Not stated</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <details>
              <summary>Raw JSON from the API</summary>
              <pre>{JSON.stringify({ tasks }, null, 2)}</pre>
            </details>
          </div>
        )}
      </div>
    </main>
  )
}
