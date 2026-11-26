import { useState, useEffect, useRef } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { useNavigate, Link } from 'react-router-dom'
import api from '../lib/api'
import { Fingerprint, Eye, EyeOff, RefreshCw } from 'lucide-react'
import toast from 'react-hot-toast'

export default function LoginPage() {
  const { login, studentLogin, qrLogin, user } = useAuth()
  const navigate = useNavigate()
  const [tab, setTab] = useState('admin')
  const [loading, setLoading] = useState(false)

  // Admin form
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPass, setShowPass] = useState(false)

  // Student form
  const [rollNumber, setRollNumber] = useState('')
  const [studentName, setStudentName] = useState('')
  const [verifyCode, setVerifyCode] = useState('')
  const [genCode, setGenCode] = useState('')
  const [sessionToken, setSessionToken] = useState('')
  const [codeExpiry, setCodeExpiry] = useState(null)
  const timerRef = useRef(null)

  useEffect(() => {
    if (user) navigate(user.role === 'student' ? '/student' : '/dashboard')
  }, [user])

  useEffect(() => {
    if (tab === 'student') generateCode()
    return () => clearInterval(timerRef.current)
  }, [tab])

  const generateCode = async () => {
    try {
      const res = await api.post('/auth/student/generate-code/')
      setGenCode(res.data.code || '????')
      setSessionToken(res.data.session_token)
      setCodeExpiry(res.data.expires_in_seconds || 300)
      clearInterval(timerRef.current)
      timerRef.current = setInterval(() => {
        setCodeExpiry(e => {
          if (e <= 1) { clearInterval(timerRef.current); generateCode(); return 0 }
          return e - 1
        })
      }, 1000)
    } catch {
      toast.error('Could not load verification code')
    }
  }

  const handleAdminLogin = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const user = await login(username, password)
      toast.success(`Welcome back, ${user.full_name || user.username}!`)
      navigate('/dashboard')
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Login failed. Check credentials.')
    } finally {
      setLoading(false)
    }
  }

  const handleStudentLogin = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      await studentLogin(sessionToken, verifyCode, rollNumber, studentName)
      toast.success('Welcome!')
      navigate('/student')
    } catch (err) {
      toast.error(err.response?.data?.error || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen relative overflow-hidden">
      {/* Hero background */}
      <div
        className="absolute inset-0 bg-gradient-to-br from-blue-900 via-blue-800 to-indigo-900"
        style={{ backgroundImage: "url('/college-bg.jpg')", backgroundSize: 'cover', backgroundPosition: 'center' }}
      >
        <div className="absolute inset-0 bg-blue-900/75" />
      </div>

      {/* Nav */}
      <nav className="relative z-10 flex items-center justify-between px-8 py-5">
        <div className="flex items-center gap-3">
          <div className="bg-white/20 backdrop-blur p-2 rounded-xl">
            <Fingerprint className="w-7 h-7 text-white" />
          </div>
          <div>
            <p className="font-bold text-white text-lg leading-tight">SOA Smart Attendance</p>
            <p className="text-blue-200 text-xs">Siksha 'O' Anusandhan University</p>
          </div>
        </div>
      </nav>

      {/* Content */}
      <div className="relative z-10 flex min-h-[calc(100vh-80px)] items-center">
        <div className="container mx-auto px-8 grid lg:grid-cols-2 gap-12 items-center">
          {/* Hero text */}
          <div className="text-white">
            <p className="text-blue-300 font-semibold text-sm uppercase tracking-widest mb-4">Welcome to</p>
            <h1 className="text-4xl lg:text-5xl font-extrabold leading-tight mb-6">
              SOA Smart<br />
              <span className="text-blue-300">Attendance</span>
            </h1>
            <p className="text-blue-100 text-lg leading-relaxed mb-8 max-w-lg">
              A smarter way to manage student attendance at Siksha 'O' Anusandhan.
              Experience automated fingerprint-based attendance, real-time monitoring,
              and transparent student records.
            </p>
            <div className="flex flex-wrap gap-4">
              <div className="flex items-center gap-2 bg-white/10 backdrop-blur px-4 py-2 rounded-lg">
                <div className="w-2 h-2 bg-green-400 rounded-full animate-pulse" />
                <span className="text-white text-sm">Real-time Monitoring</span>
              </div>
              <div className="flex items-center gap-2 bg-white/10 backdrop-blur px-4 py-2 rounded-lg">
                <Fingerprint className="w-4 h-4 text-blue-300" />
                <span className="text-white text-sm">Fingerprint Secured</span>
              </div>
            </div>
          </div>

          {/* Login Card */}
          <div className="bg-white rounded-2xl shadow-2xl p-8 max-w-md w-full mx-auto">
            <div className="flex border-b border-gray-200 mb-6">
              <button
                onClick={() => setTab('admin')}
                className={`flex-1 pb-3 text-sm font-semibold transition-colors ${tab === 'admin' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500'}`}
              >
                Admin / Teacher
              </button>
              <button
                onClick={() => setTab('student')}
                className={`flex-1 pb-3 text-sm font-semibold transition-colors ${tab === 'student' ? 'text-blue-600 border-b-2 border-blue-600' : 'text-gray-500'}`}
              >
                Student
              </button>
            </div>

            {tab === 'admin' ? (
              <form onSubmit={handleAdminLogin} className="space-y-5">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Username or Email</label>
                  <input className="input-field" value={username} onChange={e => setUsername(e.target.value)} placeholder="Enter username" required />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Password</label>
                  <div className="relative">
                    <input type={showPass ? 'text' : 'password'} className="input-field pr-10" value={password} onChange={e => setPassword(e.target.value)} placeholder="Enter password" required />
                    <button type="button" onClick={() => setShowPass(!showPass)} className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400">
                      {showPass ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>
                <button type="submit" disabled={loading} className="btn-primary w-full justify-center py-2.5">
                  {loading ? 'Signing in...' : 'Sign In'}
                </button>
              </form>
            ) : (
              <form onSubmit={handleStudentLogin} className="space-y-5">
                {/* Verification Code Display */}
                <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 text-center">
                  <p className="text-xs text-blue-600 font-medium mb-2">YOUR VERIFICATION CODE</p>
                  <div className="flex justify-center gap-2">
                    {(genCode || '????').split('').map((digit, i) => (
                      <div key={i} className="w-12 h-14 bg-blue-600 rounded-lg flex items-center justify-center text-white text-2xl font-bold select-none">{digit}</div>
                    ))}
                  </div>
                  <p className="text-xs text-blue-500 mt-2">
                    {codeExpiry ? `Expires in ${codeExpiry}s` : 'Loading...'}
                  </p>
                  <button type="button" onClick={generateCode} className="mt-2 text-xs text-blue-600 hover:underline flex items-center gap-1 mx-auto">
                    <RefreshCw className="w-3 h-3" /> Refresh Code
                  </button>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Student Name</label>
                  <input className="input-field" value={studentName} onChange={e => setStudentName(e.target.value)} placeholder="Your full name" required />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Roll Number</label>
                  <input className="input-field" value={rollNumber} onChange={e => setRollNumber(e.target.value)} placeholder="e.g. 101" required />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Enter Verification Code</label>
                  <input className="input-field text-center text-lg tracking-widest font-bold" value={verifyCode} onChange={e => setVerifyCode(e.target.value)} maxLength={4} placeholder="● ● ● ●" required />
                </div>
                <button type="submit" disabled={loading} className="btn-primary w-full justify-center py-2.5">
                  {loading ? 'Verifying...' : 'Access My Attendance'}
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

