import { useCallback, useEffect, useMemo, useState } from 'react'
import { forgetSharedAlertKeys } from '../alerts.js'
import { setAuthToken, setSessionRenewedHandler, setUnauthorizedHandler } from '../api.js'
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

// Returns { session, expired }. `expired` separates "signed out, as expected"
// from "was signed in until the token ran out", so the login page can say
// which one happened instead of appearing for no visible reason.
// Storage can throw (private browsing, blocked site data); the session then
// lives in memory only and ends on reload.
function readSession() {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY))
    if (!stored?.token || !stored.user) return { session: null, expired: false }
    if (isExpired(stored.token)) {
      localStorage.removeItem(STORAGE_KEY)
      return { session: null, expired: true }
    }
    return { session: stored, expired: false }
  } catch {
    return { session: null, expired: false }
  }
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
  const [restored] = useState(readSession)
  const [session, setSession] = useState(() => {
    setAuthToken(restored.session?.token ?? null)
    return restored.session
  })

  // True when the session ended on its own rather than by the user asking.
  // The login page turns it into a sentence, then it is cleared by signing in.
  const [sessionExpired, setSessionExpired] = useState(restored.expired)

  // Called with the { access_token, user } body that login and register return.
  const signIn = useCallback(({ access_token, user }) => {
    // Alert dismissals used to be kept under one key for the whole browser.
    // Drop that leftover so it cannot be read by whoever signs in next.
    forgetSharedAlertKeys()
    const next = { token: access_token, user }
    setAuthToken(next.token)
    writeSession(next)
    setSession(next)
    setSessionExpired(false)
  }, [])

  // Replaces the stored user after they edit their own profile, so the
  // sidebar and the greeting update without signing in again. The token is
  // untouched: it carries only the user id, which cannot change.
  const updateUser = useCallback((user) => {
    setSession((current) => {
      if (!current) return current
      const next = { ...current, user }
      writeSession(next)
      return next
    })
  }, [])

  const clearSession = useCallback(() => {
    setAuthToken(null)
    writeSession(null)
    setSession(null)
  }, [])

  // The user asked to leave.
  const signOut = useCallback(() => {
    clearSession()
    setSessionExpired(false)
  }, [clearSession])

  // The backend refused the token: it expired, or the account is gone.
  const endExpiredSession = useCallback(() => {
    clearSession()
    setSessionExpired(true)
  }, [clearSession])

  // api.js swaps a token that is about to run out for a fresh one (MS-124)
  // and hands the new session here, where it is stored like a sign-in.
  useEffect(() => {
    setSessionRenewedHandler(signIn)
    return () => setSessionRenewedHandler(null)
  }, [signIn])

  // A rejected token ends the session; RequireAuth then sends them to /login.
  useEffect(() => {
    setUnauthorizedHandler(endExpiredSession)
    return () => setUnauthorizedHandler(null)
  }, [endExpiredSession])

  const value = useMemo(
    () => ({
      user: session?.user ?? null,
      sessionExpired,
      signIn,
      signOut,
      updateUser,
    }),
    [session, sessionExpired, signIn, signOut, updateUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
