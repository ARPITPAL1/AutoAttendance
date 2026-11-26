export function StatusBadge({ status, remarks = '' }) {
  const badgeMap = {
    present: 'badge-present',
    absent: 'badge-absent',
    half_day: 'badge-halfday',
    holiday: 'badge-holiday',
  }
  const labelMap = {
    present: 'Present',
    absent: 'Absent',
    half_day: 'Half Day',
    holiday: 'Holiday',
  }
  const isLate = remarks.toLowerCase().includes('late')
  return (
    <div className="flex gap-1 flex-wrap">
      <span className={badgeMap[status] || 'badge-absent'}>{labelMap[status] || status}</span>
      {isLate && <span className="badge-late">Late</span>}
    </div>
  )
}

export function FingerprintBadge({ status }) {
  const map = {
    enrolled: 'badge-present',
    not_enrolled: 'badge-absent',
    pending: 'badge-late',
  }
  const labels = { enrolled: 'Enrolled', not_enrolled: 'Not Enrolled', pending: 'Pending' }
  return <span className={map[status] || 'badge-absent'}>{labels[status] || status}</span>
}

export function OnlineBadge({ online }) {
  return online
    ? <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-800"><span className="w-1.5 h-1.5 bg-emerald-500 rounded-full animate-pulse"></span>Online</span>
    : <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-800"><span className="w-1.5 h-1.5 bg-red-500 rounded-full"></span>Offline</span>
}

