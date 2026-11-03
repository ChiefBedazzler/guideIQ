import { useEffect, useRef, useState, type ReactNode } from 'react'
import { DeleteButton, SecondaryButton, TertiaryButton } from '@workday/canvas-kit-react/button'
import { SystemIcon } from '@workday/canvas-kit-react/icon'
import { Modal, useModalModel } from '@workday/canvas-kit-react/modal'
import {
  checkCircleIcon,
  exclamationCircleIcon,
  infoIcon,
  uploadCloudIcon,
} from '@workday/canvas-system-icons-web'

export type Icon = typeof infoIcon

export function FormSection({
  title,
  description,
  actions,
  children,
}: {
  title: string
  description?: ReactNode
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="card form-section">
      <div className="form-section-head">
        <div>
          <h2 className="section-title">{title}</h2>
          {description ? <p className="secondary">{description}</p> : null}
        </div>
        {actions ? <div className="row-actions">{actions}</div> : null}
      </div>
      <div className="form-section-body">{children}</div>
    </section>
  )
}

export type PillTone = 'neutral' | 'brand' | 'success' | 'warning' | 'danger'

export function Pill({
  tone = 'neutral',
  dot = false,
  count = false,
  title,
  children,
}: {
  tone?: PillTone
  dot?: boolean
  count?: boolean
  title?: string
  children: ReactNode
}) {
  const classes = ['pill', `pill-${tone}`]
  if (dot) classes.push('pill-dot')
  if (count) classes.push('pill-count')
  return <span className={classes.join(' ')} title={title}>{children}</span>
}

export function Banner({
  tone,
  title,
  children,
}: {
  tone: 'error' | 'success' | 'info'
  title?: string
  children?: ReactNode
}) {
  const icon = tone === 'error' ? exclamationCircleIcon : tone === 'success' ? checkCircleIcon : infoIcon
  const color = tone === 'error' ? '#dc2626' : tone === 'success' ? '#16a34a' : '#0875e1'
  return (
    <div className={`banner banner-${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
      <SystemIcon icon={icon} size={20} color={color} />
      <div>
        {title ? <p className="banner-title">{title}</p> : null}
        {children ? <p>{children}</p> : null}
      </div>
    </div>
  )
}

export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon: Icon
  title: string
  children?: ReactNode
  action?: ReactNode
}) {
  return (
    <div className="empty">
      <span className="empty-icon"><SystemIcon icon={icon} size={24} color="#0875e1" /></span>
      <h3>{title}</h3>
      {children ? <p className="secondary">{children}</p> : null}
      {action}
    </div>
  )
}

export function Skeleton({ height = 16, width = '100%' }: { height?: number; width?: number | string }) {
  return <span className="skeleton" style={{ display: 'block', height, width }} aria-hidden="true" />
}

export function IconAction({
  icon,
  label,
  onClick,
  disabled,
}: {
  icon: Icon
  label: string
  onClick: () => void
  disabled?: boolean
}) {
  return (
    <TertiaryButton
      size="small"
      icon={icon}
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={(event) => {
        event.stopPropagation()
        onClick()
      }}
    />
  )
}

export function FileDrop({
  accept,
  title,
  hint,
  actionLabel,
  busy = false,
  icon = uploadCloudIcon,
  onFile,
  children,
}: {
  accept: string
  title: string
  hint?: string
  actionLabel: string
  busy?: boolean
  icon?: Icon
  onFile: (file: File) => void
  children?: ReactNode
}) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  return (
    <div className="file-drop-preview">
      {children}
      <div
        className={dragging ? 'file-drop dragging' : 'file-drop'}
        onDragOver={(event) => {
          event.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault()
          setDragging(false)
          const file = event.dataTransfer.files?.[0]
          if (file) onFile(file)
        }}
      >
        <span className="file-drop-icon"><SystemIcon icon={icon} size={20} color="#0875e1" /></span>
        <span className="file-drop-text">
          <strong>{title}</strong>
          {hint ? <span>{hint}</span> : null}
        </span>
        <SecondaryButton size="small" disabled={busy} onClick={() => input.current?.click()}>
          {actionLabel}
        </SecondaryButton>
        <input
          ref={input}
          type="file"
          accept={accept}
          hidden
          onChange={(event) => {
            const file = event.target.files?.[0]
            event.target.value = ''
            if (file) onFile(file)
          }}
        />
      </div>
    </div>
  )
}

export function ConfirmDialog({
  open,
  title,
  children,
  confirmLabel,
  onConfirm,
  onCancel,
}: {
  open: boolean
  title: string
  children: ReactNode
  confirmLabel: string
  onConfirm: () => void
  onCancel: () => void
}) {
  const onCancelRef = useRef(onCancel)
  onCancelRef.current = onCancel
  const model = useModalModel({ onHide: () => onCancelRef.current() })
  const visible = model.state.visibility === 'visible'

  useEffect(() => {
    if (open && !visible) model.events.show()
    if (!open && visible) model.events.hide()
  }, [open, visible, model.events])

  return (
    <Modal model={model}>
      <Modal.Overlay>
        <Modal.Card>
          <Modal.CloseIcon aria-label="Close" />
          <Modal.Heading>{title}</Modal.Heading>
          <Modal.Body>
            <p style={{ margin: 0 }}>{children}</p>
            <div className="dialog-actions">
              <Modal.CloseButton>Cancel</Modal.CloseButton>
              <DeleteButton onClick={onConfirm}>{confirmLabel}</DeleteButton>
            </div>
          </Modal.Body>
        </Modal.Card>
      </Modal.Overlay>
    </Modal>
  )
}
