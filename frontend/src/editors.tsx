import type { ChangeEvent } from 'react'
import { useState } from 'react'
import { PrimaryButton, SecondaryButton, TertiaryButton } from '@workday/canvas-kit-react/button'
import { Checkbox } from '@workday/canvas-kit-react/checkbox'
import { FormField } from '@workday/canvas-kit-react/form-field'
import { SystemIcon } from '@workday/canvas-kit-react/icon'
import { TextInput } from '@workday/canvas-kit-react/text-input'
import {
  arrowDownIcon,
  arrowUpIcon,
  chevronDownIcon,
  chevronRightIcon,
  imageIcon,
  plusIcon,
  tableIcon,
  trashIcon,
} from '@workday/canvas-system-icons-web'

import { imageUrl, uploadImage } from './api'
import { RichTextField } from './RichTextField'
import { Banner, FileDrop, IconAction, Pill } from './ui'
import {
  newFaq,
  newId,
  newProcedure,
  newStep,
  newTable,
  newTopic,
  type AppendixTopic,
  type ChecklistItem,
  type FaqItem,
  type GuideTable,
  type Procedure,
  type Step,
  type VersionRow,
} from './guide'

export function TextField({
  label,
  hint,
  value,
  onChange,
  multiline = false,
}: {
  label: string
  hint?: string
  value: string
  onChange: (value: string) => void
  multiline?: boolean
}) {
  if (multiline) return <RichTextField label={label} hint={hint} value={value} onChange={onChange} />
  return (
    <FormField className="field">
      <FormField.Label className="field-label">{label}</FormField.Label>
      <FormField.Input
        as={TextInput}
        value={value}
        onChange={(event: ChangeEvent<HTMLInputElement>) => onChange(event.target.value)}
      />
      {hint ? <FormField.Hint className="field-hint">{hint}</FormField.Hint> : null}
    </FormField>
  )
}

function ItemActions({
  index,
  count,
  label,
  onMove,
  onRemove,
}: {
  index: number
  count: number
  label: string
  onMove?: (direction: -1 | 1) => void
  onRemove: () => void
}) {
  return (
    <span className="row-actions">
      {onMove ? (
        <>
          <IconAction icon={arrowUpIcon} label={`Move ${label} up`} disabled={index === 0} onClick={() => onMove(-1)} />
          <IconAction icon={arrowDownIcon} label={`Move ${label} down`} disabled={index === count - 1} onClick={() => onMove(1)} />
        </>
      ) : null}
      <IconAction icon={trashIcon} label={`Remove ${label}`} onClick={onRemove} />
    </span>
  )
}

export function ChecklistEditor({
  items,
  onChange,
  addLabel,
}: {
  items: ChecklistItem[]
  onChange: (items: ChecklistItem[]) => void
  addLabel: string
}) {
  return (
    <div className="stack">
      {items.map((item) => (
        <div className="list-row" key={item.id}>
          <Checkbox
            checked={item.checked}
            disabled={item.locked}
            label=""
            aria-label={item.label || 'Package item'}
            onChange={(event) =>
              onChange(items.map((entry) => (entry.id === item.id ? { ...entry, checked: event.target.checked } : entry)))
            }
          />
          <input
            value={item.label}
            disabled={item.locked}
            aria-label="Package item"
            onChange={(event) =>
              onChange(items.map((entry) => (entry.id === item.id ? { ...entry, label: event.target.value } : entry)))
            }
          />
          {item.locked ? (
            <Pill>Standard</Pill>
          ) : (
            <IconAction icon={trashIcon} label="Remove item" onClick={() => onChange(items.filter((entry) => entry.id !== item.id))} />
          )}
        </div>
      ))}
      <div className="add-row">
        <SecondaryButton
          icon={plusIcon}
          onClick={() => onChange([...items, { id: newId(), label: '', checked: true, locked: false }])}
        >
          {addLabel}
        </SecondaryButton>
      </div>
    </div>
  )
}

const VERSION_COLUMNS: { key: keyof Omit<VersionRow, 'id'>; label: string }[] = [
  { key: 'version', label: 'Version' },
  { key: 'date', label: 'Date' },
  { key: 'reason', label: 'Reason' },
  { key: 'by', label: 'By' },
]

