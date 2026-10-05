import { useCallback, useEffect, useMemo, useState } from 'react'
import { setAuthToken, setUnauthorizedHandler } from '../api.js'
import { AuthContext } from './authContext.js'

const STORAGE_KEY = 'moneysmart.session'

// The token's middle part is base64url JSON. Reading `exp` here only avoids
// showing an already-expired session; the backend still verifies the signature.
function isExpired(token) {
  try {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const { exp } = JSON.parse(atob(part))
    return typeof exp !== 'number' || exp * 1000 <= Date.now()
  } catch {
    return true
  }
}

// Storage can throw (private browsing, blocked site data); the session then
// lives in memory only and ends on reload.
function readSession() {
  try {
    const session = JSON.parse(localStorage.getItem(STORAGE_KEY))
    if (session?.token && session.user && !isExpired(session.token)) {
      return session
    }
  } catch {
    // fall through to signed out
  }
  return null
}

function writeSession(session) {
  try {
    if (session) localStorage.setItem(STORAGE_KEY, JSON.stringify(session))
    else localStorage.removeItem(STORAGE_KEY)
  } catch {
    // memory-only session, see readSession
  }
}

// Holds the signed-in user and their token. The token is handed to api.js
// synchronously, before any page renders, because child components fetch in
// their effects and React runs a child's effects before its parent's.
export default function AuthProvider({ children }) {
  const [session, setSession] = useState(() => {
    const stored = readSession()
    setAuthToken(stored?.token ?? null)
    return stored
  })

  // Called with the { access_token, user } body that login and register return.
  const signIn = useCallback(({ access_token, user }) => {
    const next = { token: access_token, user }
    setAuthToken(next.token)
    writeSession(next)
    setSession(next)
  }, [])

  const signOut = useCallback(() => {
    setAuthToken(null)
    writeSession(null)
    setSession(null)
  }, [])

  // A rejected token signs the user out; RequireAuth then sends them to /login.
  useEffect(() => {
    setUnauthorizedHandler(signOut)
    return () => setUnauthorizedHandler(null)
  }, [signOut])

  const value = useMemo(
    () => ({ user: session?.user ?? null, signIn, signOut }),
    [session, signIn, signOut],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
