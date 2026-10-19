import { createContext, useContext } from 'react'

export const AuthContext = createContext(null)

// { user, sessionExpired, signIn, signOut, updateUser } for whoever is
// signed in.
// user is null when signed out; sessionExpired says whether that happened
// because the login ran out rather than because they asked to leave.
export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside <AuthProvider>')
  return auth
}

// display_name is optional at sign-up, so fall back to the email.
export function nameOf(user) {
  return user.display_name || user.email
}
