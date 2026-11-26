import { createContext, useContext, useState, useEffect } from 'react'
import api from '../lib/api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = localStorage.getItem('access_token')
    const studentData = localStorage.getItem('student_data')
    if (token && studentData) {
      try {
        setUser({ ...JSON.parse(studentData), role: 'student' })
        setLoading(false)
        return
      } catch {
        localStorage.removeItem('student_data')
      }
    }
    if (token) {
      api.get('/auth/me/').then(res => setUser(res.data)).catch(() => {
        localStorage.clear()
        setUser(null)
      }).finally(() => setLoading(false))
    } else {
      setLoading(false)
    }
  }, [])

  const login = async (username, password) => {
    const { data } = await api.post('/auth/login/', { username, password })
    localStorage.setItem('access_token', data.access)
    localStorage.setItem('refresh_token', data.refresh)
    const me = await api.get('/auth/me/')
    setUser(me.data)
    return me.data
  }

  const studentLogin = async (sessionToken, code, rollNumber, studentName) => {
    const { data } = await api.post('/auth/student/verify-code/', {
      session_token: sessionToken, code, roll_number: rollNumber, student_name: studentName,
    })
    localStorage.setItem('access_token', data.access)
    localStorage.setItem('refresh_token', data.refresh)
    localStorage.setItem('student_data', JSON.stringify(data.student))
    setUser({ ...data.student, role: 'student' })
    return data.student
  }

  const qrLogin = async (qrToken) => {
    const { data } = await api.post('/auth/student/qr-login/', { qr_token: qrToken })
    localStorage.setItem('access_token', data.access)
    localStorage.setItem('refresh_token', data.refresh)
    localStorage.setItem('student_data', JSON.stringify(data.student))
    setUser({ ...data.student, role: 'student' })
    return data.student
  }

  const logout = async () => {
    try {
      await api.post('/auth/logout/', { refresh: localStorage.getItem('refresh_token') })
    } catch {}
    localStorage.clear()
    setUser(null)
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, studentLogin, qrLogin }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)

