import { createContext, useContext } from 'react'

export const AuthContext = createContext(null)

// { user, signIn, signOut } for whoever is signed in; user is null when signed out.
export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth must be used inside <AuthProvider>')
  return auth
}

// display_name is optional at sign-up, so fall back to the email.
export function nameOf(user) {
  return user.display_name || user.email
}
