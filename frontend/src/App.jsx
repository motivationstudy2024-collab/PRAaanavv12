import React, { useCallback, useEffect, useState } from 'react'
import {
  Sparkles,
  CalendarDays,
  History,
  Megaphone,
  BarChart3,
  ShieldCheck,
  RotateCcw,
  Menu,
  X,
  Loader2,
  AlertCircle,
} from 'lucide-react'
import { api } from './api'
import { AiModeBadge, Modal, Toast, VerificationPill } from './components/ui'
import VerificationModal from './components/VerificationModal'
import RescueDeskView from './views/RescueDeskView'
import TimetableView from './views/TimetableView'
import DisruptionsView from './views/DisruptionsView'
import AnnouncementsView from './views/AnnouncementsView'
import AnalyticsView from './views/AnalyticsView'

const NAV_ITEMS = [
  { id: 'rescue', label: 'Rescue Desk', Icon: Sparkles, desc: 'AI recovery console' },
  { id: 'timetable', label: 'Live Timetable', Icon: CalendarDays, desc: 'Weekly & day views' },
  { id: 'disruptions', label: 'Disruptions', Icon: History, desc: 'Cascades & rollback' },
  { id: 'announcements', label: 'Announcements', Icon: Megaphone, desc: 'Student notices' },
  { id: 'analytics', label: 'Analytics', Icon: BarChart3, desc: 'Load & utilization' },
]