export function VersionEditor({
  rows,
  onChange,
}: {
  rows: VersionRow[]
  onChange: (rows: VersionRow[]) => void
}) {
  const update = (id: string, patch: Partial<VersionRow>) =>
    onChange(rows.map((row) => (row.id === id ? { ...row, ...patch } : row)))
  return (
    <div className="stack">
      <div className="table-wrap">
        <table className="data-table compact">
          <thead>
            <tr>
              {VERSION_COLUMNS.map((column) => <th key={column.key} style={{ padding: '0 12px' }}>{column.label}</th>)}
              <th className="action-cell" aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                {VERSION_COLUMNS.map((column) => (
                  <td key={column.key}>
                    <input
                      value={row[column.key]}
                      aria-label={column.label}
                      placeholder={column.label}
                      onChange={(event) => update(row.id, { [column.key]: event.target.value })}
                    />
                  </td>
                ))}
                <td className="action-cell">
                  <IconAction icon={trashIcon} label="Remove version row" onClick={() => onChange(rows.filter((entry) => entry.id !== row.id))} />
                </td>
              </tr>
            ))}
            {rows.length === 0 ? (
              <tr>
                <td colSpan={VERSION_COLUMNS.length + 1} style={{ padding: '0 16px' }} className="secondary">No versions yet.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
      <div className="add-row">
        <SecondaryButton
          icon={plusIcon}
          onClick={() => onChange([...rows, { id: newId(), version: '', date: '', reason: '', by: '' }])}
        >
          Add version row
        </SecondaryButton>
      </div>
    </div>
  )
}

export function FaqEditor({ faqs, onChange }: { faqs: FaqItem[]; onChange: (faqs: FaqItem[]) => void }) {
  const update = (id: string, patch: Partial<FaqItem>) =>
    onChange(faqs.map((faq) => (faq.id === id ? { ...faq, ...patch } : faq)))
  return (
    <div className="stack">
      {faqs.map((faq, index) => (
        <div className="card-sub item-card" key={faq.id}>
          <div className="item-card-head">
            <span className="item-index">{index + 1}</span>
            <span className="subsection-title">{faq.question || 'New question'}</span>
            <ItemActions
              index={index}
              count={faqs.length}
              label="FAQ"
              onMove={(direction) => onChange(moveItem(faqs, index, direction))}
              onRemove={() => onChange(faqs.filter((entry) => entry.id !== faq.id))}
            />
          </div>
          <TextField label="Question" value={faq.question} onChange={(question) => update(faq.id, { question })} />
          <TextField label="Answer" value={faq.answer} multiline onChange={(answer) => update(faq.id, { answer })} />
        </div>
      ))}
      <div className="add-row">
        <SecondaryButton icon={plusIcon} onClick={() => onChange([...faqs, newFaq()])}>Add FAQ</SecondaryButton>
      </div>
    </div>
  )
}

export function StringListEditor({
  items,
  onChange,
  addLabel,
  placeholder,
}: {
  items: string[]
  onChange: (items: string[]) => void
  addLabel: string
  placeholder: string
}) {
  return (
    <div className="stack">
      {items.map((item, index) => (
        <div className="list-row" key={index}>
          <input
            value={item}
            placeholder={placeholder}
            aria-label={`${addLabel.replace(/^Add (an?|the) /, '')} ${index + 1}`}
            onChange={(event) => onChange(items.map((entry, entryIndex) => (entryIndex === index ? event.target.value : entry)))}
          />
          <IconAction icon={trashIcon} label="Remove" onClick={() => onChange(items.filter((_, entryIndex) => entryIndex !== index))} />
        </div>
      ))}
      <div className="add-row">
        <SecondaryButton icon={plusIcon} onClick={() => onChange([...items, ''])}>{addLabel}</SecondaryButton>
      </div>
    </div>
  )
}

function moveItem<T>(items: T[], index: number, direction: -1 | 1): T[] {
  const next = index + direction
  if (next < 0 || next >= items.length) return items
  const copy = items.slice()
  const [item] = copy.splice(index, 1)
  copy.splice(next, 0, item)
  return copy
}

export function ProcedureEditor({
  projectId,
  procedure,
  onChange,
  depth = 0,
}: {
  projectId: string
  procedure: Procedure
  onChange: (procedure: Procedure) => void
  depth?: number
}) {
  return (
    <div className="stack">
      <TextField
        label={depth ? 'Subsection heading' : 'Heading'}
        hint={depth ? undefined : 'This becomes a heading in the guide.'}
        value={procedure.title}
        onChange={(title) => onChange({ ...procedure, title })}
      />
      <label className="check-line">
        <Checkbox
          checked={procedure.not_applicable}
          label="Not applicable for this application"
          onChange={(event) => onChange({ ...procedure, not_applicable: event.target.checked })}
        />
      </label>
      {procedure.not_applicable ? (
        <TextField
          label="What should the guide say instead?"
          value={procedure.not_applicable_note}
          multiline
          onChange={(not_applicable_note) => onChange({ ...procedure, not_applicable_note })}
        />
      ) : (
        <>
          <TextField
            label="Introduction"
            hint="Optional lead-in before the steps."
            value={procedure.intro}
            multiline
            onChange={(intro) => onChange({ ...procedure, intro })}
          />
          <StepList
            projectId={projectId}
            steps={procedure.steps}
            onChange={(steps) => onChange({ ...procedure, steps })}
          />
          <TableList tables={procedure.tables} onChange={(tables) => onChange({ ...procedure, tables })} />
          {depth === 0 ? (
            <SubsectionList
              projectId={projectId}
              subsections={procedure.subsections}
              onChange={(subsections) => onChange({ ...procedure, subsections })}
            />
          ) : null}
        </>
      )}
    </div>
  )
}

