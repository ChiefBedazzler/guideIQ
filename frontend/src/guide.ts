export type ChecklistItem = {
  id: string
  label: string
  checked: boolean
  locked: boolean
}

export type Step = {
  id: string
  text: string
  image_id: string | null
  caption: string
}

export type GuideTable = {
  id: string
  title: string
  columns: string[]
  rows: string[][]
}

export type Procedure = {
  id: string
  title: string
  intro: string
  not_applicable: boolean
  not_applicable_note: string
  steps: Step[]
  tables: GuideTable[]
  subsections: Procedure[]
}

export type FaqItem = {
  id: string
  question: string
  answer: string
}

export type AppendixTopic = {
  id: string
  title: string
  body: string
  steps: Step[]
  tables: GuideTable[]
}

export type VersionRow = {
  id: string
  version: string
  date: string
  reason: string
  by: string
}

export type Persona = {
  id: string
  name: string
  enabled: boolean
  required: boolean
  tasks: Procedure[]
  source_id?: string
}

export type IntegrationSecurity = {
  enabled: boolean
  intro: string
  isu_names: string[]
  security_group_name: string
  source_filename: string
  permissions: GuideTable
}

export type SecurityPersona = {
  id: string
  name: string
  summary: string
  can_label: string
  capabilities: string[]
}

export type SecurityDomain = {
  id: string
  name: string
  purpose: string
  security_group: string
  access: string
}

export type SecurityDomains = {
  enabled: boolean
  personas: SecurityPersona[]
  domains: SecurityDomain[]
}

export const DEFAULT_ISU_INTRO =
  'An Integration System User (ISU) is required to initiate the Business Process (BP) Orchestration step and the Review Documents step.'

export const PERMISSION_COLUMNS = ['Domain Security Policy', 'Operation']

function headerIndex(columns: string[], name: string): number {
  const target = name.trim().toLowerCase().replace(/\s+/g, ' ')
  return columns.findIndex((column) => column.trim().toLowerCase().replace(/\s+/g, ' ') === target)
}

export function consolidatePermissions(table: GuideTable): GuideTable {
  let policyIndex = headerIndex(table.columns, 'Domain Security Policy')
  let operationIndex = headerIndex(table.columns, 'Operation')
  if (policyIndex < 0) policyIndex = operationIndex === 1 ? 0 : 1
  if (operationIndex < 0) operationIndex = policyIndex === 0 ? 1 : 0
  const grouped = new Map<string, string[]>()
  for (const row of table.rows) {
    const policy = (row[policyIndex] ?? '').trim()
    const operation = (row[operationIndex] ?? '').trim()
    if (!policy && !operation) continue
    const operations = grouped.get(policy) ?? []
    if (!grouped.has(policy)) grouped.set(policy, operations)
    for (const part of operation.split(', ')) {
      const cleaned = part.trim()
      if (cleaned && !operations.includes(cleaned)) operations.push(cleaned)
    }
  }
  const rows = [...grouped.entries()].map(([policy, operations]) => [policy, operations.join(', ')])
  const sameColumns = table.columns.length === PERMISSION_COLUMNS.length && table.columns.every((column, index) => column === PERMISSION_COLUMNS[index])
  const sameRows = rows.length === table.rows.length && rows.every((row, index) => row[0] === table.rows[index]?.[0] && row[1] === table.rows[index]?.[1])
  if (sameColumns && sameRows) return table
  return { ...table, columns: [...PERMISSION_COLUMNS], rows }
}

export type TenantConfigItem = {
  implementation_type: string
  instances: string[]
}

export type TenantConfig = {
  enabled: boolean
  source_filename: string
  items: TenantConfigItem[]
}

