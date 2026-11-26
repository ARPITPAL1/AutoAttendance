import { useState, useEffect, useRef } from 'react'
import { Wifi, WifiOff, Cpu, Clock, AlertTriangle, RefreshCw, Fingerprint, CheckCircle, XCircle, Loader2 } from 'lucide-react'
import api from '../lib/api'
import { OnlineBadge } from '../components/ui/Badge'
import { useWebSocket } from '../hooks/useWebSocket'
import toast from 'react-hot-toast'

function TestSensorModal({ device, onClose }) {
  const [step, setStep] = useState('starting') // starting, waiting, success, failed
  const [job, setJob] = useState(null)
  const pollRef = useRef(null)

  const stopPolling = () => { if (pollRef.current) clearInterval(pollRef.current) }
  useEffect(() => () => stopPolling(), [])

  useEffect(() => {
    let active = true
    const startTest = async () => {
      try {
        const { data } = await api.post('/hardware/enrollment-jobs/', {
          name: 'Sensor Test',
          roll_number: '__TEST__',
        })
        if (!active) return
        setJob(data)
        setStep('waiting')

        if (pollRef.current) clearInterval(pollRef.current)
        pollRef.current = setInterval(async () => {
          try {
            const res = await api.get(`/hardware/enrollment-jobs/${data.id}/`)
            if (!active) return
            setJob(res.data)
            if (res.data.status === 'success') {
              setStep('success')
              stopPolling()
            } else if (res.data.status === 'failed' || res.data.status === 'cancelled') {
              setStep('failed')
              stopPolling()
            }
          } catch {}
        }, 1500)
      } catch (err) {
        if (!active) return
        toast.error('Could not start sensor test')
        setStep('failed')
      }
    }

    startTest()
    return () => {
      active = false
      stopPolling()
    }
  }, [])

  return (
    <div className="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-md p-8 text-center space-y-5">
        {step === 'starting' && <Loader2 className="w-14 h-14 text-blue-500 animate-spin mx-auto" />}
        {step === 'waiting' && <Fingerprint className="w-14 h-14 text-blue-600 animate-pulse mx-auto" />}
        {step === 'success' && <CheckCircle className="w-14 h-14 text-green-500 mx-auto" />}
        {step === 'failed' && <XCircle className="w-14 h-14 text-red-500 mx-auto" />}

        <div>
          <h2 className="text-xl font-bold text-gray-900">
            {step === 'starting' && 'Connecting to Device...'}
            {step === 'waiting' && 'Optical Sensor Active'}
            {step === 'success' && 'Sensor Test Passed!'}
            {step === 'failed' && 'Sensor Test Failed'}
          </h2>
          <p className="text-xs text-gray-500 mt-1 font-mono">{device.device_name} ({device.device_identifier})</p>
        </div>

        <div className="bg-gray-50 rounded-xl p-4 text-left border border-gray-100">
          <p className="text-sm font-medium text-gray-700">Live Status:</p>
          <p className="text-sm text-blue-600 mt-1 font-mono font-medium">
            {job?.progress_msg || 'Sending activation command to Pico W...'}
          </p>
        </div>

        {step === 'waiting' && (
          <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-sm text-blue-800 text-center">
            💡 <strong>Look at the sensor:</strong> The blue LED is lit. Place any finger firmly on the sensor glass to test it!
          </div>
        )}

        <div className="flex justify-center gap-3 pt-2">
          {step === 'waiting' && (
            <button
              onClick={() => {
                if (job?.id) api.delete(`/hardware/enrollment-jobs/${job.id}/`).catch(() => {})
                stopPolling()
                onClose()
              }}
              className="btn-secondary text-red-600"
            >
              Cancel Test
            </button>
          )}
          {(step === 'success' || step === 'failed') && (
            <button onClick={onClose} className="btn-primary">
              Close
            </button>
          )}
        </div>
      </div>
    </div>
  )
}

