import { useState, useEffect, useCallback, useRef } from 'react'
import { Plus, Edit, Trash2, Fingerprint, Upload, Download, CheckCircle, XCircle, Loader2, AlertCircle } from 'lucide-react'
import api from '../lib/api'
import { DataTable } from '../components/ui/DataTable'
import { StatusBadge, FingerprintBadge } from '../components/ui/Badge'
import { PageLoader } from '../components/ui/LoadingSpinner'
import toast from 'react-hot-toast'

// ── Edit-only modal (no fingerprint enrollment) ───────────────────────────────
function EditStudentModal({ student, sections, onClose, onSaved }) {
  const [form, setForm] = useState({
    name: student.name, roll_number: student.roll_number,
    section: student.section, email: student.email || '',
    phone: student.phone || '', status: student.status,
  })
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      await api.patch(`/students/${student.id}/`, form)
      toast.success('Student updated')
      onSaved()
      onClose()
    } catch (err) {
      const msg = Object.values(err.response?.data || {}).flat().join(', ') || 'Error saving student'
      toast.error(msg)
    } finally { setLoading(false) }
  }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg">
        <div className="p-6 border-b border-gray-100">
          <h2 className="font-bold text-gray-900 text-lg">Edit Student</h2>
        </div>
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Full Name *</label>
              <input className="input-field" value={form.name} onChange={e => setForm({...form, name: e.target.value})} required />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Roll Number *</label>
              <input className="input-field" value={form.roll_number} onChange={e => setForm({...form, roll_number: e.target.value})} required />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Section *</label>
            <select className="input-field" value={form.section} onChange={e => setForm({...form, section: e.target.value})} required>
              <option value="">Select section...</option>
              {sections.map(s => <option key={s.id} value={s.id}>{s.section_name} - {s.class_year}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input type="email" className="input-field" value={form.email} onChange={e => setForm({...form, email: e.target.value})} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Phone</label>
              <input className="input-field" value={form.phone} onChange={e => setForm({...form, phone: e.target.value})} />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Status</label>
            <select className="input-field" value={form.status} onChange={e => setForm({...form, status: e.target.value})}>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={loading} className="btn-primary">{loading ? 'Saving...' : 'Save Changes'}</button>
          </div>
        </form>
      </div>
    </div>
  )
}

// ── Add Student with live fingerprint enrollment ──────────────────────────────
const STEP = { FORM: 'form', WAITING: 'waiting', ENROLLING: 'enrolling', DONE: 'done', FAILED: 'failed' }

