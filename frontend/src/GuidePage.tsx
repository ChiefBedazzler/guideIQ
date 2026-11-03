import { useEffect, useId, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { PrimaryButton, SecondaryButton, TertiaryButton } from '@workday/canvas-kit-react/button'
import { Checkbox } from '@workday/canvas-kit-react/checkbox'
import { SystemIcon } from '@workday/canvas-kit-react/icon'
import { Switch } from '@workday/canvas-kit-react/switch'
import {
  arrowDownIcon,
  arrowLeftIcon,
  arrowRightIcon,
  arrowUpIcon,
  bookOpenIcon,
  briefcaseIcon,
  chevronRightIcon,
  clipboardCheckIcon,
  configureIcon,
  dataInputIcon,
  documentIcon,
  downloadIcon,
  exportIcon,
  historyIcon,
  imageIcon,
  lightbulbIcon,
  lockIcon,
  lockKeyholeIcon,
  mailIcon,
  mapIcon,
  packageIcon,
  paperclipIcon,
  plusIcon,
  questionCircleIcon,
  setupIcon,
  trashIcon,
  uploadIcon,
  userIcon,
  xIcon,
} from '@workday/canvas-system-icons-web'

import { generateGuides, getExample, getGuide, imageUrl, listExamples, saveGuide, uploadImage, uploadIssg, uploadTenantConfig, type ExampleSection } from './api'
import {
  AppendixEditor,
  ChecklistEditor,
  FaqEditor,
  ProcedureEditor,
  ProcedureList,
  StringListEditor,
  TableList,
  TextField,
  VersionEditor,
} from './editors'
import {
  applyIssgUpload,
  applyTenantConfigUpload,
  consolidatePermissions,
  fingerprint,
  integrationSecurityPreview,
  tenantConfigPreview,
  issuesFor,
  newId,
  newSecurityDomain,
  newSecurityPersona,
  railItems,
  securityDomainsPreview,
  syncUserGuidePersonas,
  withIsuNames,
  withSecurityDomainsEnabled,
  type DeploymentGuide,
  type GuideProject,
  type Persona,
  type RailItem,
  type SecurityDomain,
  type SecurityPersona,
  type UserGuide,
} from './guide'
import { Banner, EmptyState, FileDrop, FormSection, IconAction, Pill, Skeleton, type Icon } from './ui'

type View = 'map' | 'wizard' | 'review'
type Issue = { sectionId: string; message: string }

const SECTION_ICONS: Record<string, Icon> = {
  details: briefcaseIcon,
  versions: historyIcon,
  support: mailIcon,
  'dep-about': bookOpenIcon,
  'dep-prereq': clipboardCheckIcon,
  'dep-package': packageIcon,
  'dep-install': downloadIcon,
  'dep-setup': setupIcon,
  'dep-tenant': uploadIcon,
  'dep-security': lockIcon,
  'dep-domains': lockKeyholeIcon,
  'dep-config': configureIcon,
  'dep-data': dataInputIcon,
  'dep-faqs': questionCircleIcon,
  'dep-appendix': paperclipIcon,
  'user-about': bookOpenIcon,
  'user-faqs': questionCircleIcon,
  'user-appendix': paperclipIcon,
}

function iconFor(sectionId: string): Icon {
  if (sectionId.startsWith('persona:')) return userIcon
  return SECTION_ICONS[sectionId] ?? documentIcon
}

const GROUPS = ['Shared', 'Deployment guide', 'User guide'] as const

export function GuidePage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const [project, setProject] = useState<GuideProject | null>(null)
  const [view, setView] = useState<View>('map')
  const [sectionId, setSectionId] = useState('details')
  const [loadError, setLoadError] = useState('')
  const [saveState, setSaveState] = useState<'saved' | 'saving' | 'error'>('saved')
  const [examplesOpen, setExamplesOpen] = useState(() => window.matchMedia('(min-width: 1201px)').matches)
  const [downloads, setDownloads] = useState<{ deployment: string; user: string; both: string } | null>(null)
  const [generateError, setGenerateError] = useState('')
  const [generating, setGenerating] = useState(false)

  useEffect(() => {
    const wide = window.matchMedia('(min-width: 1201px)')
    const onChange = (event: MediaQueryListEvent) => setExamplesOpen(event.matches)
    wide.addEventListener('change', onChange)
    return () => wide.removeEventListener('change', onChange)
  }, [])

  useEffect(() => {
    let active = true
    getGuide(id)
      .then((loaded) => {
        if (active) setProject(syncUserGuidePersonas(loaded))
      })
      .catch((err: Error) => {
        if (active) setLoadError(err.message)
      })
    return () => {
      active = false
    }
  }, [id])

  useEffect(() => {
    if (!project) return
    const snapshot = project
    const handle = window.setTimeout(() => {
      setSaveState('saving')
      saveGuide(snapshot)
        .then(() => setSaveState('saved'))
        .catch(() => setSaveState('error'))
    }, 400)
    return () => window.clearTimeout(handle)
    // fingerprint covers every editable field without retriggering on the server timestamp
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project ? fingerprint(project) : ''])

  if (loadError) {
    return (
      <main className="home">
        <div className="stack">
          <Banner tone="error" title="This guide could not be opened">{loadError}</Banner>
          <Link to="/">Back to applications</Link>
        </div>
      </main>
    )
  }
  if (!project) {
    return (
      <div className="app-shell" aria-busy="true">
        <header className="topbar">
          <div className="topbar-left">
            <span className="brand-mark small">IQ</span>
            <Skeleton height={14} width={220} />
          </div>
        </header>
        <div className="workspace examples-closed">
          <nav className="rail">
            <div className="stack" style={{ gap: 12 }}>
              {Array.from({ length: 9 }, (_, index) => <Skeleton key={index} height={36} />)}
            </div>
          </nav>
          <main className="content">
            <div className="content-inner stack-lg">
              <Skeleton height={32} width="45%" />
              <div className="card stack">
                <Skeleton height={18} width="30%" />
                <Skeleton height={44} />
                <Skeleton height={44} />
              </div>
            </div>
          </main>
        </div>
      </div>
    )
  }

  const items = railItems(project)
  const issues = issuesFor(project)
  const current = items.find((item) => item.id === sectionId) ?? items[0]
  const currentIndex = Math.max(items.findIndex((item) => item.id === current.id), 0)
  const issueCount = (id: string) => issues.filter((issue) => issue.sectionId === id).length
  const showExamples = examplesOpen && view === 'wizard'

  function openSection(nextId: string) {
    setSectionId(nextId)
    setView('wizard')
    window.scrollTo({ top: 0 })
  }

  async function createFiles() {
    if (!project) return
    setGenerating(true)
    setGenerateError('')
    try {
      await saveGuide(project)
      setDownloads(await generateGuides(project.id))
      setSaveState('saved')
    } catch (err) {
      setGenerateError(err instanceof Error ? err.message : 'Could not create the Word files')
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-left">
          <Link to="/" className="brand" aria-label="GuideIQ home">
            <span className="brand-mark small">IQ</span>
            <span className="hide-sm">GuideIQ</span>
          </Link>
          <span className="topbar-divider" />
          <div className="topbar-title">
            <strong>{project.app_name}</strong>
            {project.company_name ? <span>{project.company_name}</span> : null}
          </div>
          <SaveStatus state={saveState} />
        </div>
        <div className="topbar-actions">
          <TertiaryButton icon={mapIcon} onClick={() => setView('map')} className="hide-sm">Section map</TertiaryButton>
          <SecondaryButton onClick={() => setView('review')}>Review</SecondaryButton>
          <PrimaryButton icon={exportIcon} onClick={() => { setView('review'); void createFiles() }} disabled={generating}>
            {generating ? 'Creating…' : 'Create Word files'}
          </PrimaryButton>
        </div>
      </header>
      <div className={showExamples ? 'workspace' : 'workspace examples-closed'}>
        <nav className="rail" aria-label="Guide sections">
          {GROUPS.map((group) => (
            <div className="rail-group" key={group}>
              <p className="rail-label">{group}</p>
              {items.filter((item) => item.group === group).map((item) => {
                const open = issueCount(item.id)
                const active = view === 'wizard' && item.id === current.id
                return (
                  <button
                    key={item.id}
                    className={active ? 'rail-item active' : 'rail-item'}
                    aria-current={active ? 'page' : undefined}
                    onClick={() => openSection(item.id)}
                  >
                    <span className="rail-icon"><SystemIcon icon={iconFor(item.id)} size={18} /></span>
                    <span className="rail-item-label">{item.label}</span>
                    {open ? <Pill tone="warning" count title={`${open} open ${open === 1 ? 'item' : 'items'}`}>{open}</Pill> : null}
                  </button>
                )
              })}
            </div>
          ))}
        </nav>
        <main className="content">
          {view === 'map' ? (
            <SectionMap project={project} issueCount={issueCount} onChange={(next) => setProject(syncUserGuidePersonas(next))} onOpen={openSection} />
          ) : null}
          {view === 'wizard' ? (
            <div className="content-inner">
              <div className="page-head">
                <div className="page-head-text">
                  <h1 className="page-title">{current.label}</h1>
                  <div className="page-head-meta">
                    <Pill tone={current.optional ? 'neutral' : 'brand'}>{current.optional ? 'Optional' : 'Required'}</Pill>
                    <span className="secondary">{current.group} · Section {currentIndex + 1} of {items.length}</span>
                  </div>
                </div>
                {!examplesOpen && current.heading ? (
                  <button className="example-toggle" onClick={() => setExamplesOpen(true)}>
                    <SystemIcon icon={lightbulbIcon} size={18} />
                    See an example
                  </button>
                ) : null}
              </div>
              <SectionForm project={project} sectionId={current.id} onChange={(next) => setProject(syncUserGuidePersonas(next))} />
              <div className="pager">
                <SecondaryButton
                  icon={arrowLeftIcon}
                  disabled={currentIndex === 0}
                  onClick={() => openSection(items[currentIndex - 1].id)}
                >
                  Back
                </SecondaryButton>
                <div className="pager-progress">
                  <span className="progress-track" aria-hidden="true">
                    <span className="progress-fill" style={{ display: 'block', width: `${((currentIndex + 1) / items.length) * 100}%` }} />
                  </span>
                  <span>{currentIndex + 1} / {items.length}</span>
                </div>
                {currentIndex < items.length - 1 ? (
                  <PrimaryButton icon={arrowRightIcon} iconPosition="end" onClick={() => openSection(items[currentIndex + 1].id)}>Next</PrimaryButton>
                ) : (
                  <PrimaryButton icon={arrowRightIcon} iconPosition="end" onClick={() => setView('review')}>Review</PrimaryButton>
                )}
              </div>
            </div>
          ) : null}
          {view === 'review' ? (
            <Review
              project={project}
              items={items}
              issues={issues}
              downloads={downloads}
              generating={generating}
              error={generateError}
              onCreate={createFiles}
              onJump={openSection}
              onBack={() => navigate('/')}
            />
          ) : null}
        </main>
        {showExamples ? (
          <ExamplePanel
            heading={current.heading}
            guide={current.guide}
            onClose={() => setExamplesOpen(false)}
          />
        ) : null}
      </div>
    </div>
  )
}

function SaveStatus({ state }: { state: 'saved' | 'saving' | 'error' }) {
  if (state === 'saving') return <Pill tone="neutral" dot>Saving…</Pill>
  if (state === 'error') return <Pill tone="danger" dot>Save failed</Pill>
  return <Pill tone="success" dot>Saved</Pill>
}

function SectionMap({
  project,
  issueCount,
  onChange,
  onOpen,
}: {
  project: GuideProject
  issueCount: (id: string) => number
  onChange: (project: GuideProject) => void
  onOpen: (id: string) => void
}) {
  const deployment = project.deployment
  const user = project.user_guide
  const [personaName, setPersonaName] = useState('')

  function setDeployment(patch: Partial<DeploymentGuide>) {
    onChange({ ...project, deployment: { ...deployment, ...patch } })
  }
  function setUser(patch: Partial<UserGuide>) {
    onChange({ ...project, user_guide: { ...user, ...patch } })
  }
  function setPersona(id: string, patch: Partial<Persona>) {
    setUser({ personas: user.personas.map((persona) => (persona.id === id ? { ...persona, ...patch } : persona)) })
  }
  function addPersona() {
    const name = personaName.trim()
    if (!name) return
    setUser({ personas: [...user.personas, { id: newId(), name, enabled: true, required: false, tasks: [], source_id: '' }] })
    setPersonaName('')
  }

  return (
    <div className="content-wide">
      <div className="page-head">
        <div className="page-head-text">
          <h1 className="page-title">Choose the sections this app needs</h1>
          <p className="secondary">
            Required sections stay in both guides. Turn on optional sections only when this application uses them.
            Version history and support are entered once and written into both files.
          </p>
        </div>
        <PrimaryButton icon={arrowRightIcon} iconPosition="end" onClick={() => onOpen('details')}>Start the walkthrough</PrimaryButton>
      </div>
      <div className="map-grid">
        <section className="card map-card">
          <div className="map-card-head">
            <h2 className="section-title">Deployment guide</h2>
          </div>
          <div className="map-list">
            <MapRow id="dep-about" label="About this Guide" issues={issueCount('dep-about')} onOpen={onOpen} />
            <MapRow id="dep-prereq" label="Prerequisites" issues={issueCount('dep-prereq')} onOpen={onOpen} />
            <ToggleRow
              label="Workday Accounts"
              hint="Implementer accounts, ISUs, or other accounts."
              checked={deployment.accounts_enabled}
              onChange={(accounts_enabled) => setDeployment({ accounts_enabled })}
              onOpen={() => onOpen('dep-prereq')}
            />
            <MapRow id="dep-package" label="Installation package" issues={issueCount('dep-package')} onOpen={onOpen} />
            <MapRow id="dep-install" label="Application installation" issues={issueCount('dep-install')} onOpen={onOpen} />
            <MapRow id="dep-setup" label="Application set up" issues={issueCount('dep-setup')} onOpen={onOpen} />
            <ToggleRow
              label="Install tenant configuration"
              hint="Implementation types and instances from a tenant configuration sheet."
              checked={deployment.tenant_config.enabled}
              onChange={(enabled) => setDeployment({ tenant_config: { ...deployment.tenant_config, enabled } })}
            />
            {deployment.tenant_config.enabled ? (
              <MapRow id="dep-tenant" label="Tenant configuration" nested issues={issueCount('dep-tenant')} onOpen={onOpen} />
            ) : null}
            <ToggleRow
              label="Integration security"
              hint="Integration System User, security group, and domain permissions."
              checked={deployment.integration_security.enabled}
              onChange={(enabled) =>
                setDeployment({ integration_security: { ...deployment.integration_security, enabled } })
              }
            />
            {deployment.integration_security.enabled ? (
              <MapRow id="dep-security" label="ISU and security group" nested issues={issueCount('dep-security')} onOpen={onOpen} />
            ) : null}
            <ToggleRow
              label="Application security domains"
              hint="Custom domains delivered with the app, the personas who use them, and the permission matrix."
              checked={deployment.security_domains.enabled}
              onChange={(enabled) => setDeployment(withSecurityDomainsEnabled(deployment, enabled))}
            />
            {deployment.security_domains.enabled ? (
              <MapRow id="dep-domains" label="Security domains" nested issues={issueCount('dep-domains')} onOpen={onOpen} />
            ) : null}
            <ToggleRow
              label="Workday configuration"
              hint="Studio integrations, RaaS, or Prism pipelines."
              checked={deployment.wd_config_enabled}
              onChange={(wd_config_enabled) => setDeployment({ wd_config_enabled })}
              onOpen={deployment.wd_config_enabled ? () => onOpen('dep-config') : undefined}
            />
            <ToggleRow
              label="Loading data"
              hint="Only if someone has to load data after install."
              checked={deployment.data_load_enabled}
              onChange={(data_load_enabled) => setDeployment({ data_load_enabled })}
              onOpen={deployment.data_load_enabled ? () => onOpen('dep-data') : undefined}
            />
            <MapRow id="dep-faqs" label="FAQs" issues={issueCount('dep-faqs')} onOpen={onOpen} />
            <ToggleRow
              label="Appendix"
              hint="Reference topics at the end of the guide."
              checked={deployment.appendix_enabled}
              onChange={(appendix_enabled) => setDeployment({ appendix_enabled })}
              onOpen={deployment.appendix_enabled ? () => onOpen('dep-appendix') : undefined}
            />
          </div>
        </section>
        <section className="card map-card">
          <div className="map-card-head">
            <h2 className="section-title">User guide</h2>
          </div>
          <div className="map-list">
            <MapRow id="user-about" label="About this Guide" issues={issueCount('user-about')} onOpen={onOpen} />
            {user.personas.map((persona) =>
              persona.required ? (
                <MapRow
                  key={persona.id}
                  id={`persona:${persona.id}`}
                  label={`Application usage — ${persona.name}`}
                  hint="The main persona for this app."
                  issues={issueCount(`persona:${persona.id}`)}
                  onOpen={onOpen}
                />
              ) : (
                <ToggleRow
                  key={persona.id}
                  label={persona.name}
                  hint="Persona"
                  checked={persona.enabled}
                  onChange={(enabled) => setPersona(persona.id, { enabled })}
                  onOpen={persona.enabled ? () => onOpen(`persona:${persona.id}`) : undefined}
                  onRemove={() => setUser({ personas: user.personas.filter((entry) => entry.id !== persona.id) })}
                />
              ),
            )}
            <div className="map-add">
              <input
                value={personaName}
                aria-label="New persona name"
                placeholder="Add a persona, such as Approver"
                onChange={(event) => setPersonaName(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') addPersona()
                }}
              />
              <SecondaryButton onClick={addPersona} disabled={!personaName.trim()}>Add persona</SecondaryButton>
            </div>
            <MapRow id="user-faqs" label="FAQs" issues={issueCount('user-faqs')} onOpen={onOpen} />
            <ToggleRow
              label="Appendix"
              hint="Reference topics at the end of the guide."
              checked={user.appendix_enabled}
              onChange={(appendix_enabled) => setUser({ appendix_enabled })}
              onOpen={user.appendix_enabled ? () => onOpen('user-appendix') : undefined}
            />
          </div>
        </section>
      </div>
    </div>
  )
}

function MapRow({
  id,
  label,
  hint = 'Required',
  nested = false,
  issues,
  onOpen,
}: {
  id: string
  label: string
  hint?: string
  nested?: boolean
  issues: number
  onOpen: (id: string) => void
}) {
  return (
    <div
      className={nested ? 'map-row clickable nested' : 'map-row clickable'}
      role="button"
      tabIndex={0}
      aria-label={`Edit ${label}`}
      onClick={() => onOpen(id)}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          onOpen(id)
        }
      }}
    >
      <span className="map-row-lead"><SystemIcon icon={iconFor(id)} size={20} color="#6b7280" /></span>
      <span className="map-row-text">
        <strong>{label}</strong>
        <span>{hint}</span>
      </span>
      <span className="map-row-end">
        {issues ? <Pill tone="warning">{issues} open</Pill> : null}
        <SystemIcon icon={chevronRightIcon} size={20} color="#9ca3af" />
      </span>
    </div>
  )
}

