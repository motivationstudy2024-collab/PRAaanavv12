import React from 'react'
import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Sparkles,
  ArrowRightLeft,
  CalendarClock,
  Building2,
  UserCheck,
  ShieldCheck,
  X,
} from 'lucide-react'

export function Avatar({ initials, color = '#2563EB', size = 'md' }) {
  const sizes = {
    xs: 'w-5 h-5 text-[10px]',
    sm: 'w-7 h-7 text-[11px]',
    md: 'w-9 h-9 text-xs',
    lg: 'w-11 h-11 text-sm',
  }
  return (
    <span
      className={`inline-flex items-center justify-center rounded-full font-semibold text-white shrink-0 select-none ${sizes[size] || sizes.md}`}
      style={{ backgroundColor: color }}
    >
      {initials}
    </span>
  )
}

export function ActionPill({ action }) {
  const map = {
    replace_teacher: {
      label: 'Substitute Faculty',
      cls: 'bg-blue-50 text-blue-700 border-blue-200',
      Icon: UserCheck,
    },
    replace_room: {
      label: 'Room Relocated',
      cls: 'bg-emerald-50 text-emerald-700 border-emerald-200',
      Icon: Building2,
    },
    replace_both: {
      label: 'Dual Recovery',
      cls: 'bg-violet-50 text-violet-700 border-violet-200',
      Icon: ArrowRightLeft,
    },
    reschedule_slot: {
      label: 'Rescheduled',
      cls: 'bg-amber-50 text-amber-800 border-amber-200',
      Icon: CalendarClock,
    },
    cancel: {
      label: 'Cancelled',
      cls: 'bg-rose-50 text-rose-700 border-rose-200',
      Icon: XCircle,
    },
  }
  const cfg = map[action] || map.replace_teacher
  const Icon = cfg.Icon
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${cfg.cls}`}>
      <Icon className="w-3.5 h-3.5" />
      {cfg.label}
    </span>
  )
}

export function StatusBadge({ status }) {
  const map = {
    normal: { label: 'Scheduled', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
    recovered: { label: 'Recovered', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
    rescheduled: { label: 'Rescheduled', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
    cancelled: { label: 'Cancelled', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
    active: { label: 'Active', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
    rolled_back: { label: 'Rolled Back', cls: 'bg-slate-100 text-slate-500 border-slate-200' },
  }
  const cfg = map[status] || map.normal
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold border ${cfg.cls}`}>
      {status === 'recovered' || status === 'active' ? (
        <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
      ) : status === 'rescheduled' ? (
        <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
      ) : status === 'cancelled' ? (
        <span className="w-1.5 h-1.5 rounded-full bg-rose-500" />
      ) : null}
      {cfg.label}
    </span>
  )
}

export function SeverityBadge({ severity }) {
  const map = {
    critical: 'bg-rose-50 text-rose-700 border-rose-200',
    high: 'bg-orange-50 text-orange-700 border-orange-200',
    medium: 'bg-amber-50 text-amber-800 border-amber-200',
    low: 'bg-slate-100 text-slate-600 border-slate-200',
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border capitalize ${map[severity] || map.medium}`}>
      {severity}
    </span>
  )
}

export function CheckPill({ ok, label }) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium border ${
        ok
          ? 'bg-emerald-50/70 text-emerald-800 border-emerald-200/80'
          : 'bg-amber-50 text-amber-800 border-amber-200'
      }`}
    >
      {ok ? (
        <CheckCircle2 className="w-3 h-3 text-emerald-600 shrink-0" />
      ) : (
        <AlertTriangle className="w-3 h-3 text-amber-600 shrink-0" />
      )}
      {label}
    </span>
  )
}

export function AiModeBadge({ ai }) {
  const isGemini = ai?.mode === 'gemini'
  return (
    <span
      title={
        isGemini
          ? `Connected to ${ai.model} for natural-language parsing. Scheduling verification remains 100% deterministic.`
          : 'GEMINI_API_KEY not set — running built-in deterministic smart NLP parser. Scheduling engine is always 100% deterministic.'
      }
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
        isGemini
          ? 'bg-violet-50 text-violet-700 border-violet-200'
          : 'bg-slate-100 text-slate-700 border-slate-200'
      }`}
    >
      <Sparkles className={`w-3.5 h-3.5 ${isGemini ? 'text-violet-600' : 'text-slate-500'}`} />
      <span>{isGemini ? 'Gemini AI' : 'Fallback NLP'}</span>
    </span>
  )
}

export function VerificationPill({ verification, onClick }) {
  const ok = verification?.is_valid ?? true
  const count = verification?.hard_conflicts_count ?? 0
  return (
    <button
      onClick={onClick}
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border transition cursor-pointer ${
        ok
          ? 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100/80'
          : 'bg-rose-50 text-rose-700 border-rose-200 hover:bg-rose-100'
      }`}
    >
      {ok ? (
        <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
      ) : (
        <AlertTriangle className="w-3.5 h-3.5 text-rose-600" />
      )}
      <span>{ok ? '0 Conflicts · Verified' : `${count} Conflict${count === 1 ? '' : 's'}`}</span>
    </button>
  )
}

export function Modal({ open, onClose, title, subtitle, maxWidth = 'max-w-2xl', children }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[2px]" onClick={onClose}>
      <div
        className={`w-full ${maxWidth} bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden animate-fade-in-up max-h-[88vh] flex flex-col`}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between px-6 py-4 border-b border-slate-100 bg-slate-50/70">
          <div>
            <h3 className="text-base font-bold text-slate-900">{title}</h3>
            {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-200/60 transition cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto">{children}</div>
      </div>
    </div>
  )
}

export function Toast({ toast, onDismiss }) {
  if (!toast) return null
  const styles = {
    success: 'bg-emerald-900 text-white border-emerald-700',
    error: 'bg-rose-900 text-white border-rose-700',
    info: 'bg-slate-900 text-white border-slate-700',
  }
  return (
    <div className="fixed bottom-5 right-5 z-[60] animate-fade-in-up">
      <div className={`flex items-center gap-3 px-4 py-3 rounded-xl shadow-xl border text-sm font-medium ${styles[toast.type] || styles.info}`}>
        {toast.type === 'success' ? (
          <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
        ) : toast.type === 'error' ? (
          <XCircle className="w-4 h-4 text-rose-400 shrink-0" />
        ) : (
          <Sparkles className="w-4 h-4 text-blue-400 shrink-0" />
        )}
        <span>{toast.message}</span>
        <button onClick={onDismiss} className="opacity-70 hover:opacity-100 cursor-pointer">
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  )
}
