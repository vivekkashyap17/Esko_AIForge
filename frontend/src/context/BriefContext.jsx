// One BriefContext for the whole app (DESIGN.md §4: useState + context, no Redux).
// Holds the current job's Brief + ArtworkModel and every action that changes them.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import { changedRowIds, highConfidencePending } from '../utils/briefUtils'

const BriefContext = createContext(null)
const FLASH_MS = 1100

export function BriefProvider({ children }) {
  const [jobId, setJobId] = useState(null)
  const [brief, setBrief] = useState(null)
  const [artwork, setArtwork] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [flashIds, setFlashIds] = useState([])
  const loadingFor = useRef(null)
  const flashTimer = useRef(null)
  const briefRef = useRef(null)
  const artworkRef = useRef(null)
  briefRef.current = brief
  artworkRef.current = artwork

  const flash = useCallback((ids) => {
    if (!ids.length) return
    setFlashIds(ids)
    clearTimeout(flashTimer.current)
    flashTimer.current = setTimeout(() => setFlashIds([]), FLASH_MS)
  }, [])
  useEffect(() => () => clearTimeout(flashTimer.current), [])

  /** Load brief + artwork for a job (no-op when already loaded, unless force). */
  const loadJob = useCallback(async (id, { force = false } = {}) => {
    if (!id) return
    const loaded = briefRef.current?.job_id === id && artworkRef.current?.job_id === id
    if (!force && (loadingFor.current === id || loaded)) return
    loadingFor.current = id
    setJobId(id)
    setLoading(true)
    setError(null)
    try {
      const [b, a] = await Promise.all([api.getBrief(id), api.getArtwork(id)])
      if (loadingFor.current !== id) return
      setBrief(b)
      setArtwork(a)
    } catch (e) {
      if (loadingFor.current === id) {
        setError(e)
        setBrief(null)
      }
    } finally {
      if (loadingFor.current === id) {
        setLoading(false)
        loadingFor.current = null
      }
    }
  }, [])

  /** Called by the Analyzing page when POST /analyze returns. */
  const setAnalyzed = useCallback(async (id, newBrief) => {
    setJobId(id)
    setBrief(newBrief)
    setError(null)
    const a = await api.getArtwork(id)
    setArtwork(a)
    return a
  }, [])

  const mergeRow = useCallback((row) => {
    setBrief((b) => (b ? { ...b, rows: b.rows.map((r) => (r.id === row.id ? row : r)) } : b))
  }, [])

  // PATCH returns only the row, but the backend also recomputes brief.warnings (e.g. "2 row(s)
  // still need input" disappears after an edit). Re-read them so the banner is never stale.
  const refreshWarnings = useCallback(async (id) => {
    try {
      const fresh = await api.getBrief(id)
      setBrief((b) => (b?.job_id === id ? { ...b, warnings: fresh.warnings } : b))
    } catch {
      // keep the old warnings; the row change itself succeeded
    }
  }, [])

  const updateRow = useCallback(async (rowId, patch) => {
    const row = await api.patchRow(jobId, rowId, patch)
    mergeRow(row)
    await refreshWarnings(jobId)
    return row
  }, [jobId, mergeRow, refreshWarnings])

  const acceptHighConfidence = useCallback(async () => {
    const targets = highConfidencePending(briefRef.current?.rows ?? [])
    const rows = await Promise.all(targets.map((r) => api.patchRow(jobId, r.id, { status: 'accepted' })))
    rows.forEach(mergeRow)
    if (rows.length) await refreshWarnings(jobId)
    return rows.length
  }, [jobId, mergeRow, refreshWarnings])

  const submitAnswers = useCallback(async (answers) => {
    const before = briefRef.current?.rows ?? []
    const next = await api.submitAnswers(jobId, answers)
    setBrief(next)
    flash(changedRowIds(before, next.rows))
    return next
  }, [jobId, flash])

  const finalize = useCallback(async () => {
    const next = await api.finalize(jobId)
    setBrief(next)
    return next
  }, [jobId])

  const value = useMemo(() => ({
    jobId, brief, artwork, loading, error, flashIds,
    loadJob, setAnalyzed, updateRow, acceptHighConfidence, submitAnswers, finalize,
  }), [jobId, brief, artwork, loading, error, flashIds, loadJob, setAnalyzed, updateRow, acceptHighConfidence, submitAnswers, finalize])

  return <BriefContext.Provider value={value}>{children}</BriefContext.Provider>
}

export function useBrief() {
  const ctx = useContext(BriefContext)
  if (!ctx) throw new Error('useBrief must be used inside <BriefProvider>')
  return ctx
}

/** Page hook: make sure the job from the URL is loaded, then return the context. */
export function useJob(jobId) {
  const ctx = useBrief()
  const { loadJob } = ctx
  useEffect(() => {
    loadJob(jobId)
  }, [jobId, loadJob])
  const ready = Boolean(ctx.brief && ctx.artwork && ctx.brief.job_id === jobId)
  return { ...ctx, ready }
}
