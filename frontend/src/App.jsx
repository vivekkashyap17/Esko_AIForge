import { Component } from 'react'
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
import AppHeader from './components/AppHeader'
import { BriefProvider } from './context/BriefContext'
import UploadPage from './pages/UploadPage'
import AnalyzingPage from './pages/AnalyzingPage'
import ReviewPage from './pages/ReviewPage'
import ExportPage from './pages/ExportPage'
import VerifyPage from './pages/VerifyPage'

export function AppRoutes() {
  return (
    <div className="flex h-full flex-col">
      <AppHeader />
      <main className="min-h-0 flex-1">
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<UploadPage />} />
            <Route path="/jobs/:jobId/analyzing" element={<AnalyzingPage />} />
            <Route path="/jobs/:jobId/review" element={<ReviewPage />} />
            <Route path="/jobs/:jobId/export" element={<ExportPage />} />
            <Route path="/jobs/:jobId/verify" element={<VerifyPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </ErrorBoundary>
      </main>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <BriefProvider>
        <AppRoutes />
      </BriefProvider>
    </BrowserRouter>
  )
}

function NotFound() {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 text-slate-600">
      <h1>Page not found</h1>
      <Link to="/" className="btn-primary">Start a new brief</Link>
    </div>
  )
}

/** Last line of defence: a render error shows a message instead of a blank screen. */
class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
        <h1>Something went wrong on this screen</h1>
        <p className="max-w-lg text-slate-600">{String(this.state.error.message ?? this.state.error)}</p>
        <div className="flex gap-2">
          <button type="button" className="btn-secondary" onClick={() => window.location.reload()}>Reload</button>
          <a href="/" className="btn-primary">Start over</a>
        </div>
      </div>
    )
  }
}