export default function App() {
  const [activeTab, setActiveTab] = useState('rescue')
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [entities, setEntities] = useState(null)
  const [dashboard, setDashboard] = useState(null)
  const [timetableData, setTimetableData] = useState({ entries: [], verification: null, active_constraints: [] })
  const [disruptions, setDisruptions] = useState([])
  const [announcements, setAnnouncements] = useState([])

  const [verifyModalOpen, setVerifyModalOpen] = useState(false)
  const [resetModalOpen, setResetModalOpen] = useState(false)
  const [resetting, setResetting] = useState(false)
  const [toast, setToast] = useState(null)

  const notify = useCallback((message, type = 'info') => {
    setToast({ message, type })
    setTimeout(() => {
      setToast((prev) => (prev?.message === message ? null : prev))
    }, 3600)
  }, [])

  const loadAll = useCallback(async () => {
    try {
      const [ent, dash, tt, dis, ann] = await Promise.all([
        api.entities(),
        api.dashboard(),
        api.timetable(),
        api.disruptions(),
        api.announcements(),
      ])
      setEntities(ent)
      setDashboard(dash)
      setTimetableData(tt)
      setDisruptions(dis.disruptions || [])
      setAnnouncements(ann.announcements || [])
      setError('')
    } catch (err) {
      setError(`Unable to connect to ClassRescue backend API (${err.message}). Make sure FastAPI is running on port 8000.`)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  async function handleRollback(id) {
    try {
      const res = await api.rollbackDisruption(id)
      notify(`Rolled back ${res.code} and restored ${res.restored_count} session(s).`, 'success')
      await loadAll()
    } catch (err) {
      notify(err.message, 'error')
    }
  }

  async function handleRegenerate(announcementId, tone) {
    try {
      await api.regenerateAnnouncement({ announcement_id: announcementId, tone })
      notify(`Announcement updated to ${tone} tone.`, 'success')
      await loadAll()
    } catch (err) {
      notify(err.message, 'error')
    }
  }

  async function handleResetDemo() {
    setResetting(true)
    try {
      const res = await api.resetDemo()
      notify(`Demo reset: ${res.entries} conflict-free sessions restored.`, 'success')
      setResetModalOpen(false)
      await loadAll()
    } catch (err) {
      notify(err.message, 'error')
    } finally {
      setResetting(false)
    }
  }

  const activeCount = dashboard?.kpis?.active_disruptions || 0
  const verification = timetableData?.verification || dashboard?.verification

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Mobile Sidebar Backdrop */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/40 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* Left Sidebar Rail */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-[252px] bg-white border-r border-slate-200 flex flex-col justify-between transition-transform duration-200 ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div>
          {/* Brand Header */}
          <div className="h-16 px-5 border-b border-slate-100 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-blue-600 to-indigo-700 text-white flex items-center justify-center shadow-sm shadow-blue-600/25">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div className="leading-tight">
                <div className="font-display font-extrabold text-[15px] tracking-tight text-slate-900">
                  ClassRescue
                </div>
                <div className="text-[10px] font-semibold uppercase tracking-wider text-blue-600">
                  AIgnite 2026
                </div>
              </div>
            </div>
            <button
              onClick={() => setMobileMenuOpen(false)}
              className="lg:hidden p-1 rounded-lg text-slate-400 hover:bg-slate-100"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Nav Links */}
          <nav className="p-3 space-y-1">
            {NAV_ITEMS.map(({ id, label, Icon }) => {
              const active = activeTab === id
              const badge =
                id === 'disruptions' && activeCount > 0
                  ? activeCount
                  : id === 'announcements' && announcements.length > 0
                  ? announcements.length
                  : null
              return (
                <button
                  key={id}
                  onClick={() => {
                    setActiveTab(id)
                    setMobileMenuOpen(false)
                  }}
                  className={`w-full flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition cursor-pointer ${
                    active
                      ? 'bg-blue-50 text-blue-700 border border-blue-200/70'
                      : 'text-slate-600 hover:bg-slate-100/80 hover:text-slate-900 border border-transparent'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className={`w-4 h-4 ${active ? 'text-blue-600' : 'text-slate-400'}`} />
                    {label}
                  </span>
                  {badge !== null && (
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold font-mono ${
                        id === 'disruptions'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {badge}
                    </span>
                  )}
                </button>
              )
            })}
          </nav>
        </div>

        {/* Institutional Footer */}
        <div className="p-4 border-t border-slate-100 space-y-3">
          <div className="p-3 rounded-xl bg-slate-50 border border-slate-200/80">
            <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Campus Deployment
            </div>
            <div className="text-xs font-bold text-slate-800 mt-0.5">
              JSPM&apos;s RSCOE, Pune
            </div>
            <div className="text-[11px] text-slate-500">
              Dept. of Computer Engg · ACES
            </div>
          </div>
          <button
            onClick={() => setResetModalOpen(true)}
            className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 hover:bg-slate-100 text-xs font-semibold text-slate-600 transition cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reset Demo Data
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Utility Bar */}
        <header className="sticky top-0 z-30 h-16 bg-white/90 backdrop-blur border-b border-slate-200 px-4 md:px-7 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="truncate">
              <div className="text-sm font-bold text-slate-900 truncate">
                {NAV_ITEMS.find((n) => n.id === activeTab)?.label}
              </div>
              <div className="text-[11px] text-slate-500 hidden sm:block">
                {NAV_ITEMS.find((n) => n.id === activeTab)?.desc} · Academic Year 2026–27
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <AiModeBadge ai={dashboard?.ai || entities?.ai} />
            <VerificationPill
              verification={verification}
              onClick={() => setVerifyModalOpen(true)}
            />
          </div>
        </header>

        {/* View Content */}
        <main className="flex-1 p-4 md:p-7 max-w-[1440px] w-full mx-auto">
          {loading ? (
            <div className="flex flex-col items-center justify-center py-24 text-slate-500">
              <Loader2 className="w-7 h-7 animate-spin text-blue-600 mb-3" />
              <div className="text-sm font-medium">Loading live timetable state...</div>
            </div>
          ) : error ? (
            <div className="max-w-lg mx-auto mt-16 p-6 rounded-2xl bg-white border border-rose-200 shadow-sm text-center">
              <AlertCircle className="w-9 h-9 text-rose-500 mx-auto mb-3" />
              <h3 className="text-base font-bold text-slate-900">Backend Connection Issue</h3>
              <p className="text-xs text-slate-600 mt-1.5">{error}</p>
              <button
                onClick={loadAll}
                className="mt-4 px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 cursor-pointer"
              >
                Retry Connection
              </button>
            </div>
          ) : (
            <>
              {activeTab === 'rescue' && (
                <RescueDeskView
                  entities={entities}
                  dashboard={dashboard}
                  onApplied={loadAll}
                  onNavigate={setActiveTab}
                  notify={notify}
                />
              )}
              {activeTab === 'timetable' && (
                <TimetableView
                  entities={entities}
                  entries={timetableData.entries}
                  activeConstraints={timetableData.active_constraints}
                  disruptions={disruptions}
                />
              )}
              {activeTab === 'disruptions' && (
                <DisruptionsView
                  disruptions={disruptions}
                  auditLog={dashboard?.recent_audit || []}
                  onRollback={handleRollback}
                  onNavigate={setActiveTab}
                />
              )}
              {activeTab === 'announcements' && (
                <AnnouncementsView
                  announcements={announcements}
                  onRegenerate={handleRegenerate}
                  notify={notify}
                />
              )}
              {activeTab === 'analytics' && (
                <AnalyticsView dashboard={dashboard} entities={entities} />
              )}
            </>
          )}
        </main>
      </div>

      {/* Verification Audit Modal */}
      <VerificationModal
        open={verifyModalOpen}
        onClose={() => setVerifyModalOpen(false)}
        verification={verification}
      />

      {/* Reset Demo Confirmation Modal */}
      <Modal
        open={resetModalOpen}
        onClose={() => setResetModalOpen(false)}
        title="Reset Demo Timetable?"
        subtitle="Restores the clean baseline Computer Engineering schedule and clears active disruptions."
        maxWidth="max-w-md"
      >
        <div className="space-y-4">
          <p className="text-xs text-slate-600 leading-relaxed">
            This will reset SQLite back to the original <strong>{dashboard?.kpis?.total_sessions || 99}</strong> conflict-free weekly lectures and labs across SE, TE, and BE Computer Engineering divisions.
          </p>
          <div className="flex justify-end gap-2">
            <button
              onClick={() => setResetModalOpen(false)}
              className="px-4 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
            >
              Cancel
            </button>
            <button
              onClick={handleResetDemo}
              disabled={resetting}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold cursor-pointer disabled:opacity-60"
            >
              {resetting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Reset to Baseline
            </button>
          </div>
        </div>
      </Modal>

      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  )
}