function GroupHeading({ title, count }: { title: string; count: number }) {
  return (
    <div className="row" style={{ marginTop: 8 }}>
      <h3 className="subsection-title">{title}</h3>
      {count ? <Pill count>{count}</Pill> : null}
    </div>
  )
}

function StepList({
  projectId,
  steps,
  onChange,
}: {
  projectId: string
  steps: Step[]
  onChange: (steps: Step[]) => void
}) {
  const update = (id: string, patch: Partial<Step>) =>
    onChange(steps.map((step) => (step.id === id ? { ...step, ...patch } : step)))
  return (
    <div className="stack">
      <GroupHeading title="Steps" count={steps.length} />
      {steps.map((step, index) => (
        <StepCard
          key={step.id}
          projectId={projectId}
          step={step}
          index={index}
          count={steps.length}
          onChange={(patch) => update(step.id, patch)}
          onRemove={() => onChange(steps.filter((entry) => entry.id !== step.id))}
          onMove={(direction) => onChange(moveItem(steps, index, direction))}
        />
      ))}
      <div className="add-row">
        <SecondaryButton icon={plusIcon} onClick={() => onChange([...steps, newStep()])}>Add step</SecondaryButton>
      </div>
    </div>
  )
}

function stepPreview(text: string): string {
  return text.replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim()
}

