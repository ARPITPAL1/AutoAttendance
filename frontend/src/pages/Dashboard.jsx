import { useEffect, useState } from 'react'
import { Users, UserCheck, UserX, Clock, CalendarCheck, TrendingUp, AlertCircle } from 'lucide-react'
import { StatCard } from '../components/ui/StatCard'
import { StatusBadge } from '../components/ui/Badge'
import { PageLoader } from '../components/ui/LoadingSpinner'
import { useWebSocket } from '../hooks/useWebSocket'
import api from '../lib/api'
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  BarChart, Bar, PieChart, Pie, Cell, Legend
} from 'recharts'

const COLORS = { present: '#10b981', absent: '#ef4444', late: '#f59e0b', half_day: '#f97316' }

export default function Dashboard() {
  const [stats, setStats] = useState(null)
  const [sectionStats, setSectionStats] = useState([])
  const [liveAttendance, setLiveAttendance] = useState([])
  const [trend, setTrend] = useState([])
  const [loading, setLoading] = useState(true)

  const fetchAll = async () => {
    try {
      const [s, sec, att, t] = await Promise.all([
        api.get('/attendance/dashboard/'),
        api.get('/attendance/section-stats/'),
        api.get('/attendance/today/'),
        api.get('/attendance/trend/?days=14'),
      ])
      setStats(s.data)
      setSectionStats(sec.data)
      setLiveAttendance(att.data.results || att.data)
      setTrend(t.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchAll()
    const timer = setInterval(fetchAll, 5000)
    return () => clearInterval(timer)
  }, [])

  useWebSocket('/ws/attendance/', (data) => {
    if (data.type === 'attendance_update') {
      fetchAll()
    }
  })

  if (loading) return <PageLoader />

  const pieData = stats ? [
    { name: 'Present', value: stats.present_today, color: COLORS.present },
    { name: 'Absent', value: stats.absent_today, color: COLORS.absent },
  ] : []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 text-sm mt-1">Today's attendance overview — {new Date().toLocaleDateString('en-IN', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}</p>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard title="Total Students" value={stats?.total_students} icon={Users} color="blue" />
        <StatCard title="Present Today" value={stats?.present_today} icon={UserCheck} color="green" />
        <StatCard title="Absent Today" value={stats?.absent_today} icon={UserX} color="red" />
        <StatCard title="Late Arrivals" value={stats?.late_arrivals} icon={Clock} color="yellow" />
        <StatCard title="Half Days" value={stats?.half_day_students} icon={CalendarCheck} color="orange" />
        <StatCard title="Attendance %" value={`${stats?.attendance_percentage ?? 0}%`} icon={TrendingUp} color="purple" />
      </div>

      {/* Charts Row */}
      <div className="grid lg:grid-cols-3 gap-6">
        {/* Trend Chart */}
        <div className="lg:col-span-2 card">
          <h2 className="font-semibold text-gray-900 mb-4">Daily Attendance Trend (Last 14 Days)</h2>
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={trend}>
              <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => new Date(v).toLocaleDateString('en-IN', { day: '2-digit', month: 'short' })} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Area type="monotone" dataKey="present" stackId="1" stroke="#10b981" fill="#d1fae5" name="Present" />
              <Area type="monotone" dataKey="absent" stackId="1" stroke="#ef4444" fill="#fee2e2" name="Absent" />
            </AreaChart>
          </ResponsiveContainer>
        </div>

        {/* Pie Chart */}
        <div className="card">
          <h2 className="font-semibold text-gray-900 mb-4">Today's Distribution</h2>
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie data={pieData} cx="50%" cy="50%" innerRadius={50} outerRadius={75} dataKey="value" label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`} labelLine={false}>
                {pieData.map((entry, idx) => <Cell key={idx} fill={entry.color} />)}
              </Pie>
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Section Stats */}
      <div className="card">
        <h2 className="font-semibold text-gray-900 mb-4">Section-wise Attendance Overview</h2>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                {['Section', 'Class Year', 'Total', 'Present', 'Absent', 'Percentage'].map(h => <th key={h} className="table-th">{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {sectionStats.length === 0 ? (
                <tr><td colSpan={6} className="text-center py-8 text-gray-400">No section data</td></tr>
              ) : sectionStats.map((s) => (
                <tr key={s.section_id} className="hover:bg-gray-50">
                  <td className="table-td font-medium">{s.section_name}</td>
                  <td className="table-td">{s.class_year}</td>
                  <td className="table-td">{s.total_students}</td>
                  <td className="table-td text-emerald-600 font-medium">{s.present}</td>
                  <td className="table-td text-red-600">{s.absent}</td>
                  <td className="table-td">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 bg-gray-200 rounded-full h-2">
                        <div className="bg-emerald-500 h-2 rounded-full" style={{ width: `${s.percentage}%` }} />
                      </div>
                      <span className="text-xs font-medium text-gray-700 w-12 text-right">{s.percentage}%</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Live Attendance Feed */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-gray-900 flex items-center gap-2">
            <span className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
            Live Attendance Activity
          </h2>
          <span className="text-xs text-gray-500">{liveAttendance.length} records today</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                {['Student', 'Roll No', 'Section', 'IN Time', 'OUT Time', 'Status', 'Remarks'].map(h => <th key={h} className="table-th">{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {liveAttendance.length === 0 ? (
                <tr><td colSpan={7} className="text-center py-8 text-gray-400">No attendance recorded today</td></tr>
              ) : liveAttendance.slice(0, 10).map((a) => (
                <tr key={a.id} className="hover:bg-gray-50">
                  <td className="table-td font-medium">{a.student_name}</td>
                  <td className="table-td">{a.student_roll}</td>
                  <td className="table-td">{a.section_name}</td>
                  <td className="table-td text-emerald-600">{a.in_time_display}</td>
                  <td className="table-td text-blue-600">{a.out_time_display}</td>
                  <td className="table-td"><StatusBadge status={a.attendance_status} remarks={a.remarks} /></td>
                  <td className="table-td text-xs text-gray-500">{a.remarks || '--'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