function AddStudentModal({ sections, onClose, onSaved }) {
  const [step, setStep] = useState(STEP.FORM)
  const [form, setForm] = useState({ name: '', roll_number: '', section: '', email: '', phone: '' })
  const [submitting, setSubmitting] = useState(false)
  const [job, setJob] = useState(null)
  const pollRef = useRef(null)

  // Poll job status every 1.5 seconds once job is created for responsive live feedback
  const startPolling = (jobId) => {
    pollRef.current = setInterval(async () => {
      try {
        const { data } = await api.get(`/hardware/enrollment-jobs/${jobId}/`)
        setJob(data)
        if (data.status === 'in_progress') setStep(STEP.ENROLLING)
        if (data.status === 'success') {
          setStep(STEP.DONE)
          stopPolling()
          onSaved()
        }
        if (data.status === 'failed' || data.status === 'cancelled') {
          setStep(STEP.FAILED)
          stopPolling()
        }
      } catch {}
    }, 1500)
  }

  const stopPolling = () => { if (pollRef.current) clearInterval(pollRef.current) }
  useEffect(() => () => stopPolling(), [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    try {
      const { data } = await api.post('/hardware/enrollment-jobs/', {
        name: form.name, roll_number: form.roll_number,
        section: parseInt(form.section), email: form.email, phone: form.phone,
      })
      setJob(data)
      setStep(STEP.WAITING)
      startPolling(data.id)
    } catch (err) {
      const msg = err.response?.data?.error || Object.values(err.response?.data || {}).flat().join(', ') || 'Error creating enrollment'
      toast.error(msg)
    } finally { setSubmitting(false) }
  }

  const handleCancel = async () => {
    if (job?.id) {
      try { await api.delete(`/hardware/enrollment-jobs/${job.id}/`) } catch {}
    }
    stopPolling()
    onClose()
  }

  // ── FORM step ──
  if (step === STEP.FORM) return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg">
        <div className="p-6 border-b border-gray-100">
          <h2 className="font-bold text-gray-900 text-lg">Add New Student</h2>
          <p className="text-sm text-gray-500 mt-1">Student will be saved after fingerprint enrollment on the device.</p>
        </div>
        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Full Name *</label>
              <input className="input-field" value={form.name} onChange={e => setForm({...form, name: e.target.value})} required />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Roll Number *</label>
              <input className="input-field" value={form.roll_number} onChange={e => setForm({...form, roll_number: e.target.value})} required />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Section *</label>
            <select className="input-field" value={form.section} onChange={e => setForm({...form, section: e.target.value})} required>
              <option value="">Select section...</option>
              {sections.map(s => <option key={s.id} value={s.id}>{s.section_name} - {s.class_year}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Email</label>
              <input type="email" className="input-field" value={form.email} onChange={e => setForm({...form, email: e.target.value})} />
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Phone</label>
              <input className="input-field" value={form.phone} onChange={e => setForm({...form, phone: e.target.value})} />
            </div>
          </div>
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-sm text-blue-800 flex gap-2">
            <Fingerprint className="w-4 h-4 mt-0.5 flex-shrink-0" />
            Make sure the Pico W device is powered on and ONLINE before submitting.
          </div>
          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={submitting} className="btn-primary">
              {submitting ? 'Sending...' : 'Start Enrollment'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )

  // ── WAITING / ENROLLING / DONE / FAILED steps ──
  const icons = {
    [STEP.WAITING]: <Loader2 className="w-12 h-12 text-blue-500 animate-spin" />,
    [STEP.ENROLLING]: <Fingerprint className="w-12 h-12 text-blue-600 animate-pulse" />,
    [STEP.DONE]: <CheckCircle className="w-12 h-12 text-green-500" />,
    [STEP.FAILED]: <XCircle className="w-12 h-12 text-red-500" />,
  }
  const titles = {
    [STEP.WAITING]: 'Waiting for Device',
    [STEP.ENROLLING]: 'Enrolling Fingerprint',
    [STEP.DONE]: 'Enrollment Complete!',
    [STEP.FAILED]: 'Enrollment Failed',
  }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-8 text-center space-y-5">
        {icons[step]}
        <h2 className="text-xl font-bold text-gray-900">{titles[step]}</h2>
        <div className="bg-gray-50 rounded-xl p-4 text-left">
          <p className="text-sm font-medium text-gray-700">Student: {form.name} ({form.roll_number})</p>
          <p className="text-sm text-gray-500 mt-2 font-mono">{job?.progress_msg || 'Sending to device...'}</p>
        </div>
        {step === STEP.DONE && (
          <p className="text-sm text-green-700">
            Fingerprint ID <strong>{job?.fingerprint_id}</strong> assigned. Student saved successfully.
          </p>
        )}
        {(step === STEP.WAITING || step === STEP.ENROLLING) && (
          <div className="w-full bg-gray-200 rounded-full h-2">
            <div className={`bg-blue-500 h-2 rounded-full transition-all duration-1000 ${step === STEP.WAITING ? 'w-1/4' : 'w-3/4'}`} />
          </div>
        )}
        <div className="flex justify-center gap-3">
          {step === STEP.DONE && (
            <button onClick={onClose} className="btn-primary">Done</button>
          )}
          {(step === STEP.FAILED) && (
            <>
              <button onClick={() => { setStep(STEP.FORM); setJob(null) }} className="btn-secondary">Try Again</button>
              <button onClick={onClose} className="btn-primary">Close</button>
            </>
          )}
          {(step === STEP.WAITING || step === STEP.ENROLLING) && (
            <button onClick={handleCancel} className="btn-secondary text-red-600 border-red-200 hover:bg-red-50">
              Cancel
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
export default function StudentsPage() {
  const [students, setStudents] = useState([])
  const [sections, setSections] = useState([])
  const [loading, setLoading] = useState(true)
  const [modal, setModal] = useState(null) // null | 'add' | student_obj
  const [search, setSearch] = useState('')
  const [sectionFilter, setSectionFilter] = useState('')
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)

  const fetchStudents = useCallback(async () => {
    setLoading(true)
    try {
      const params = { page, search, section: sectionFilter || undefined }
      const res = await api.get('/students/', { params })
      setStudents(res.data.results || res.data)
      setTotalPages(Math.ceil((res.data.count || res.data.length) / 20))
    } finally { setLoading(false) }
  }, [page, search, sectionFilter])

  useEffect(() => { fetchStudents() }, [fetchStudents])
  useEffect(() => { api.get('/students/sections/').then(r => setSections(r.data.results || r.data)) }, [])

  const handleDelete = async (id) => {
    if (!confirm('Permanently delete this student and all their records from the database?')) return
    try {
      await api.delete(`/students/${id}/`)
      toast.success('Student deleted permanently')
      fetchStudents()
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete student')
    }
  }

  const triggerDownload = (blob, filename) => {
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  const handleExport = async (exportFormat = 'csv') => {
    try {
      const params = { export_format: exportFormat }
      if (sectionFilter) params.section = sectionFilter
      const res = await api.get('/students/export/', { params, responseType: 'blob' })
      const mime = exportFormat === 'xlsx'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'text/csv;charset=utf-8;'
      triggerDownload(new Blob([res.data], { type: mime }), `students.${exportFormat}`)
      toast.success(`Exported students.${exportFormat}`)
    } catch {
      toast.error('Export failed')
    }
  }

  const handleDownloadSample = () => {
    const sample = 'name,roll_number,section,class_year,email,phone\nJohn Doe,101,CSE-A,1st Year,john@soa.ac.in,9876543210\n'
    triggerDownload(new Blob([sample], { type: 'text/csv;charset=utf-8;' }), 'students_sample.csv')
  }

  const handleImport = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    const form = new FormData(); form.append('file', file)
    try {
      const res = await api.post('/students/bulk-import/', form, { headers: { 'Content-Type': 'multipart/form-data' } })
      toast.success(`Imported ${res.data.created} students`)
      fetchStudents()
    } catch (err) {
      toast.error('Import failed: ' + (err.response?.data?.detail || 'Unknown error'))
    }
  }

  const columns = [
    { key: 'name', label: 'Name', render: (v, r) => <div><p className="font-medium text-gray-900">{v}</p><p className="text-xs text-gray-500">{r.email}</p></div> },
    { key: 'roll_number', label: 'Roll No' },
    { key: 'section_name', label: 'Section', render: (v, r) => <div><p>{v}</p><p className="text-xs text-gray-500">{r.class_year}</p></div> },
    { key: 'fingerprint_status', label: 'Fingerprint', render: (v) => <FingerprintBadge status={v} /> },
    { key: 'status', label: 'Status', render: (v) => <span className={`badge-${v === 'active' ? 'present' : 'absent'}`}>{v}</span> },
    { key: 'overall_attendance_percentage', label: 'Attendance', render: (v) => <span className="font-medium">{v}%</span> },
    { key: 'id', label: 'Actions', render: (v, r) => (
      <div className="flex gap-2">
        <button onClick={() => setModal(r)} className="p-1 hover:bg-blue-50 text-blue-600 rounded"><Edit className="w-4 h-4" /></button>
        <button onClick={() => handleDelete(v)} className="p-1 hover:bg-red-50 text-red-600 rounded"><Trash2 className="w-4 h-4" /></button>
      </div>
    )},
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Student Management</h1>
          <p className="text-gray-500 text-sm mt-1">Manage all enrolled students</p>
        </div>
        <div className="flex gap-3 flex-wrap">
          <button onClick={handleDownloadSample} className="btn-secondary"><Download className="w-4 h-4" /> Sample CSV</button>
          <label className="btn-secondary cursor-pointer">
            <Upload className="w-4 h-4" /> Import CSV
            <input type="file" accept=".csv" className="hidden" onChange={handleImport} />
          </label>
          <button onClick={() => handleExport('csv')} className="btn-secondary"><Download className="w-4 h-4" /> Export CSV</button>
          <button onClick={() => handleExport('xlsx')} className="btn-secondary"><Download className="w-4 h-4" /> Export Excel</button>
          <button onClick={() => setModal('add')} className="btn-primary"><Plus className="w-4 h-4" /> Add Student</button>
        </div>
      </div>

      <div className="flex gap-4 flex-wrap">
        <select className="input-field w-auto" value={sectionFilter} onChange={e => setSectionFilter(e.target.value)}>
          <option value="">All Sections</option>
          {sections.map(s => <option key={s.id} value={s.id}>{s.section_name} - {s.class_year}</option>)}
        </select>
      </div>

      <DataTable
        columns={columns} data={students} loading={loading}
        onSearch={setSearch} page={page} totalPages={totalPages}
        onPageChange={setPage} emptyMessage="No students found"
      />

      {modal === 'add' && (
        <AddStudentModal
          sections={sections}
          onClose={() => setModal(null)}
          onSaved={fetchStudents}
        />
      )}

      {modal && modal !== 'add' && (
        <EditStudentModal
          student={modal}
          sections={sections}
          onClose={() => setModal(null)}
          onSaved={fetchStudents}
        />
      )}
    </div>
  )
}
