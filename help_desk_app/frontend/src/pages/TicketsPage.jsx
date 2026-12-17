import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import * as api from '../api.js'
import { useAuth } from '../AuthContext.jsx'
import ErrorMessage from '../components/ErrorMessage.jsx'
import StatusBadge from '../components/StatusBadge.jsx'
import { formatDate } from '../format.js'

const PAGE_SIZE = 20

function NewTicketForm({ onCreated }) {
  const [customerId, setCustomerId] = useState('')
  const [issue, setIssue] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const ticket = await api.createTicket(Number(customerId), issue.trim())
      onCreated(ticket)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card" onSubmit={handleSubmit}>
      <h2>New ticket</h2>
      <div className="form-row">
        <label className="narrow">
          Customer ID
          <input
            type="number"
            min="1"
            max="2500"
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
            required
          />
          <span className="hint">1 to 2500</span>
        </label>
        <label className="grow">
          Issue
          <textarea
            rows="2"
            maxLength="2000"
            value={issue}
            onChange={(e) => setIssue(e.target.value)}
            required
          />
        </label>
      </div>
      <ErrorMessage error={error} />
      <button className="btn" type="submit" disabled={busy || !issue.trim()}>
        {busy ? 'Creating...' : 'Create ticket'}
      </button>
    </form>
  )
}

export default function TicketsPage() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [offset, setOffset] = useState(0)
  const [tickets, setTickets] = useState(null)
  const [error, setError] = useState(null)
  const isAdmin = user.role === 'admin'

  useEffect(() => {
    let cancelled = false
    setTickets(null)
    setError(null)
    api
      .listTickets(PAGE_SIZE, offset)
      .then((rows) => !cancelled && setTickets(rows))
      .catch((err) => !cancelled && setError(err))
    return () => {
      cancelled = true
    }
  }, [offset])

  return (
    <>
      <NewTicketForm onCreated={(ticket) => navigate(`/tickets/${ticket.id}`)} />

      <div className="card">
        <h2>{isAdmin ? 'All tickets' : 'My tickets'}</h2>
        <ErrorMessage error={error} />
        {!tickets && !error && <p className="muted">Loading...</p>}
        {tickets && tickets.length === 0 && (
          <p className="muted">{offset === 0 ? 'No tickets yet. Create one above.' : 'No more tickets.'}</p>
        )}
        {tickets && tickets.length > 0 && (
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Issue</th>
                <th>Status</th>
                {isAdmin && <th>Owner</th>}
                <th>Created</th>
              </tr>
            </thead>
            <tbody>
              {tickets.map((t) => (
                <tr key={t.id}>
                  <td>
                    <Link to={`/tickets/${t.id}`}>#{t.id}</Link>
                  </td>
                  <td className="issue">{t.issue}</td>
                  <td>
                    <StatusBadge status={t.status} />
                  </td>
                  {isAdmin && <td>{t.created_by ?? 'imported'}</td>}
                  <td className="nowrap">{formatDate(t.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <div className="pager">
          <button className="btn secondary" disabled={offset === 0} onClick={() => setOffset(offset - PAGE_SIZE)}>
            Previous
          </button>
          <span className="muted small">Page {offset / PAGE_SIZE + 1}</span>
          <button
            className="btn secondary"
            disabled={!tickets || tickets.length < PAGE_SIZE}
            onClick={() => setOffset(offset + PAGE_SIZE)}
          >
            Next
          </button>
        </div>
      </div>
    </>
  )
}
