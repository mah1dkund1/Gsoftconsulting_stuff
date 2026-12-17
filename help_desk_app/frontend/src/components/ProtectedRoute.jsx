import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from '../AuthContext.jsx'

// Wraps pages that need a logged-in user (and optionally a specific role).
export default function ProtectedRoute({ role }) {
  const { user, loading } = useAuth()
  if (loading) return <p className="container muted">Loading...</p>
  if (!user) return <Navigate to="/login" replace />
  if (role && user.role !== role) return <Navigate to="/" replace />
  return <Outlet />
}
