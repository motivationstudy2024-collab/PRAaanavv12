import React, { useState } from 'react'
import {
  RotateCcw,
  Sparkles,
  ArrowRight,
  Clock,
  CheckCircle2,
  History,
  Loader2,
  Layers,
} from 'lucide-react'
import { ActionPill, StatusBadge } from '../components/ui'

export default function DisruptionsView({ disruptions, auditLog, onRollback, onNavigate }) {
  const [rollingBackId, setRollingBackId] = useState(null)

  async function handleRollback(dis) {
    setRollingBackId(dis.id)
    try {
      await onRollback(dis.id)
    } finally {
      setRollingBackId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">Disruptions &amp; Recovery History</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Every stacked disruption is recorded with exact Before → After snapshots and cascade-safe rollback.
          </p>
        </div>
        <button
          onClick={() => onNavigate('rescue')}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold transition cursor-pointer"
        >
          <Sparkles className="w-3.5 h-3.5" />
          Report New Disruption
        </button>
      </div>

      {disruptions.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm">
          <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-3" />
          <h3 className="text-sm font-bold text-slate-800">No disruptions recorded yet</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
            The baseline JSPM&apos;s RSCOE Computer Engineering timetable is currently running clean with zero conflicts. Go to Rescue Desk to test a live recovery scenario.
          </p>
          <button
            onClick={() => onNavigate('rescue')}
            className="mt-4 px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 transition cursor-pointer"
          >
            Open Rescue Desk
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {disruptions.map((dis) => (
            <div
              key={dis.id}
              className={`bg-white rounded-2xl border shadow-sm overflow-hidden ${
                dis.status === 'active' ? 'border-slate-200' : 'border-slate-200 opacity-75'
              }`}
            >
              <div className="px-5 py-4 border-b border-slate-100 bg-slate-50/70 flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2 py-0.5 rounded bg-slate-900 text-white font-mono text-xs font-bold">
                      {dis.code}
                    </span>
                    <StatusBadge status={dis.status} />
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-violet-50 text-violet-700 border border-violet-200 text-[10px] font-semibold">
                      {dis.parser_mode === 'gemini' ? 'Gemini AI' : 'Fallback NLP'}
                    </span>
                    <span className="text-[11px] text-slate-400 inline-flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {dis.created_at}
                    </span>
                  </div>
                  <p className="text-sm font-semibold text-slate-900">
                    &ldquo;{dis.raw_text}&rdquo;
                  </p>
                  <p className="text-xs text-slate-500">
                    {dis.summary} · {dis.recovered_count} recovered
                    {dis.cancelled_count > 0 ? `, ${dis.cancelled_count} cancelled` : ''}
                  </p>
                </div>

                {dis.status === 'active' && (
                  <button
                    onClick={() => handleRollback(dis)}
                    disabled={rollingBackId === dis.id}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-rose-200 hover:bg-rose-50 text-rose-700 text-xs font-semibold transition cursor-pointer shrink-0 disabled:opacity-50"
                  >
                    {rollingBackId === dis.id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <RotateCcw className="w-3.5 h-3.5" />
                    )}
                    Rollback
                  </button>
                )}
              </div>

              {dis.changes?.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-50/40 text-slate-500 uppercase text-[10px] tracking-wider">
                      <tr>
                        <th className="px-5 py-2.5 text-left font-semibold">Class &amp; Subject</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Action</th>
                        <th className="px-4 py-2.5 text-left font-semibold">Before</th>
                        <th className="px-2 py-2.5" />
                        <th className="px-4 py-2.5 text-left font-semibold">After (Verified)</th>
                        <th className="px-4 py-2.5 text-right font-semibold">Score</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {dis.changes.map((ch) => (
                        <tr key={ch.id} className="hover:bg-slate-50/60">
                          <td className="px-5 py-3">
                            <span className="font-mono font-bold text-slate-800 mr-1.5">
                              {ch.class_code}
                            </span>
                            <span className="text-slate-600">{ch.subject_short}</span>
                          </td>
                          <td className="px-4 py-3">
                            <ActionPill action={ch.action} />
                          </td>
                          <td className="px-4 py-3 text-slate-600">
                            <div className="font-medium text-slate-800">{ch.prev_faculty_name}</div>
                            <div className="font-mono text-[11px] text-slate-500">
                              {ch.prev_day_name} {ch.prev_slot_label} · {ch.prev_room_code}
                            </div>
                          </td>
                          <td className="px-2 py-3 text-slate-400">
                            <ArrowRight className="w-3.5 h-3.5" />
                          </td>
                          <td className="px-4 py-3">
                            {ch.action === 'cancel' ? (
                              <span className="font-semibold text-rose-700">Cancelled</span>
                            ) : (
                              <>
                                <div className="font-semibold text-emerald-900">
                                  {ch.new_faculty_name}
                                </div>
                                <div className="font-mono text-[11px] text-emerald-700">
                                  {ch.new_day_name} {ch.new_slot_label} · {ch.new_room_code}
                                </div>
                              </>
                            )}
                          </td>
                          <td className="px-4 py-3 text-right font-mono font-bold text-slate-700">
                            {ch.action === 'cancel' ? '—' : ch.score}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* System Audit Log */}
      {auditLog?.length > 0 && (
        <section className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-100 flex items-center gap-2 text-xs font-bold text-slate-800">
            <History className="w-4 h-4 text-slate-500" />
            Recent Audit Log
          </div>
          <div className="divide-y divide-slate-100">
            {auditLog.slice(0, 8).map((item) => (
              <div key={item.id} className="px-5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <Layers className="w-3.5 h-3.5 text-blue-500 shrink-0" />
                  <span className="text-slate-700">{item.message}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-400">{item.created_at}</span>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