export type DeploymentGuide = {
  audience: string
  purpose: string
  tenant_notes: string
  accounts_enabled: boolean
  accounts: string
  roles_notes: string
  package_items: ChecklistItem[]
  integration_security: IntegrationSecurity
  security_domains: SecurityDomains
  installation: string
  setup_intro: string
  tenant_config: TenantConfig
  setup_topics: Procedure[]
  wd_config_enabled: boolean
  wd_config_intro: string
  wd_config_topics: Procedure[]
  data_load_enabled: boolean
  data_load: Procedure
  faqs_not_applicable: boolean
  faqs_not_applicable_note: string
  faqs: FaqItem[]
  appendix_enabled: boolean
  appendix: AppendixTopic[]
}

export type UserGuide = {
  audience: string
  purpose: string
  assumption: string
  personas: Persona[]
  faqs_not_applicable: boolean
  faqs_not_applicable_note: string
  faqs: FaqItem[]
  appendix_enabled: boolean
  appendix: AppendixTopic[]
}

export type GuideProject = {
  id: string
  app_name: string
  company_name: string
  logo_id: string | null
  created_at: string
  updated_at: string
  related_docs: string[]
  support_name: string
  support_email: string
  support_notes: string
  versions: VersionRow[]
  deployment: DeploymentGuide
  user_guide: UserGuide
}

export type GuideSummary = {
  id: string
  app_name: string
  company_name?: string
  updated_at: string
}

export type RailItem = {
  id: string
  label: string
  group: 'Shared' | 'Deployment guide' | 'User guide'
  optional: boolean
  guide: 'deployment' | 'user'
  heading: string
}

export type Issue = {
  sectionId: string
  message: string
}

export function newId(): string {
  return crypto.randomUUID()
}

export function newStep(): Step {
  return { id: newId(), text: '', image_id: null, caption: '' }
}

export function newTable(columns: string[]): GuideTable {
  return { id: newId(), title: '', columns, rows: [columns.map(() => '')] }
}

export function newProcedure(title = ''): Procedure {
  return {
    id: newId(),
    title,
    intro: '',
    not_applicable: false,
    not_applicable_note: '',
    steps: [],
    tables: [],
    subsections: [],
  }
}

export function newSecurityPersona(): SecurityPersona {
  return { id: newId(), name: '', summary: '', can_label: '', capabilities: [] }
}

export function newSecurityDomain(): SecurityDomain {
  return { id: newId(), name: '', purpose: '', security_group: '', access: '' }
}

export function newTopic(): AppendixTopic {
  return { id: newId(), title: '', body: '', steps: [], tables: [] }
}

export function newFaq(): FaqItem {
  return { id: newId(), question: '', answer: '' }
}

const HTML_TAG = /<\/?[a-z][\s\S]*?>/i

export function isRichHtml(value: string): boolean {
  return HTML_TAG.test(value)
}

export function richTextIsBlank(value: string): boolean {
  if (/<table[\s>]/i.test(value)) return false
  return !value.replace(/<[^>]*>/g, '').replace(/&nbsp;/g, ' ').trim()
}

