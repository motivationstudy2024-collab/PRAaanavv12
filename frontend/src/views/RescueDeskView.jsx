import React, { useState } from 'react'
import {
  Sparkles,
  ArrowRight,
  ShieldCheck,
  AlertCircle,
  Loader2,
  CheckCircle2,
  Copy,
  Check,
  Layers,
  Calendar,
  Clock,
  Users,
  MapPin,
  Cpu,
  MessageSquareText,
  ChevronDown,
  ChevronUp,
  RotateCcw,
  Megaphone,
  Zap,
} from 'lucide-react'
import { api } from '../api'
import {
  ActionPill,
  AiModeBadge,
  Avatar,
  CheckPill,
  SeverityBadge,
} from '../components/ui'

const DEMO_SCENARIOS = [
  {
    step: '1',
    tag: 'Teacher Absent',
    label: 'Prof. Amit Joshi absent Monday',
    text: 'Prof. Amit Joshi is sick and absent all day on Monday.',
  },
  {
    step: '2',
    tag: 'Lab Cascade',
    label: 'LAB-B2 down Monday afternoon',
    text: 'LAB-B2 stopped working on Monday afternoon due to a power outage.',
  },
  {
    step: '3',
    tag: 'Compound AI',
    label: 'Dr. Patil leave + CR-301 projector',
    text: 'Dr. Priya Patil is on medical leave on Monday and CR-301 projector failed on Monday morning.',
  },
  {
    step: '4',
    tag: 'Room Issue',
    label: 'CR-201 AC issue Tue morning',
    text: 'Classroom CR-201 AC is broken on Tuesday morning so it cannot be used.',
  },
]

