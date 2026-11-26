import { useState, useEffect } from 'react'
import api from '../lib/api'
import toast from 'react-hot-toast'
import { Save, Plus, Trash2 } from 'lucide-react'

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState('attendance')
  const [settings, setSettings] = useState(null)
  const [holidays, setHolidays] = useState([])
  const [sections, setSections] = useState([])
  const [users, setUsers] = useState([])
  const [auditLogs, setAuditLogs] = useState([])
  const [loading, setLoading] = useState(false)
  const [pwForm, setPwForm] = useState({ old_password: '', new_password: '', confirm_password: '' })

  // New holiday form
  const [newHoliday, setNewHoliday] = useState({ date: '', name: '' })
  // New section form
  const [newSection, setNewSection] = useState({ section_name: '', class_year: '', academic_session: 1 })
  // New user form
  const [newUser, setNewUser] = useState({ username: '', email: '', first_name: '', last_name: '', password: '', confirm_password: '', role: 'teacher' })

  useEffect(() => {
    api.get('/auth/settings/').then(r => setSettings(r.data))
    api.get('/auth/holidays/').then(r => setHolidays(r.data.results || r.data))
    api.get('/students/sections/').then(r => setSections(r.data.results || r.data))
    api.get('/auth/users/').then(r => setUsers(r.data.results || r.data))
    api.get('/auth/audit-logs/').then(r => setAuditLogs(r.data.results || r.data))
  }, [])

  const saveSettings = async () => {
    setLoading(true)
    try {
      await api.put('/auth/settings/', settings)
      toast.success('Settings saved')
    } catch { toast.error('Failed to save') } finally { setLoading(false) }
  }

  const changePassword = async (e) => {
    e.preventDefault()
    if (pwForm.new_password !== pwForm.confirm_password) { toast.error('Passwords do not match'); return }
    try {
      await api.post('/auth/change-password/', pwForm)
      toast.success('Password changed')
      setPwForm({ old_password: '', new_password: '', confirm_password: '' })
    } catch (err) { toast.error(err.response?.data?.error || 'Failed') }
  }

  const addHoliday = async () => {
    if (!newHoliday.date || !newHoliday.name) return
    try {
      const res = await api.post('/auth/holidays/', newHoliday)
      setHolidays(prev => [...prev, res.data])
      setNewHoliday({ date: '', name: '' })
      toast.success('Holiday added')
    } catch { toast.error('Failed to add holiday') }
  }

  const deleteHoliday = async (id) => {
    await api.delete(`/auth/holidays/${id}/`)
    setHolidays(prev => prev.filter(h => h.id !== id))
    toast.success('Holiday removed')
  }

  const addSection = async () => {
    try {
      const res = await api.post('/students/sections/', newSection)
      setSections(prev => [...prev, res.data])
      setNewSection({ section_name: '', class_year: '', academic_session: 1 })
      toast.success('Section added')
    } catch (err) { toast.error(Object.values(err.response?.data || {}).flat().join(', ') || 'Error') }
  }

  const addUser = async (e) => {
    e.preventDefault()
    try {
      const res = await api.post('/auth/users/', newUser)
      setUsers(prev => [...prev, res.data])
      setNewUser({ username: '', email: '', first_name: '', last_name: '', password: '', confirm_password: '', role: 'teacher' })
      toast.success('User created')
    } catch (err) { toast.error(Object.values(err.response?.data || {}).flat().join(', ') || 'Error') }
  }

  const TABS = [
    { key: 'attendance', label: 'Attendance Settings' },
    { key: 'holidays', label: 'Holidays' },
    { key: 'sections', label: 'Sections' },
    { key: 'users', label: 'Manage Users' },
    { key: 'password', label: 'Change Password' },
    { key: 'audit', label: 'Audit Logs' },
  ]

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
        <p className="text-gray-500 text-sm mt-1">System configuration and administration</p>
      </div>

      {/* Tab nav */}
      <div className="flex gap-1 bg-gray-100 p-1 rounded-xl flex-wrap">
        {TABS.map(t => (
          <button key={t.key} onClick={() => setActiveTab(t.key)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${activeTab === t.key ? 'bg-white text-blue-600 shadow-sm' : 'text-gray-600 hover:text-gray-900'}`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Attendance Settings */}
      {activeTab === 'attendance' && settings && (
        <div className="card space-y-6 max-w-xl">
          <h2 className="font-semibold text-gray-900">Attendance Time Rules (IST)</h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">IN Time Cutoff</label>
              <input type="time" className="input-field" value={settings.in_time_cutoff} onChange={e => setSettings({ ...settings, in_time_cutoff: e.target.value })} />
              <p className="text-xs text-gray-400 mt-1">Scans before this time = IN; after = OUT</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Late Arrival Threshold</label>
              <input type="time" className="input-field" value={settings.late_arrival_threshold} onChange={e => setSettings({ ...settings, late_arrival_threshold: e.target.value })} />
              <p className="text-xs text-gray-400 mt-1">Students arriving after this time are marked Late</p>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Half Day Threshold</label>
              <input type="time" className="input-field" value={settings.half_day_threshold} onChange={e => setSettings({ ...settings, half_day_threshold: e.target.value })} />
              <p className="text-xs text-gray-400 mt-1">Students leaving before this time are marked Half Day</p>
            </div>
          </div>
          <button onClick={saveSettings} disabled={loading} className="btn-primary"><Save className="w-4 h-4" /> Save Settings</button>
        </div>
      )}

      {/* Holidays */}
      {activeTab === 'holidays' && (
        <div className="card space-y-4">
          <h2 className="font-semibold text-gray-900">Holiday Calendar</h2>
          <div className="flex gap-3 flex-wrap">
            <input type="date" className="input-field w-auto" value={newHoliday.date} onChange={e => setNewHoliday({ ...newHoliday, date: e.target.value })} />
            <input className="input-field flex-1 min-w-48" placeholder="Holiday name" value={newHoliday.name} onChange={e => setNewHoliday({ ...newHoliday, name: e.target.value })} />
            <button onClick={addHoliday} className="btn-primary"><Plus className="w-4 h-4" /> Add</button>
          </div>
          <div className="space-y-2 mt-2">
            {holidays.length === 0 && <p className="text-sm text-gray-400">No holidays configured</p>}
            {holidays.map(h => (
              <div key={h.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                <div>
                  <span className="font-medium text-gray-900 text-sm">{h.name}</span>
                  <span className="text-gray-400 text-xs ml-2">· {h.date}</span>
                </div>
                <button onClick={() => deleteHoliday(h.id)} className="text-red-500 hover:text-red-700 p-1"><Trash2 className="w-4 h-4" /></button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Sections */}
      {activeTab === 'sections' && (
        <div className="card space-y-4">
          <h2 className="font-semibold text-gray-900">Manage Sections</h2>
          <div className="flex gap-3 flex-wrap">
            <input className="input-field w-32" placeholder="Section (e.g. CSE-A)" value={newSection.section_name} onChange={e => setNewSection({ ...newSection, section_name: e.target.value })} />
            <input className="input-field w-36" placeholder="Class Year" value={newSection.class_year} onChange={e => setNewSection({ ...newSection, class_year: e.target.value })} />
            <button onClick={addSection} className="btn-primary"><Plus className="w-4 h-4" /> Add Section</button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead><tr><th className="table-th">Section</th><th className="table-th">Class Year</th><th className="table-th">Students</th></tr></thead>
              <tbody>
                {sections.map(s => (
                  <tr key={s.id} className="hover:bg-gray-50">
                    <td className="table-td font-medium">{s.section_name}</td>
                    <td className="table-td">{s.class_year}</td>
                    <td className="table-td">{s.student_count ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Users */}
      {activeTab === 'users' && (
        <div className="space-y-6">
          <div className="card">
            <h2 className="font-semibold text-gray-900 mb-4">Create User</h2>
            <form onSubmit={addUser} className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div><label className="block text-sm font-medium text-gray-700 mb-1">First Name</label><input className="input-field" value={newUser.first_name} onChange={e => setNewUser({ ...newUser, first_name: e.target.value })} required /></div>
              <div><label className="block text-sm font-medium text-gray-700 mb-1">Last Name</label><input className="input-field" value={newUser.last_name} onChange={e => setNewUser({ ...newUser, last_name: e.target.value })} /></div>
              <div><label className="block text-sm font-medium text-gray-700 mb-1">Username</label><input className="input-field" value={newUser.username} onChange={e => setNewUser({ ...newUser, username: e.target.value })} required /></div>
              <div><label className="block text-sm font-medium text-gray-700 mb-1">Email</label><input type="email" className="input-field" value={newUser.email} onChange={e => setNewUser({ ...newUser, email: e.target.value })} /></div>
              <div><label className="block text-sm font-medium text-gray-700 mb-1">Role</label>
                <select className="input-field" value={newUser.role} onChange={e => setNewUser({ ...newUser, role: e.target.value })}>
                  <option value="teacher">Teacher</option><option value="admin">Admin</option>
                </select>
              </div>
              <div><label className="block text-sm font-medium text-gray-700 mb-1">Password</label><input type="password" className="input-field" value={newUser.password} onChange={e => setNewUser({ ...newUser, password: e.target.value })} required /></div>
              <div><label className="block text-sm font-medium text-gray-700 mb-1">Confirm Password</label><input type="password" className="input-field" value={newUser.confirm_password} onChange={e => setNewUser({ ...newUser, confirm_password: e.target.value })} required /></div>
              <div className="md:col-span-2"><button type="submit" className="btn-primary"><Plus className="w-4 h-4" /> Create User</button></div>
            </form>
          </div>
          <div className="card">
            <h2 className="font-semibold text-gray-900 mb-4">All Users</h2>
            <table className="w-full">
              <thead><tr><th className="table-th">Name</th><th className="table-th">Username</th><th className="table-th">Role</th><th className="table-th">Status</th></tr></thead>
              <tbody>
                {users.map(u => (
                  <tr key={u.id} className="hover:bg-gray-50">
                    <td className="table-td font-medium">{u.full_name || u.username}</td>
                    <td className="table-td">{u.username}</td>
                    <td className="table-td capitalize"><span className="badge-present">{u.role}</span></td>
                    <td className="table-td">{u.is_active ? <span className="badge-present">Active</span> : <span className="badge-absent">Inactive</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Change Password */}
      {activeTab === 'password' && (
        <div className="card max-w-md">
          <h2 className="font-semibold text-gray-900 mb-4">Change Password</h2>
          <form onSubmit={changePassword} className="space-y-4">
            <div><label className="block text-sm font-medium text-gray-700 mb-1">Current Password</label><input type="password" className="input-field" value={pwForm.old_password} onChange={e => setPwForm({ ...pwForm, old_password: e.target.value })} required /></div>
            <div><label className="block text-sm font-medium text-gray-700 mb-1">New Password</label><input type="password" className="input-field" value={pwForm.new_password} onChange={e => setPwForm({ ...pwForm, new_password: e.target.value })} required /></div>
            <div><label className="block text-sm font-medium text-gray-700 mb-1">Confirm New Password</label><input type="password" className="input-field" value={pwForm.confirm_password} onChange={e => setPwForm({ ...pwForm, confirm_password: e.target.value })} required /></div>
            <button type="submit" className="btn-primary"><Save className="w-4 h-4" /> Update Password</button>
          </form>
        </div>
      )}

      {/* Audit Logs */}
      {activeTab === 'audit' && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-x-auto">
          <div className="p-4 border-b border-gray-100">
            <h2 className="font-semibold text-gray-900">Audit Logs</h2>
          </div>
          <table className="w-full">
            <thead><tr><th className="table-th">Time</th><th className="table-th">User</th><th className="table-th">Action</th><th className="table-th">Table</th><th className="table-th">Record ID</th></tr></thead>
            <tbody>
              {auditLogs.length === 0 ? <tr><td colSpan={5} className="text-center py-8 text-gray-400">No audit logs</td></tr>
                : auditLogs.slice(0, 50).map(l => (
                  <tr key={l.id} className="hover:bg-gray-50">
                    <td className="table-td text-xs">{new Date(l.created_at).toLocaleString('en-IN')}</td>
                    <td className="table-td">{l.user_name}</td>
                    <td className="table-td capitalize"><span className="badge-present">{l.action}</span></td>
                    <td className="table-td">{l.affected_table}</td>
                    <td className="table-td">{l.affected_record_id || '—'}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
