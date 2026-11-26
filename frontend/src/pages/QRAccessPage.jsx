import { useState, useEffect } from 'react'
import api from '../lib/api'
import { QRCodeSVG } from 'qrcode.react'
import { Download, RefreshCw, Copy, ExternalLink } from 'lucide-react'
import { DataTable } from '../components/ui/DataTable'
import { FingerprintBadge } from '../components/ui/Badge'
import toast from 'react-hot-toast'

function QRModal({ student, onClose, onRegenerate }) {
  // Direct tracking link that opens the student's personal attendance
  const trackUrl = `${window.location.origin}/track/${student.qr_token}`
  
  const downloadQR = () => {
    const svg = document.getElementById(`qr-${student.id}`)
    if (!svg) return
    const svgData = new XMLSerializer().serializeToString(svg)
    const canvas = document.createElement('canvas')
    canvas.width = 300; canvas.height = 300
    const ctx = canvas.getContext('2d')
    const img = new Image()
    img.onload = () => { ctx.drawImage(img, 0, 0); const a = document.createElement('a'); a.download = `qr_${student.roll_number}.png`; a.href = canvas.toDataURL('image/png'); a.click() }
    img.src = 'data:image/svg+xml;base64,' + btoa(svgData)
  }

  const copyToken = () => { navigator.clipboard.writeText(trackUrl); toast.success('Tracking Link copied to clipboard!') }

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-sm text-center p-8">
        <h2 className="font-bold text-gray-900 text-lg mb-1">{student.name}</h2>
        <p className="text-gray-500 text-sm mb-4">{student.roll_number} · {student.section_name}</p>
        
        <div className="flex justify-center mb-4">
          <div className="p-4 border-2 border-gray-100 rounded-xl bg-white shadow-sm">
            <QRCodeSVG id={`qr-${student.id}`} value={trackUrl} size={180} level="H" />
          </div>
        </div>

        <div className="bg-blue-50 border border-blue-100 rounded-lg p-2.5 mb-4 text-left">
          <p className="text-[11px] font-semibold text-blue-900 mb-0.5">Personal Tracking URL:</p>
          <p className="text-[11px] text-blue-700 font-mono break-all line-clamp-2">{trackUrl}</p>
        </div>

        <div className="flex gap-2 justify-center flex-wrap">
          <button onClick={downloadQR} className="btn-primary text-xs py-1.5"><Download className="w-3.5 h-3.5" /> Download QR</button>
          <button onClick={copyToken} className="btn-secondary text-xs py-1.5"><Copy className="w-3.5 h-3.5" /> Copy Link</button>
          <a href={trackUrl} target="_blank" rel="noopener noreferrer" className="btn-secondary text-xs py-1.5 flex items-center gap-1">
            <ExternalLink className="w-3.5 h-3.5" /> Open Portal
          </a>
        </div>
        <div className="mt-3">
          <button onClick={() => { onRegenerate(student); onClose() }} className="text-xs text-orange-600 hover:underline">
            Revoke & Regenerate QR
          </button>
        </div>
        <button onClick={onClose} className="mt-4 text-sm text-gray-500 hover:underline block mx-auto">Close</button>
      </div>
    </div>
  )
}

export default function QRAccessPage() {
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)
  const [qrModal, setQrModal] = useState(null)
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)

  const fetchStudents = async () => {
    setLoading(true)
    try {
      const res = await api.get('/students/', { params: { page, search } })
      setStudents(res.data.results || res.data)
      setTotalPages(Math.ceil((res.data.count || 0) / 20))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchStudents() }, [page, search])

  const handleRegenerate = async (student) => {
    if (!confirm('This will revoke the existing QR code. Continue?')) return
    try {
      await api.post(`/students/${student.id}/regenerate-qr/`)
      toast.success('QR token regenerated')
      fetchStudents()
    } catch { toast.error('Failed to regenerate QR') }
  }

  const columns = [
    { key: 'name', label: 'Name', render: (v, r) => <div><p className="font-medium">{v}</p><p className="text-xs text-gray-500">{r.email}</p></div> },
    { key: 'roll_number', label: 'Roll No' },
    { key: 'section_name', label: 'Section', render: (v, r) => `${v} · ${r.class_year}` },
    { key: 'fingerprint_status', label: 'Fingerprint', render: v => <FingerprintBadge status={v} /> },
    { key: 'qr_token', label: 'QR Token', render: v => <span className="font-mono text-xs text-gray-400">{v?.slice(0, 12)}...</span> },
    { key: 'id', label: 'QR Code', render: (v, r) => (
      <button onClick={() => setQrModal(r)} className="btn-primary text-xs py-1">View QR</button>
    )},
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">QR Code Access</h1>
        <p className="text-gray-500 text-sm mt-1">Generate and manage student QR codes for secure portal access</p>
      </div>

      <div className="card bg-blue-50 border border-blue-200">
        <p className="text-sm text-blue-800">
          <strong>How QR Access Works:</strong> Each student's QR code contains a unique secure token. When scanned, it opens the student portal and authenticates them automatically — no password needed. Revoke and regenerate anytime if compromised.
        </p>
      </div>

      <DataTable
        columns={columns}
        data={students}
        loading={loading}
        onSearch={setSearch}
        page={page}
        totalPages={totalPages}
        onPageChange={setPage}
      />

      {qrModal && <QRModal student={qrModal} onClose={() => setQrModal(null)} onRegenerate={handleRegenerate} />}
    </div>
  )
}

