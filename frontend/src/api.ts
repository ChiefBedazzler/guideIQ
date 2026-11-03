import type { GuideProject, GuideSummary } from './guide'

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json()
    if (typeof body.detail === 'string') return body.detail
  } catch {
    // The response was not JSON.
  }
  return `Request failed (${response.status})`
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) throw new Error(await readError(response))
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export function listGuides(): Promise<GuideSummary[]> {
  return request('/api/guides')
}

export function createGuide(companyName: string, appName: string): Promise<GuideProject> {
  return request('/api/guides', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ company_name: companyName, app_name: appName }),
  })
}

export function getGuide(id: string): Promise<GuideProject> {
  return request(`/api/guides/${id}`)
}

export function saveGuide(project: GuideProject): Promise<GuideProject> {
  return request(`/api/guides/${project.id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(project),
  })
}

export function deleteGuide(id: string): Promise<void> {
  return request(`/api/guides/${id}`, { method: 'DELETE' })
}

export type IssgUpload = {
  security_group_name: string
  isu_names: string[]
  source_filename: string
  columns: string[]
  rows: string[][]
}

export function uploadIssg(projectId: string, file: File): Promise<IssgUpload> {
  const body = new FormData()
  body.append('file', file)
  return request(`/api/guides/${projectId}/issg`, { method: 'POST', body })
}

export type TenantConfigUpload = {
  source_filename: string
  items: { implementation_type: string; instances: string[] }[]
}

export function uploadTenantConfig(projectId: string, file: File): Promise<TenantConfigUpload> {
  const body = new FormData()
  body.append('file', file)
  return request(`/api/guides/${projectId}/tenant-config`, { method: 'POST', body })
}

export async function uploadImage(projectId: string, file: File): Promise<string> {
  const body = new FormData()
  body.append('file', file)
  const result = await request<{ id: string }>(`/api/guides/${projectId}/images`, {
    method: 'POST',
    body,
  })
  return result.id
}

export function imageUrl(projectId: string, imageId: string): string {
  return `/api/guides/${projectId}/images/${imageId}`
}

export function generateGuides(projectId: string): Promise<{ deployment: string; user: string; both: string }> {
  return request(`/api/guides/${projectId}/generate`, { method: 'POST' })
}

export type ExampleBlock = { level: number; text: string }

export type ExampleSection = {
  reference_id: string
  reference_name: string
  guide: string
  matched_heading: string | null
  headings: string[]
  blocks: ExampleBlock[]
}

export function listExamples(): Promise<{ id: string; name: string }[]> {
  return request('/api/examples')
}

export function getExample(referenceId: string, guide: string, heading: string): Promise<ExampleSection> {
  const params = new URLSearchParams({ guide, heading })
  return request(`/api/examples/${referenceId}?${params}`)
}