function escapeHtml(text: string): string {
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

export function toEditorHtml(value: string): string {
  if (!value) return ''
  if (isRichHtml(value)) return value
  return value
    .split(/\r?\n/)
    .filter((line) => line.trim())
    .map((line) => `<p>${escapeHtml(line.trim())}</p>`)
    .join('')
}

export function procedureReady(procedure: Procedure): boolean {
  if (procedure.not_applicable && !richTextIsBlank(procedure.not_applicable_note)) return true
  if (!richTextIsBlank(procedure.intro)) return true
  if (procedure.steps.some((step) => !richTextIsBlank(step.text) || step.image_id)) return true
  if (procedure.tables.some((table) => table.rows.some((row) => row.some((cell) => cell.trim())))) return true
  return procedure.subsections.some(procedureReady)
}

export function railItems(project: GuideProject): RailItem[] {
  const items: RailItem[] = [
    { id: 'details', label: 'App details', group: 'Shared', optional: false, guide: 'deployment', heading: '' },
    { id: 'versions', label: 'Version history', group: 'Shared', optional: false, guide: 'deployment', heading: 'Version Control' },
    { id: 'support', label: 'Support', group: 'Shared', optional: false, guide: 'deployment', heading: 'Application Support' },
    { id: 'dep-about', label: 'About this Guide', group: 'Deployment guide', optional: false, guide: 'deployment', heading: 'About this Guide' },
    { id: 'dep-prereq', label: 'Prerequisites', group: 'Deployment guide', optional: false, guide: 'deployment', heading: 'Prerequisites for this Application' },
    { id: 'dep-package', label: 'Installation package', group: 'Deployment guide', optional: false, guide: 'deployment', heading: 'Installation Package Content' },
    { id: 'dep-install', label: 'Application installation', group: 'Deployment guide', optional: false, guide: 'deployment', heading: 'Application Installation' },
    { id: 'dep-setup', label: 'Application set up', group: 'Deployment guide', optional: false, guide: 'deployment', heading: 'Application Set Up' },
  ]
  if (project.deployment.tenant_config.enabled) {
    items.push({
      id: 'dep-tenant',
      label: 'Tenant configuration',
      group: 'Deployment guide',
      optional: true,
      guide: 'deployment',
      heading: 'Install Tenant Configuration',
    })
  }
  if (project.deployment.integration_security.enabled) {
    items.push({
      id: 'dep-security',
      label: 'Integration security',
      group: 'Deployment guide',
      optional: true,
      guide: 'deployment',
      heading: 'Create Integration System User',
    })
  }
  if (project.deployment.security_domains.enabled) {
    items.push({
      id: 'dep-domains',
      label: 'Security domains',
      group: 'Deployment guide',
      optional: true,
      guide: 'deployment',
      heading: 'Set Up Application Security Domains',
    })
  }
  if (project.deployment.wd_config_enabled) {
    items.push({
      id: 'dep-config',
      label: 'Workday configuration',
      group: 'Deployment guide',
      optional: true,
      guide: 'deployment',
      heading: 'Workday Configuration Installation',
    })
  }
  if (project.deployment.data_load_enabled) {
    items.push({
      id: 'dep-data',
      label: 'Loading data',
      group: 'Deployment guide',
      optional: true,
      guide: 'deployment',
      heading: 'Instructions for Loading Data',
    })
  }
  items.push({
    id: 'dep-faqs',
    label: 'FAQs',
    group: 'Deployment guide',
    optional: false,
    guide: 'deployment',
    heading: 'FAQs',
  })
  if (project.deployment.appendix_enabled) {
    items.push({
      id: 'dep-appendix',
      label: 'Appendix',
      group: 'Deployment guide',
      optional: true,
      guide: 'deployment',
      heading: 'Appendix',
    })
  }
  items.push({
    id: 'user-about',
    label: 'About this Guide',
    group: 'User guide',
    optional: false,
    guide: 'user',
    heading: 'About this Guide',
  })
  for (const persona of project.user_guide.personas) {
    if (!persona.enabled) continue
    items.push({
      id: `persona:${persona.id}`,
      label: persona.name || 'Persona',
      group: 'User guide',
      optional: !persona.required,
      guide: 'user',
      heading: `Application Usage - ${persona.name || 'Persona'}`,
    })
  }
  items.push({
    id: 'user-faqs',
    label: 'FAQs',
    group: 'User guide',
    optional: false,
    guide: 'user',
    heading: 'FAQs',
  })
  if (project.user_guide.appendix_enabled) {
    items.push({
      id: 'user-appendix',
      label: 'Appendix',
      group: 'User guide',
      optional: true,
      guide: 'user',
      heading: 'Appendix',
    })
  }
  return items
}

export function issuesFor(project: GuideProject): Issue[] {
  const issues: Issue[] = []
  const add = (sectionId: string, message: string) => issues.push({ sectionId, message })
  if (!project.company_name.trim()) add('details', 'Add the company name.')
  if (!project.app_name.trim()) add('details', 'Add the application name.')
  if (!project.logo_id) add('details', 'Add the company logo for the header.')
  if (!project.versions.some((row) => row.version.trim())) add('versions', 'Add a version number.')
  if (!project.support_name.trim() && !project.support_email.trim()) add('support', 'Add a support contact.')
  if (richTextIsBlank(project.deployment.audience) || richTextIsBlank(project.deployment.purpose)) {
    add('dep-about', 'Audience and purpose are both needed.')
  }
  if (richTextIsBlank(project.deployment.tenant_notes)) {
    add('dep-prereq', 'Describe the Workday tenant this app needs.')
  }
  if (richTextIsBlank(project.deployment.roles_notes)) {
    add('dep-prereq', 'Describe the roles and skills this app needs.')
  }
  if (project.deployment.accounts_enabled && richTextIsBlank(project.deployment.accounts)) {
    add('dep-prereq', 'Describe the accounts this app needs, or turn that section off.')
  }
  if (
    project.deployment.integration_security.enabled &&
    !project.deployment.integration_security.isu_names.some((name) => name.trim())
  ) {
    add('dep-security', 'Add at least one Integration System User name, or turn this section off.')
  }
  if (
    project.deployment.security_domains.enabled &&
    !project.deployment.security_domains.domains.some((domain) => domain.name.trim())
  ) {
    add('dep-domains', 'Add at least one security domain, or turn this section off.')
  }
  if (!project.deployment.package_items.some((item) => item.checked && item.label.trim())) {
    add('dep-package', 'Choose at least one package item.')
  }
  if (richTextIsBlank(project.deployment.installation)) {
    add('dep-install', 'Add the installation steps.')
  }
  if (project.deployment.setup_topics.some((topic) => !procedureReady(topic))) {
    add('dep-setup', 'Each setup topic needs steps, a table, or a not-applicable note.')
  }
  if (project.deployment.tenant_config.enabled && !tenantConfigReady(project.deployment.tenant_config)) {
    add('dep-tenant', 'Upload a tenant configuration sheet, or turn this section off.')
  }
  if (project.deployment.wd_config_enabled && !project.deployment.wd_config_topics.some(procedureReady)) {
    add('dep-config', 'Add a configuration topic, or turn this section off.')
  }
  if (project.deployment.data_load_enabled && !procedureReady(project.deployment.data_load)) {
    add('dep-data', 'Add the data-load steps, or turn this section off.')
  }
  if (!project.deployment.faqs_not_applicable && !project.deployment.faqs.some((faq) => faq.question.trim())) {
    add('dep-faqs', 'Add a deployment FAQ, or mark the section as not applicable.')
  }
  if (project.deployment.appendix_enabled && !project.deployment.appendix.some((topic) => topic.title.trim())) {
    add('dep-appendix', 'Add an appendix topic, or turn the appendix off.')
  }
  if (richTextIsBlank(project.user_guide.audience) || richTextIsBlank(project.user_guide.purpose)) {
    add('user-about', 'Audience and purpose are both needed.')
  }
  for (const persona of project.user_guide.personas) {
    if (!persona.enabled) continue
    const ready = persona.tasks.some(procedureReady)
    if (!ready) add(`persona:${persona.id}`, `Add at least one task for ${persona.name || 'this persona'}.`)
  }
  if (!project.user_guide.faqs_not_applicable && !project.user_guide.faqs.some((faq) => faq.question.trim())) {
    add('user-faqs', 'Add a user-guide FAQ, or mark the section as not applicable.')
  }
  if (project.user_guide.appendix_enabled && !project.user_guide.appendix.some((topic) => topic.title.trim())) {
    add('user-appendix', 'Add an appendix topic, or turn the appendix off.')
  }
  return issues
}

export type IssgUpload = {
  security_group_name: string
  isu_names: string[]
  source_filename: string
  columns: string[]
  rows: string[][]
}

function uniqueNames(names: string[]): string[] {
  const seen = new Set<string>()
  const unique: string[] = []
  for (const name of names) {
    const trimmed = name.trim()
    if (!trimmed || seen.has(trimmed)) continue
    seen.add(trimmed)
    unique.push(trimmed)
  }
  return unique
}

function visibleText(html: string): string {
  return html
    .replace(/<[^>]*>/g, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/\s+/g, ' ')
    .trim()
}

export function syncAccountsWithIsus(accounts: string, previousNames: string[], nextNames: string[]): string {
  const previous = new Set(uniqueNames(previousNames))
  const next = uniqueNames(nextNames)
  const nextSet = new Set(next)
  const source = isRichHtml(accounts) ? accounts : toEditorHtml(accounts)
  const withoutLists = source.replace(/<(ul|ol)\b[^>]*>[\s\S]*?<\/\1>/gi, '')
  const keptParagraphs = [...withoutLists.matchAll(/<p\b[^>]*>[\s\S]*?<\/p>/gi)]
    .map((match) => match[0])
    .filter((block) => {
      const text = visibleText(block)
      return text && !previous.has(text) && !nextSet.has(text)
    })
  const keptItems = [...source.matchAll(/<li\b[^>]*>[\s\S]*?<\/li>/gi)]
    .map((match) => match[0])
    .filter((block) => {
      const text = visibleText(block)
      return text && !previous.has(text) && !nextSet.has(text)
    })
  const isuItems = next.map((name) => `<li><p>${escapeHtml(name)}</p></li>`)
  const list = keptItems.length || isuItems.length ? `<ul>${keptItems.join('')}${isuItems.join('')}</ul>` : ''
  return `${keptParagraphs.join('')}${list}`
}

export function withIsuNames(deployment: DeploymentGuide, isuNames: string[]): DeploymentGuide {
  const hasNames = isuNames.some((name) => name.trim())
  return {
    ...deployment,
    accounts: syncAccountsWithIsus(deployment.accounts, deployment.integration_security.isu_names, isuNames),
    accounts_enabled: hasNames ? true : deployment.accounts_enabled,
    integration_security: {
      ...deployment.integration_security,
      isu_names: isuNames,
    },
  }
}

export function applyIssgUpload(project: GuideProject, parsed: IssgUpload): GuideProject {
  const deployment = project.deployment
  const hasNames = parsed.isu_names.some((name) => name.trim())
  return {
    ...project,
    deployment: {
      ...deployment,
      accounts: syncAccountsWithIsus(deployment.accounts, deployment.integration_security.isu_names, parsed.isu_names),
      accounts_enabled: hasNames ? true : deployment.accounts_enabled,
      integration_security: {
        ...deployment.integration_security,
        enabled: true,
        isu_names: parsed.isu_names,
        security_group_name: parsed.security_group_name,
        source_filename: parsed.source_filename,
        permissions: consolidatePermissions({
          id: deployment.integration_security.permissions.id || newId(),
          title: '',
          columns: parsed.columns.length ? parsed.columns : PERMISSION_COLUMNS,
          rows: parsed.rows,
        }),
      },
    },
  }
}

function plainLine(value: string): string {
  return value.replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim()
}

function tenantConfigReady(config: TenantConfig): boolean {
  return config.items.some((item) => item.implementation_type.trim() || item.instances.some((name) => name.trim()))
}

export function tenantConfigPreview(project: GuideProject): string {
  const app = project.app_name.trim() || 'the application'
  const lines = [
    'Install Tenant Configuration',
    '',
    `1. Open the ${app}`,
    '   • Navigate to App Manager.',
    `   • Locate the ${app}`,
    '   • Click Configure.',
    '2. Under Tenant Configuration, click on the Action, Install',
    '3. Click Launch Object Transporter in Customer Central',
    '4. Click Install.',
    '5. You have successfully imported the following Tenant Config',
  ]
  for (const item of project.deployment.tenant_config.items) {
    const implementationType = item.implementation_type.trim()
    const instances = item.instances.map((name) => name.trim()).filter(Boolean)
    if (implementationType) lines.push(`   • ${implementationType}`)
    for (const instance of instances) {
      lines.push(`${implementationType ? '     • ' : '   • '}${instance}`)
    }
  }
  if (!tenantConfigReady(project.deployment.tenant_config)) {
    lines.push('   • Implementation types and instances appear here after you upload a sheet.')
  }
  return lines.join('\n')
}

export function applyTenantConfigUpload(
  project: GuideProject,
  parsed: { source_filename: string; items: TenantConfigItem[] },
): GuideProject {
  return {
    ...project,
    deployment: {
      ...project.deployment,
      tenant_config: {
        ...project.deployment.tenant_config,
        enabled: true,
        source_filename: parsed.source_filename,
        items: parsed.items,
      },
    },
  }
}

function linkedPersona(persona: Persona, name: string, sourceId: string): Persona {
  if (persona.name === name && persona.enabled && persona.required && persona.source_id === sourceId) return persona
  return { ...persona, name, enabled: true, required: true, source_id: sourceId }
}

export function syncUserGuidePersonas(project: GuideProject): GuideProject {
  const section = project.deployment.security_domains
  if (!section.enabled) return project
  const named = section.personas.filter((persona) => persona.name.trim())
  const liveIds = new Set(named.map((persona) => persona.id))
  const claimed = new Set<string>()
  let changed = false
  const next: Persona[] = []

  for (const persona of project.user_guide.personas) {
    const linked = persona.source_id ? named.find((security) => security.id === persona.source_id) : undefined
    if (linked) {
      claimed.add(linked.id)
      const updated = linkedPersona(persona, linked.name.trim(), linked.id)
      if (updated !== persona) changed = true
      next.push(updated)
      continue
    }
    if (persona.source_id && !liveIds.has(persona.source_id)) {
      if (persona.tasks.length === 0) {
        changed = true
        continue
      }
      next.push(persona)
      continue
    }
    const match = named.find(
      (security) => !claimed.has(security.id) && security.name.trim().toLowerCase() === persona.name.trim().toLowerCase(),
    )
    if (match) {
      claimed.add(match.id)
      const updated = linkedPersona(persona, match.name.trim(), match.id)
      if (updated !== persona) changed = true
      next.push(updated)
      continue
    }
    next.push(persona)
  }

  for (const security of named) {
    if (claimed.has(security.id)) continue
    changed = true
    next.push({
      id: newId(),
      name: security.name.trim(),
      enabled: true,
      required: true,
      tasks: [],
      source_id: security.id,
    })
  }

  if (!changed) return project
  return { ...project, user_guide: { ...project.user_guide, personas: next } }
}

export function withSecurityDomainsEnabled(deployment: DeploymentGuide, enabled: boolean): DeploymentGuide {
  const current = deployment.security_domains
  return {
    ...deployment,
    security_domains: {
      ...current,
      enabled,
      personas: enabled && current.personas.length === 0 ? [newSecurityPersona()] : current.personas,
      domains: enabled && current.domains.length === 0 ? [newSecurityDomain()] : current.domains,
    },
  }
}

export function securityDomainsPreview(appName: string, section: SecurityDomains): string {
  const domains = section.domains.filter((domain) => domain.name.trim())
  const personas = section.personas.filter((persona) => persona.name.trim())
  const domainPhrase = domains.length === 1 ? '1 security domain is' : `${domains.length} security domains are`
  const lines = [
    'Set Up Application Security Domains',
    `${domainPhrase} delivered with the application by default. Before you can assign security groups to these domains, they must first be created. This can be done directly from the App Manager > Configure.`,
    '',
    'Click on each Security domain and use the following Matrix to select appropriate permissions',
  ]
  if (personas.length) {
    const personaPhrase = personas.length === 1 ? '1 primary persona' : `${personas.length} primary personas`
    lines.push('', 'Personas', `The ${appName.trim() || 'application'} supports ${personaPhrase}:`)
    personas.forEach((persona, index) => {
      const name = persona.name.trim()
      lines.push(`${index + 1}. ${name}`)
      if (persona.summary.trim()) lines.push(`   ${plainLine(persona.summary)}`)
      const capabilities = persona.capabilities.filter((line) => line.trim())
      if (capabilities.length) {
        lines.push(`   ${name} can:`)
        for (const capability of capabilities) lines.push(`   • ${capability.trim()}`)
      }
    })
  }
  lines.push('', 'Security Domains')
  if (!domains.length) {
    lines.push('Add at least one security domain.')
  } else {
    for (const domain of domains) {
      const details = [domain.purpose, domain.security_group, domain.access].map((value) => value.trim()).filter(Boolean)
      lines.push(`• ${domain.name.trim()}${details.length ? ` — ${details.join(' — ')}` : ''}`)
    }
  }
  return lines.join('\n')
}

export function integrationSecurityPreview(security: IntegrationSecurity): string {
  const names = uniqueNames(security.isu_names)
  if (!names.length) {
    return 'Add at least one ISU name. The Create ISU and security group steps are written at the start of Application Set Up.'
  }
  const group = security.security_group_name.trim() || 'the security group'
  const intro = plainLine(security.intro) || DEFAULT_ISU_INTRO
  const nameLines = names.map((name) => `     • ${name}`)
  const phrase = names.length === 1 ? names[0] : names.length === 2 ? `${names[0]} and ${names[1]}` : `${names.slice(0, -1).join(', ')}, and ${names[names.length - 1]}`
  const lines = [
    'Create Integration System User',
    intro,
    '',
    'Steps to Create the ISU',
    '1. Search for the Task',
    '   • In the Workday search bar, type: Create Integration System User, Select and run the task.',
    '2. Enter User Details',
    '   • Username:',
    ...nameLines,
    "   • Password: Enter a secure password following your org's policy",
    '   • Session Timeout Minutes: Leave as 0',
    '     • Prevents session timeouts that could interrupt integrations',
    '   • Do Not Allow UI Sessions: Check this box',
    '     • Blocks UI access (optional, but recommended)',
    '3. Click OK, then Done',
    '',
    'Prevent ISU Password from Expiring',
    'To avoid integration failures due to password expiration:',
    '1. Search for and open the Maintain Password Rules task.',
    '2. In the field "System Users Exempt from Password Expiration", add:',
    ...names.map((name) => `   • ${name}`),
    '3. Click OK, then Done.',
    '',
    'Create Integration System Security Group (Unconstrained)',
    `An Integration System Security Group (Unconstrained) is needed in order to give ${phrase} domain access for the app.`,
    '',
    'Steps to Create and Configure the Security Group',
    '1. Launch the Task',
    '   • In the Workday search bar, type "Create Security Group".',
    '   • Click on the Task from the search results.',
    '2. Create security group',
    '   • Type of Tenanted Security Group: Integration System Security Group (Unconstrained)',
    `   • Name: ${group} (Click Ok)`,
    '3. Assign ISU to security group',
    '   • Add the following into the Integration System Users field (Click Ok):',
    ...nameLines,
  ]
  const rows = consolidatePermissions(security.permissions).rows.filter((row) => row.some((cell) => cell.trim()))
  if (rows.length) {
    lines.push('', 'Domain Security Policy Permissions')
    for (const row of rows) {
      const policy = (row[0] || '').trim()
      const operation = (row[1] || '').trim()
      lines.push(`• ${policy}${operation ? ` — ${operation}` : ''}`)
    }
  } else {
    lines.push('', 'Domain Security Policy Permissions is added when you upload a security group sheet.')
  }
  lines.push('', 'The Create Integration System User and Create Security Group screenshots are inserted in the Word file.')
  return lines.join('\n')
}

export function fingerprint(project: GuideProject): string {
  return JSON.stringify({ ...project, updated_at: '' })
}

