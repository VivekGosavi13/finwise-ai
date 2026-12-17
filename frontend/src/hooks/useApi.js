import { useCallback, useEffect, useRef, useState } from 'react'
import { get, errorMessage, fetchBlobUrl } from '../services/api'

/** Fetch data on mount / when deps change. Returns { data, loading, error, reload, setData }. */
export function useFetch(url, params, { enabled = true } = {}) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(enabled)
  const [error, setError] = useState(null)
  const key = JSON.stringify([url, params])
  const seq = useRef(0)

  const load = useCallback(async () => {
    if (!enabled) return
    const id = ++seq.current
    setLoading(true); setError(null)
    try {
      const d = await get(url, params)
      if (id === seq.current) setData(d)
    } catch (e) {
      if (id === seq.current) setError(errorMessage(e))
    } finally {
      if (id === seq.current) setLoading(false)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, enabled])

  useEffect(() => { load() }, [load])
  return { data, loading, error, reload: load, setData }
}

/** Load an authenticated file (receipt/avatar) as an object URL. */
export function useBlobUrl(path) {
  const [state, setState] = useState({ url: null, type: null, loading: !!path })
  useEffect(() => {
    let alive = true, created = null
    if (!path) { setState({ url: null, type: null, loading: false }); return }
    setState({ url: null, type: null, loading: true })
    fetchBlobUrl(path).then((r) => { created = r.url; if (alive) setState({ ...r, loading: false }) }).catch(() => alive && setState({ url: null, type: null, loading: false }))
    return () => { alive = false; if (created) URL.revokeObjectURL(created) }
  }, [path])
  return state
}

export function useDebounced(value, ms = 350) {
  const [v, setV] = useState(value)
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t) }, [value, ms])
  return v
}