function ToggleRow({
  label,
  hint,
  checked,
  onChange,
  onOpen,
  onRemove,
}: {
  label: string
  hint?: string
  checked: boolean
  onChange: (checked: boolean) => void
  onOpen?: () => void
  onRemove?: () => void
}) {
  const switchId = useId()
  return (
    <div className="map-row">
      <span className="map-row-lead">
        <Switch id={switchId} checked={checked} onChange={(event) => onChange(event.target.checked)} />
      </span>
      <label className="map-row-text" htmlFor={switchId} style={{ cursor: 'pointer' }}>
        <strong>{label}</strong>
        {hint ? <span>{hint}</span> : null}
      </label>
      <span className="map-row-end">
        <Pill tone={checked ? 'success' : 'neutral'}>{checked ? 'On' : 'Off'}</Pill>
        {onRemove ? <IconAction icon={trashIcon} label={`Remove ${label}`} onClick={onRemove} /> : null}
        {onOpen ? <IconAction icon={chevronRightIcon} label={`Edit ${label}`} onClick={onOpen} /> : null}
      </span>
    </div>
  )
}

function LogoField({
  project,
  onChange,
}: {
  project: GuideProject
  onChange: (project: GuideProject) => void
}) {
  const [error, setError] = useState('')

  async function onFile(file: File) {
    setError('')
    try {
      const logoId = await uploadImage(project.id, file)
      onChange({ ...project, logo_id: logoId })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not upload the logo')
    }
  }

  return (
    <div className="stack">
      <FileDrop
        accept="image/png,image/jpeg,image/gif"
        icon={imageIcon}
        title={project.logo_id ? 'Company logo' : 'Drop a logo here'}
        hint="PNG, JPEG, or GIF."
        actionLabel={project.logo_id ? 'Replace logo' : 'Upload logo'}
        onFile={(file) => void onFile(file)}
      >
        {project.logo_id ? (
          <div className="row">
            <img className="logo-preview" src={imageUrl(project.id, project.logo_id)} alt="Company logo" />
            <TertiaryButton size="small" icon={trashIcon} onClick={() => onChange({ ...project, logo_id: null })}>Remove</TertiaryButton>
          </div>
        ) : null}
      </FileDrop>
      {error ? <Banner tone="error">{error}</Banner> : null}
    </div>
  )
}

