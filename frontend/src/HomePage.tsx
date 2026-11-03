import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { PrimaryButton } from '@workday/canvas-kit-react/button'
import { documentIcon, trashIcon } from '@workday/canvas-system-icons-web'

import { createGuide, deleteGuide, listGuides } from './api'
import type { GuideSummary } from './guide'
import { TextField } from './editors'
import { Banner, ConfirmDialog, EmptyState, IconAction, Skeleton } from './ui'

function updatedLabel(value: string) {
  const date = new Date(value)
  const minutes = Math.round((Date.now() - date.getTime()) / 60000)
  if (minutes < 1) return 'Updated just now'
  if (minutes < 60) return `Updated ${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `Updated ${hours} hr ago`
  return `Updated ${date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })}`
}

export function HomePage() {
  const navigate = useNavigate()
  const [guides, setGuides] = useState<GuideSummary[]>([])
  const [company, setCompany] = useState('')
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<GuideSummary | null>(null)

  function refresh() {
    return listGuides()
      .then(setGuides)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    void refresh()
  }, [])

  async function onCreate() {
    setError('')
    setCreating(true)
    try {
      const project = await createGuide(company, name)
      navigate(`/guides/${project.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create that application')
      setCreating(false)
    }
  }

  return (
    <main className="home">
      <header className="home-header">
        <span className="brand-mark">IQ</span>
        <div>
          <h1 className="page-title">GuideIQ</h1>
          <p className="lede">
            Walk through the deployment guide and the user guide for a new Extend application, then download both as Workday template documents.
          </p>
        </div>
      </header>

      {error ? <div style={{ marginBottom: 24 }}><Banner tone="error" title="Something went wrong">{error}</Banner></div> : null}

      <div className="home-layout">
      <form
        className="card"
        onSubmit={(event) => {
          event.preventDefault()
          void onCreate()
        }}
      >
        <div className="stack">
          <div>
            <h2 className="section-title">New guide</h2>
            <p className="secondary" style={{ margin: '4px 0 0' }}>You can change either name later.</p>
          </div>
          <TextField label="Company name" hint="The first line of both covers." value={company} onChange={setCompany} />
          <TextField label="Application name" hint="The title on both covers." value={name} onChange={setName} />
        </div>
        <div className="card-footer">
          <PrimaryButton type="submit" disabled={creating || !company.trim() || !name.trim()}>
            {creating ? 'Creating…' : 'Create guide'}
          </PrimaryButton>
        </div>
      </form>

      <div>
      <div className="list-head">
        <h2 className="section-title">Applications</h2>
        {!loading && guides.length ? <span className="secondary">{guides.length} {guides.length === 1 ? 'guide' : 'guides'}</span> : null}
      </div>

      {loading ? (
        <div className="guide-list" aria-busy="true">
          {[0, 1].map((key) => (
            <div className="card guide-card" key={key}>
              <Skeleton height={44} width={44} />
              <div className="guide-card-body stack" style={{ gap: 8 }}>
                <Skeleton height={14} width="40%" />
                <Skeleton height={12} width="24%" />
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {!loading && guides.length === 0 ? (
        <EmptyState icon={documentIcon} title="No applications yet">
          Create a guide to start the deployment and user guides for an Extend application.
        </EmptyState>
      ) : null}

      <div className="guide-list">
        {guides.map((guide) => (
          <article
            className="card card-click guide-card"
            key={guide.id}
            role="link"
            tabIndex={0}
            onClick={() => navigate(`/guides/${guide.id}`)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') navigate(`/guides/${guide.id}`)
            }}
          >
            <span className="avatar">{(guide.company_name || guide.app_name).trim().charAt(0).toUpperCase() || '?'}</span>
            <div className="guide-card-body">
              <h3>{guide.app_name}</h3>
              <p className="secondary">
                {guide.company_name ? `${guide.company_name} · ` : ''}{updatedLabel(guide.updated_at)}
              </p>
            </div>
            <div className="row-actions" onClick={(event) => event.stopPropagation()}>
              <PrimaryButton size="small" onClick={() => navigate(`/guides/${guide.id}`)}>Open</PrimaryButton>
              <IconAction icon={trashIcon} label={`Delete ${guide.app_name}`} onClick={() => setPendingDelete(guide)} />
            </div>
          </article>
        ))}
      </div>
      </div>
      </div>

      <ConfirmDialog
        open={pendingDelete !== null}
        title={`Delete ${pendingDelete?.app_name ?? 'this guide'}?`}
        confirmLabel="Delete guide"
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => {
          const target = pendingDelete
          setPendingDelete(null)
          if (!target) return
          deleteGuide(target.id).then(refresh).catch((err: Error) => setError(err.message))
        }}
      >
        This removes the saved answers and screenshots. It cannot be undone.
      </ConfirmDialog>
    </main>
  )
}
