import { useState, useEffect } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../lib/api'
import { Fingerprint, Calendar, Clock, TrendingUp, LogOut, User } from 'lucide-react'
import { StatusBadge } from '../components/ui/Badge'
import { PageLoader } from '../components/ui/LoadingSpinner'
import { QRCodeSVG } from 'qrcode.react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, PieChart, Pie, Cell, Legend
} from 'recharts'
import toast from 'react-hot-toast'

export default function StudentPortalPage() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [activeTab, setActiveTab] = useState('overview')

  useEffect(() => {
    if (!user || user.role !== 'student') {
      navigate('/login')
      return
    }
    api.get('/attendance/my/').then(res => setData(res.data)).catch(() => toast.error('Failed to load')).finally(() => setLoading(false))
  }, [user])

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  if (loading) return <PageLoader />
  if (!data) return null

  const monthlyData = Object.values(
    (data.records || []).reduce((acc, r) => {
      const month = r.attendance_date.substring(0, 7)
      if (!acc[month]) acc[month] = { month, present: 0, absent: 0, late: 0 }
      if (r.attendance_status === 'present' || r.attendance_status === 'half_day') acc[month].present++
      else acc[month].absent++
      if (r.is_late) acc[month].late++
      return acc
    }, {})
  )

  const pieData = [
    { name: 'Present', value: data.summary.present, color: '#10b981' },
    { name: 'Absent', value: data.summary.absent, color: '#ef4444' },
    { name: 'Late', value: data.summary.late, color: '#f59e0b' },
  ].filter(d => d.value > 0)

  const student = data.student

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-blue-600 p-2 rounded-xl">
              <Fingerprint className="w-5 h-5 text-white" />
            </div>
            <div>
              <p className="font-bold text-gray-900 text-sm">SOA Smart Attendance</p>
              <p className="text-xs text-gray-500">Student Portal</p>
            </div>
          </div>
          <button onClick={handleLogout} className="btn-secondary text-xs py-1.5">
            <LogOut className="w-3.5 h-3.5" /> Logout
          </button>
        </div>
      </header>

      <div className="max-w-5xl mx-auto px-6 py-8 space-y-6">
        {/* Welcome card */}
        <div className="bg-gradient-to-r from-blue-600 to-indigo-600 rounded-2xl p-6 text-white">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-blue-200 text-sm">Welcome back,</p>
              <h1 className="text-2xl font-bold mt-0.5">{student.name}</h1>
              <div className="flex flex-wrap gap-4 mt-3 text-blue-100 text-sm">
                <span>Roll: <strong className="text-white">{student.roll_number}</strong></span>
                <span>Section: <strong className="text-white">{student.section_name} · {student.class_year}</strong></span>
              </div>
            </div>
            <div className="bg-white rounded-xl p-3 text-center text-gray-800 shadow-md">
              <QRCodeSVG value={`${window.location.origin}/track/${student.qr_token}`} size={85} level="H" />
              <p className="text-[10px] text-gray-500 font-bold mt-1 uppercase">Track Link QR</p>
            </div>
          </div>
        </div>

        {/* Summary cards */}
        <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
          {[
            { label: 'Working Days', value: data.summary.total_working_days },
            { label: 'Present', value: data.summary.present, cls: 'text-emerald-600' },
            { label: 'Absent', value: data.summary.absent, cls: 'text-red-600' },
            { label: 'Late Arrivals', value: data.summary.late, cls: 'text-yellow-600' },
            { label: 'Half Days', value: data.summary.half_days, cls: 'text-orange-600' },
            { label: 'Attendance %', value: `${data.summary.percentage}%`, cls: data.summary.percentage >= 75 ? 'text-emerald-600' : 'text-red-600' },
          ].map(c => (
            <div key={c.label} className="card text-center py-4">
              <p className={`text-2xl font-bold ${c.cls || 'text-gray-900'}`}>{c.value}</p>
              <p className="text-xs text-gray-500 mt-1">{c.label}</p>
            </div>
          ))}
        </div>

        {/* Attendance % warning */}
        {data.summary.percentage < 75 && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-red-800 text-sm font-medium">
            ⚠️ Your attendance is below 75%. Please ensure regular attendance to meet academic requirements.
          </div>
        )}

        {/* Tabs */}
        <div className="flex gap-1 bg-gray-100 p-1 rounded-xl">
          {[{ k: 'overview', l: 'Overview' }, { k: 'history', l: 'Attendance History' }, { k: 'monthly', l: 'Monthly Stats' }].map(t => (
            <button key={t.k} onClick={() => setActiveTab(t.k)}
              className={`flex-1 py-2 rounded-lg text-sm font-medium transition-colors ${activeTab === t.k ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-600'}`}>
              {t.l}
            </button>
          ))}
        </div>

        {activeTab === 'overview' && (
          <div className="grid md:grid-cols-2 gap-6">
            <div className="card">
              <h3 className="font-semibold text-gray-900 mb-4">Attendance Distribution</h3>
              <ResponsiveContainer width="100%" height={200}>
                <PieChart><Pie data={pieData} cx="50%" cy="50%" outerRadius={75} dataKey="value" label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`} labelLine={false}>
                  {pieData.map((e, i) => <Cell key={i} fill={e.color} />)}
                </Pie><Legend /></PieChart>
              </ResponsiveContainer>
            </div>
            <div className="card">
              <h3 className="font-semibold text-gray-900 mb-4">Recent Attendance</h3>
              <div className="space-y-2">
                {(data.records || []).slice(0, 5).map(r => (
                  <div key={r.id} className="flex items-center justify-between py-2 border-b border-gray-100 last:border-0">
                    <div>
                      <p className="text-sm font-medium text-gray-900">{new Date(r.attendance_date).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })}</p>
                      <p className="text-xs text-gray-500">{r.in_time_display} → {r.out_time_display}</p>
                    </div>
                    <StatusBadge status={r.attendance_status} remarks={r.remarks} />
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {activeTab === 'history' && (
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
            <table className="w-full">
              <thead><tr>{['Date', 'IN Time', 'OUT Time', 'Duration', 'Status', 'Remarks'].map(h => <th key={h} className="table-th">{h}</th>)}</tr></thead>
              <tbody>
                {(data.records || []).map(r => (
                  <tr key={r.id} className="hover:bg-gray-50">
                    <td className="table-td font-medium">{new Date(r.attendance_date).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })}</td>
                    <td className="table-td text-emerald-600">{r.in_time_display}</td>
                    <td className={`table-td ${r.out_time ? 'text-blue-600' : 'text-orange-500'}`}>{r.out_time_display}</td>
                    <td className="table-td">{r.duration_display}</td>
                    <td className="table-td"><StatusBadge status={r.attendance_status} remarks={r.remarks} /></td>
                    <td className="table-td text-xs text-gray-500">{r.remarks || '--'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {activeTab === 'monthly' && (
          <div className="card">
            <h3 className="font-semibold text-gray-900 mb-4">Monthly Attendance</h3>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={monthlyData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="present" fill="#10b981" name="Present" />
                <Bar dataKey="absent" fill="#ef4444" name="Absent" />
                <Bar dataKey="late" fill="#f59e0b" name="Late" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  )
}