function SectionForm({
  project,
  sectionId,
  onChange,
}: {
  project: GuideProject
  sectionId: string
  onChange: (project: GuideProject) => void
}) {
  const deployment = project.deployment
  const user = project.user_guide
  const [issgBusy, setIssgBusy] = useState(false)
  const [issgError, setIssgError] = useState('')
  const [tenantBusy, setTenantBusy] = useState(false)
  const [tenantError, setTenantError] = useState('')
  const setDeployment = (patch: Partial<DeploymentGuide>) =>
    onChange({ ...project, deployment: { ...deployment, ...patch } })
  const setUser = (patch: Partial<UserGuide>) => onChange({ ...project, user_guide: { ...user, ...patch } })

  if (sectionId === 'details') {
    return (
      <div className="section-grid">
        <FormSection title="Cover" description="Both names appear on the cover of each Word file.">
          <TextField label="Company name" hint="This is the first line of both covers." value={project.company_name} onChange={(company_name) => onChange({ ...project, company_name })} />
          <TextField label="Application name" hint="This is the title on both covers." value={project.app_name} onChange={(app_name) => onChange({ ...project, app_name })} />
        </FormSection>
        <FormSection title="Company logo" description="This replaces the partner logo in the header of both Word files.">
          <LogoField project={project} onChange={onChange} />
        </FormSection>
        <div className="section-span">
          <FormSection
            title="Related documents"
            description="The deployment guide and user guide are already listed as companions of each other."
          >
            <StringListEditor
              items={project.related_docs}
              onChange={(related_docs) => onChange({ ...project, related_docs })}
              addLabel="Add a related file"
              placeholder="Security matrix.xlsx"
            />
          </FormSection>
        </div>
      </div>
    )
  }
  if (sectionId === 'versions') {
    return (
      <FormSection title="Version history" description="Each row becomes a line in the Version Control table of both guides.">
        <VersionEditor rows={project.versions} onChange={(versions) => onChange({ ...project, versions })} />
      </FormSection>
    )
  }
  if (sectionId === 'support') {
    return (
      <div className="section-grid">
        <FormSection title="Contact" description="Who readers reach for help with this application.">
          <TextField label="Contact name" value={project.support_name} onChange={(support_name) => onChange({ ...project, support_name })} />
          <TextField label="Email" value={project.support_email} onChange={(support_email) => onChange({ ...project, support_email })} />
        </FormSection>
        <FormSection title="Notes">
          <TextField label="Notes" hint="Hours, a queue, or anything else the reader should know." value={project.support_notes} multiline onChange={(support_notes) => onChange({ ...project, support_notes })} />
        </FormSection>
      </div>
    )
  }
  if (sectionId === 'dep-about') {
    return (
      <FormSection title="About this guide" description="Who the deployment guide is for and what it covers.">
        <div className="grid-2">
          <TextField label="Audience" value={deployment.audience} multiline onChange={(audience) => setDeployment({ audience })} />
          <TextField label="Purpose" value={deployment.purpose} multiline onChange={(purpose) => setDeployment({ purpose })} />
        </div>
      </FormSection>
    )
  }
  if (sectionId === 'dep-prereq') {
    return (
      <div className="section-grid">
        <FormSection title="Workday tenant" description="Platform components the tenant needs before install.">
          <TextField
            label="Workday tenant"
            hint="Written under Workday Tenant. Edit the list for this app."
            value={deployment.tenant_notes}
            multiline
            onChange={(tenant_notes) => setDeployment({ tenant_notes })}
          />
        </FormSection>
        <FormSection title="Roles and skills" description="Who should carry out the deployment.">
          <TextField
            label="Roles and skills"
            hint="Written under Roles and Skills."
            value={deployment.roles_notes}
            multiline
            onChange={(roles_notes) => setDeployment({ roles_notes })}
          />
        </FormSection>
        <div className="section-span">
          <FormSection title="Workday accounts" description="Implementer accounts and Integration System Users.">
            <label className="check-line">
              <Checkbox
                checked={deployment.accounts_enabled}
                label="This app needs specific Workday accounts"
                onChange={(event) => setDeployment({ accounts_enabled: event.target.checked })}
              />
            </label>
            {deployment.accounts_enabled ? (
              <TextField
                label="Workday accounts"
                hint="Implementer accounts stay in this list. ISU names from Integration security are added as bullets."
                value={deployment.accounts}
                multiline
                onChange={(accounts) => setDeployment({ accounts })}
              />
            ) : null}
          </FormSection>
        </div>
      </div>
    )
  }
  if (sectionId === 'dep-package') {
    return (
      <FormSection title="Package contents" description="Checked items are listed under Installation Package Content.">
        <ChecklistEditor items={deployment.package_items} onChange={(package_items) => setDeployment({ package_items })} addLabel="Add a package item" />
      </FormSection>
    )
  }
  if (sectionId === 'dep-install') {
    return (
      <FormSection title="Installation steps" description="Written into the deployment guide exactly as shown.">
        <TextField
          label="Installation steps"
          hint="Starts from the standard installation steps, with this app's name filled in. Edit them here if the name or the steps change."
          value={deployment.installation}
          multiline
          onChange={(installation) => setDeployment({ installation })}
        />
      </FormSection>
    )
  }
  if (sectionId === 'dep-tenant') {
    return (
      <TenantConfigForm
        project={project}
        busy={tenantBusy}
        error={tenantError}
        onFile={(file) => {
          setTenantError('')
          setTenantBusy(true)
          uploadTenantConfig(project.id, file)
            .then((parsed) => onChange(applyTenantConfigUpload(project, parsed)))
            .catch((err: unknown) => {
              setTenantError(err instanceof Error ? err.message : 'Could not read that tenant configuration sheet')
            })
            .finally(() => setTenantBusy(false))
        }}
      />
    )
  }
  if (sectionId === 'dep-security') {
    const security = deployment.integration_security
    return (
      <IntegrationSecurityForm
        project={project}
        busy={issgBusy}
        error={issgError}
        onFile={(file) => {
          setIssgError('')
          setIssgBusy(true)
          uploadIssg(project.id, file)
            .then((parsed) => onChange(applyIssgUpload(project, parsed)))
            .catch((err: unknown) => {
              setIssgError(err instanceof Error ? err.message : 'Could not read that security group sheet')
            })
            .finally(() => setIssgBusy(false))
        }}
        onNames={(isu_names) => setDeployment(withIsuNames(deployment, isu_names))}
        onIntro={(intro) => setDeployment({ integration_security: { ...security, intro } })}
        onGroup={(security_group_name) => setDeployment({ integration_security: { ...security, security_group_name } })}
        onPermissions={(permissions) => setDeployment({ integration_security: { ...security, permissions } })}
      />
    )
  }
  if (sectionId === 'dep-domains') {
    return <SecurityDomainsForm deployment={deployment} appName={project.app_name} setDeployment={setDeployment} />
  }
  if (sectionId === 'dep-setup') {
    return (
      <div className="stack-lg">
        <FormSection title="Introduction">
          <TextField label="Introduction" value={deployment.setup_intro} multiline onChange={(setup_intro) => setDeployment({ setup_intro })} />
        </FormSection>
        <FormSection
          title="Setup topics"
          description="Add a topic for each remaining setup task, such as the WQL domain policy and set up values. Mark a topic not applicable if this app does not use it. The heading stays in the guide."
        >
          <ProcedureList
            projectId={project.id}
            procedures={deployment.setup_topics}
            onChange={(setup_topics) => setDeployment({ setup_topics })}
            addLabel="Add setup topic"
          />
        </FormSection>
      </div>
    )
  }
  if (sectionId === 'dep-config') {
    return (
      <div className="stack-lg">
        <FormSection title="Introduction">
          <TextField label="Introduction" value={deployment.wd_config_intro} multiline onChange={(wd_config_intro) => setDeployment({ wd_config_intro })} />
        </FormSection>
        <FormSection title="Configuration topics" description="Studio integrations, RaaS, or Prism pipelines this app needs.">
          <ProcedureList
            projectId={project.id}
            procedures={deployment.wd_config_topics}
            onChange={(wd_config_topics) => setDeployment({ wd_config_topics })}
            addLabel="Add configuration topic"
            presets={['Configure Integration', 'Configure RaaS', 'Configure Prism Pipeline']}
          />
        </FormSection>
      </div>
    )
  }
  if (sectionId === 'dep-data') {
    return (
      <FormSection title="Loading data" description="Steps someone follows to load data after install.">
        <ProcedureEditor
          projectId={project.id}
          procedure={deployment.data_load}
          onChange={(data_load) => setDeployment({ data_load })}
        />
      </FormSection>
    )
  }
  if (sectionId === 'dep-faqs') {
    return (
      <FaqBlock
        notApplicable={deployment.faqs_not_applicable}
        note={deployment.faqs_not_applicable_note}
        faqs={deployment.faqs}
        onNotApplicable={(faqs_not_applicable) => setDeployment({ faqs_not_applicable })}
        onNote={(faqs_not_applicable_note) => setDeployment({ faqs_not_applicable_note })}
        onFaqs={(faqs) => setDeployment({ faqs })}
      />
    )
  }
  if (sectionId === 'dep-appendix') {
    return (
      <FormSection title="Appendix topics" description="Reference material at the end of the deployment guide.">
        <AppendixEditor projectId={project.id} topics={deployment.appendix} onChange={(appendix) => setDeployment({ appendix })} />
      </FormSection>
    )
  }
  if (sectionId === 'user-about') {
    return (
      <FormSection title="About this guide" description="Who the user guide is for and what it covers.">
        <div className="grid-2">
          <TextField label="Audience" value={user.audience} multiline onChange={(audience) => setUser({ audience })} />
          <TextField label="Purpose" value={user.purpose} multiline onChange={(purpose) => setUser({ purpose })} />
        </div>
        <TextField
          label="Assumption"
          hint="Shown after the related documents."
          value={user.assumption}
          multiline
          onChange={(assumption) => setUser({ assumption })}
        />
      </FormSection>
    )
  }
  if (sectionId.startsWith('persona:')) {
    const personaId = sectionId.slice('persona:'.length)
    const persona = user.personas.find((entry) => entry.id === personaId)
    if (!persona) {
      return <EmptyState icon={userIcon} title="Persona not found">That persona is no longer in this guide.</EmptyState>
    }
    return (
      <div className="stack-lg">
        <FormSection title="Persona">
          <TextField
            label="Persona name"
            hint={
              persona.source_id
                ? 'This name comes from the deployment guide persona.'
                : 'This becomes the heading, for example Application Usage - Approver.'
            }
            value={persona.name}
            onChange={(name) => {
              const personas = user.personas.map((entry) => (entry.id === persona.id ? { ...entry, name } : entry))
              if (!persona.source_id) {
                setUser({ personas })
                return
              }
              onChange({
                ...project,
                deployment: {
                  ...deployment,
                  security_domains: {
                    ...deployment.security_domains,
                    personas: deployment.security_domains.personas.map((entry) =>
                      entry.id === persona.source_id ? { ...entry, name } : entry,
                    ),
                  },
                },
                user_guide: { ...user, personas },
              })
            }}
          />
        </FormSection>
        <FormSection title="Tasks" description="Add one task for each thing this person does in the app. Put a screenshot on the steps that need one.">
          <ProcedureList
            projectId={project.id}
            procedures={persona.tasks}
            onChange={(tasks) =>
              setUser({ personas: user.personas.map((entry) => (entry.id === persona.id ? { ...entry, tasks } : entry)) })
            }
            addLabel="Add task"
          />
        </FormSection>
      </div>
    )
  }
  if (sectionId === 'user-faqs') {
    return (
      <FaqBlock
        notApplicable={user.faqs_not_applicable}
        note={user.faqs_not_applicable_note}
        faqs={user.faqs}
        onNotApplicable={(faqs_not_applicable) => setUser({ faqs_not_applicable })}
        onNote={(faqs_not_applicable_note) => setUser({ faqs_not_applicable_note })}
        onFaqs={(faqs) => setUser({ faqs })}
      />
    )
  }
  if (sectionId === 'user-appendix') {
    return (
      <FormSection title="Appendix topics" description="Reference material at the end of the user guide.">
        <AppendixEditor projectId={project.id} topics={user.appendix} onChange={(appendix) => setUser({ appendix })} />
      </FormSection>
    )
  }
  return null
}

