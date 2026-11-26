import { useState, useEffect } from 'react'
import { Search, Download, FileText } from 'lucide-react'
import api from '../lib/api'
import { PageLoader } from '../components/ui/LoadingSpinner'
import { QRCodeSVG } from 'qrcode.react'
import { StatusBadge } from '../components/ui/Badge'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts'

export default function StudentAttendancePage() {
  const [query, setQuery] = useState('')
  const [student, setStudent] = useState(null)
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [suggestions, setSuggestions] = useState([])
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')

  useEffect(() => {
    if (query.length >= 2) {
      api.get('/students/minimal/', { params: { search: query } }).then(r => setSuggestions(r.data || []))
    } else {
      setSuggestions([])
    }
  }, [query])

  const loadStudentData = async (s) => {
    setStudent(s)
    setSuggestions([])
    setQuery(s.name)
    setLoading(true)
    try {
      const params = {}
      if (dateFrom) params.date_from = dateFrom
      if (dateTo) params.date_to = dateTo
      const res = await api.get(`/attendance/student/${s.id}/`, { params })
      setData(res.data)
    } finally {
      setLoading(false)
    }
  }

  const handleExport = async (fmt) => {
    if (!student) return
    const params = { student: student.id, format: fmt, date_from: dateFrom, date_to: dateTo }
    const res = await api.get('/reports/attendance/', { params, responseType: 'blob' })
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `attendance_${student.roll_number}.${fmt === 'excel' ? 'xlsx' : fmt}`
    a.click()
  }

  // Monthly calendar data
  const calendarData = data?.records ? Object.values(
    data.records.reduce((acc, r) => {
      const month = r.attendance_date.substring(0, 7)
      if (!acc[month]) acc[month] = { month, present: 0, absent: 0, late: 0, half: 0 }
      if (r.attendance_status === 'present') acc[month].present++
      else if (r.attendance_status === 'absent') acc[month].absent++
      if (r.is_late) acc[month].late++
      if (r.is_half_day) acc[month].half++
      return acc
    }, {})
  ) : []

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Individual Student Attendance</h1>
        <p className="text-gray-500 text-sm mt-1">Search and view complete attendance history</p>
      </div>

      {/* Search */}
      <div className="card">
        <div className="flex flex-wrap gap-4">
          <div className="relative flex-1 min-w-48">
            <label className="block text-sm font-medium text-gray-700 mb-1">Search Student</label>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 w-4 h-4" />
              <input className="input-field pl-9" placeholder="Name or Roll Number..." value={query} onChange={e => setQuery(e.target.value)} />
            </div>
            {suggestions.length > 0 && (
              <div className="absolute z-10 mt-1 w-full bg-white border border-gray-200 rounded-lg shadow-lg">
                {suggestions.map(s => (
                  <button key={s.id} onClick={() => loadStudentData(s)} className="w-full text-left px-4 py-2.5 hover:bg-blue-50 text-sm flex justify-between">
                    <span className="font-medium">{s.name}</span>
                    <span className="text-gray-500">{s.roll_number} · {s.section_name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">From</label>
            <input type="date" className="input-field" value={dateFrom} onChange={e => setDateFrom(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">To</label>
            <input type="date" className="input-field" value={dateTo} onChange={e => setDateTo(e.target.value)} />
          </div>
          {student && (
            <div className="flex gap-2 items-end">
              <button onClick={() => loadStudentData(student)} className="btn-primary">View</button>
              <button onClick={() => handleExport('csv')} className="btn-secondary"><Download className="w-4 h-4" /> CSV</button>
              <button onClick={() => handleExport('excel')} className="btn-secondary"><FileText className="w-4 h-4" /> Excel</button>
              <button onClick={() => handleExport('pdf')} className="btn-secondary"><FileText className="w-4 h-4" /> PDF</button>
            </div>
          )}
        </div>
      </div>

      {loading && <PageLoader />}

      {data && !loading && (
        <>
          {/* Student Profile */}
          <div className="grid lg:grid-cols-3 gap-6">
            <div className="card flex gap-4 items-start">
              <div className="bg-blue-100 p-4 rounded-xl">
                <span className="text-2xl font-bold text-blue-600">{data.student_name[0]}</span>
              </div>
              <div>
                <h2 className="font-bold text-gray-900 text-lg">{data.student_name}</h2>
                <p className="text-gray-500 text-sm">{data.roll_number} · {data.section}</p>
                <div className="mt-3 flex items-center gap-3">
                  <div className="p-1.5 bg-white border border-gray-200 rounded-lg shadow-sm">
                    <QRCodeSVG 
                      id={`student-qr-${data.student_id}`}
                      value={`${window.location.origin}/track/${data.qr_token || student?.qr_token}`} 
                      size={80} 
                      level="H" 
                    />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-gray-700">Scan to Track</p>
                    <p className="text-[11px] text-gray-500">Student personal link</p>
                    <a
                      href={`${window.location.origin}/track/${data.qr_token || student?.qr_token}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-blue-600 hover:underline font-medium inline-block mt-1"
                    >
                      Open Live Tracker ↗
                    </a>
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-2 grid grid-cols-3 gap-4">
              {[
                { label: 'Working Days', value: data.summary.total_working_days, color: 'text-gray-900' },
                { label: 'Present', value: data.summary.present, color: 'text-emerald-600' },
                { label: 'Absent', value: data.summary.absent, color: 'text-red-600' },
                { label: 'Late', value: data.summary.late_arrivals, color: 'text-yellow-600' },
                { label: 'Half Days', value: data.summary.half_days, color: 'text-orange-600' },
                { label: 'Percentage', value: `${data.summary.attendance_percentage}%`, color: data.summary.attendance_percentage >= 75 ? 'text-emerald-600' : 'text-red-600' },
              ].map(c => (
                <div key={c.label} className="card text-center">
                  <p className={`text-2xl font-bold ${c.color}`}>{c.value}</p>
                  <p className="text-xs text-gray-500 mt-1">{c.label}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Monthly Chart */}
          {calendarData.length > 0 && (
            <div className="card">
              <h3 className="font-semibold text-gray-900 mb-4">Monthly Summary</h3>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={calendarData}>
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

          {/* Records Table */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
            <div className="p-4 border-b border-gray-100">
              <h3 className="font-semibold text-gray-900">Attendance History</h3>
            </div>
            <table className="w-full">
              <thead>
                <tr>{['Date', 'IN Time', 'OUT Time', 'Duration', 'Status', 'Remarks'].map(h => <th key={h} className="table-th">{h}</th>)}</tr>
              </thead>
              <tbody>
                {data.records.map(r => (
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
        </>
      )}

      {!data && !loading && (
        <div className="card text-center py-16 text-gray-400">
          <Search className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p>Search for a student to view their attendance history</p>
        </div>
      )}
    </div>
  )
}

