import { useState, useEffect } from 'react'
import { Download, FileText, Filter } from 'lucide-react'
import api from '../lib/api'
import toast from 'react-hot-toast'

const REPORT_TYPES = [
  { value: 'daily', label: 'Daily Report' },
  { value: 'weekly', label: 'Weekly Report' },
  { value: 'monthly', label: 'Monthly Report' },
  { value: 'section', label: 'Section-wise Report' },
  { value: 'student', label: 'Individual Student Report' },
  { value: 'late', label: 'Late Comer Report' },
  { value: 'halfday', label: 'Half Day Report' },
  { value: 'absentee', label: 'Absentee Report' },
]

export default function ReportsPage() {
  const [reportType, setReportType] = useState('daily')
  const [dateFrom, setDateFrom] = useState(new Date().toISOString().split('T')[0])
  const [dateTo, setDateTo] = useState(new Date().toISOString().split('T')[0])
  const [section, setSection] = useState('')
  const [studentId, setStudentId] = useState('')
  const [sections, setSections] = useState([])
  const [students, setStudents] = useState([])
  const [preview, setPreview] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    api.get('/students/sections/').then(r => setSections(r.data.results || r.data))
    api.get('/students/minimal/').then(r => setStudents(r.data || []))
  }, [])

  const buildParams = () => {
    const p = { type: reportType, date_from: dateFrom, date_to: dateTo }
    if (section) p.section = section
    if (studentId) p.student = studentId
    if (reportType === 'late') p.is_late = true
    if (reportType === 'halfday') p.is_half_day = true
    if (reportType === 'absentee') p.attendance_status = 'absent'
    return p
  }

  const handlePreview = async () => {
    setLoading(true)
    try {
      const res = await api.get('/reports/attendance/', { params: { ...buildParams(), format: 'json' } })
      setPreview(res.data)
    } catch { toast.error('Failed to load report') }
    finally { setLoading(false) }
  }

  const handleExport = async (fmt) => {
    setLoading(true)
    try {
      const res = await api.get('/reports/attendance/', {
        params: { ...buildParams(), format: fmt },
        responseType: 'blob'
      })
      const ext = fmt === 'excel' ? 'xlsx' : fmt
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url; a.download = `attendance_report.${ext}`; a.click()
      URL.revokeObjectURL(url)
      toast.success(`${fmt.toUpperCase()} downloaded`)
    } catch { toast.error('Export failed') }
    finally { setLoading(false) }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Attendance Reports</h1>
        <p className="text-gray-500 text-sm mt-1">Generate and export attendance reports</p>
      </div>

      {/* Filters Card */}
      <div className="card space-y-4">
        <h2 className="font-semibold text-gray-800 flex items-center gap-2"><Filter className="w-4 h-4" /> Report Filters</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Report Type</label>
            <select className="input-field" value={reportType} onChange={e => setReportType(e.target.value)}>
              {REPORT_TYPES.map(r => <option key={r.value} value={r.value}>{r.label}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">From Date</label>
            <input type="date" className="input-field" value={dateFrom} onChange={e => setDateFrom(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">To Date</label>
            <input type="date" className="input-field" value={dateTo} onChange={e => setDateTo(e.target.value)} />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Section</label>
            <select className="input-field" value={section} onChange={e => setSection(e.target.value)}>
              <option value="">All Sections</option>
              {sections.map(s => <option key={s.id} value={s.id}>{s.section_name} – {s.class_year}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Student (optional)</label>
            <select className="input-field" value={studentId} onChange={e => setStudentId(e.target.value)}>
              <option value="">All Students</option>
              {students.map(s => <option key={s.id} value={s.id}>{s.name} ({s.roll_number})</option>)}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-3 pt-2">
          <button onClick={handlePreview} disabled={loading} className="btn-primary">
            {loading ? 'Loading...' : 'Preview Report'}
          </button>
          <button onClick={() => handleExport('csv')} disabled={loading} className="btn-secondary">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button onClick={() => handleExport('excel')} disabled={loading} className="btn-secondary">
            <FileText className="w-4 h-4" /> Export Excel
          </button>
          <button onClick={() => handleExport('pdf')} disabled={loading} className="btn-secondary">
            <FileText className="w-4 h-4" /> Export PDF
          </button>
        </div>
      </div>

      {/* Preview */}
      {preview && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            {[
              { label: 'Total Records', value: preview.summary.total_records },
              { label: 'Present', value: preview.summary.present, cls: 'text-emerald-600' },
              { label: 'Absent', value: preview.summary.absent, cls: 'text-red-600' },
              { label: 'Late Arrivals', value: preview.summary.late_arrivals, cls: 'text-yellow-600' },
              { label: 'Attendance %', value: `${preview.summary.attendance_percentage}%`, cls: 'text-blue-600' },
            ].map(c => (
              <div key={c.label} className="card text-center">
                <p className={`text-2xl font-bold ${c.cls || 'text-gray-900'}`}>{c.value}</p>
                <p className="text-xs text-gray-500 mt-1">{c.label}</p>
              </div>
            ))}
          </div>

          {/* Table */}
          <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
            <div className="p-4 border-b border-gray-100 flex justify-between items-center">
              <h3 className="font-semibold text-gray-900">Report Preview (first 500 records)</h3>
              <span className="text-sm text-gray-500">{preview.date_from} → {preview.date_to}</span>
            </div>
            <table className="w-full">
              <thead>
                <tr>{['Date','Name','Roll No','Section','IN Time','OUT Time','Duration','Status','Remarks'].map(h => <th key={h} className="table-th">{h}</th>)}</tr>
              </thead>
              <tbody>
                {preview.records.length === 0 ? (
                  <tr><td colSpan={9} className="text-center py-8 text-gray-400">No records for this filter</td></tr>
                ) : preview.records.map((r, i) => (
                  <tr key={i} className="hover:bg-gray-50">
                    <td className="table-td">{r.date}</td>
                    <td className="table-td font-medium">{r.name}</td>
                    <td className="table-td">{r.roll_number}</td>
                    <td className="table-td">{r.section}</td>
                    <td className="table-td text-emerald-600">{r.in_time}</td>
                    <td className="table-td text-blue-600">{r.out_time}</td>
                    <td className="table-td">{r.duration}</td>
                    <td className="table-td">
                      <span className={`badge-${r.status}`}>{r.status}</span>
                    </td>
                    <td className="table-td text-xs text-gray-500">{r.remarks || '--'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
