import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react"
import { api } from "./api.js"

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(undefined) // undefined while loading, null when signed out

  useEffect(() => {
    // Also sets the CSRF cookie the app needs for every write.
    api("/auth/session/")
      .then((data) => setUser(data.user))
      .catch(() => setUser(null))
  }, [])

  const login = useCallback(async (email, password) => {
    const data = await api("/auth/login/", { method: "POST", body: { email, password } })
    setUser(data.user)
    return data.user
  }, [])

  const logout = useCallback(async () => {
    await api("/auth/logout/", { method: "POST" })
    setUser(null)
  }, [])

  const value = useMemo(() => ({ user, setUser, login, logout, ready: user !== undefined }), [user, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
