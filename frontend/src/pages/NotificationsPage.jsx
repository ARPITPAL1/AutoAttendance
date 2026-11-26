import { useState, useEffect } from 'react'
import { Bell, CheckCheck, AlertTriangle, Info, CheckCircle, XCircle } from 'lucide-react'
import api from '../lib/api'
import { useWebSocket } from '../hooks/useWebSocket'
import toast from 'react-hot-toast'

const ICONS = {
  registration_request: { Icon: Bell, bg: 'bg-blue-100', color: 'text-blue-600' },
  registration_complete: { Icon: CheckCircle, bg: 'bg-emerald-100', color: 'text-emerald-600' },
  attendance_recorded: { Icon: CheckCircle, bg: 'bg-emerald-100', color: 'text-emerald-600' },
  late_arrival: { Icon: AlertTriangle, bg: 'bg-yellow-100', color: 'text-yellow-600' },
  half_day: { Icon: AlertTriangle, bg: 'bg-orange-100', color: 'text-orange-600' },
  unrecognized_fingerprint: { Icon: XCircle, bg: 'bg-red-100', color: 'text-red-600' },
  hardware_offline: { Icon: XCircle, bg: 'bg-red-100', color: 'text-red-600' },
  hardware_online: { Icon: CheckCircle, bg: 'bg-emerald-100', color: 'text-emerald-600' },
  missing_out_time: { Icon: AlertTriangle, bg: 'bg-orange-100', color: 'text-orange-600' },
  flagged_scan: { Icon: AlertTriangle, bg: 'bg-red-100', color: 'text-red-600' },
  system: { Icon: Info, bg: 'bg-gray-100', color: 'text-gray-600' },
}

function timeAgo(dateStr) {
  const diff = (Date.now() - new Date(dateStr).getTime()) / 1000
  if (diff < 60) return `${Math.floor(diff)}s ago`
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`
  return new Date(dateStr).toLocaleDateString('en-IN')
}

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState('all')

  const fetchNotifications = async () => {
    setLoading(true)
    try {
      const res = await api.get('/notifications/')
      setNotifications(res.data.results || res.data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchNotifications() }, [])

  useWebSocket('/ws/notifications/', (data) => {
    setNotifications(prev => [{ ...data, id: Date.now(), is_read: false, created_at: new Date().toISOString() }, ...prev])
  })

  const markRead = async (id) => {
    await api.post(`/notifications/${id}/read/`)
    setNotifications(prev => prev.map(n => n.id === id ? { ...n, is_read: true } : n))
  }

  const markAllRead = async () => {
    await api.post('/notifications/mark-all-read/')
    setNotifications(prev => prev.map(n => ({ ...n, is_read: true })))
    toast.success('All notifications marked as read')
  }

  const filtered = filter === 'all' ? notifications
    : filter === 'unread' ? notifications.filter(n => !n.is_read)
    : notifications.filter(n => n.notification_type === filter)

  const unreadCount = notifications.filter(n => !n.is_read).length

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900 flex items-center gap-2">
            Notifications
            {unreadCount > 0 && <span className="bg-red-500 text-white text-xs px-2 py-0.5 rounded-full">{unreadCount}</span>}
          </h1>
          <p className="text-gray-500 text-sm mt-1">System alerts and activity feed</p>
        </div>
        {unreadCount > 0 && (
          <button onClick={markAllRead} className="btn-secondary">
            <CheckCheck className="w-4 h-4" /> Mark All Read
          </button>
        )}
      </div>

      {/* Filter tabs */}
      <div className="flex gap-2 flex-wrap">
        {[
          { key: 'all', label: 'All' },
          { key: 'unread', label: 'Unread' },
          { key: 'registration_request', label: 'Reg. Requests' },
          { key: 'attendance_recorded', label: 'Attendance' },
          { key: 'late_arrival', label: 'Late Arrivals' },
          { key: 'hardware_offline', label: 'Hardware' },
        ].map(f => (
          <button key={f.key} onClick={() => setFilter(f.key)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${filter === f.key ? 'bg-blue-600 text-white' : 'bg-white border border-gray-300 text-gray-600 hover:bg-gray-50'}`}>
            {f.label}
          </button>
        ))}
      </div>

      <div className="space-y-2">
        {loading && <p className="text-center text-gray-400 py-8">Loading...</p>}
        {!loading && filtered.length === 0 && (
          <div className="card text-center py-12 text-gray-400">
            <Bell className="w-12 h-12 mx-auto mb-3 opacity-30" />
            <p>No notifications</p>
          </div>
        )}
        {filtered.map(n => {
          const ic = ICONS[n.notification_type] || ICONS.system
          const { Icon, bg, color } = ic
          return (
            <div key={n.id}
              onClick={() => !n.is_read && markRead(n.id)}
              className={`flex gap-4 p-4 rounded-xl border transition-colors cursor-pointer ${n.is_read ? 'bg-white border-gray-100' : 'bg-blue-50 border-blue-200'}`}
            >
              <div className={`${bg} p-2.5 rounded-xl flex-shrink-0 h-fit`}>
                <Icon className={`w-5 h-5 ${color}`} />
              </div>
              <div className="flex-1 min-w-0">
                <div className="flex items-start justify-between gap-2">
                  <p className={`font-semibold text-sm ${n.is_read ? 'text-gray-700' : 'text-gray-900'}`}>{n.title}</p>
                  <span className="text-xs text-gray-400 flex-shrink-0">{timeAgo(n.created_at)}</span>
                </div>
                <p className="text-sm text-gray-600 mt-0.5">{n.message}</p>
                <span className="text-xs text-gray-400 mt-1 capitalize">{n.notification_type?.replace(/_/g, ' ')}</span>
              </div>
              {!n.is_read && <div className="w-2 h-2 bg-blue-500 rounded-full flex-shrink-0 mt-1.5" />}
            </div>
          )
        })}
      </div>
    </div>
  )
}
