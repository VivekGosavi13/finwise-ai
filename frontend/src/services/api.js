import axios from 'axios'

const BASE = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const ACCESS = 'fw_access'
const REFRESH = 'fw_refresh'

export const tokens = {
  get access() { return localStorage.getItem(ACCESS) },
  get refresh() { return localStorage.getItem(REFRESH) },
  set({ access, refresh }) {
    if (access) localStorage.setItem(ACCESS, access)
    if (refresh) localStorage.setItem(REFRESH, refresh)
  },
  clear() { localStorage.removeItem(ACCESS); localStorage.removeItem(REFRESH) },
}

export const api = axios.create({ baseURL: BASE, timeout: 30000 })
let onAuthLost = () => {}
export const setAuthLostHandler = (fn) => { onAuthLost = fn }

api.interceptors.request.use((config) => {
  if (tokens.access) config.headers.Authorization = `Bearer ${tokens.access}`
  return config
})

let refreshing = null
api.interceptors.response.use(
  (r) => r,
  async (error) => {
    const original = error.config
    const status = error.response?.status
    const isAuthCall = original?.url?.includes('/auth/login') || original?.url?.includes('/auth/refresh') || original?.url?.includes('/auth/register')
    if (status === 401 && !original._retry && !isAuthCall && tokens.refresh) {
      original._retry = true
      try {
        refreshing = refreshing || axios.post(`${BASE}/auth/refresh/`, { refresh: tokens.refresh }).finally(() => { refreshing = null })
        const { data } = await refreshing
        tokens.set(data)
        original.headers.Authorization = `Bearer ${data.access}`
        return api(original)
      } catch {
        tokens.clear()
        onAuthLost()
      }
    } else if (status === 401 && !isAuthCall) {
      tokens.clear()
      onAuthLost()
    }
    return Promise.reject(error)
  },
)

/** Extract a human-readable message from the API's consistent error envelope. */
export function errorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (!error.response) return error.code === 'ECONNABORTED' ? 'The request timed out.' : 'Cannot reach the server. Check your connection.'
  const e = error.response.data?.error
  if (e?.message) return e.message
  if (error.response.status === 429) return 'Too many requests. Please wait a moment.'
  return fallback
}

/** Field-level errors from a validation response: { field: 'message' } */
export function fieldErrors(error) {
  const d = error.response?.data?.error?.details
  if (!d || typeof d !== 'object') return {}
  const out = {}
  for (const [k, v] of Object.entries(d)) out[k] = Array.isArray(v) ? v.join(' ') : typeof v === 'string' ? v : ''
  return out
}

export const get = (url, params) => api.get(url, { params }).then((r) => r.data)
export const post = (url, data, config) => api.post(url, data, config).then((r) => r.data)
export const patch = (url, data, config) => api.patch(url, data, config).then((r) => r.data)
export const put = (url, data) => api.put(url, data).then((r) => r.data)
export const del = (url, config) => api.delete(url, config).then((r) => r.data)

export async function downloadFile(url, params, fallbackName) {
  const r = await api.get(url, { params, responseType: 'blob' })
  const cd = r.headers['content-disposition'] || ''
  const name = /filename="?([^";]+)"?/.exec(cd)?.[1] || fallbackName
  const href = URL.createObjectURL(r.data)
  const a = document.createElement('a')
  a.href = href; a.download = name; document.body.appendChild(a); a.click(); a.remove()
  setTimeout(() => URL.revokeObjectURL(href), 1000)
}

export async function fetchBlobUrl(path) {
  const r = await api.get(path, { responseType: 'blob' })
  return { url: URL.createObjectURL(r.data), type: r.data.type }
}
