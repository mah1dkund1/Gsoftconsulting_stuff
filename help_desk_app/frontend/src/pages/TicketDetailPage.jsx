import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import * as api from '../api.js'
import { useAuth } from '../AuthContext.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import { formatDate } from '../format.js'

export default function TicketDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const [ticket, setTicket] = useState(null)
  const [events, setEvents] = useState([])
  const [error, setError] = useState(null) // load error: the page cannot be shown
  const [actionError, setActionError] = useState(null)
  const [agentId, setAgentId] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    const [t, e] = await Promise.all([api.getTicket(id), api.getEvents(id)])
    setTicket(t)
    setEvents(e)
  }, [id])

  useEffect(() => {
    let cancelled = false
    setTicket(null)
    setError(null)
    load().catch((err) => !cancelled && setError(err))
    return () => {
      cancelled = true
    }
  }, [load])

  async function runAction(action) {
    setActionError(null)
    setBusy(true)
    try {
      await action()
      await load()
    } catch (err) {
      setActionError(err)
    } finally {
      setBusy(false)
    }
  }

  if (error) {
    return (
      <>
        <ErrorMessage error={error} />
        <Link to="/">Back to tickets</Link>
      </>
    )
  }
  if (!ticket) return <p className="muted">Loading...</p>

  const isAdmin = user.role === 'admin'

  return (
    <>
      <p>
        <Link to="/">&larr; All tickets</Link>
      </p>
      <div className="card">
        <div className="title-row">
          <h1>Ticket #{ticket.id}</h1>
          <StatusBadge status={ticket.status} />
        </div>
        <p className="issue-text">{ticket.issue}</p>
        <dl className="facts">
          <dt>Customer</dt>
          <dd>{ticket.customer_id}</dd>
          <dt>Agent</dt>
          <dd>{ticket.agent_id ?? 'Unassigned'}</dd>
          <dt>Created</dt>
          <dd>{formatDate(ticket.created_at)}</dd>
          <dt>Resolved</dt>
          <dd>{formatDate(ticket.resolved_at)}</dd>
        </dl>

        <ErrorMessage error={actionError} />
        <div className="actions">
          {ticket.status !== 'resolved' && (
            <button className="btn" disabled={busy} onClick={() => runAction(() => api.resolveTicket(ticket.id))}>
              Mark as resolved
            </button>
          )}
          {isAdmin && ticket.status === 'open' && (
            <form
              className="inline-form"
              onSubmit={(e) => {
                e.preventDefault()
                runAction(() => api.serveTicket(ticket.id, Number(agentId)))
              }}
            >
              <input
                type="number"
                min="1"
                max="25"
                placeholder="Agent ID (1-25)"
                value={agentId}
                onChange={(e) => setAgentId(e.target.value)}
                required
              />
              <button className="btn secondary" type="submit" disabled={busy}>
                Assign agent
              </button>
            </form>
          )}
        </div>
      </div>

      <div className="card">
        <h2>History</h2>
        {events.length === 0 ? (
          <p className="muted">No events recorded.</p>
        ) : (
          <ul className="timeline">
            {events.map((ev, i) => (
              <li key={i}>
                <strong>{ev.event_type}</strong> by {ev.agent}
                <span className="muted small"> &middot; {formatDate(ev.created_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </>
  )
}
