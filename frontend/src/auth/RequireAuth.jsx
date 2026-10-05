import { Navigate, Outlet, useLocation } from 'react-router'
import { useAuth } from './authContext.js'

// Layout route that guards everything nested inside it. Signed-out visitors go
// to /login, carrying the page they wanted so login can send them back there.
export default function RequireAuth() {
  const { user } = useAuth()
  const location = useLocation()

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />
  }

  return <Outlet />
}
