import { useEffect, useState } from 'react'
import * as api from '../api.js'
import ErrorMessage from '../components/ErrorMessage.jsx'
import { formatHours } from '../format.js'

function TeamStats() {
  const [stats, setStats] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    api
      .teamStats()
      .then((rows) => !cancelled && setStats(rows))
      .catch((err) => !cancelled && setError(err))
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <div className="card">
      <h2>Team performance</h2>
      <ErrorMessage error={error} />
      {!stats && !error && <p className="muted">Loading...</p>}
      {stats && stats.length === 0 && <p className="muted">No resolved tickets yet.</p>}
      {stats && stats.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Team</th>
              <th>Resolved</th>
              <th>Average resolution time</th>
            </tr>
          </thead>
          <tbody>
            {stats.map((row) => (
              <tr key={row.team}>
                <td>{row.team}</td>
                <td>{row.resolved_count}</td>
                <td>{formatHours(row.avg_time)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}

function IntakePanel() {
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function handleRun() {
    setError(null)
    setResult(null)
    setBusy(true)
    try {
      setResult(await api.runIntake())
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <h2>Multi-channel intake</h2>
      <p className="muted">Fetches tickets from the email, chat and phone channels at the same time and saves them.</p>
      <button className="btn" onClick={handleRun} disabled={busy}>
        {busy ? 'Running...' : 'Run intake'}
      </button>
      <ErrorMessage error={error} />
      {result && (
        <div className="intake-result">
          <p className="success">Saved {result.saved_ticket_ids.length} tickets.</p>
          {result.channel_errors.length > 0 && (
            <p className="error">Channel errors: {result.channel_errors.join('; ')}</p>
          )}
        </div>
      )}
    </div>
  )
}

export default function AdminPage() {
  return (
    <>
      <h1>Admin</h1>
      <TeamStats />
      <IntakePanel />
    </>
  )
}
