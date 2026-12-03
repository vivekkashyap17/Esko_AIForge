// Screen 1 — Upload: artwork PDF (required), spec XLSX (optional), change email, or one-click demo.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CircleAlert, LoaderCircle, Play, ShieldCheck } from 'lucide-react'
import FileDrop from '../components/FileDrop'
import ServerNotice from '../components/ServerNotice'
import { api } from '../api'
import { errorMessage } from '../utils/errors'

export const MIN_EMAIL_CHARS = 20

/** Pure validation, mirrors DESIGN.md: PDF required, email ≥ 20 chars, spec must be .xlsx. */
export function validateUpload({ artwork, spec, email }) {
  const errors = {}
  if (!artwork) errors.artwork = 'Please add the current artwork PDF.'
  else if (!/\.pdf$/i.test(artwork.name) && artwork.type !== 'application/pdf') errors.artwork = 'Artwork must be a PDF file.'
  if (spec && !/\.xlsx$/i.test(spec.name)) errors.spec = 'Spec sheet must be an .xlsx file.'
  const len = (email ?? '').trim().length
  if (len === 0) errors.email = 'Please paste the change-request email.'
  else if (len < MIN_EMAIL_CHARS) errors.email = `The email looks too short (at least ${MIN_EMAIL_CHARS} characters).`
  return errors
}

export default function UploadPage() {
  const navigate = useNavigate()
  const [artwork, setArtwork] = useState(null)
  const [spec, setSpec] = useState(null)
  const [email, setEmail] = useState('')
  const [errors, setErrors] = useState({})
  const [busy, setBusy] = useState(null) // 'generate' | 'demo'
  const [apiError, setApiError] = useState('')

  const clear = (key) => setErrors((e) => ({ ...e, [key]: undefined }))

  const start = async (kind, call) => {
    setBusy(kind)
    setApiError('')
    try {
      const { job_id: jobId } = await call()
      navigate(`/jobs/${jobId}/analyzing`)
    } catch (e) {
      setApiError(errorMessage(e))
      setBusy(null)
    }
  }

  const generate = (e) => {
    e.preventDefault()
    const errs = validateUpload({ artwork, spec, email })
    setErrors(errs)
    if (Object.keys(errs).length) return
    start('generate', () => api.createJob({ artwork, spec, emailText: email.trim() }))
  }

  return (
    <div className="h-full overflow-y-auto">
      <form onSubmit={generate} noValidate className="mx-auto max-w-4xl px-6 py-8">
        <h1>Turn a change email into a designer-ready brief</h1>
        <p className="mt-1 text-slate-600">
          Add the current artwork and paste the email from the product team. RevBrief AI finds every element that
          must change, including the changes the email didn&apos;t mention, and asks you about anything it doesn&apos;t know.
        </p>
        <ServerNotice />

        <div className="card mt-6 space-y-5 p-6">
          <div className="grid gap-4 md:grid-cols-2">
            <FileDrop label="Drop current artwork PDF" hint="or click to browse · .pdf" accept=".pdf,application/pdf"
              file={artwork} onFile={(f) => { setArtwork(f); clear('artwork') }} error={errors.artwork} testId="drop-artwork" />
            <FileDrop label="Drop spec sheet XLSX" hint="product content / spec sheet · .xlsx" optional accept=".xlsx"
              file={spec} onFile={(f) => { setSpec(f); clear('spec') }} error={errors.spec} testId="drop-spec" />
          </div>

          <label className="block">
            <span className="font-medium text-slate-800">Change request email</span>
            <textarea
              value={email}
              onChange={(e) => { setEmail(e.target.value); clear('email') }}
              rows={7}
              placeholder="Paste the email here…"
              aria-invalid={Boolean(errors.email)}
              className={`mt-1 w-full resize-y rounded-card border px-3 py-2 focus:outline-none focus:ring-1 ${errors.email ? 'border-bad-fg focus:ring-bad-fg' : 'border-slate-300 focus:border-brand focus:ring-brand'}`}
            />
            <span className="flex justify-between text-xs">
              <span className="text-bad-fg" role={errors.email ? 'alert' : undefined}>{errors.email}</span>
              <span className="text-slate-400">{email.trim().length} characters</span>
            </span>
          </label>

          {apiError && (
            <p role="alert" className="flex items-start gap-2 rounded-card border border-bad-fg/30 bg-bad-bg px-3 py-2 text-[13px] text-bad-fg">
              <CircleAlert size={16} className="mt-0.5 shrink-0" aria-hidden /> {apiError}
            </p>
          )}

          <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 pt-5">
            <button type="submit" className="btn-primary" disabled={Boolean(busy)}>
              {busy === 'generate' && <LoaderCircle size={16} className="animate-spin" aria-hidden />} Generate brief
            </button>
            <span className="text-slate-400">or</span>
            <button type="button" className="btn-secondary" disabled={Boolean(busy)} onClick={() => start('demo', api.startDemo)}>
              {busy === 'demo' ? <LoaderCircle size={16} className="animate-spin" aria-hidden /> : <Play size={14} className="fill-current text-brand" aria-hidden />}
              Try with sample files
            </button>
            <span className="text-xs text-slate-500">Berry Crunch 480 g carton + change email + spec sheet</span>
          </div>
        </div>

        <p className="mt-4 flex items-center gap-2 text-[13px] text-slate-500">
          <ShieldCheck size={16} className="text-brand" aria-hidden />
          Every row shows its evidence. Unknown values (nutrition, barcode…) are never guessed: you get a question instead.
        </p>
      </form>
    </div>
  )
}
