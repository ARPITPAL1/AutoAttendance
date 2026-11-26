import { useState, useEffect } from 'react'
import api from '../lib/api'
import { PageLoader } from '../components/ui/LoadingSpinner'
import { StatusBadge } from '../components/ui/Badge'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'

export default function SectionAttendancePage() {
  const [sections, setSections] = useState([])
  const [selected, setSelected] = useState('')
  const [date, setDate] = useState(new Date().toISOString().split('T')[0])
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get('/students/sections/').then(r => {
      const list = r.data.results || r.data
      setSections(list)
      if (list.length > 0) setSelected(String(list[0].id))
    })
  }, [])

  useEffect(() => {
    if (selected) loadData()
  }, [selected, date])

  const loadData = async () => {
    setLoading(true)
    try {
      const res = await api.get(`/attendance/section/${selected}/`, { params: { date } })
      setData(res.data)
    } finally {
      setLoading(false)
    }
  }

  const statColors = [
    { label: 'Total', key: 'total', color: 'text-gray-900' },
    { label: 'Present', key: 'present', color: 'text-emerald-600' },
    { label: 'Absent', key: 'absent', color: 'text-red-600' },
    { label: 'Late', key: 'late', color: 'text-yellow-600' },
    { label: 'Half Day', key: 'half_day', color: 'text-orange-600' },
    { label: 'Percentage', key: 'percentage', color: 'text-blue-600', suffix: '%' },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Section-wise Attendance</h1>
        <p className="text-gray-500 text-sm mt-1">View attendance by section</p>
      </div>

      <div className="card flex flex-wrap gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Section</label>
          <select className="input-field w-auto" value={selected} onChange={e => setSelected(e.target.value)}>
            {sections.map(s => <option key={s.id} value={s.id}>{s.section_name} - {s.class_year}</option>)}
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Date</label>
          <input type="date" className="input-field" value={date} onChange={e => setDate(e.target.value)} />
        </div>
      </div>

      {loading && <PageLoader />}

      {data && !loading && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
            {statColors.map(({ label, key, color, suffix = '' }) => (
              <div key={key} className="card text-center">
                <p className={`text-2xl font-bold ${color}`}>{data.summary[key]}{suffix}</p>
                <p className="text-xs text-gray-500 mt-1">{label}</p>
              </div>
            ))}
          </div>

          <div className="card">
            <h3 className="font-semibold text-gray-900 mb-1">{data.section_name} · {data.class_year} · {date}</h3>
            <div className="overflow-x-auto mt-4">
              <table className="w-full">
                <thead>
                  <tr>{['Name', 'Roll No', 'IN Time', 'OUT Time', 'Duration', 'Status', 'Remarks'].map(h => <th key={h} className="table-th">{h}</th>)}</tr>
                </thead>
                <tbody>
                  {data.records.map(r => (
                    <tr key={r.student_id} className="hover:bg-gray-50">
                      <td className="table-td font-medium">{r.name}</td>
                      <td className="table-td">{r.roll_number}</td>
                      <td className="table-td text-emerald-600">{r.in_time}</td>
                      <td className={`table-td ${r.out_time !== '--' ? 'text-blue-600' : 'text-orange-500'}`}>{r.out_time}</td>
                      <td className="table-td">{r.duration}</td>
                      <td className="table-td"><StatusBadge status={r.status} remarks={r.remarks} /></td>
                      <td className="table-td text-xs text-gray-500">{r.remarks || '--'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

