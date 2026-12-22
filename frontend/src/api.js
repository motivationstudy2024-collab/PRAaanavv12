function resolveApiBase() {
  const raw = (import.meta.env.VITE_API_BASE || '').trim()
  if (!raw) return '/api'
  const clean = raw.replace(/\/+$/, '')
  return clean.endsWith('/api') ? clean : `${clean}/api`
}

export const API_BASE = resolveApiBase()

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  })
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = { detail: text }
  }
  if (!res.ok) {
    const msg =
      typeof data?.detail === 'string'
        ? data.detail
        : data?.detail?.message || data?.message || `Request failed (${res.status})`
    const err = new Error(msg)
    err.status = res.status
    err.payload = data
    throw err
  }
  return data
}

export const api = {
  health: () => request('/health'),
  entities: () => request('/entities'),
  dashboard: () => request('/dashboard'),
  timetable: (params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') qs.set(k, String(v))
    })
    const query = qs.toString()
    return request(`/timetable${query ? `?${query}` : ''}`)
  },
  verifyTimetable: () => request('/timetable/verify'),
  analyzeDisruption: ({ text, tone = 'concise', default_day_id = 1 }) =>
    request('/disruptions/analyze', {
      method: 'POST',
      body: JSON.stringify({ text, tone, default_day_id }),
    }),
  applyDisruption: (payload) =>
    request('/disruptions/apply', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  disruptions: () => request('/disruptions'),
  rollbackDisruption: (id) =>
    request(`/disruptions/${id}/rollback`, {
      method: 'POST',
    }),
  announcements: (params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') qs.set(k, String(v))
    })
    const query = qs.toString()
    return request(`/announcements${query ? `?${query}` : ''}`)
  },
  regenerateAnnouncement: ({ announcement_id, tone }) =>
    request('/announcements/regenerate', {
      method: 'POST',
      body: JSON.stringify({ announcement_id, tone }),
    }),
  facultyAvailability: (id) => request(`/faculty/${id}/availability`),
  roomAvailability: (id) => request(`/rooms/${id}/availability`),
  resetDemo: () =>
    request('/demo/reset', {
      method: 'POST',
    }),
}