function StepCard({
  projectId,
  step,
  index,
  count,
  onChange,
  onRemove,
  onMove,
}: {
  projectId: string
  step: Step
  index: number
  count: number
  onChange: (patch: Partial<Step>) => void
  onRemove: () => void
  onMove: (direction: -1 | 1) => void
}) {
  const [open, setOpen] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const label = stepPreview(step.text) || `Step ${index + 1}`

  async function attach(file: File | null) {
    if (!file) return
    setError('')
    setBusy(true)
    try {
      const imageId = await uploadImage(projectId, file)
      onChange({ image_id: imageId })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not upload that screenshot')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div
      className="card-sub item-card"
      onPaste={(event) => {
        const item = Array.from(event.clipboardData.items).find((entry) => entry.type.startsWith('image/'))
        if (!item) return
        event.preventDefault()
        void attach(item.getAsFile())
      }}
    >
      <div className="item-card-head">
        <button
          className="collapse-toggle"
          type="button"
          aria-expanded={open}
          aria-label={`${open ? 'Collapse' : 'Expand'} ${label}`}
          onClick={() => setOpen((current) => !current)}
        >
          <SystemIcon icon={open ? chevronDownIcon : chevronRightIcon} size={20} color="#6b7280" />
          <span className="item-index">{index + 1}</span>
          <span className="subsection-title">{label}</span>
          {step.image_id ? <Pill>Screenshot</Pill> : null}
        </button>
        <ItemActions index={index} count={count} label={`step ${index + 1}`} onMove={onMove} onRemove={onRemove} />
      </div>
      {open ? (
        <>
          <TextField label="Instruction" value={step.text} multiline onChange={(text) => onChange({ text })} />
          <FileDrop
            accept="image/png,image/jpeg,image/gif"
            icon={imageIcon}
            title={step.image_id ? 'Screenshot attached' : 'Paste or drop a screenshot'}
            hint="PNG, JPEG, or GIF. You can also paste an image while this step is focused."
            actionLabel={busy ? 'Uploading…' : step.image_id ? 'Replace' : 'Upload'}
            busy={busy}
            onFile={(file) => void attach(file)}
          >
            {step.image_id ? (
              <div className="stack" style={{ gap: 8 }}>
                <img src={imageUrl(projectId, step.image_id)} alt={`Screenshot for step ${index + 1}`} />
                <div>
                  <TertiaryButton size="small" icon={trashIcon} onClick={() => onChange({ image_id: null, caption: '' })}>Remove screenshot</TertiaryButton>
                </div>
              </div>
            ) : null}
          </FileDrop>
          {error ? <Banner tone="error">{error}</Banner> : null}
          <TextField label="Caption" hint="Optional. Shown under the screenshot." value={step.caption} onChange={(caption) => onChange({ caption })} />
        </>
      ) : null}
    </div>
  )
}

export function TableList({
  tables,
  onChange,
  heading = 'Tables',
  allowAdd = true,
}: {
  tables: GuideTable[]
  onChange: (tables: GuideTable[]) => void
  heading?: string
  allowAdd?: boolean
}) {
  return (
    <div className="stack">
      {heading ? <GroupHeading title={heading} count={tables.length} /> : null}
      {tables.map((table) => (
        <TableEditor
          key={table.id}
          table={table}
          bare={!heading}
          onChange={(next) => onChange(tables.map((entry) => (entry.id === table.id ? next : entry)))}
          onRemove={() => onChange(tables.filter((entry) => entry.id !== table.id))}
        />
      ))}
      {allowAdd ? (
        <div className="add-row">
          <SecondaryButton icon={tableIcon} onClick={() => onChange([...tables, newTable(['Column 1', 'Column 2'])])}>Add table</SecondaryButton>
          <SecondaryButton onClick={() => onChange([...tables, newTable(['Domain', 'Security Group', 'View', 'Modify'])])}>
            Security matrix
          </SecondaryButton>
          <SecondaryButton onClick={() => onChange([...tables, newTable(['Attribute', 'Required', 'Description', 'Value'])])}>
            App attributes
          </SecondaryButton>
        </div>
      ) : null}
    </div>
  )
}

function TableEditor({
  table,
  bare,
  onChange,
  onRemove,
}: {
  table: GuideTable
  bare: boolean
  onChange: (table: GuideTable) => void
  onRemove: () => void
}) {
  const setColumn = (index: number, value: string) =>
    onChange({ ...table, columns: table.columns.map((column, columnIndex) => (columnIndex === index ? value : column)) })
  const setCell = (rowIndex: number, columnIndex: number, value: string) =>
    onChange({
      ...table,
      rows: table.rows.map((row, index) =>
        index === rowIndex ? row.map((cell, cellIndex) => (cellIndex === columnIndex ? value : cell)) : row,
      ),
    })
  return (
    <div className={bare ? 'stack' : 'card-sub stack'}>
      <TextField label="Table title" hint="Optional." value={table.title} onChange={(title) => onChange({ ...table, title })} />
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              {table.columns.map((column, index) => (
                <th key={`col-${index}`}>
                  <input value={column} aria-label={`Column ${index + 1} heading`} onChange={(event) => setColumn(index, event.target.value)} />
                </th>
              ))}
              <th className="action-cell" aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row, rowIndex) => (
              <tr key={rowIndex}>
                {table.columns.map((column, columnIndex) => (
                  <td key={columnIndex}>
                    <input
                      value={row[columnIndex] ?? ''}
                      aria-label={`${column || `Column ${columnIndex + 1}`}, row ${rowIndex + 1}`}
                      onChange={(event) => setCell(rowIndex, columnIndex, event.target.value)}
                    />
                  </td>
                ))}
                <td className="action-cell">
                  <IconAction
                    icon={trashIcon}
                    label={`Remove row ${rowIndex + 1}`}
                    onClick={() => onChange({ ...table, rows: table.rows.filter((_, index) => index !== rowIndex) })}
                  />
                </td>
              </tr>
            ))}
            {table.rows.length === 0 ? (
              <tr>
                <td colSpan={table.columns.length + 1} style={{ padding: '0 16px' }} className="secondary">No rows yet.</td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </div>
      <div className="row-actions">
        <TertiaryButton
          size="small"
          icon={plusIcon}
          onClick={() => onChange({ ...table, rows: [...table.rows, table.columns.map(() => '')] })}
        >
          Add row
        </TertiaryButton>
        <TertiaryButton
          size="small"
          icon={plusIcon}
          onClick={() =>
            onChange({
              ...table,
              columns: [...table.columns, 'Column'],
              rows: table.rows.map((row) => [...row, '']),
            })
          }
        >
          Add column
        </TertiaryButton>
        <span className="spacer" />
        <TertiaryButton size="small" icon={trashIcon} onClick={onRemove}>Remove table</TertiaryButton>
      </div>
    </div>
  )
}