function TenantConfigForm({
  project,
  busy,
  error,
  onFile,
}: {
  project: GuideProject
  busy: boolean
  error: string
  onFile: (file: File) => void
}) {
  const config = project.deployment.tenant_config
  const items = config.items.filter((item) => item.implementation_type.trim() || item.instances.some((name) => name.trim()))
  return (
    <div className="stack-lg">
      <Banner tone="info">
        These steps are written into Application Set Up, after the introduction and before the Integration System User steps.
      </Banner>
      <FormSection
        title="Tenant configuration sheet"
        description="The sheet needs Implementation Type and Instances columns. Replacing the sheet replaces the list below."
      >
        <FileDrop
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          icon={uploadIcon}
          title={config.source_filename || 'Tenant configuration sheet'}
          hint={config.source_filename ? 'Loaded from this workbook.' : 'Drop a tenant configuration .xlsx here.'}
          actionLabel={busy ? 'Reading sheet…' : config.source_filename ? 'Replace sheet' : 'Upload sheet'}
          busy={busy}
          onFile={onFile}
        />
        {error ? <Banner tone="error" title="The sheet could not be read">{error}</Banner> : null}
      </FormSection>
      <FormSection title="Imported tenant configuration" description="Each implementation type becomes a bullet. Each instance is nested under that type.">
        {items.length ? (
          <ul className="issue-group">
            {items.map((item, index) => (
              <li key={`${item.implementation_type}-${index}`}>
                <strong>{item.implementation_type.trim() || 'Instances'}</strong>
                {item.instances.some((name) => name.trim()) ? (
                  <ul>
                    {item.instances.filter((name) => name.trim()).map((name) => (
                      <li key={name}>{name}</li>
                    ))}
                  </ul>
                ) : null}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState icon={uploadIcon} title="No tenant configuration yet">
            Upload a sheet to list the implementation types and instances.
          </EmptyState>
        )}
      </FormSection>
      <FormSection title="What the guide will say">
        <pre className="preview-block">{tenantConfigPreview(project)}</pre>
      </FormSection>
    </div>
  )
}

function moveEntry<T>(items: T[], index: number, direction: -1 | 1): T[] {
  const next = index + direction
  if (next < 0 || next >= items.length) return items
  const copy = items.slice()
  const [item] = copy.splice(index, 1)
  copy.splice(next, 0, item)
  return copy
}

function SecurityDomainsForm({
  deployment,
  appName,
  setDeployment,
}: {
  deployment: DeploymentGuide
  appName: string
  setDeployment: (patch: Partial<DeploymentGuide>) => void
}) {
  const section = deployment.security_domains
  const update = (patch: Partial<typeof section>) => setDeployment({ security_domains: { ...section, ...patch } })
  const personas = section.personas
  const domains = section.domains
  const setPersona = (id: string, patch: Partial<SecurityPersona>) =>
    update({ personas: personas.map((persona) => (persona.id === id ? { ...persona, ...patch } : persona)) })
  const setDomain = (id: string, patch: Partial<SecurityDomain>) =>
    update({ domains: domains.map((domain) => (domain.id === id ? { ...domain, ...patch } : domain)) })

  return (
    <div className="section-grid">
      <div className="section-span">
        <Banner tone="info">
          Use this when the application delivers its own security domains. The domain count, personas, and matrix are written under Set Up Application Security Domains.
        </Banner>
      </div>
      <div className="section-span">
        <FormSection title="Personas" description="Who these domains are for, and what each persona is allowed to do.">
          {personas.length === 0 ? (
            <EmptyState icon={userIcon} title="No personas yet">
              Add a persona when readers need to know who receives access to these domains.
            </EmptyState>
          ) : (
            <div className="stack">
              {personas.map((persona, index) => (
                <div className="card-sub item-card" key={persona.id}>
                  <div className="item-card-head">
                    <span className="item-index">{index + 1}</span>
                    <span className="subsection-title">{persona.name.trim() || 'New persona'}</span>
                    <span className="row-actions">
                      <IconAction icon={arrowUpIcon} label="Move persona up" disabled={index === 0} onClick={() => update({ personas: moveEntry(personas, index, -1) })} />
                      <IconAction icon={arrowDownIcon} label="Move persona down" disabled={index === personas.length - 1} onClick={() => update({ personas: moveEntry(personas, index, 1) })} />
                      <IconAction icon={trashIcon} label="Remove persona" onClick={() => update({ personas: personas.filter((entry) => entry.id !== persona.id) })} />
                    </span>
                  </div>
                  <TextField
                    label="Persona name"
                    hint="Numbered in the guide, for example Administrator."
                    value={persona.name}
                    onChange={(name) => setPersona(persona.id, { name })}
                  />
                  <TextField
                    label="Summary"
                    hint="One sentence on what this persona does."
                    value={persona.summary}
                    multiline
                    onChange={(summary) => setPersona(persona.id, { summary })}
                  />
                  <StringListEditor
                    items={persona.capabilities}
                    onChange={(capabilities) => setPersona(persona.id, { capabilities })}
                    addLabel="Add a capability"
                    placeholder="Maintain API configuration and credentials."
                  />
                </div>
              ))}
            </div>
          )}
          <div className="add-row">
            <SecondaryButton icon={plusIcon} onClick={() => update({ personas: [...personas, newSecurityPersona()] })}>Add persona</SecondaryButton>
          </div>
        </FormSection>
      </div>
      <div className="section-span">
        <FormSection title="Security domain matrix" description="Each row is one domain readers create from App Manager, then Configure.">
          {domains.length === 0 ? (
            <EmptyState icon={lockKeyholeIcon} title="No security domains yet">
              Add each custom domain, the group it is assigned to, and the access that group needs.
            </EmptyState>
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Security Domain</th>
                    <th>Purpose</th>
                    <th>Assigned Security Group</th>
                    <th>Access</th>
                    <th className="action-cell" aria-label="Actions" />
                  </tr>
                </thead>
                <tbody>
                  {domains.map((domain, index) => (
                    <tr key={domain.id}>
                      <td>
                        <input value={domain.name} aria-label={`Security domain, row ${index + 1}`} onChange={(event) => setDomain(domain.id, { name: event.target.value })} />
                      </td>
                      <td>
                        <input value={domain.purpose} aria-label={`Purpose, row ${index + 1}`} onChange={(event) => setDomain(domain.id, { purpose: event.target.value })} />
                      </td>
                      <td>
                        <input value={domain.security_group} aria-label={`Assigned security group, row ${index + 1}`} onChange={(event) => setDomain(domain.id, { security_group: event.target.value })} />
                      </td>
                      <td>
                        <input value={domain.access} aria-label={`Access, row ${index + 1}`} onChange={(event) => setDomain(domain.id, { access: event.target.value })} />
                      </td>
                      <td className="action-cell">
                        <IconAction icon={trashIcon} label={`Remove domain ${index + 1}`} onClick={() => update({ domains: domains.filter((entry) => entry.id !== domain.id) })} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="add-row">
            <SecondaryButton icon={plusIcon} onClick={() => update({ domains: [...domains, newSecurityDomain()] })}>Add domain</SecondaryButton>
          </div>
        </FormSection>
      </div>
      <div className="section-span">
        <FormSection title="What the guide will say" description="A preview of this section in the deployment guide.">
          <pre className="preview-block">{securityDomainsPreview(appName, section)}</pre>
        </FormSection>
      </div>
    </div>
  )
}

function IntegrationSecurityForm({
  project,
  busy,
  error,
  onFile,
  onNames,
  onIntro,
  onGroup,
  onPermissions,
}: {
  project: GuideProject
  busy: boolean
  error: string
  onFile: (file: File) => void
  onNames: (names: string[]) => void
  onIntro: (intro: string) => void
  onGroup: (name: string) => void
  onPermissions: (table: GuideProject['deployment']['integration_security']['permissions']) => void
}) {
  const security = project.deployment.integration_security
  const hasPermissions = security.permissions.rows.some((row) => row.some((cell) => cell.trim()))
  useEffect(() => {
    const next = consolidatePermissions(security.permissions)
    if (next !== security.permissions) onPermissions(next)
  }, [onPermissions, security.permissions])
  return (
    <div className="section-grid">
      <div className="section-span">
        <Banner tone="info">
          These steps are written at the start of Application Set Up. Enter the ISU names, or upload a View Integration System Security Group sheet to fill the names, the security group, and the permissions table.
        </Banner>
      </div>
      <FormSection title="Why the ISU is needed">
        <TextField
          label="Why this ISU is required"
          hint="Shown under Create Integration System User. Change it when this app does not use those business process steps."
          value={security.intro}
          multiline
          onChange={onIntro}
        />
      </FormSection>
      <FormSection title="Integration System Users" description="Changing an ISU name here also updates Workday Accounts.">
        <StringListEditor
          items={security.isu_names}
          onChange={onNames}
          addLabel="Add an ISU"
          placeholder="ISU_AppName"
        />
      </FormSection>
      <div className="section-span">
      <FormSection title="Security group" description="Uploading a sheet replaces the group name, the ISU list, and the permission rows.">
        <TextField
          label="Security group name"
          hint="Filled from the sheet. This is the Name on Create Security Group."
          value={security.security_group_name}
          onChange={onGroup}
        />
        <FileDrop
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          icon={uploadIcon}
          title={security.source_filename || 'Security group sheet'}
          hint={security.source_filename ? 'Loaded from this workbook.' : 'Drop a View Integration System Security Group .xlsx here.'}
          actionLabel={busy ? 'Reading sheet…' : security.source_filename ? 'Replace sheet' : 'Upload sheet'}
          busy={busy}
          onFile={onFile}
        />
        {error ? <Banner tone="error" title="The sheet could not be read">{error}</Banner> : null}
      </FormSection>
      </div>
      <div className="section-span">
      <FormSection
        title="Domain Security Policy Permissions"
        description={hasPermissions ? 'These rows are written under that heading. Correct a cell here if the sheet needs a change.' : undefined}
      >
        {hasPermissions ? (
          <TableList
            heading=""
            allowAdd={false}
            tables={[security.permissions]}
            onChange={(tables) => onPermissions(tables[0] ?? { ...security.permissions, rows: [] })}
          />
        ) : (
          <EmptyState icon={lockIcon} title="No permissions yet">
            Upload a security group sheet to fill Domain Security Policy Permissions.
          </EmptyState>
        )}
      </FormSection>
      </div>
      <div className="section-span">
      <FormSection title="What the guide will say" description="A preview of the steps written into the deployment guide.">
        <pre className="preview-block">{integrationSecurityPreview(security)}</pre>
      </FormSection>
      </div>
    </div>
  )
}

function FaqBlock({
  notApplicable,
  note,
  faqs,
  onNotApplicable,
  onNote,
  onFaqs,
}: {
  notApplicable: boolean
  note: string
  faqs: GuideProject['deployment']['faqs']
  onNotApplicable: (value: boolean) => void
  onNote: (value: string) => void
  onFaqs: (faqs: GuideProject['deployment']['faqs']) => void
}) {
  return (
    <FormSection title="Frequently asked questions" description="Questions readers ask about this application.">
      <label className="check-line">
        <Checkbox
          checked={notApplicable}
          label="No application-specific FAQs"
          onChange={(event) => onNotApplicable(event.target.checked)}
        />
      </label>
      {notApplicable ? (
        <TextField label="Note for the guide" value={note} multiline onChange={onNote} />
      ) : (
        <FaqEditor faqs={faqs} onChange={onFaqs} />
      )}
    </FormSection>
  )
}

function Review({
  project,
  items,
  issues,
  downloads,
  generating,
  error,
  onCreate,
  onJump,
  onBack,
}: {
  project: GuideProject
  items: RailItem[]
  issues: Issue[]
  downloads: { deployment: string; user: string; both: string } | null
  generating: boolean
  error: string
  onCreate: () => void
  onJump: (id: string) => void
  onBack: () => void
}) {
  const grouped = items
    .map((item) => ({ item, messages: issues.filter((issue) => issue.sectionId === item.id).map((issue) => issue.message) }))
    .filter((entry) => entry.messages.length)
  return (
    <div className="content-wide stack-lg">
      <div className="page-head" style={{ marginBottom: 0 }}>
        <div className="page-head-text">
          <h1 className="page-title">Review {project.app_name}</h1>
          <p className="secondary">
            Creating the files writes a deployment guide and a user guide from the Workday templates. Open each file in Word so the table of contents can refresh.
          </p>
        </div>
        <TertiaryButton icon={arrowLeftIcon} onClick={onBack}>All applications</TertiaryButton>
      </div>

      <div className="kpi-grid">
        <div className="card kpi">
          <span className="kpi-label">Open items</span>
          <span className="kpi-value" style={{ color: issues.length ? '#d97706' : '#16a34a' }}>{issues.length}</span>
          <span className="secondary">{issues.length ? `Across ${grouped.length} ${grouped.length === 1 ? 'section' : 'sections'}` : 'Every section is complete'}</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Sections included</span>
          <span className="kpi-value">{items.length}</span>
          <span className="secondary">Required plus the optional sections you turned on</span>
        </div>
        <div className="card kpi">
          <span className="kpi-label">Word files</span>
          <span className="kpi-value">2</span>
          <span className="secondary">Deployment guide and user guide</span>
        </div>
      </div>

      <div className="section-grid">
      {grouped.length ? (
        <FormSection
          title="Still open"
          description="You can still create the Word files. Empty required headings are kept, and optional sections you left off are omitted."
        >
          <div>
            {grouped.map(({ item, messages }) => (
              <div className="issue-group" key={item.id}>
                <div className="issue-group-head">
                  <span className="row">
                    <SystemIcon icon={iconFor(item.id)} size={18} color="#6b7280" />
                    <strong style={{ color: '#111827' }}>{item.label}</strong>
                    <span className="secondary">{item.group}</span>
                    <Pill tone="warning">{messages.length} open</Pill>
                  </span>
                  <button className="linkish" onClick={() => onJump(item.id)}>Go to section</button>
                </div>
                <ul>
                  {messages.map((message) => <li key={message}>{message}</li>)}
                </ul>
              </div>
            ))}
          </div>
        </FormSection>
      ) : (
        <Banner tone="success" title="Ready to create">Every section has the details it needs.</Banner>
      )}

      <FormSection
        title="Create the Word files"
        description="Your latest answers are saved before the files are built."
        actions={
          <PrimaryButton icon={exportIcon} onClick={onCreate} disabled={generating}>
            {generating ? 'Creating…' : downloads ? 'Create again' : 'Create both guides'}
          </PrimaryButton>
        }
      >
        {generating ? <Banner tone="info" title="Creating the Word files">This can take a moment while the table of contents is built.</Banner> : null}
        {error ? <Banner tone="error" title="The files could not be created">{error}</Banner> : null}
        {downloads && !generating ? (
          <>
            <Banner tone="success" title="Your guides are ready">Download them below.</Banner>
            <div className="download-grid">
              <DownloadCard href={downloads.deployment} title="Deployment guide" detail="Word document" />
              <DownloadCard href={downloads.user} title="User guide" detail="Word document" />
              <DownloadCard href={downloads.both} title="Both guides" detail="Zip archive" />
            </div>
          </>
        ) : null}
        {!downloads && !generating && !error ? (
          <p className="secondary" style={{ margin: 0 }}>The download links appear here once the files are created.</p>
        ) : null}
      </FormSection>
      </div>
    </div>
  )
}

function DownloadCard({ href, title, detail }: { href: string; title: string; detail: string }) {
  return (
    <a className="card card-click download-card" href={href}>
      <span className="download-icon"><SystemIcon icon={documentIcon} size={20} color="#0875e1" /></span>
      <span style={{ flex: 1 }}>
        <strong>{title}</strong>
        <span>{detail}</span>
      </span>
      <SystemIcon icon={downloadIcon} size={20} color="#6b7280" />
    </a>
  )
}

function ExamplePanel({
  heading,
  guide,
  onClose,
}: {
  heading: string
  guide: 'deployment' | 'user'
  onClose: () => void
}) {
  const [references, setReferences] = useState<{ id: string; name: string }[]>([])
  const [referenceId, setReferenceId] = useState('ccm')
  const [section, setSection] = useState<ExampleSection | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const selectId = useId()

  useEffect(() => {
    listExamples().then(setReferences).catch(() => setReferences([]))
  }, [])

  useEffect(() => {
    if (!heading) {
      setSection(null)
      return
    }
    let active = true
    setError('')
    setSection(null)
    setLoading(true)
    getExample(referenceId, guide, heading)
      .then((result) => {
        if (active) setSection(result)
      })
      .catch((err: Error) => {
        if (active) setError(err.message)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [referenceId, guide, heading])

  return (
    <aside className="examples" aria-label="Example">
      <div className="examples-head">
        <h2 className="section-title">
          <SystemIcon icon={lightbulbIcon} size={20} color="#0875e1" />
          Example
        </h2>
        <IconAction icon={xIcon} label="Hide example" onClick={onClose} />
      </div>
      <p className="secondary" style={{ margin: 0 }}>How another app wrote this section. Nothing here is copied into your file unless you type it.</p>
      {heading ? (
        <>
          <div className="field">
            <label className="field-label" htmlFor={selectId}>Reference app</label>
            <select id={selectId} value={referenceId} onChange={(event) => setReferenceId(event.target.value)}>
              {references.map((reference) => (
                <option key={reference.id} value={reference.id}>{reference.name}</option>
              ))}
            </select>
          </div>
          {error ? <Banner tone="error">{error}</Banner> : null}
          {loading ? (
            <div className="example-body stack" style={{ gap: 8 }}>
              <Skeleton height={14} width="60%" />
              <Skeleton height={12} />
              <Skeleton height={12} />
              <Skeleton height={12} width="80%" />
            </div>
          ) : null}
          {section && !section.matched_heading ? (
            <div className="example-body">
              <p><strong>This reference does not have a matching section.</strong></p>
              <ul style={{ margin: 0, paddingLeft: 18 }}>{section.headings.slice(0, 12).map((item) => <li key={item}>{item}</li>)}</ul>
            </div>
          ) : null}
          {section?.matched_heading ? (
            <div className="example-body">
              {section.blocks.map((block, index) => (
                <p key={`${block.level}-${index}`} className={block.level ? `example-h${block.level}` : undefined}>{block.text}</p>
              ))}
            </div>
          ) : null}
        </>
      ) : (
        <EmptyState icon={lightbulbIcon} title="No example here">
          Examples show up on guide sections. App details are shared and do not come from a reference section.
        </EmptyState>
      )}
    </aside>
  )
}