export default function DevicesPage() {
  const [devices, setDevices] = useState([])
  const [regRequests, setRegRequests] = useState([])
  const [loading, setLoading] = useState(true)
  const [testingDevice, setTestingDevice] = useState(null)

  const fetchAll = async () => {
    try {
      const [d, r] = await Promise.all([
        api.get('/hardware/devices/'),
        api.get('/hardware/registration-requests/', { params: { status: 'pending' } }),
      ])
      setDevices(d.data.results || d.data)
      setRegRequests(r.data.results || r.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchAll()
    const timer = setInterval(fetchAll, 3000)
    return () => clearInterval(timer)
  }, [])

  useWebSocket('/ws/notifications/', (data) => {
    if (data.type === 'hardware_offline' || data.type === 'hardware_online') fetchAll()
  })

  if (loading && devices.length === 0) return <div className="text-center py-16 text-gray-400">Loading devices...</div>

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Device Management</h1>
          <p className="text-gray-500 text-sm mt-1">Monitor Raspberry Pi hardware and control sensor</p>
        </div>
        <button onClick={fetchAll} className="btn-secondary"><RefreshCw className="w-4 h-4" /> Refresh</button>
      </div>

      {devices.length === 0 ? (
        <div className="card text-center py-16 text-gray-400">
          <Wifi className="w-12 h-12 mx-auto mb-3 opacity-30" />
          <p className="font-medium">No devices registered yet</p>
          <p className="text-sm mt-1">Use the hardware API to register a Raspberry Pi</p>
        </div>
      ) : (
        <div className="grid md:grid-cols-2 gap-6">
          {devices.map(device => (
            <div key={device.id} className="card space-y-4">
              <div className="flex items-start justify-between">
                <div className="flex items-center gap-3">
                  <div className={`p-3 rounded-xl ${device.is_online ? 'bg-emerald-50' : 'bg-red-50'}`}>
                    {device.is_online ? <Wifi className="w-6 h-6 text-emerald-600" /> : <WifiOff className="w-6 h-6 text-red-600" />}
                  </div>
                  <div>
                    <h3 className="font-bold text-gray-900">{device.device_name}</h3>
                    <p className="text-xs text-gray-500 font-mono">{device.device_identifier}</p>
                  </div>
                </div>
                <OnlineBadge online={device.is_online} />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <InfoRow label="Location" value={device.location || '—'} />
                <InfoRow label="Firmware" value={device.firmware_version || '—'} />
                <InfoRow label="Sensor Status" value={device.fingerprint_sensor_status} />
                <InfoRow label="Stored Templates" value={device.template_count ?? 0} />
                <InfoRow label="Wi-Fi Signal" value={device.wifi_signal ? `${device.wifi_signal} dBm` : '—'} />
                <InfoRow label="Last Heartbeat" value={device.last_seen_ago} />
              </div>

              <div className="flex items-center justify-between text-xs text-gray-500 border-t border-gray-100 pt-3">
                <div className="flex items-center gap-1.5">
                  <Clock className="w-3.5 h-3.5" />
                  Last seen: {device.last_seen_ago}
                </div>
              </div>

              {/* Direct sensor test button */}
              <div className="pt-1">
                <button
                  onClick={() => setTestingDevice(device)}
                  disabled={!device.is_online}
                  className="w-full btn-primary flex items-center justify-center gap-2 py-2 text-sm shadow-sm"
                >
                  <Fingerprint className="w-4 h-4" />
                  {device.is_online ? 'Test / Turn On Sensor From Website' : 'Device Offline (Cannot Test)'}
                </button>
              </div>

              {/* Pending requests for this device */}
              {regRequests.filter(r => r.device === device.id).length > 0 && (
                <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-3 flex items-center gap-2 text-sm text-yellow-800">
                  <AlertTriangle className="w-4 h-4 text-yellow-600 flex-shrink-0" />
                  {regRequests.filter(r => r.device === device.id).length} pending registration request(s)
                </div>
              )}

              {!device.is_online && (
                <div className="bg-red-50 border border-red-200 rounded-lg p-3 flex items-center gap-2 text-sm text-red-800">
                  <WifiOff className="w-4 h-4 text-red-600 flex-shrink-0" />
                  Device is offline. Check power and Wi-Fi connection.
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {testingDevice && (
        <TestSensorModal device={testingDevice} onClose={() => setTestingDevice(null)} />
      )}
    </div>
  )
}

function InfoRow({ label, value }) {
  return (
    <div className="bg-gray-50 rounded-lg p-2.5">
      <p className="text-xs text-gray-400">{label}</p>
      <p className="text-sm font-medium text-gray-800 mt-0.5">{value}</p>
    </div>
  )
}
