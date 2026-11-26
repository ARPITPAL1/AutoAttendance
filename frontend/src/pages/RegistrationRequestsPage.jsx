import { useState, useEffect, useRef } from 'react'
import { Bell, Clock, CheckCircle, XCircle, UserPlus, Fingerprint, Loader2 } from 'lucide-react'
import api from '../lib/api'
import { PageLoader } from '../components/ui/LoadingSpinner'
import { useWebSocket } from '../hooks/useWebSocket'
import toast from 'react-hot-toast'

const STEP = { FORM: 'form', WAITING: 'waiting', ENROLLING: 'enrolling', DONE: 'done', FAILED: 'failed' }

function EnrollmentModal({ request, onClose, onDone }) {
  const [form, setForm] = useState({ name: '', roll_number: '', section: '', email: '', phone: '' })
  const [sections, setSections] = useState([])
  const [step, setStep] = useState(STEP.FORM)
  const [submitting, setSubmitting] = useState(false)
  const [job, setJob] = useState(null)
  const pollRef = useRef(null)

  useEffect(() => {
    api.get('/students/sections/').then(r => setSections(r.data.results || r.data))
  }, [])

  const startPolling = (jobId) => {
    pollRef.current = setInterval(async () => {
      try {
        const { data } = await api.get(`/hardware/enrollment-jobs/${jobId}/`)
        setJob(data)
        if (data.status === 'in_progress') setStep(STEP.ENROLLING)
        if (data.status === 'success') {
          setStep(STEP.DONE)
          stopPolling()
          if (request?.id) {
            try {
              await api.patch(`/hardware/registration-requests/${request.id}/`, {
                status: 'completed',
                student: data.student_id,
                fingerprint_slot: data.fingerprint_id
              })
            } catch {}
          }
          onDone()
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
        name: form.name,
        roll_number: form.roll_number,
        section: parseInt(form.section),
        email: form.email,
        phone: form.phone,
        device: request?.device,
        registration_request_id: request?.id,
      })
      setJob(data)
      setStep(STEP.WAITING)
      startPolling(data.id)
    } catch (err) {
      const msg = err.response?.data?.error || Object.values(err.response?.data || {}).flat().join(', ') || 'Error creating enrollment'
      toast.error(msg)
    } finally {
      setSubmitting(false)
    }
  }

  const handleCancel = async () => {
    if (job?.id) {
      try { await api.delete(`/hardware/enrollment-jobs/${job.id}/`) } catch {}
    }
    stopPolling()
    onClose()
  }

  if (step === STEP.FORM) {
    return (
      <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
        <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg">
          <div className="p-6 border-b border-gray-100 flex justify-between items-center">
            <div>
              <h2 className="font-bold text-gray-900 text-lg">Enroll Student from Device Request</h2>
              <p className="text-xs text-gray-500 mt-0.5">Pico W terminal requested registration</p>
            </div>
            <span className="text-xs bg-blue-100 text-blue-700 px-2.5 py-1 rounded-full font-medium">Step 1/2</span>
          </div>

          <form onSubmit={handleSubmit} className="p-6 space-y-4">
            <p className="text-sm text-gray-600 bg-blue-50 p-3 rounded-lg border border-blue-100">
              Request from: <strong>{request.device_name}</strong> at {new Date(request.request_time).toLocaleTimeString('en-IN')}
            </p>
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
            <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-800 flex gap-2">
              <Fingerprint className="w-4 h-4 mt-0.5 flex-shrink-0" />
              Clicking below will signal the Pico W sensor to ask the student for their fingerprint.
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
              <button type="submit" disabled={submitting} className="btn-primary">
                {submitting ? 'Connecting...' : 'Start Fingerprint Scan →'}
              </button>
            </div>
          </form>
        </div>
      </div>
    )
  }

  const icons = {
    [STEP.WAITING]: <Loader2 className="w-12 h-12 text-blue-500 animate-spin" />,
    [STEP.ENROLLING]: <Fingerprint className="w-12 h-12 text-blue-600 animate-pulse" />,
    [STEP.DONE]: <CheckCircle className="w-12 h-12 text-green-500" />,
    [STEP.FAILED]: <XCircle className="w-12 h-12 text-red-500" />,
  }
  const titles = {
    [STEP.WAITING]: 'Waiting for Device',
    [STEP.ENROLLING]: 'Place Finger on Sensor',
    [STEP.DONE]: 'Enrollment Complete!',
    [STEP.FAILED]: 'Enrollment Failed',
  }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-8 text-center space-y-5">
        {icons[step]}
        <h2 className="text-xl font-bold text-gray-900">{titles[step]}</h2>
        <div className="bg-gray-50 rounded-xl p-4 text-left border border-gray-100">
          <p className="text-sm font-medium text-gray-700">Student: {form.name} ({form.roll_number})</p>
          <p className="text-sm text-blue-600 mt-2 font-mono font-medium">{job?.progress_msg || 'Connecting to Pico W sensor...'}</p>
        </div>
        {step === STEP.DONE && (
          <p className="text-sm text-green-700">
            Fingerprint ID <strong>{job?.fingerprint_id}</strong> registered on device. Student saved successfully.
          </p>
        )}
        {(step === STEP.WAITING || step === STEP.ENROLLING) && (
          <div className="w-full bg-gray-200 rounded-full h-2 overflow-hidden">
            <div className={`bg-blue-500 h-2 rounded-full transition-all duration-700 ${step === STEP.WAITING ? 'w-1/3 animate-pulse' : 'w-4/5'}`} />
          </div>
        )}
        <div className="flex justify-center gap-3">
          {step === STEP.DONE && (
            <button onClick={onClose} className="btn-primary">Done</button>
          )}
          {step === STEP.FAILED && (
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

export default function RegistrationRequestsPage() {
  const [requests, setRequests] = useState([])
  const [loading, setLoading] = useState(true)
  const [modal, setModal] = useState(null)

  const fetchRequests = async () => {
    try {
      const res = await api.get('/hardware/registration-requests/')
      setRequests(res.data.results || res.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchRequests()
    const timer = setInterval(fetchRequests, 3000)
    return () => clearInterval(timer)
  }, [])

  useWebSocket('/ws/notifications/', (data) => {
    if (data.type === 'registration_request') {
      fetchRequests()
      toast('New registration request!', { icon: '🔔' })
    }
  })

  const handleAction = async (id, action) => {
    try {
      await api.patch(`/hardware/registration-requests/${id}/`, { status: action })
      fetchRequests()
      toast.success(`Request ${action}`)
    } catch { toast.error('Action failed') }
  }

  const statusColor = { pending: 'badge-late', in_progress: 'badge-halfday', completed: 'badge-present', rejected: 'badge-absent', cancelled: 'badge-absent' }

  if (loading && requests.length === 0) return <PageLoader />

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Registration Requests</h1>
          <p className="text-gray-500 text-sm mt-1">Hardware registration button events</p>
        </div>
        <div className="flex items-center gap-2 text-sm text-gray-600">
          <Bell className="w-4 h-4" />
          {requests.filter(r => r.status === 'pending').length} pending
        </div>
      </div>

      <div className="space-y-3">
        {requests.length === 0 && (
          <div className="card text-center py-12 text-gray-400">
            <Bell className="w-12 h-12 mx-auto mb-3 opacity-30" />
            <p>No registration requests yet</p>
          </div>
        )}
        {requests.map(req => (
          <div key={req.id} className="card flex flex-wrap items-center gap-4">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-3 mb-1">
                <span className={statusColor[req.status]}>{req.status}</span>
                <span className="text-xs text-gray-500">#{req.request_id.slice(0, 8)}</span>
              </div>
              <p className="font-medium text-gray-900">{req.device_name}</p>
              <p className="text-sm text-gray-500 flex items-center gap-1 mt-0.5">
                <Clock className="w-3 h-3" /> {new Date(req.request_time).toLocaleString('en-IN')}
              </p>
              {req.student_name && <p className="text-sm text-emerald-600 mt-1">Student: {req.student_name}</p>}
            </div>
            {req.status === 'pending' && (
              <div className="flex gap-2">
                <button onClick={() => setModal(req)} className="btn-primary"><UserPlus className="w-4 h-4" /> Enroll Student</button>
                <button onClick={() => handleAction(req.id, 'rejected')} className="btn-secondary"><XCircle className="w-4 h-4" /> Reject</button>
              </div>
            )}
            {req.status === 'completed' && <CheckCircle className="w-6 h-6 text-emerald-500" />}
          </div>
        ))}
      </div>

      {modal && <EnrollmentModal request={modal} onClose={() => setModal(null)} onDone={fetchRequests} />}
    </div>
  )
}