export default function RescueDeskView({
  entities,
  dashboard,
  onApplied,
  onNavigate,
  notify,
}) {
  const [inputText, setInputText] = useState('')
  const [tone, setTone] = useState('concise')
  const [analyzing, setAnalyzing] = useState(false)
  const [applying, setApplying] = useState(false)
  const [analysis, setAnalysis] = useState(null)
  const [selectedCandidates, setSelectedCandidates] = useState({})
  const [expandedAlt, setExpandedAlt] = useState({})
  const [appliedResult, setAppliedResult] = useState(null)
  const [copiedId, setCopiedId] = useState(null)
  const [channelTab, setChannelTab] = useState('whatsapp')
  const [errorMsg, setErrorMsg] = useState('')

  const activeDisruptions = dashboard?.active_disruptions || []
  const ai = dashboard?.ai || entities?.ai

  async function handleAnalyze(customText) {
    const query = (customText ?? inputText).trim()
    if (query.length < 3) {
      setErrorMsg('Please describe the disruption in a short sentence.')
      return
    }
    setErrorMsg('')
    setAppliedResult(null)
    setAnalyzing(true)
    try {
      const data = await api.analyzeDisruption({ text: query, tone, default_day_id: 1 })
      setAnalysis(data)
      if (!data.understood) {
        setErrorMsg(data.message)
      } else {
        const defaults = {}
        data.plan.forEach((p) => {
          defaults[p.entry.id] = p.recommended
        })
        setSelectedCandidates(defaults)
        setExpandedAlt({})
      }
    } catch (err) {
      setErrorMsg(err.message)
    } finally {
      setAnalyzing(false)
    }
  }

  function handleSelectCandidate(entryId, cand) {
    setSelectedCandidates((prev) => ({ ...prev, [entryId]: cand }))
    setExpandedAlt((prev) => ({ ...prev, [entryId]: false }))
  }

  async function handleApply() {
    if (!analysis || !analysis.understood) return
    setApplying(true)
    setErrorMsg('')
    try {
      const decisions = analysis.plan.map((p) => {
        const chosen = selectedCandidates[p.entry.id] || p.recommended
        return {
          entry_id: p.entry.id,
          action: chosen.action,
          new_day_id: chosen.new_day_id,
          new_slot_id: chosen.new_slot_id,
          new_faculty_id: chosen.new_faculty_id,
          new_room_id: chosen.new_room_id,
          score: chosen.score,
          reasons: chosen.reasons || [],
        }
      })
      const data = await api.applyDisruption({
        raw_text: analysis.raw_text,
        parser_mode: analysis.parser_mode,
        parsed_items: analysis.parsed_items,
        decisions,
        tone,
      })
      setAppliedResult(data)
      notify(
        `Applied ${data.code}: ${data.recovered_count} session(s) recovered with 0 conflicts.`,
        'success'
      )
      await onApplied()
    } catch (err) {
      setErrorMsg(err.message)
      notify(err.message, 'error')
    } finally {
      setApplying(false)
    }
  }

  async function handleCopy(text, key) {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedId(key)
      notify('Announcement copied to clipboard.', 'success')
      setTimeout(() => setCopiedId(null), 1800)
    } catch {
      notify('Copy failed — please select and copy manually.', 'error')
    }
  }

  function handleKeyDown(e) {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault()
      handleAnalyze()
    }
  }

  return (
    <div className="space-y-6">
      {/* Compact Hero Command Composer */}
      <section className="hero-surface rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <div className="p-6 md:p-7">
          <div className="flex flex-wrap items-start justify-between gap-4 mb-5">
            <div>
              <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-blue-50 border border-blue-200/80 text-blue-700 text-[11px] font-semibold mb-2.5">
                <Zap className="w-3.5 h-3.5" />
                AI Extraction + Deterministic Conflict-Free Engine
              </div>
              <h1 className="text-2xl md:text-[26px] font-extrabold tracking-tight text-slate-900">
                Describe a disruption. Rescue the timetable in seconds.
              </h1>
              <p className="text-sm text-slate-600 mt-1 max-w-2xl">
                Report absent faculty, broken projectors, or lab outages in everyday English. ClassRescue
                finds ranked substitutes &amp; rooms, verifies zero conflicts, updates SQLite live, and drafts student notices.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <AiModeBadge ai={ai} />
            </div>
          </div>

          <div className="bg-white rounded-xl border border-slate-300 focus-within:border-blue-500 focus-within:ring-4 focus-within:ring-blue-500/10 transition shadow-sm">
            <textarea
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              onKeyDown={handleKeyDown}
              rows={2}
              placeholder='e.g. "Prof. Amit Joshi is absent on Monday" or "LAB-B2 stopped working Monday afternoon due to power outage"'
              className="w-full px-4 pt-3.5 pb-2 bg-transparent text-sm md:text-[15px] text-slate-900 placeholder:text-slate-400 focus:outline-none resize-none"
            />
            <div className="flex flex-wrap items-center justify-between gap-3 px-3.5 py-2.5 border-t border-slate-100 bg-slate-50/60 rounded-b-xl">
              <div className="flex items-center gap-2 text-xs text-slate-500">
                <span>Notice tone:</span>
                {['concise', 'formal', 'urgent'].map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setTone(t)}
                    className={`px-2.5 py-1 rounded-lg font-medium capitalize transition cursor-pointer ${
                      tone === t
                        ? 'bg-slate-900 text-white shadow-sm'
                        : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {t}
                  </button>
                ))}
                <span className="hidden sm:inline text-slate-400 ml-2">Ctrl + Enter</span>
              </div>
              <div className="flex items-center gap-2">
                {inputText && (
                  <button
                    type="button"
                    onClick={() => {
                      setInputText('')
                      setAnalysis(null)
                      setAppliedResult(null)
                      setErrorMsg('')
                    }}
                    className="px-3 py-2 rounded-lg text-xs font-medium text-slate-500 hover:text-slate-800 hover:bg-slate-200/60 transition cursor-pointer"
                  >
                    Clear
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleAnalyze()}
                  disabled={analyzing}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm shadow-blue-600/20 transition cursor-pointer"
                >
                  {analyzing ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Analyzing...
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-4 h-4" />
                      Analyze &amp; Find Recovery
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>

          {/* Demo Scenario Chips (great for hackathon live walkthrough!) */}
          <div className="mt-4">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Try a live demo cascade (click sequentially to test multi-disruption stacking)
            </div>
            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2">
              {DEMO_SCENARIOS.map((sc) => (
                <button
                  key={sc.step}
                  type="button"
                  onClick={() => {
                    setInputText(sc.text)
                    handleAnalyze(sc.text)
                  }}
                  className="group flex items-start gap-2.5 p-2.5 rounded-xl bg-white border border-slate-200 hover:border-blue-300 hover:bg-blue-50/40 text-left transition cursor-pointer"
                >
                  <span className="w-5 h-5 rounded-md bg-slate-100 group-hover:bg-blue-600 group-hover:text-white text-slate-600 text-[11px] font-bold flex items-center justify-center shrink-0 mt-0.5 transition">
                    {sc.step}
                  </span>
                  <div className="min-w-0">
                    <div className="text-[10px] font-semibold uppercase tracking-wider text-blue-600">
                      {sc.tag}
                    </div>
                    <div className="text-xs font-medium text-slate-800 truncate">
                      {sc.label}
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </div>

          {errorMsg && (
            <div className="mt-4 flex items-start gap-2.5 p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-800">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}
        </div>

        {/* Active Stacked Disruptions Strip */}
        {activeDisruptions.length > 0 && (
          <div className="px-6 py-3 bg-slate-900 text-white flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1.5 font-semibold text-amber-300">
                <Layers className="w-3.5 h-3.5" />
                {activeDisruptions.length} Active Disruption{activeDisruptions.length > 1 ? 's' : ''} Stacked:
              </span>
              {activeDisruptions.slice(0, 3).map((d) => (
                <span
                  key={d.id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-white/10 text-slate-100 font-mono text-[11px]"
                >
                  {d.code} · {d.recovered_count} rescued
                </span>
              ))}
              {activeDisruptions.length > 3 && (
                <span className="text-slate-400">+{activeDisruptions.length - 3} more</span>
              )}
            </div>
            <button
              onClick={() => onNavigate('disruptions')}
              className="text-xs font-medium text-blue-300 hover:text-white transition cursor-pointer"
            >
              Inspect history / rollback →
            </button>
          </div>
        )}
      </section>

      {/* Post-Apply Success & Instant Student Announcements */}
      {appliedResult && (
        <section className="rounded-2xl border border-emerald-200 bg-emerald-50/70 overflow-hidden animate-fade-in-up">
          <div className="p-5 md:p-6">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shrink-0">
                  <CheckCircle2 className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-emerald-950">
                    Timetable Updated Live — {appliedResult.code} Applied
                  </h2>
                  <p className="text-xs text-emerald-800 mt-0.5">
                    {appliedResult.recovered_count} session(s) recovered
                    {appliedResult.cancelled_count > 0 ? `, ${appliedResult.cancelled_count} cancelled` : ''} ·
                    Verified <strong>0 hard conflicts</strong> across {appliedResult.verification.total_entries_checked} active sessions.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => onNavigate('timetable')}
                  className="px-3.5 py-2 rounded-xl bg-white border border-emerald-300 text-emerald-900 text-xs font-semibold hover:bg-emerald-100/60 transition cursor-pointer"
                >
                  View Updated Timetable
                </button>
                <button
                  onClick={() => onNavigate('announcements')}
                  className="px-3.5 py-2 rounded-xl bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 transition cursor-pointer"
                >
                  Open Announcements Hub
                </button>
              </div>
            </div>

            {appliedResult.announcements?.length > 0 && (
              <div className="mt-5 bg-white rounded-xl border border-emerald-200/80 overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-2.5 bg-emerald-50/50 border-b border-emerald-100">
                  <div className="flex items-center gap-2 text-xs font-bold text-slate-800">
                    <Megaphone className="w-4 h-4 text-emerald-600" />
                    Generated Student Announcements ({appliedResult.announcements.length})
                  </div>
                  <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-lg p-0.5">
                    {[
                      { id: 'whatsapp', label: 'WhatsApp' },
                      { id: 'email', label: 'Email' },
                      { id: 'notice', label: 'Notice Board' },
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        onClick={() => setChannelTab(tab.id)}
                        className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition cursor-pointer ${
                          channelTab === tab.id
                            ? 'bg-emerald-600 text-white'
                            : 'text-slate-600 hover:bg-slate-100'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="divide-y divide-slate-100">
                  {appliedResult.announcements.map((ann) => {
                    const copyText =
                      channelTab === 'whatsapp'
                        ? ann.whatsapp_text
                        : channelTab === 'email'
                        ? `Subject: ${ann.email_subject}\n\n${ann.email_body}`
                        : ann.notice_text
                    const key = `${ann.id}-${channelTab}`
                    return (
                      <div key={ann.id} className="p-4 flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2 mb-1.5">
                            <span className="px-2 py-0.5 rounded bg-slate-900 text-white text-[10px] font-mono font-semibold">
                              {ann.class_code}
                            </span>
                            <span className="text-xs font-semibold text-slate-800">{ann.title}</span>
                          </div>
                          <pre className="whitespace-pre-wrap font-sans text-xs text-slate-700 bg-slate-50 border border-slate-200 rounded-lg p-3 leading-relaxed">
                            {copyText}
                          </pre>
                        </div>
                        <button
                          onClick={() => handleCopy(copyText, key)}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-slate-200 hover:border-slate-300 text-xs font-semibold text-slate-700 shrink-0 cursor-pointer transition"
                        >
                          {copiedId === key ? (
                            <>
                              <Check className="w-3.5 h-3.5 text-emerald-600" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="w-3.5 h-3.5" />
                              Copy
                            </>
                          )}
                        </button>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </div>
        </section>
      )}

      {/* Analysis Preview (Before Applying) */}
      {analysis?.understood && !appliedResult && (
        <div className="space-y-5 animate-fade-in-up">
          {/* Step 1: Structured Extraction */}
          <section className="bg-white rounded-2xl border border-slate-200 shadow-sm p-5">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-violet-100 text-violet-700 text-xs font-bold flex items-center justify-center">
                  1
                </span>
                <div>
                  <h2 className="text-sm font-bold text-slate-900">
                    Understood Disruption Specification
                  </h2>
                  <p className="text-xs text-slate-500">
                    Parsed using{' '}
                    <span className="font-semibold text-slate-700">
                      {analysis.parser_mode === 'gemini'
                        ? 'Google Gemini AI'
                        : 'Deterministic Smart Fallback NLP Parser'}
                    </span>{' '}
                    · {analysis.parsed_items.length} constraint{analysis.parsed_items.length > 1 ? 's' : ''} extracted
                  </p>
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-100 text-slate-600 text-[11px] font-medium">
                <Cpu className="w-3.5 h-3.5" />
                Zero AI in scheduling math
              </span>
            </div>

            <div className="grid md:grid-cols-2 gap-3">
              {analysis.parsed_items.map((item, idx) => (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 flex flex-col gap-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-slate-900 capitalize">
                      {item.disruption_type.replace('_', ' ')}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <SeverityBadge severity={item.severity} />
                      <span className="text-[11px] font-mono text-slate-500">
                        {Math.round((item.confidence || 0.9) * 100)}% conf.
                      </span>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs text-slate-700">
                    {item.faculty_name && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white border border-slate-200 font-medium">
                        <Users className="w-3 h-3 text-blue-600" />
                        {item.faculty_name}
                      </span>
                    )}
                    {item.room_code && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white border border-slate-200 font-medium font-mono">
                        <MapPin className="w-3 h-3 text-rose-600" />
                        {item.room_code}
                      </span>
                    )}
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white border border-slate-200">
                      <Calendar className="w-3 h-3 text-slate-500" />
                      {item.day_name}
                    </span>
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-white border border-slate-200">
                      <Clock className="w-3 h-3 text-slate-500" />
                      {item.time_description}
                    </span>
                  </div>
                  <div className="text-xs text-slate-500 flex items-center gap-1.5">
                    <MessageSquareText className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                    Reason: <span className="text-slate-700 font-medium">{item.reason}</span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Step 2: Verification Banner + Recovery Plan */}
          <section className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="p-5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-2.5">
                <span className="w-6 h-6 rounded-full bg-blue-100 text-blue-700 text-xs font-bold flex items-center justify-center">
                  2
                </span>
                <div>
                  <h2 className="text-sm font-bold text-slate-900">
                    Proposed Conflict-Free Recovery Plan ({analysis.affected_count} affected session{analysis.affected_count === 1 ? '' : 's'})
                  </h2>
                  <p className="text-xs text-slate-500">
                    Respects all {analysis.active_constraints_count} previously active disruption constraint(s)
                    {analysis.cascade_count > 0 && (
                      <span className="ml-1.5 px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                        {analysis.cascade_count} cascading re-recovery
                      </span>
                    )}
                  </p>
                </div>
              </div>

              {analysis.verification && (
                <div
                  className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs font-semibold ${
                    analysis.verification.is_valid
                      ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                      : 'bg-rose-50 border-rose-200 text-rose-800'
                  }`}
                >
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  Dry-Run Verified: {analysis.verification.hard_conflicts_count} Hard Conflicts
                </div>
              )}
            </div>

            {analysis.affected_count === 0 ? (
              <div className="p-8 text-center">
                <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-2" />
                <p className="text-sm font-semibold text-slate-800">
                  No scheduled lectures or labs are affected in this time window.
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  You can still record this unavailability constraint to protect future reschedules, or try a different day/time.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-slate-100">
                {analysis.plan.map((item) => {
                  const e = item.entry
                  const chosen = selectedCandidates[e.id] || item.recommended
                  const isExpanded = !!expandedAlt[e.id]
                  return (
                    <div key={e.id} className="p-5 hover:bg-slate-50/50 transition">
                      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="px-2 py-0.5 rounded-md bg-slate-900 text-white font-mono text-xs font-semibold">
                            {e.class_code}
                          </span>
                          <span className="text-sm font-bold text-slate-900">
                            {e.subject_name}
                            {e.batch_label !== 'All' && (
                              <span className="ml-1.5 text-xs font-medium text-slate-500">
                                ({e.batch_label})
                              </span>
                            )}
                          </span>
                          <span className="text-xs text-slate-500 font-mono">
                            {e.student_count} students · {e.session_type.toUpperCase()}
                          </span>
                          {item.is_cascade && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 border border-amber-200 text-[11px] font-semibold">
                              <Layers className="w-3 h-3" />
                              Cascade from {e.last_disruption_code}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <ActionPill action={chosen.action} />
                          {chosen.action !== 'cancel' && (
                            <span className="px-2 py-0.5 rounded-full bg-blue-50 border border-blue-200 text-blue-700 font-mono text-[11px] font-bold">
                              Score {chosen.score}
                            </span>
                          )}
                        </div>
                      </div>

                      {/* Before -> After visual diff */}
                      <div className="grid md:grid-cols-[1fr_auto_1fr] gap-3 items-stretch">
                        {/* BEFORE */}
                        <div className="p-3.5 rounded-xl bg-rose-50/50 border border-rose-200/80">
                          <div className="text-[10px] font-bold uppercase tracking-wider text-rose-600 mb-2">
                            Impacted Session
                          </div>
                          <div className="flex items-center gap-2.5 mb-2">
                            <Avatar initials={e.faculty_initials} color={e.faculty_color} size="sm" />
                            <div className="min-w-0">
                              <div className={`text-xs font-semibold truncate ${item.teacher_unavailable ? 'line-through text-rose-700' : 'text-slate-800'}`}>
                                {e.faculty_name}
                              </div>
                              <div className="text-[11px] text-slate-500">
                                {e.day_name} · {e.slot_display}
                              </div>
                            </div>
                          </div>
                          <div className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-white border font-mono text-xs ${item.room_unavailable ? 'border-rose-300 text-rose-700 line-through' : 'border-slate-200 text-slate-700'}`}>
                            <MapPin className="w-3 h-3" />
                            {e.room_code} · {e.room_name}
                          </div>
                        </div>

                        <div className="hidden md:flex items-center justify-center">
                          <div className="w-8 h-8 rounded-full bg-slate-100 border border-slate-200 flex items-center justify-center text-slate-500">
                            <ArrowRight className="w-4 h-4" />
                          </div>
                        </div>

                        {/* AFTER */}
                        <div
                          className={`p-3.5 rounded-xl border ${
                            chosen.action === 'cancel'
                              ? 'bg-rose-50 border-rose-300'
                              : 'bg-emerald-50/60 border-emerald-200'
                          }`}
                        >
                          <div className={`text-[10px] font-bold uppercase tracking-wider mb-2 ${chosen.action === 'cancel' ? 'text-rose-700' : 'text-emerald-700'}`}>
                            Verified Recovery
                          </div>
                          {chosen.action === 'cancel' ? (
                            <div className="text-xs font-semibold text-rose-800">
                              No conflict-free substitute or slot available. Session flagged for manual reschedule.
                            </div>
                          ) : (
                            <>
                              <div className="flex items-center gap-2.5 mb-2">
                                <Avatar
                                  initials={chosen.new_faculty_initials}
                                  color={chosen.new_faculty_color}
                                  size="sm"
                                />
                                <div className="min-w-0">
                                  <div className="text-xs font-bold text-slate-900 truncate">
                                    {chosen.new_faculty_name}
                                    {chosen.new_faculty_id !== e.faculty_id && (
                                      <span className="ml-1.5 text-[10px] font-semibold text-blue-700 bg-blue-100 px-1.5 py-0.5 rounded">
                                        NEW
                                      </span>
                                    )}
                                  </div>
                                  <div className={`text-[11px] ${chosen.new_day_id !== e.day_id || chosen.new_slot_id !== e.slot_id ? 'font-bold text-amber-800' : 'text-slate-600'}`}>
                                    {chosen.new_day_name} · {chosen.new_slot_display}
                                  </div>
                                </div>
                              </div>
                              <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-white border border-emerald-300 font-mono text-xs text-emerald-900 font-medium">
                                <MapPin className="w-3 h-3 text-emerald-600" />
                                {chosen.new_room_code} ({chosen.new_room_capacity} seats)
                                {chosen.new_room_id !== e.room_id && (
                                  <span className="text-[10px] font-sans font-semibold text-emerald-700 bg-emerald-100 px-1 rounded">
                                    NEW
                                  </span>
                                )}
                              </div>
                            </>
                          )}
                        </div>
                      </div>

                      {/* Hard constraint proof pills */}
                      <div className="flex flex-wrap gap-1.5 mt-3">
                        <CheckPill ok={chosen.checks.no_teacher_clash} label="No teacher clash" />
                        <CheckPill ok={chosen.checks.no_room_clash} label="No room clash" />
                        <CheckPill ok={chosen.checks.no_class_clash} label="No class clash" />
                        <CheckPill ok={chosen.checks.capacity_ok} label="Capacity OK" />
                        <CheckPill ok={chosen.checks.room_type_ok} label="Room type OK" />
                        {e.session_type === 'lab' && (
                          <CheckPill ok={chosen.checks.equipment_ok} label="Lab spec OK" />
                        )}
                      </div>

                      {/* Reasoning + Alternative picker toggle */}
                      <div className="flex flex-wrap items-center justify-between gap-2 mt-3 pt-2.5 border-t border-slate-100">
                        <div className="text-xs text-slate-600">
                          {chosen.reasons?.slice(0, 3).join(' · ')}
                        </div>
                        {item.alternatives.length > 1 && (
                          <button
                            type="button"
                            onClick={() =>
                              setExpandedAlt((prev) => ({ ...prev, [e.id]: !prev[e.id] }))
                            }
                            className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-800 cursor-pointer"
                          >
                            Switch option ({item.alternatives.length})
                            {isExpanded ? (
                              <ChevronUp className="w-3.5 h-3.5" />
                            ) : (
                              <ChevronDown className="w-3.5 h-3.5" />
                            )}
                          </button>
                        )}
                      </div>

                      {isExpanded && (
                        <div className="mt-3 p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                            Ranked Conflict-Free Alternatives
                          </div>
                          {item.alternatives.map((cand) => {
                            const selected = cand.candidate_id === chosen.candidate_id
                            return (
                              <button
                                key={cand.candidate_id}
                                type="button"
                                onClick={() => handleSelectCandidate(e.id, cand)}
                                className={`w-full flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg border text-left transition cursor-pointer ${
                                  selected
                                    ? 'bg-blue-50 border-blue-400 ring-1 ring-blue-400'
                                    : 'bg-white border-slate-200 hover:border-blue-300'
                                }`}
                              >
                                <div className="min-w-0">
                                  <div className="text-xs font-semibold text-slate-900">
                                    {cand.summary_label}
                                  </div>
                                  <div className="text-[11px] text-slate-500 mt-0.5">
                                    {cand.reasons?.slice(0, 2).join(' · ')}
                                  </div>
                                </div>
                                <div className="flex items-center gap-2 shrink-0">
                                  <ActionPill action={cand.action} />
                                  <span className="font-mono text-xs font-bold text-slate-700">
                                    {cand.score}
                                  </span>
                                </div>
                              </button>
                            )
                          })}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}

            {/* Apply Action Bar */}
            <div className="px-5 py-4 bg-slate-50 border-t border-slate-200 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-slate-600">
                Applying will atomically update SQLite, log active constraints for future cascades, and generate ready-to-send student announcements.
              </div>
              <div className="flex items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setAnalysis(null)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100 transition cursor-pointer"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Discard Preview
                </button>
                <button
                  type="button"
                  onClick={handleApply}
                  disabled={applying || !analysis.verification?.is_valid}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-60 text-white text-sm font-semibold shadow-sm shadow-emerald-600/20 transition cursor-pointer"
                >
                  {applying ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Committing...
                    </>
                  ) : (
                    <>
                      <ShieldCheck className="w-4 h-4" />
                      Apply Recovery Plan
                    </>
                  )}
                </button>
              </div>
            </div>
          </section>
        </div>
      )}

      {/* Calm Baseline Operational Summary when idle */}
      {!analysis && !appliedResult && dashboard && (
        <section className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <KpiCard
            label="Weekly Sessions"
            value={dashboard.kpis.total_sessions}
            sub="Mon–Fri · 6 CS Divisions"
            accent="blue"
          />
          <KpiCard
            label="Recovered / Rescheduled"
            value={dashboard.kpis.recovered_sessions + dashboard.kpis.rescheduled_sessions}
            sub={`${dashboard.kpis.cancelled_sessions} cancelled`}
            accent="emerald"
          />
          <KpiCard
            label="Active Disruptions"
            value={dashboard.kpis.active_disruptions}
            sub="Stacked live constraints"
            accent={dashboard.kpis.active_disruptions > 0 ? 'amber' : 'slate'}
          />
          <KpiCard
            label="Conflict-Free Score"
            value={`${dashboard.kpis.conflict_free_score}%`}
            sub={`${dashboard.kpis.hard_conflicts} hard conflicts detected`}
            accent="emerald"
          />
        </section>
      )}
    </div>
  )
}

function KpiCard({ label, value, sub, accent }) {
  const ring = {
    blue: 'border-t-blue-500',
    emerald: 'border-t-emerald-500',
    amber: 'border-t-amber-500',
    slate: 'border-t-slate-400',
  }
  return (
    <div className={`bg-white rounded-2xl border border-slate-200 border-t-4 ${ring[accent] || ring.blue} p-5 shadow-sm`}>
      <div className="text-xs font-semibold text-slate-500 uppercase tracking-wider">{label}</div>
      <div className="text-3xl font-extrabold text-slate-900 font-display mt-1.5">{value}</div>
      <div className="text-xs text-slate-500 mt-1">{sub}</div>
    </div>
  )
}
