import React, { useMemo, useState } from 'react'
import { Copy, Check, Megaphone, MessageCircle, Mail, FileText, Sparkles, Loader2 } from 'lucide-react'
import { StatusBadge } from '../components/ui'

export default function AnnouncementsView({ announcements, onRegenerate, notify }) {
  const [channel, setChannel] = useState('whatsapp')
  const [classFilter, setClassFilter] = useState('all')
  const [copiedKey, setCopiedKey] = useState(null)
  const [regenId, setRegenId] = useState(null)

  const uniqueClasses = useMemo(
    () => Array.from(new Set(announcements.map((a) => a.class_code))).sort(),
    [announcements]
  )

  // Track newest active announcement ID per timetable entry so earlier cascaded notices show "Superseded"
  const latestActiveByEntry = useMemo(() => {
    const map = {}
    announcements.forEach((a) => {
      if (a.disruption_status === 'active' && a.entry_id) {
        if (!map[a.entry_id] || a.id > map[a.entry_id]) {
          map[a.entry_id] = a.id
        }
      }
    })
    return map
  }, [announcements])

  const filtered = useMemo(() => {
    if (classFilter === 'all') return announcements
    return announcements.filter((a) => a.class_code === classFilter)
  }, [announcements, classFilter])

  async function handleCopy(text, key) {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedKey(key)
      notify('Copied to clipboard.', 'success')
      setTimeout(() => setCopiedKey(null), 1600)
    } catch {
      notify('Could not copy automatically.', 'error')
    }
  }

  async function handleCopyAll() {
    const joined = filtered
      .map((a) =>
        channel === 'whatsapp'
          ? a.whatsapp_text
          : channel === 'email'
          ? `Subject: ${a.email_subject}\n\n${a.email_body}`
          : a.notice_text
      )
      .join('\n\n====================\n\n')
    await handleCopy(joined, 'all')
  }

  async function handleTone(id, tone) {
    setRegenId(`${id}-${tone}`)
    try {
      await onRegenerate(id, tone)
    } finally {
      setRegenId(null)
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">Student Announcements Hub</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Fact-grounded notices auto-drafted from verified timetable recoveries — zero hallucinated rooms or timings.
          </p>
        </div>
        {filtered.length > 0 && (
          <button
            onClick={handleCopyAll}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 transition cursor-pointer"
          >
            {copiedKey === 'all' ? (
              <>
                <Check className="w-3.5 h-3.5 text-emerald-400" />
                Copied All
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" />
                Copy All ({filtered.length})
              </>
            )}
          </button>
        )}
      </div>

      {/* Controls */}
      <div className="bg-white rounded-2xl border border-slate-200 p-3.5 shadow-sm flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
          {[
            { id: 'whatsapp', label: 'WhatsApp', Icon: MessageCircle },
            { id: 'email', label: 'Email', Icon: Mail },
            { id: 'notice', label: 'Notice Board', Icon: FileText },
          ].map(({ id, label, Icon }) => (
            <button
              key={id}
              onClick={() => setChannel(id)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                channel === id
                  ? 'bg-white text-slate-900 shadow-sm'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-500">Division:</span>
          <select
            value={classFilter}
            onChange={(e) => setClassFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-800"
          >
            <option value="all">All Divisions</option>
            {uniqueClasses.map((cc) => (
              <option key={cc} value={cc}>
                {cc}
              </option>
            ))}
          </select>
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 text-center shadow-sm">
          <Megaphone className="w-10 h-10 text-slate-300 mx-auto mb-3" />
          <h3 className="text-sm font-bold text-slate-800">No announcements generated yet</h3>
          <p className="text-xs text-slate-500 mt-1">
            Apply a recovery plan from the Rescue Desk to automatically draft WhatsApp, Email, and Notice Board updates for affected classes.
          </p>
        </div>
      ) : (
        <div className="grid lg:grid-cols-2 gap-4">
          {filtered.map((ann) => {
            const text =
              channel === 'whatsapp'
                ? ann.whatsapp_text
                : channel === 'email'
                ? `Subject: ${ann.email_subject}\n\n${ann.email_body}`
                : ann.notice_text
            const key = `${ann.id}-${channel}`
            const isSuperseded =
              ann.disruption_status === 'active' &&
              ann.entry_id &&
              latestActiveByEntry[ann.entry_id] > ann.id

            return (
              <div
                key={ann.id}
                className={`bg-white rounded-2xl border border-slate-200 shadow-sm flex flex-col overflow-hidden ${
                  isSuperseded ? 'opacity-70' : ''
                }`}
              >
                <div className="px-4 py-3 border-b border-slate-100 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="px-2 py-0.5 rounded bg-slate-900 text-white font-mono text-[10px] font-bold">
                      {ann.class_code}
                    </span>
                    <span className="text-[11px] font-mono text-slate-500">
                      {ann.disruption_code}
                    </span>
                    {isSuperseded ? (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border bg-slate-100 text-slate-500 border-slate-200">
                        Superseded
                      </span>
                    ) : (
                      <StatusBadge status={ann.disruption_status} />
                    )}
                  </div>
                  <div className="flex items-center gap-1">
                    {['concise', 'formal', 'urgent'].map((tone) => (
                      <button
                        key={tone}
                        onClick={() => handleTone(ann.id, tone)}
                        disabled={regenId === `${ann.id}-${tone}`}
                        className={`px-2 py-0.5 rounded text-[10px] font-semibold capitalize transition cursor-pointer ${
                          ann.tone === tone
                            ? 'bg-blue-600 text-white'
                            : 'bg-white border border-slate-200 text-slate-500 hover:bg-slate-100'
                        }`}
                      >
                        {regenId === `${ann.id}-${tone}` ? (
                          <Loader2 className="w-2.5 h-2.5 animate-spin inline" />
                        ) : (
                          tone
                        )}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="p-4 flex-1 flex flex-col">
                  <h3 className="text-xs font-bold text-slate-900 mb-2 flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-blue-500" />
                    {ann.title}
                  </h3>
                  <pre className="whitespace-pre-wrap font-sans text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded-xl p-3.5 leading-relaxed flex-1">
                    {text}
                  </pre>
                  <div className="flex items-center justify-between gap-2 mt-3 pt-2.5 border-t border-slate-100">
                    <span className="text-[10px] font-mono text-slate-400">{ann.created_at}</span>
                    <button
                      onClick={() => handleCopy(text, key)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:border-blue-300 hover:text-blue-700 text-xs font-semibold text-slate-700 transition cursor-pointer"
                    >
                      {copiedKey === key ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-emerald-600" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" />
                          Copy Notice
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
