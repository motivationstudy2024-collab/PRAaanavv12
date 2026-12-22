import React from 'react'
import { ShieldCheck, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react'
import { Modal } from './ui'

export default function VerificationModal({ open, onClose, verification }) {
  if (!verification) return null
  const isValid = verification.is_valid

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Deterministic Conflict Audit (HC1–HC8)"
      subtitle="Zero AI dependency — verified directly against live SQLite state and active disruption constraints."
      maxWidth="max-w-2xl"
    >
      <div className="space-y-5">
        <div
          className={`flex items-center justify-between p-4 rounded-xl border ${
            isValid
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-rose-50 border-rose-200 text-rose-900'
          }`}
        >
          <div className="flex items-center gap-3">
            {isValid ? (
              <ShieldCheck className="w-8 h-8 text-emerald-600 shrink-0" />
            ) : (
              <XCircle className="w-8 h-8 text-rose-600 shrink-0" />
            )}
            <div>
              <div className="text-sm font-bold">
                {isValid
                  ? 'All hard scheduling constraints satisfied'
                  : `${verification.hard_conflicts_count} hard conflict(s) detected`}
              </div>
              <div className="text-xs opacity-80 mt-0.5">
                Scanned {verification.total_entries_checked} active weekly sessions across all faculty, rooms, and student divisions.
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="text-2xl font-extrabold font-mono">
              {verification.hard_conflicts_count}
            </div>
            <div className="text-[11px] uppercase tracking-wider font-semibold opacity-75">
              Hard Clashes
            </div>
          </div>
        </div>

        <div>
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
            Hard & Equipment Constraint Rules
          </h4>
          <div className="grid sm:grid-cols-2 gap-2.5">
            {(verification.rules_checked || []).map((rule) => (
              <div
                key={rule.code}
                className={`flex items-center justify-between px-3.5 py-2.5 rounded-xl border text-xs ${
                  rule.passed
                    ? 'bg-white border-slate-200 text-slate-800'
                    : 'bg-rose-50 border-rose-200 text-rose-900'
                }`}
              >
                <div className="flex items-center gap-2 min-w-0">
                  {rule.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-600 shrink-0" />
                  )}
                  <div className="truncate">
                    <span className="font-mono font-semibold text-slate-500 mr-1.5">
                      {rule.code}
                    </span>
                    <span className="font-medium">{rule.name}</span>
                  </div>
                </div>
                {rule.warnings > 0 && (
                  <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-semibold shrink-0 ml-2">
                    {rule.warnings} note
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>

        {verification.conflicts?.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-600 mb-2">
              Blocking Conflicts
            </h4>
            <div className="space-y-2">
              {verification.conflicts.map((c, idx) => (
                <div key={idx} className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs text-rose-900">
                  <span className="font-mono font-bold mr-1.5">{c.rule_code}</span>
                  {c.day_name && <span className="font-semibold">{c.day_name} {c.slot_label}: </span>}
                  {c.description}
                </div>
              ))}
            </div>
          </div>
        )}

        {verification.warnings?.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-700 mb-2">
              Soft Warnings & Advisories ({verification.warnings.length})
            </h4>
            <div className="space-y-2">
              {verification.warnings.map((w, idx) => (
                <div key={idx} className="flex items-start gap-2 p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <span className="font-mono font-bold mr-1.5">{w.rule_code}</span>
                    {w.day_name && <span className="font-semibold">{w.day_name}: </span>}
                    {w.description}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </Modal>
  )
}
