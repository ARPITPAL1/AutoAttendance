import { useState, useEffect, useCallback } from 'react'
import { RefreshCw, Filter } from 'lucide-react'
import api from '../lib/api'
import { StatusBadge } from '../components/ui/Badge'
import { useWebSocket } from '../hooks/useWebSocket'

const TABS = [
  { key: 'all', label: 'All' },
  { key: 'in', label: 'IN Records' },
  { key: 'out', label: 'OUT Records' },
  { key: 'late', label: 'Late Arrivals' },
  { key: 'half', label: 'Half Days' },
  { key: 'missing', label: 'Missing OUT' },
]

export default function LiveAttendancePage() {
  const [records, setRecords] = useState([])
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState('all')
  const [date, setDate] = useState(() => new Date().toLocaleDateString('en-CA'))
  const [section, setSection] = useState('')
  const [sections, setSections] = useState([])
  const [search, setSearch] = useState('')
  const [lastUpdate, setLastUpdate] = useState(new Date())

  const fetchAttendance = useCallback(async () => {
    setLoading(true)
    try {
      const params = { attendance_date: date, search }
      if (section) params.student__section = section
      if (tab === 'late') params.is_late = true
      if (tab === 'half') params.is_half_day = true
      if (tab === 'in') params.in_time__isnull = false
      if (tab === 'out') params.out_time__isnull = false

      let qs = await api.get('/attendance/', { params })
      let data = qs.data.results || qs.data

      if (tab === 'missing') data = data.filter(r => r.in_time && !r.out_time)
      setRecords(data)
      setLastUpdate(new Date())
    } finally {
      setLoading(false)
    }
  }, [date, tab, section, search])

  useEffect(() => {
    fetchAttendance()
    const timer = setInterval(fetchAttendance, 5000)
    return () => clearInterval(timer)
  }, [fetchAttendance])
  useEffect(() => { api.get('/students/sections/').then(r => setSections(r.data.results || r.data)) }, [])

  useWebSocket('/ws/attendance/', () => { fetchAttendance() })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            <span className="w-2 h-2 bg-green-500 rounded-full animate-pulse" />
            Live Attendance
          </h1>
          <p className="text-gray-500 text-sm mt-1">Last updated: {lastUpdate.toLocaleTimeString('en-IN')}</p>
        </div>
        <button onClick={fetchAttendance} disabled={loading} className="btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /> Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="card flex flex-wrap gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-500 mb-1">Date</label>
          <input type="date" className="input-field w-auto" value={date} onChange={e => setDate(e.target.value)} />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-500 mb-1">Section</label>
          <select className="input-field w-auto" value={section} onChange={e => setSection(e.target.value)}>
            <option value="">All Sections</option>
            {sections.map(s => <option key={s.id} value={s.id}>{s.section_name} - {s.class_year}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-500 mb-1">Search</label>
          <input className="input-field" placeholder="Name or Roll No..." value={search} onChange={e => setSearch(e.target.value)} />
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-gray-100 p-1 rounded-xl w-fit flex-wrap">
        {TABS.map(t => (
          <button key={t.key} onClick={() => setTab(t.key)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${tab === t.key ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr>
              {['Student', 'Roll No', 'Section', 'Date', 'IN Time', 'OUT Time', 'Duration', 'Status', 'Remarks'].map(h => (
                <th key={h} className="table-th">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={9} className="text-center py-12 text-gray-400">Loading...</td></tr>
            ) : records.length === 0 ? (
              <tr><td colSpan={9} className="text-center py-12 text-gray-400">No records found</td></tr>
            ) : records.map(r => (
              <tr key={r.id} className="hover:bg-gray-50">
                <td className="table-td font-medium">{r.student_name}</td>
                <td className="table-td">{r.student_roll}</td>
                <td className="table-td">{r.section_name}</td>
                <td className="table-td">{r.attendance_date}</td>
                <td className="table-td text-emerald-600 font-medium">{r.in_time_display}</td>
                <td className={`table-td font-medium ${r.out_time ? 'text-blue-600' : 'text-orange-500'}`}>{r.out_time_display}</td>
                <td className="table-td">{r.duration_display}</td>
                <td className="table-td"><StatusBadge status={r.attendance_status} remarks={r.remarks} /></td>
                <td className="table-td text-xs text-gray-500">{r.remarks || '--'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