function SubsectionList({
  projectId,
  subsections,
  onChange,
}: {
  projectId: string
  subsections: Procedure[]
  onChange: (subsections: Procedure[]) => void
}) {
  return (
    <div className="stack">
      <GroupHeading title="Subsections" count={subsections.length} />
      {subsections.map((subsection, index) => (
        <div className="card-sub item-card" key={subsection.id}>
          <div className="item-card-head">
            <span className="item-index">{index + 1}</span>
            <span className="subsection-title">{subsection.title || 'Untitled subsection'}</span>
            <ItemActions
              index={index}
              count={subsections.length}
              label="subsection"
              onMove={(direction) => onChange(moveItem(subsections, index, direction))}
              onRemove={() => onChange(subsections.filter((entry) => entry.id !== subsection.id))}
            />
          </div>
          <ProcedureEditor
            projectId={projectId}
            procedure={subsection}
            depth={1}
            onChange={(next) => onChange(subsections.map((entry) => (entry.id === subsection.id ? next : entry)))}
          />
        </div>
      ))}
      <div className="add-row">
        <SecondaryButton icon={plusIcon} onClick={() => onChange([...subsections, newProcedure('')])}>Add subsection</SecondaryButton>
      </div>
    </div>
  )
}

export function ProcedureList({
  projectId,
  procedures,
  onChange,
  addLabel,
  presets = [],
}: {
  projectId: string
  procedures: Procedure[]
  onChange: (procedures: Procedure[]) => void
  addLabel: string
  presets?: string[]
}) {
  const [openIds, setOpenIds] = useState<Set<string>>(() => new Set())
  const toggle = (id: string) =>
    setOpenIds((previous) => {
      const next = new Set(previous)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  return (
    <div className="stack">
      {procedures.map((procedure, index) => {
        const open = openIds.has(procedure.id)
        return (
          <div className="card-sub item-card" key={procedure.id}>
            <div className="item-card-head">
              <button className="collapse-toggle" aria-expanded={open} onClick={() => toggle(procedure.id)}>
                <SystemIcon icon={open ? chevronDownIcon : chevronRightIcon} size={20} color="#6b7280" />
                <span className="item-index">{index + 1}</span>
                <span className="subsection-title">{procedure.title || 'Untitled topic'}</span>
                {procedure.not_applicable ? (
                  <Pill>Not applicable</Pill>
                ) : (
                  <Pill count title="Steps">{procedure.steps.length}</Pill>
                )}
              </button>
              <ItemActions
                index={index}
                count={procedures.length}
                label="topic"
                onMove={(direction) => onChange(moveItem(procedures, index, direction))}
                onRemove={() => onChange(procedures.filter((entry) => entry.id !== procedure.id))}
              />
            </div>
            {open ? (
              <ProcedureEditor
                projectId={projectId}
                procedure={procedure}
                onChange={(next) => onChange(procedures.map((entry) => (entry.id === procedure.id ? next : entry)))}
              />
            ) : null}
          </div>
        )
      })}
      <div className="add-row">
        <PrimaryButton icon={plusIcon} onClick={() => onChange([...procedures, newProcedure('')])}>{addLabel}</PrimaryButton>
        {presets.map((preset) => (
          <SecondaryButton key={preset} onClick={() => onChange([...procedures, newProcedure(preset)])}>
            {preset}
          </SecondaryButton>
        ))}
      </div>
    </div>
  )
}

export function AppendixEditor({
  projectId,
  topics,
  onChange,
}: {
  projectId: string
  topics: AppendixTopic[]
  onChange: (topics: AppendixTopic[]) => void
}) {
  const update = (id: string, patch: Partial<AppendixTopic>) =>
    onChange(topics.map((topic) => (topic.id === id ? { ...topic, ...patch } : topic)))
  return (
    <div className="stack">
      {topics.map((topic, index) => (
        <div className="card-sub item-card" key={topic.id}>
          <div className="item-card-head">
            <span className="item-index">{index + 1}</span>
            <span className="subsection-title">{topic.title || 'Untitled topic'}</span>
            <ItemActions
              index={index}
              count={topics.length}
              label="topic"
              onMove={(direction) => onChange(moveItem(topics, index, direction))}
              onRemove={() => onChange(topics.filter((entry) => entry.id !== topic.id))}
            />
          </div>
          <TextField label="Topic heading" value={topic.title} onChange={(title) => update(topic.id, { title })} />
          <TextField label="Details" value={topic.body} multiline onChange={(body) => update(topic.id, { body })} />
          <StepList projectId={projectId} steps={topic.steps} onChange={(steps) => update(topic.id, { steps })} />
          <TableList tables={topic.tables} onChange={(tables) => update(topic.id, { tables })} />
        </div>
      ))}
      <div className="add-row">
        <SecondaryButton icon={plusIcon} onClick={() => onChange([...topics, newTopic()])}>Add appendix topic</SecondaryButton>
      </div>
    </div>
  )
}
