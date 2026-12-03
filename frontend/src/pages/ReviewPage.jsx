// Screen 3 — Review (main screen): artwork with pins on the left, the brief on the right.
import { useCallback, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { CircleAlert, X } from 'lucide-react'
import ArtworkViewer from '../components/ArtworkViewer'
import BriefTable from '../components/BriefTable'
import DoNotChangeList from '../components/DoNotChangeList'
import QuestionPanel from '../components/QuestionPanel'
import WarningsBanner, { splitWarnings } from '../components/WarningsBanner'
import { FilterBar, FinalizeBar, QuestionsBanner } from '../components/ReviewBars'
import { JobGate } from '../components/StatusViews'
import { api } from '../api'
import { useJob } from '../context/BriefContext'
import { errorMessage } from '../utils/errors'
import { COPY } from '../utils/labels'

export default function ReviewPage() {
  const { jobId } = useParams()
  const job = useJob(jobId)
  return (
    <JobGate job={job} jobId={jobId}>
      <Review job={job} jobId={jobId} />
    </JobGate>
  )
}

function Review({ job, jobId }) {
  const navigate = useNavigate()
  const { brief, artwork, flashIds, updateRow, acceptHighConfidence, submitAnswers, finalize } = job
  const [selectedRowId, setSelectedRowId] = useState(null)
  const [selectedDncId, setSelectedDncId] = useState(null)
  const [showDnc, setShowDnc] = useState(false)
  const [filter, setFilter] = useState('all')
  const [questionsOpen, setQuestionsOpen] = useState(false)
  const [focusQuestionId, setFocusQuestionId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const readOnly = brief.finalized

  // Every action goes through here so failures show one clear message.
  const act = useCallback(async (fn) => {
    setActionError('')
    try {
      return await fn()
    } catch (e) {
      setActionError(errorMessage(e))
      throw e
    }
  }, [])

  const openQuestions = useCallback((qid = null) => {
    setFocusQuestionId(qid)
    setQuestionsOpen(true)
  }, [])

  const selectRow = useCallback((id) => {
    setSelectedRowId(id)
    setSelectedDncId(null)
  }, [])

  const selectDnc = useCallback((id) => {
    setShowDnc(true)
    setSelectedDncId(id)
    setSelectedRowId(null)
  }, [])

  const onFinalize = async () => {
    setBusy(true)
    try {
      await act(finalize)
      navigate(`/jobs/${jobId}/export`)
    } catch {
      // message shown by act()
    } finally {
      setBusy(false)
    }
  }

  const onAcceptHigh = async () => {
    setBusy(true)
    try {
      await act(acceptHighConfidence)
    } catch {
      // message shown by act()
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="grid h-full grid-cols-[45%_55%] overflow-hidden">
      <section aria-label="Artwork" className="min-h-0 border-r border-slate-200">
        <ArtworkViewer
          pages={artwork.pages}
          rows={brief.rows}
          doNotChange={brief.do_not_change}
          selectedRowId={selectedRowId}
          onSelectRow={selectRow}
          showDnc={showDnc}
          onToggleDnc={setShowDnc}
          selectedDncId={selectedDncId}
          onSelectDnc={selectDnc}
          imageUrlFor={(p) => api.pageImageUrl(jobId, p.page, p)}
        />
      </section>

      <section aria-label="Brief" className="flex min-h-0 flex-col bg-slate-50">
        <div className="space-y-2 px-4 pb-2 pt-3">
          <QuestionsBanner questions={brief.questions} onOpen={openQuestions} />
          <WarningsBanner
            warnings={brief.warnings}
            decided={brief.rows.filter((r) => r.status !== 'pending').length}
            onRerun={readOnly ? null : () => navigate(`/jobs/${jobId}/analyzing?again=1`)}
          />
          {actionError && (
            <p role="alert" className="flex items-center gap-2 rounded-card border border-bad-fg/30 bg-bad-bg px-3 py-1.5 text-[13px] text-bad-fg">
              <CircleAlert size={15} aria-hidden /> {actionError}
              <button type="button" aria-label="Dismiss" onClick={() => setActionError('')} className="ml-auto"><X size={14} /></button>
            </p>
          )}
          <FilterBar rows={brief.rows} filter={filter} onFilter={setFilter} onAcceptHigh={onAcceptHigh} busy={busy} readOnly={readOnly} />
        </div>

        <div className="mx-4 min-h-0 flex-1 overflow-y-auto rounded-card border border-slate-200 bg-white">
          <BriefTable
            rows={brief.rows}
            filter={filter}
            selectedRowId={selectedRowId}
            onSelect={selectRow}
            onAccept={(id) => act(() => updateRow(id, { status: 'accepted' }))}
            onReject={(id) => act(() => updateRow(id, { status: 'rejected' }))}
            onReset={(id) => act(() => updateRow(id, { status: 'pending' }))}
            onEdit={(id, patch) => act(() => updateRow(id, patch))}
            questions={brief.questions}
            onOpenQuestion={openQuestions}
            flashIds={flashIds}
            readOnly={readOnly}
            emptyText={splitWarnings(brief.warnings).failed.length ? COPY.emptyAfterFailure : COPY.empty}
          />
        </div>

        <div className="px-4 py-2">
          <DoNotChangeList items={brief.do_not_change} onSelect={selectDnc} selectedId={selectedDncId} />
        </div>

        <FinalizeBar brief={brief} busy={busy} onFinalize={onFinalize} onGoExport={() => navigate(`/jobs/${jobId}/export`)} />
      </section>

      {questionsOpen && (
        <QuestionPanel
          questions={brief.questions}
          focusId={focusQuestionId}
          readOnly={readOnly}
          onClose={() => setQuestionsOpen(false)}
          onSubmit={async (answers) => {
            await act(() => submitAnswers(answers))
            setQuestionsOpen(false)
          }}
        />
      )}
    </div>
  )
}
