import { useEffect, useState } from 'react'

export default function App() {
  const [status, setStatus] = useState('checking...')

  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((body) => setStatus(body.status))
      .catch(() => setStatus('API not reachable'))
  }, [])

  return (
    <main className="container">
      <h1>Help Desk</h1>
      <p>API status: {status}</p>
    </main>
  )
}
