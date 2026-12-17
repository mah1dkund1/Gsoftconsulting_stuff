import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import * as api from './api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(api.hasStoredSession())

  // if the server says the session is over (refresh token rejected), drop the user
  useEffect(() => {
    api.setSessionExpiredHandler(() => setUser(null))
  }, [])

  // after a page reload, try to restore the session from the stored refresh token
  useEffect(() => {
    if (!api.hasStoredSession()) return
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (email, password) => {
    await api.login(email, password)
    setUser(await api.me())
  }, [])

  const signup = useCallback(
    async (email, password) => {
      await api.signup(email, password)
      await login(email, password)
    },
    [login],
  )

  const logout = useCallback(async () => {
    await api.logout()
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, loading, login, signup, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
