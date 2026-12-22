import React, { useMemo, useState } from 'react'
import {
  LayoutGrid,
  Columns3,
  Filter,
  MapPin,
  Clock,
  Users,
  FlaskConical,
  BookOpen,
  History,
  X,
  Coffee,
  AlertTriangle,
} from 'lucide-react'
import { Avatar, StatusBadge } from '../components/ui'

export default function TimetableView({ entities, entries, activeConstraints, disruptions = [] }) {
  const [viewMode, setViewMode] = useState('week') // 'week' | 'day'
  const [filterType, setFilterType] = useState('class') // 'class' | 'faculty' | 'room'
  const [selectedId, setSelectedId] = useState(() => entities?.classes?.[0]?.id || 1)
  const [selectedDayId, setSelectedDayId] = useState(1)
  const [statusFilter, setStatusFilter] = useState('all')
  const [activeEntry, setActiveEntry] = useState(null)

  const days = entities?.days || []
  const slots = entities?.time_slots || []
  const classes = entities?.classes || []
  const faculty = entities?.faculty || []
  const rooms = entities?.rooms || []

  // Keep selectedId valid when switching filterType
  function handleFilterTypeChange(type) {
    setFilterType(type)
    if (type === 'class' && classes.length) setSelectedId(classes[0].id)
    if (type === 'faculty' && faculty.length) setSelectedId(faculty[0].id)
    if (type === 'room' && rooms.length) setSelectedId(rooms[0].id)
  }

  const filteredEntries = useMemo(() => {
    return entries.filter((e) => {
      if (statusFilter !== 'all' && e.status !== statusFilter) return false
      if (viewMode === 'week') {
        if (filterType === 'class') return e.class_id === Number(selectedId)
        if (filterType === 'faculty') return e.faculty_id === Number(selectedId)
        if (filterType === 'room') return e.room_id === Number(selectedId)
      } else {
        return e.day_id === Number(selectedDayId)
      }
      return true
    })
  }, [entries, viewMode, filterType, selectedId, selectedDayId, statusFilter])

  const entryMapWeek = useMemo(() => {
    const map = {}
    filteredEntries.forEach((e) => {
      map[`${e.day_id}-${e.slot_id}`] = e
    })
    return map
  }, [filteredEntries])

  const entryMapDay = useMemo(() => {
    const map = {}
    filteredEntries.forEach((e) => {
      map[`${e.class_id}-${e.slot_id}`] = e
    })
    return map
  }, [filteredEntries])

  // Check if a resource is blocked by an active disruption in a given (day, slot)
  function isBlocked(dayId, slotId, classId = null) {
    return (activeConstraints || []).find((c) => {
      if (c.day_id && c.day_id !== dayId) return false
      if (c.slot_ids?.length && !c.slot_ids.includes(slotId)) return false
      if (viewMode === 'week' && !classId) {
        if (filterType === 'faculty' && c.faculty_id === Number(selectedId)) return true
        if (filterType === 'room' && c.room_id === Number(selectedId)) return true
      }
      return false
    })
  }

  const entityOptions =
    filterType === 'class' ? classes : filterType === 'faculty' ? faculty : rooms

  function renderSlotCard(entry) {
    if (!entry) return null
    const borderAccent =
      entry.status === 'recovered'
        ? 'border-l-4 border-l-emerald-500 bg-emerald-50/50 border-emerald-200 hover:bg-emerald-50'
        : entry.status === 'rescheduled'
        ? 'border-l-4 border-l-amber-500 bg-amber-50/60 border-amber-200 hover:bg-amber-50'
        : entry.status === 'cancelled'
        ? 'border-l-4 border-l-rose-500 bg-rose-50/60 border-rose-200 opacity-75'
        : entry.session_type === 'lab'
        ? 'border-l-4 border-l-violet-500 bg-violet-50/30 border-slate-200 hover:border-violet-300'
        : 'border-l-4 border-l-blue-500 bg-white border-slate-200 hover:border-blue-300'

    return (
      <button
        type="button"
        onClick={() => setActiveEntry(entry)}
        className={`w-full h-full min-h-[88px] p-2.5 rounded-xl border text-left transition shadow-[0_1px_2px_rgba(15,23,42,0.03)] hover:shadow-md cursor-pointer flex flex-col justify-between ${borderAccent}`}
      >
        <div>
          <div className="flex items-start justify-between gap-1">
            <span
              className={`text-xs font-bold leading-snug ${
                entry.status === 'cancelled' ? 'line-through text-rose-700' : 'text-slate-900'
              }`}
            >
              {entry.subject_short}
            </span>
            {entry.session_type === 'lab' ? (
              <FlaskConical className="w-3.5 h-3.5 text-violet-600 shrink-0 mt-0.5" />
            ) : (
              <BookOpen className="w-3 h-3 text-blue-500 shrink-0 mt-0.5 opacity-60" />
            )}
          </div>
          <div className="text-[11px] text-slate-600 mt-1 truncate">
            {filterType === 'faculty' && viewMode === 'week'
              ? entry.class_code
              : entry.faculty_name}
          </div>
        </div>
        <div className="flex items-center justify-between flex-wrap gap-1 mt-2 pt-1.5 border-t border-slate-200/60">
          <span className="inline-flex items-center gap-1 font-mono text-[10px] font-semibold text-slate-700 whitespace-nowrap shrink-0">
            <MapPin className="w-2.5 h-2.5 text-slate-400 shrink-0" />
            {entry.room_code}
          </span>
          {entry.status !== 'normal' ? (
            <span
              className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wide whitespace-nowrap shrink-0 ${
                entry.status === 'recovered'
                  ? 'bg-emerald-200/80 text-emerald-900'
                  : entry.status === 'rescheduled'
                  ? 'bg-amber-200/80 text-amber-900'
                  : 'bg-rose-200/80 text-rose-900'
              }`}
            >
              {entry.status === 'recovered' ? 'Rescued' : entry.status === 'rescheduled' ? 'Moved' : 'Off'}
            </span>
          ) : entry.batch_label !== 'All' ? (
            <span className="text-[9px] font-medium text-violet-700 bg-violet-100 px-1.5 py-0.5 rounded whitespace-nowrap shrink-0">
              {entry.batch_label}
            </span>
          ) : null}
        </div>
      </button>
    )
  }

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          {/* View mode toggle */}
          <div className="flex items-center bg-slate-100 p-1 rounded-xl">
            <button
              onClick={() => setViewMode('week')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                viewMode === 'week'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <LayoutGrid className="w-3.5 h-3.5" />
              Weekly Grid
            </button>
            <button
              onClick={() => setViewMode('day')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                viewMode === 'day'
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Columns3 className="w-3.5 h-3.5" />
              All Classes (Day)
            </button>
          </div>

          {viewMode === 'week' ? (
            <>
              <select
                value={filterType}
                onChange={(e) => handleFilterTypeChange(e.target.value)}
                className="px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              >
                <option value="class">By Class / Division</option>
                <option value="faculty">By Faculty</option>
                <option value="room">By Room / Lab</option>
              </select>
              <select
                value={selectedId}
                onChange={(e) => setSelectedId(Number(e.target.value))}
                className="px-3 py-2 rounded-xl border border-slate-300 bg-white text-xs font-bold text-slate-900 min-w-[190px] focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              >
                {entityOptions.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {filterType === 'class'
                      ? `${opt.code} (${opt.strength} students)`
                      : filterType === 'faculty'
                      ? opt.name
                      : `${opt.code} — ${opt.name}`}
                  </option>
                ))}
              </select>
            </>
          ) : (
            <div className="flex items-center gap-1.5 flex-wrap">
              {days.map((d) => (
                <button
                  key={d.id}
                  onClick={() => setSelectedDayId(d.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition cursor-pointer ${
                    selectedDayId === d.id
                      ? 'bg-slate-900 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {d.name}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          <Filter className="w-3.5 h-3.5 text-slate-400" />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700"
          >
            <option value="all">All Statuses</option>
            <option value="normal">Normal Only</option>
            <option value="recovered">Recovered Only</option>
            <option value="rescheduled">Rescheduled Only</option>
            <option value="cancelled">Cancelled Only</option>
          </select>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-4 px-1 text-[11px] font-medium text-slate-600">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-blue-500" /> Lecture
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-violet-500" /> Lab Session
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-emerald-500" /> Recovered (Substitute / Room Swap)
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-amber-500" /> Rescheduled Slot
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-2.5 h-2.5 rounded-sm bg-rose-500" /> Blocked / Cancelled
        </span>
      </div>

      {/* Timetable Grid */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full min-w-[900px] border-collapse">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200">
              <th className="w-[130px] px-3 py-3 text-left text-[11px] font-bold uppercase tracking-wider text-slate-500 sticky left-0 bg-slate-50 z-10 border-r border-slate-200">
                Time Slot
              </th>
              {(viewMode === 'week' ? days : classes).map((col) => (
                <th
                  key={col.id}
                  className="px-3 py-3 text-left text-xs font-bold text-slate-800 border-r last:border-r-0 border-slate-200/70"
                >
                  {viewMode === 'week' ? (
                    <span>{col.name}</span>
                  ) : (
                    <div>
                      <div className="font-mono">{col.code}</div>
                      <div className="text-[10px] font-normal text-slate-500">
                        {col.strength} students · {col.semester}
                      </div>
                    </div>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {slots.map((slot) => (
              <React.Fragment key={slot.id}>
                {/* Visual break dividers */}
                {slot.period_no === 3 && (
                  <tr className="bg-slate-50/90">
                    <td
                      colSpan={1 + (viewMode === 'week' ? days.length : classes.length)}
                      className="px-4 py-1.5 text-[11px] font-semibold text-slate-400 text-center tracking-wide"
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <Coffee className="w-3.5 h-3.5" />
                        Short Break · 11:00 AM – 11:15 AM
                      </span>
                    </td>
                  </tr>
                )}
                {slot.period_no === 5 && (
                  <tr className="bg-slate-50/90">
                    <td
                      colSpan={1 + (viewMode === 'week' ? days.length : classes.length)}
                      className="px-4 py-1.5 text-[11px] font-semibold text-slate-400 text-center tracking-wide"
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <Coffee className="w-3.5 h-3.5" />
                        Lunch Break · 1:15 PM – 2:00 PM
                      </span>
                    </td>
                  </tr>
                )}

                <tr>
                  <td className="px-3 py-3 align-top sticky left-0 bg-white z-10 border-r border-slate-200">
                    <div className="text-[10px] font-bold uppercase text-slate-400">
                      Period {slot.period_no}
                    </div>
                    <div className="font-mono text-xs font-semibold text-slate-800 mt-0.5">
                      {slot.label}
                    </div>
                    <div className="text-[10px] text-slate-400 mt-0.5 capitalize">
                      {slot.part_of_day}
                    </div>
                  </td>

                  {(viewMode === 'week' ? days : classes).map((col) => {
                    const entry =
                      viewMode === 'week'
                        ? entryMapWeek[`${col.id}-${slot.id}`]
                        : entryMapDay[`${col.id}-${slot.id}`]
                    const blocked = viewMode === 'week' ? isBlocked(col.id, slot.id) : null
                    return (
                      <td
                        key={col.id}
                        className="p-2 align-top border-r last:border-r-0 border-slate-100 w-[18%]"
                      >
                        {entry ? (
                          renderSlotCard(entry)
                        ) : blocked ? (
                          <div className="h-full min-h-[88px] rounded-xl border border-dashed border-rose-300 bg-rose-50/60 p-2.5 flex flex-col justify-center items-center text-center">
                            <AlertTriangle className="w-4 h-4 text-rose-500 mb-1" />
                            <span className="text-[10px] font-bold text-rose-700 uppercase">
                              Unavailable
                            </span>
                            <span className="text-[10px] text-rose-600 line-clamp-2 mt-0.5">
                              {blocked.reason}
                            </span>
                          </div>
                        ) : (
                          <div className="h-full min-h-[88px] rounded-xl border border-dashed border-slate-200/70 bg-slate-50/40 flex items-center justify-center text-[10px] text-slate-300 font-medium">
                            Free
                          </div>
                        )}
                      </td>
                    )
                  })}
                </tr>
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>

      {/* Slot Detail Slide-Over Drawer */}
      {activeEntry && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 backdrop-blur-[1px]"
          onClick={() => setActiveEntry(null)}
        >
          <div
            className="w-full max-w-md bg-white h-full shadow-2xl border-l border-slate-200 p-6 overflow-y-auto animate-slide-in-right"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 mb-5">
              <div>
                <div className="flex items-center gap-2 mb-1.5">
                  <span className="px-2 py-0.5 rounded bg-slate-900 text-white font-mono text-xs font-semibold">
                    {activeEntry.class_code}
                  </span>
                  <StatusBadge status={activeEntry.status} />
                </div>
                <h3 className="text-lg font-extrabold text-slate-900">
                  {activeEntry.subject_name}
                </h3>
                <p className="text-xs text-slate-500 mt-0.5 font-mono">
                  {activeEntry.subject_code} · {activeEntry.session_type.toUpperCase()}
                  {activeEntry.batch_label !== 'All' ? ` · ${activeEntry.batch_label}` : ''}
                </p>
              </div>
              <button
                onClick={() => setActiveEntry(null)}
                className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 hover:text-slate-800 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-3">
                <div className="flex items-center gap-3">
                  <Avatar
                    initials={activeEntry.faculty_initials}
                    color={activeEntry.faculty_color}
                    size="md"
                  />
                  <div>
                    <div className="text-xs text-slate-500">Assigned Faculty</div>
                    <div className="text-sm font-bold text-slate-900">
                      {activeEntry.faculty_name}
                    </div>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3 pt-2 border-t border-slate-200/70 text-xs">
                  <div>
                    <div className="text-slate-400 flex items-center gap-1 mb-0.5">
                      <Clock className="w-3 h-3" /> Day &amp; Time
                    </div>
                    <div className="font-semibold text-slate-800">
                      {activeEntry.day_name}
                    </div>
                    <div className="text-slate-600 font-mono text-[11px]">
                      {activeEntry.slot_display}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-400 flex items-center gap-1 mb-0.5">
                      <MapPin className="w-3 h-3" /> Room / Venue
                    </div>
                    <div className="font-semibold text-slate-800 font-mono">
                      {activeEntry.room_code}
                    </div>
                    <div className="text-slate-600 text-[11px]">
                      {activeEntry.room_name} ({activeEntry.room_capacity} seats)
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-400 flex items-center gap-1 mb-0.5">
                      <Users className="w-3 h-3" /> Strength
                    </div>
                    <div className="font-semibold text-slate-800">
                      {activeEntry.student_count} students
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-400 mb-0.5">Building</div>
                    <div className="font-semibold text-slate-800">
                      {activeEntry.room_building}, F{activeEntry.room_floor}
                    </div>
                  </div>
                </div>
              </div>

              {activeEntry.status !== 'normal' && (() => {
                const stackedHistory = disruptions
                  .filter((d) => d.status === 'active')
                  .flatMap((d) =>
                    (d.changes || [])
                      .filter((ch) => ch.entry_id === activeEntry.id)
                      .map((ch) => ({ ...ch, disruption_code: d.code, applied_at: d.created_at }))
                  )
                  .sort((a, b) => a.id - b.id)

                return (
                  <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 text-xs font-bold text-emerald-900">
                        <History className="w-4 h-4 text-emerald-600" />
                        Recovery Audit Trail
                      </div>
                      {stackedHistory.length > 1 && (
                        <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-200 text-[10px] font-bold">
                          {stackedHistory.length} stacked steps
                        </span>
                      )}
                    </div>
                    {stackedHistory.length > 0 ? (
                      <div className="space-y-2">
                        {stackedHistory.map((step) => (
                          <div key={step.id} className="p-2.5 rounded-lg bg-white/80 border border-emerald-200/80 text-[11px] space-y-0.5">
                            <div className="flex items-center justify-between font-bold text-emerald-950">
                              <span className="font-mono">{step.disruption_code}</span>
                              <span className="text-[10px] font-semibold text-emerald-700 uppercase">
                                {step.action.replace('_', ' ')}
                              </span>
                            </div>
                            <div className="text-slate-700">
                              {step.prev_faculty_name} ({step.prev_room_code}) → <strong>{step.new_faculty_name} ({step.new_room_code})</strong>
                            </div>
                            {(step.prev_day_name !== step.new_day_name || step.prev_slot_label !== step.new_slot_label) && (
                              <div className="text-amber-800 font-mono text-[10px]">
                                Moved: {step.prev_day_name} {step.prev_slot_label} → {step.new_day_name} {step.new_slot_label}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    ) : (
                      <p className="text-xs text-emerald-800 font-medium">
                        {activeEntry.recovery_note || 'Recovered via ClassRescue'}
                      </p>
                    )}
                    <div className="text-[11px] text-emerald-800/80 pt-2 border-t border-emerald-200/70 space-y-1">
                      <div>
                        <strong>Baseline Day/Slot:</strong> {activeEntry.orig_day_name} ·{' '}
                        {activeEntry.orig_slot_display}
                      </div>
                      <div>
                        <strong>Baseline Faculty:</strong> {activeEntry.orig_faculty_name}
                      </div>
                      <div>
                        <strong>Baseline Room:</strong> {activeEntry.orig_room_code} ({activeEntry.orig_room_name})
                      </div>
                    </div>
                  </div>
                )
              })()}

              {activeEntry.room_equipment?.length > 0 && (
                <div>
                  <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">
                    Room Equipment Tags
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {activeEntry.room_equipment.map((eq) => (
                      <span
                        key={eq}
                        className="px-2.5 py-1 rounded-lg bg-slate-100 text-slate-700 text-xs font-mono"
                      >
                        {eq}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
