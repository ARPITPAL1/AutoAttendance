import { useState, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import axios from 'axios'
import { Fingerprint, CheckCircle, XCircle, Clock, Calendar, AlertTriangle, ArrowLeft, Download } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from 'recharts'
import { PageLoader } from '../components/ui/LoadingSpinner'
import { StatusBadge } from '../components/ui/Badge'
import toast from 'react-hot-toast'

export default function StudentDirectAttendancePage() {
  const { token } = useParams()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [data, setData] = useState(null)
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  const fetchAttendanceByToken = async () => {
    setLoading(true)
    setError(null)
    try {
      const params = { qr_token: token }
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo

      // Public QR lookup — never overwrite existing admin/staff localStorage session
      const res = await axios.get('/api/attendance/my/', { params })
      setData(res.data)
    } catch (err) {
      console.error(err)
      setError('Invalid, expired or revoked student QR token. Please contact the administrator.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (token) {
      fetchAttendanceByToken()
    }
  }, [token])

  const handleFilter = (e) => {
    e.preventDefault()
    fetchAttendanceByToken()
  }

  if (loading) return <PageLoader />

  if (error) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
        <div className="bg-white rounded-2xl shadow-xl max-w-md w-full p-8 text-center space-y-4 border border-gray-100">
          <div className="w-16 h-16 bg-red-100 text-red-600 rounded-full flex items-center justify-center mx-auto">
            <XCircle className="w-8 h-8" />
          </div>
          <h2 className="text-xl font-bold text-gray-900">Unable to Load Attendance</h2>
          <p className="text-sm text-gray-500 leading-relaxed">{error}</p>
          <div className="pt-2">
            <Link to="/login" className="btn-primary inline-flex items-center gap-2">
              <ArrowLeft className="w-4 h-4" /> Go to Login
            </Link>
          </div>
        </div>
      </div>
    )
  }

  if (!data) return null

  const student = data.student
  const summary = data.summary
  const records = data.records || []

  // Monthly breakdown for chart
  const monthlyData = Object.values(
    records.reduce((acc, r) => {
      const month = r.attendance_date.substring(0, 7)
      if (!acc[month]) acc[month] = { month, present: 0, absent: 0, late: 0 }
      if (r.attendance_status === 'present' || r.attendance_status === 'half_day') acc[month].present++
      else acc[month].absent++
      if (r.is_late) acc[month].late++
      return acc
    }, {})
  )

  const directUrl = window.location.href

  return (
    <div className="min-h-screen bg-gray-50 pb-12">
      {/* Top Navbar */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-20 shadow-sm">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="bg-blue-600 p-2 rounded-xl text-white shadow-md">
              <Fingerprint className="w-6 h-6" />
            </div>
            <div>
              <p className="font-bold text-gray-900 leading-tight">SOA Smart Attendance</p>
              <p className="text-xs text-gray-500">Student Personal Attendance Portal</p>
            </div>
          </div>
          <span className="bg-emerald-50 text-emerald-700 text-xs px-3 py-1 rounded-full font-semibold border border-emerald-200 flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" /> Live Student Access
          </span>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-8 space-y-6">
        {/* Student Profile Card */}
        <div className="bg-gradient-to-r from-blue-700 via-blue-600 to-indigo-700 rounded-3xl p-6 sm:p-8 text-white shadow-xl relative overflow-hidden">
          <div className="absolute right-0 top-0 -mr-16 -mt-16 w-64 h-64 bg-white/10 rounded-full blur-2xl pointer-events-none" />
          
          <div className="flex flex-col md:flex-row items-center md:items-start justify-between gap-6 relative z-10">
            <div className="space-y-3 text-center md:text-left">
              <div className="inline-block bg-white/20 backdrop-blur-md px-3 py-1 rounded-full text-xs font-semibold tracking-wide">
                STUDENT ID VERIFIED
              </div>
              <h1 className="text-3xl font-extrabold tracking-tight">{student.name}</h1>
              <div className="flex flex-wrap items-center justify-center md:justify-start gap-4 text-sm text-blue-100 font-medium">
                <span>Roll No: <strong className="text-white bg-white/10 px-2 py-0.5 rounded">{student.roll_number}</strong></span>
                <span>Section: <strong className="text-white">{student.section_name}</strong> ({student.class_year})</span>
                {student.fingerprint_id && (
                  <span>Fingerprint Slot: <strong className="text-emerald-300">#{student.fingerprint_id}</strong></span>
                )}
              </div>
            </div>

            {/* QR Code Container */}
            <div className="bg-white p-3.5 rounded-2xl shadow-lg text-center flex-shrink-0">
              <QRCodeSVG value={directUrl} size={110} level="H" />
              <p className="text-[10px] text-gray-500 font-bold mt-1.5 uppercase tracking-wider">Personal QR</p>
            </div>
          </div>
        </div>

        {/* Attendance Summary Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4">
          {[
            { label: 'Total Classes', value: summary.total_working_days, color: 'text-gray-900', bg: 'bg-white' },
            { label: 'Present', value: summary.present, color: 'text-emerald-600', bg: 'bg-emerald-50/50' },
            { label: 'Absent', value: summary.absent, color: 'text-red-600', bg: 'bg-red-50/50' },
            { label: 'Late Arrivals', value: summary.late, color: 'text-amber-600', bg: 'bg-amber-50/50' },
            { label: 'Half Days', value: summary.half_days, color: 'text-orange-600', bg: 'bg-orange-50/50' },
            { 
              label: 'Attendance %', 
              value: `${summary.percentage}%`, 
              color: summary.percentage >= 75 ? 'text-emerald-600' : 'text-red-600', 
              bg: summary.percentage >= 75 ? 'bg-emerald-50/80' : 'bg-red-50/80',
              highlight: true
            },
          ].map(item => (
            <div key={item.label} className={`card ${item.bg} text-center py-4 px-3 border border-gray-100 shadow-sm rounded-2xl`}>
              <p className={`text-2xl sm:text-3xl font-extrabold ${item.color}`}>{item.value}</p>
              <p className="text-xs text-gray-500 font-medium mt-1">{item.label}</p>
            </div>
          ))}
        </div>

        {/* Warning if <75% */}
        {summary.percentage < 75 && (
          <div className="bg-red-50 border-2 border-red-200 rounded-2xl p-4 text-red-800 text-sm flex items-start gap-3 shadow-sm">
            <AlertTriangle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Attendance Shortage Alert</p>
              <p className="text-xs text-red-700 mt-0.5">
                Your overall attendance is currently {summary.percentage}%, which is below the mandatory 75% criterion. Please attend upcoming lectures regularly.
              </p>
            </div>
          </div>
        )}

        {/* Monthly Trend Chart */}
        {monthlyData.length > 0 && (
          <div className="card bg-white p-6 rounded-2xl shadow-sm border border-gray-100">
            <h3 className="text-base font-bold text-gray-900 mb-4 flex items-center gap-2">
              <Calendar className="w-4 h-4 text-blue-600" /> Monthly Attendance Summary
            </h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthlyData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#f0f0f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: '#6b7280' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#6b7280' }} />
                  <Tooltip 
                    contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 12px rgba(0,0,0,0.1)' }}
                  />
                  <Bar dataKey="present" fill="#10b981" name="Present Days" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="absent" fill="#ef4444" name="Absent Days" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="late" fill="#f59e0b" name="Late Arrivals" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}

        {/* Date Filter & History */}
        <div className="card bg-white p-6 rounded-2xl shadow-sm border border-gray-100 space-y-4">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-2 border-b border-gray-100">
            <div>
              <h3 className="text-base font-bold text-gray-900">Attendance Log & History</h3>
              <p className="text-xs text-gray-500">Every check-in and check-out verified by the biometric device</p>
            </div>
            
            <form onSubmit={handleFilter} className="flex flex-wrap items-center gap-2 w-full sm:w-auto">
              <input
                type="date"
                value={dateFrom}
                onChange={e => setDateFrom(e.target.value)}
                className="input-field text-xs py-1.5 px-2.5 w-auto"
                title="From Date"
              />
              <span className="text-gray-400 text-xs">to</span>
              <input
                type="date"
                value={dateTo}
                onChange={e => setDateTo(e.target.value)}
                className="input-field text-xs py-1.5 px-2.5 w-auto"
                title="To Date"
              />
              <button type="submit" className="btn-primary text-xs py-1.5 px-3">Filter</button>
              {(dateFrom || dateTo) && (
                <button
                  type="button"
                  onClick={() => { setDateFrom(''); setDateTo(''); setTimeout(fetchAttendanceByToken, 50); }}
                  className="btn-secondary text-xs py-1.5 px-2.5"
                >
                  Clear
                </button>
              )}
            </form>
          </div>

          {records.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <Calendar className="w-10 h-10 mx-auto mb-2 opacity-30" />
              <p className="text-sm font-medium">No attendance records found for this period.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="border-b border-gray-100 text-xs font-semibold text-gray-500 uppercase tracking-wider">
                    <th className="py-3 px-3">Date</th>
                    <th className="py-3 px-3">Status</th>
                    <th className="py-3 px-3">Punch IN</th>
                    <th className="py-3 px-3">Punch OUT</th>
                    <th className="py-3 px-3">Duration</th>
                    <th className="py-3 px-3">Remarks</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100 text-sm">
                  {records.map(rec => (
                    <tr key={rec.id} className="hover:bg-gray-50/70 transition-colors">
                      <td className="py-3 px-3 font-medium text-gray-900">
                        {new Date(rec.attendance_date).toLocaleDateString('en-IN', {
                          weekday: 'short', day: '2-digit', month: 'short', year: 'numeric'
                        })}
                      </td>
                      <td className="py-3 px-3">
                        <StatusBadge status={rec.attendance_status} remarks={rec.remarks} />
                      </td>
                      <td className="py-3 px-3 text-emerald-600 font-mono text-xs font-semibold">
                        {rec.in_time_display || '—'}
                      </td>
                      <td className="py-3 px-3 text-blue-600 font-mono text-xs font-semibold">
                        {rec.out_time_display || '—'}
                      </td>
                      <td className="py-3 px-3 text-gray-600 text-xs">
                        {rec.duration_display || '—'}
                      </td>
                      <td className="py-3 px-3 text-gray-500 text-xs">
                        {rec.remarks || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>
    </div>
  )
}
