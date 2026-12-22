import React, { useState } from 'react'
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts'
import { Users, MapPin, ShieldCheck, AlertTriangle, FlaskConical, Building2 } from 'lucide-react'
import { Avatar } from '../components/ui'

export default function AnalyticsView({ dashboard, entities }) {
  const [directoryTab, setDirectoryTab] = useState('faculty')

  if (!dashboard) return null
  const { kpis, faculty_workload, room_utilization, day_breakdown, active_constraints } = dashboard
  const faculty = entities?.faculty || []
  const rooms = entities?.rooms || []

  const blockedFacIds = new Set(active_constraints.filter((c) => c.faculty_id).map((c) => c.faculty_id))
  const blockedRoomIds = new Set(active_constraints.filter((c) => c.room_id).map((c) => c.room_id))

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-extrabold text-slate-900">Analytics &amp; Campus Resources</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          Live faculty teaching load, room utilization, and availability status across JSPM&apos;s RSCOE Computer Engineering.
        </p>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Total Sessions</div>
          <div className="text-2xl font-extrabold text-slate-900 mt-1">{kpis.total_sessions}</div>
          <div className="text-xs text-slate-500 mt-0.5">{kpis.normal_sessions} unchanged</div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Sessions Rescued</div>
          <div className="text-2xl font-extrabold text-emerald-700 mt-1">
            {kpis.recovered_sessions + kpis.rescheduled_sessions}
          </div>
          <div className="text-xs text-slate-500 mt-0.5">
            {kpis.recovered_sessions} same-slot · {kpis.rescheduled_sessions} rescheduled
          </div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Announcements</div>
          <div className="text-2xl font-extrabold text-blue-700 mt-1">{kpis.announcements_generated}</div>
          <div className="text-xs text-slate-500 mt-0.5">Ready across 3 channels</div>
        </div>
        <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">Verification Score</div>
          <div className="text-2xl font-extrabold text-emerald-700 mt-1 flex items-center gap-1.5">
            <ShieldCheck className="w-5 h-5" />
            {kpis.conflict_free_score}%
          </div>
          <div className="text-xs text-slate-500 mt-0.5">{kpis.hard_conflicts} hard conflicts</div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
          <h3 className="text-sm font-bold text-slate-900">Faculty Weekly Load (Baseline vs Current)</h3>
          <p className="text-xs text-slate-500 mb-4">Tracks substitute assignments so workload stays balanced.</p>
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={faculty_workload} margin={{ top: 5, right: 10, left: -18, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis dataKey="initials" tick={{ fontSize: 11, fill: '#475569' }} />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: '1px solid #e2e8f0',
                    fontSize: 12,
                    boxShadow: '0 4px 12px rgba(15,23,42,0.08)',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="baseline" name="Baseline" fill="#cbd5e1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="current" name="Current Live" fill="#2563eb" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
          <h3 className="text-sm font-bold text-slate-900">Room &amp; Lab Utilization (Sessions / Week)</h3>
          <p className="text-xs text-slate-500 mb-4">Shows classroom vs lab load out of 35 weekly periods.</p>
          <div className="h-[270px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={room_utilization} margin={{ top: 5, right: 10, left: -18, bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                <XAxis
                  dataKey="code"
                  tick={{ fontSize: 10, fill: '#475569' }}
                  angle={-25}
                  textAnchor="end"
                  height={48}
                />
                <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
                <Tooltip
                  contentStyle={{
                    borderRadius: 12,
                    border: '1px solid #e2e8f0',
                    fontSize: 12,
                    boxShadow: '0 4px 12px rgba(15,23,42,0.08)',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="baseline" name="Baseline" fill="#e2e8f0" radius={[4, 4, 0, 0]} />
                <Bar dataKey="sessions" name="Current Live" fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Day-wise status breakdown */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
        <h3 className="text-sm font-bold text-slate-900">Day-Wise Schedule Health</h3>
        <p className="text-xs text-slate-500 mb-4">Stacked distribution of unchanged, recovered, and cancelled sessions.</p>
        <div className="h-[200px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={day_breakdown} margin={{ top: 5, right: 10, left: -18, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
              <XAxis dataKey="day_name" tick={{ fontSize: 12, fill: '#334155' }} />
              <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
              <Tooltip
                contentStyle={{
                  borderRadius: 12,
                  border: '1px solid #e2e8f0',
                  fontSize: 12,
                }}
              />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="normal" name="Unchanged" stackId="a" fill="#3b82f6" />
              <Bar dataKey="recovered" name="Recovered / Moved" stackId="a" fill="#10b981" />
              <Bar dataKey="cancelled" name="Cancelled" stackId="a" fill="#f43f5e" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Faculty & Room Directory */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-100 flex items-center justify-between gap-3">
          <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
            <button
              onClick={() => setDirectoryTab('faculty')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition ${
                directoryTab === 'faculty'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Users className="w-3.5 h-3.5" />
              Faculty ({faculty.length})
            </button>
            <button
              onClick={() => setDirectoryTab('rooms')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer transition ${
                directoryTab === 'rooms'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <MapPin className="w-3.5 h-3.5" />
              Rooms &amp; Labs ({rooms.length})
            </button>
          </div>
        </div>

        {directoryTab === 'faculty' ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 p-5">
            {faculty.map((f) => {
              const isBlocked = blockedFacIds.has(f.id)
              const wl = faculty_workload.find((w) => w.id === f.id)
              return (
                <div
                  key={f.id}
                  className={`p-3.5 rounded-xl border ${
                    isBlocked ? 'bg-rose-50/50 border-rose-200' : 'bg-slate-50/60 border-slate-200'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <Avatar initials={f.initials} color={f.avatar_color} size="sm" />
                      <div className="min-w-0">
                        <div className="text-xs font-bold text-slate-900 truncate">{f.name}</div>
                        <div className="text-[11px] text-slate-500 truncate">{f.department}</div>
                      </div>
                    </div>
                    {isBlocked && (
                      <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 text-[10px] font-bold shrink-0">
                        <AlertTriangle className="w-2.5 h-2.5" />
                        Disrupted
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1 mt-2.5">
                    {(f.qualified_subjects || []).map((s) => (
                      <span
                        key={s}
                        className="px-1.5 py-0.5 rounded bg-white border border-slate-200 font-mono text-[10px] text-slate-600"
                      >
                        {s}
                      </span>
                    ))}
                  </div>
                  <div className="text-[11px] text-slate-500 mt-2.5 pt-2 border-t border-slate-200/70 flex justify-between">
                    <span>Weekly Load</span>
                    <span className="font-mono font-semibold text-slate-800">
                      {wl?.current ?? 0} sessions
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 p-5">
            {rooms.map((r) => {
              const isBlocked = blockedRoomIds.has(r.id)
              const ru = room_utilization.find((x) => x.id === r.id)
              return (
                <div
                  key={r.id}
                  className={`p-3.5 rounded-xl border ${
                    isBlocked ? 'bg-rose-50/50 border-rose-200' : 'bg-slate-50/60 border-slate-200'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-1.5">
                        {r.room_type === 'lab' ? (
                          <FlaskConical className="w-3.5 h-3.5 text-violet-600" />
                        ) : (
                          <Building2 className="w-3.5 h-3.5 text-blue-600" />
                        )}
                        <span className="font-mono text-xs font-bold text-slate-900">{r.code}</span>
                      </div>
                      <div className="text-[11px] text-slate-500 mt-0.5">{r.name}</div>
                    </div>
                    {isBlocked ? (
                      <span className="px-1.5 py-0.5 rounded bg-rose-100 text-rose-700 text-[10px] font-bold">
                        Blocked
                      </span>
                    ) : (
                      <span className="px-1.5 py-0.5 rounded bg-white border border-slate-200 text-[10px] font-mono text-slate-600">
                        {r.capacity} seats
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1 mt-2.5">
                    {(r.equipment || []).map((eq) => (
                      <span
                        key={eq}
                        className="px-1.5 py-0.5 rounded bg-white border border-slate-200 font-mono text-[10px] text-slate-600"
                      >
                        {eq}
                      </span>
                    ))}
                  </div>
                  <div className="text-[11px] text-slate-500 mt-2.5 pt-2 border-t border-slate-200/70 flex justify-between">
                    <span>{r.building}, F{r.floor}</span>
                    <span className="font-mono font-semibold text-slate-800">
                      {ru?.utilization_pct ?? 0}% used
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}
