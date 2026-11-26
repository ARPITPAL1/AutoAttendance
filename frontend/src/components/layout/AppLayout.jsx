import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'
import { Bell, Search } from 'lucide-react'
import { useEffect, useState, useRef } from 'react'
import api from '../../lib/api'
import { useWebSocket } from '../../hooks/useWebSocket'
import toast from 'react-hot-toast'
import { Link } from 'react-router-dom'

export default function AppLayout() {
  const [unreadCount, setUnreadCount] = useState(0)
  const [pendingRegCount, setPendingRegCount] = useState(0)
  const lastNotifIdRef = useRef(null)

  const pollNotifications = async () => {
    try {
      const res = await api.get('/notifications/unread-count/')
      setUnreadCount(res.data.unread_count)

      // Check pending hardware registration requests
      const regRes = await api.get('/hardware/registration-requests/?status=pending')
      const pendingList = regRes.data.results || regRes.data || []
      setPendingRegCount(pendingList.length)

      // Also check latest unread notification to trigger popup
      const notifRes = await api.get('/notifications/?limit=1')
      const items = notifRes.data.results || notifRes.data || []
      if (items.length > 0) {
        const latest = items[0]
        if (!latest.is_read && latest.id !== lastNotifIdRef.current) {
          lastNotifIdRef.current = latest.id
          if (latest.notification_type === 'registration_request') {
            toast((t) => (
              <div>
                <p className="font-bold text-gray-900">🔔 Hardware Registration Request</p>
                <p className="text-sm text-gray-600 mt-1">{latest.message}</p>
                <Link
                  to="/registration-requests"
                  onClick={() => toast.dismiss(t.id)}
                  className="inline-block mt-2 text-xs bg-blue-600 text-white px-3 py-1.5 rounded-lg font-medium hover:bg-blue-700"
                >
                  Enroll Student Now →
                </Link>
              </div>
            ), { duration: 10000 })
          } else if (latest.severity === 'error') {
            toast.error(latest.title)
          } else if (latest.severity === 'warning') {
            toast(latest.title, { icon: '⚠️' })
          } else {
            toast.success(latest.title)
          }
        }
      }
    } catch {}
  }

  useEffect(() => {
    pollNotifications()
    const timer = setInterval(pollNotifications, 5000)
    return () => clearInterval(timer)
  }, [])

  useWebSocket('/ws/notifications/', (data) => {
    setUnreadCount(c => c + 1)
    if (data.severity === 'error') toast.error(data.title)
    else if (data.severity === 'warning') toast(data.title, { icon: '⚠️' })
    else toast.success(data.title)
  })

  return (
    <div className="min-h-screen bg-gray-50">
      <Sidebar unreadCount={unreadCount} />
      <div className="lg:pl-64">
        {/* Top bar */}
        <header className="sticky top-0 z-20 bg-white border-b border-gray-200 px-6 py-3 flex items-center justify-between">
          <div className="relative max-w-sm w-full hidden md:block">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 w-4 h-4" />
            <input placeholder="Search students, attendance..." className="pl-9 pr-4 py-1.5 w-full border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 bg-gray-50" />
          </div>
          <div className="flex items-center gap-3 ml-auto">
            <Link to="/notifications" className="relative p-2 hover:bg-gray-100 rounded-lg">
              <Bell className="w-5 h-5 text-gray-600" />
              {unreadCount > 0 && (
                <span className="absolute top-1 right-1 w-2 h-2 bg-red-500 rounded-full" />
              )}
            </Link>
          </div>
        </header>

        {/* Global Pending Hardware Registration Banner */}
        {pendingRegCount > 0 && (
          <div className="bg-amber-500 text-white px-6 py-2.5 flex items-center justify-between text-sm shadow-md animate-pulse">
            <div className="flex items-center gap-2 font-medium">
              <Bell className="w-5 h-5 flex-shrink-0" />
              <span>Registration button pressed on Pico W! Student waiting to be enrolled.</span>
            </div>
            <Link to="/registration-requests" className="bg-white text-amber-900 font-bold px-3 py-1 rounded-lg text-xs hover:bg-amber-100 shadow-sm ml-4 flex-shrink-0">
              Enroll Student Now →
            </Link>
          </div>
        )}

        <main className="p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

