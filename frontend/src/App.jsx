import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { Toaster } from 'react-hot-toast'
import { AuthProvider, useAuth } from './contexts/AuthContext'
import AppLayout from './components/layout/AppLayout'
import LoginPage from './pages/LoginPage'
import Dashboard from './pages/Dashboard'
import StudentsPage from './pages/StudentsPage'
import RegistrationRequestsPage from './pages/RegistrationRequestsPage'
import LiveAttendancePage from './pages/LiveAttendancePage'
import SectionAttendancePage from './pages/SectionAttendancePage'
import StudentAttendancePage from './pages/StudentAttendancePage'
import QRAccessPage from './pages/QRAccessPage'
import ReportsPage from './pages/ReportsPage'
import NotificationsPage from './pages/NotificationsPage'
import DevicesPage from './pages/DevicesPage'
import SettingsPage from './pages/SettingsPage'
import StudentPortalPage from './pages/StudentPortalPage'
import StudentDirectAttendancePage from './pages/StudentDirectAttendancePage'

function RequireAuth({ children, role }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="min-h-screen flex items-center justify-center"><div className="w-8 h-8 border-2 border-blue-200 border-t-blue-600 rounded-full animate-spin" /></div>
  if (!user) return <Navigate to="/login" replace />
  if (role === 'student' && user.role !== 'student') return <Navigate to="/dashboard" replace />
  if (role === 'staff' && user.role === 'student') return <Navigate to="/student" replace />
  return children
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Toaster position="top-right" toastOptions={{ duration: 4000, style: { borderRadius: '12px', fontSize: '14px' } }} />
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/track/:token" element={<StudentDirectAttendancePage />} />
          <Route path="/student/track/:token" element={<StudentDirectAttendancePage />} />
          <Route path="/student" element={<RequireAuth role="student"><StudentPortalPage /></RequireAuth>} />
          <Route path="/" element={<RequireAuth role="staff"><AppLayout /></RequireAuth>}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<Dashboard />} />
            <Route path="students" element={<StudentsPage />} />
            <Route path="registration-requests" element={<RegistrationRequestsPage />} />
            <Route path="attendance" element={<LiveAttendancePage />} />
            <Route path="section-attendance" element={<SectionAttendancePage />} />
            <Route path="student-attendance" element={<StudentAttendancePage />} />
            <Route path="qr-access" element={<QRAccessPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="notifications" element={<NotificationsPage />} />
            <Route path="devices" element={<DevicesPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
