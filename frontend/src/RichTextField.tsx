import { useEffect, useId, useRef, useState } from 'react'
import { EditorContent, useEditor, useEditorState, type Editor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import { TableKit } from '@tiptap/extension-table'
import TextAlign from '@tiptap/extension-text-align'
import { PrimaryButton, TertiaryButton, ToolbarIconButton } from '@workday/canvas-kit-react/button'
import {
  alignCenterIcon,
  alignLeftIcon,
  alignRightIcon,
  boldIcon,
  indentIcon,
  italicsIcon,
  justifyIcon,
  linkIcon,
  orderedListIcon,
  removeIndentIcon,
  tableIcon,
  underlineIcon,
  unlinkIcon,
  unorderedListIcon,
} from '@workday/canvas-system-icons-web'

import { richTextIsBlank, toEditorHtml } from './guide'

const LINK_PROTOCOLS = ['http', 'https', 'mailto']

const extensions = [
  StarterKit.configure({
    heading: { levels: [1, 2, 3] },
    blockquote: false,
    code: false,
    codeBlock: false,
    horizontalRule: false,
    strike: false,
    link: {
      openOnClick: false,
      autolink: true,
      protocols: LINK_PROTOCOLS,
      defaultProtocol: 'https',
      isAllowedUri: (url, ctx) => {
        if (!ctx.defaultValidate(url)) return false
        const scheme = url.split(':')[0]?.toLowerCase()
        return !url.includes(':') || LINK_PROTOCOLS.includes(scheme)
      },
    },
  }),
  TextAlign.configure({ types: ['heading', 'paragraph'] }),
  TableKit.configure({ table: { resizable: true } }),
]

type Align = 'left' | 'center' | 'right' | 'justify'

export function RichTextField({
  label,
  hint,
  value,
  onChange,
}: {
  label: string
  hint?: string
  value: string
  onChange: (value: string) => void
}) {
  const labelId = useId()
  const hintId = useId()
  const onChangeRef = useRef(onChange)
  onChangeRef.current = onChange
  const editor = useEditor({
    extensions,
    content: toEditorHtml(value),
    editorProps: {
      attributes: {
        class: 'rich-text-content',
        role: 'textbox',
        'aria-multiline': 'true',
        'aria-labelledby': labelId,
        ...(hint ? { 'aria-describedby': hintId } : {}),
      },
    },
    onUpdate: ({ editor: current }) => {
      const html = current.getHTML()
      onChangeRef.current(richTextIsBlank(html) ? '' : html)
    },
  })

  useEffect(() => {
    if (!editor) return
    const current = editor.getHTML()
    if ((richTextIsBlank(current) ? '' : current) === value) return
    if (richTextIsBlank(current) && richTextIsBlank(value)) return
    editor.commands.setContent(toEditorHtml(value), { emitUpdate: false })
  }, [editor, value])

  return (
    <div className="rich-text-field">
      <span className="field-label" id={labelId}>{label}</span>
      <div className="rich-text">
        {editor ? <Toolbar editor={editor} /> : null}
        <EditorContent editor={editor} />
      </div>
      {hint ? <span className="rich-text-hint" id={hintId}>{hint}</span> : null}
    </div>
  )
}

function LinkBar({ editor, onDone }: { editor: Editor; onDone: () => void }) {
  const previous = editor.getAttributes('link').href as string | undefined
  const [url, setUrl] = useState(previous ?? 'https://')

  function apply() {
    const trimmed = url.trim()
    const chain = editor.chain().focus().extendMarkRange('link')
    if (!trimmed || trimmed === 'https://') chain.unsetLink().run()
    else chain.setLink({ href: trimmed }).run()
    onDone()
  }

  return (
    <div className="rt-link-bar">
      <input
        autoFocus
        value={url}
        aria-label="Link address"
        placeholder="https://, http://, or mailto:"
        onChange={(event) => setUrl(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault()
            apply()
          }
          if (event.key === 'Escape') {
            event.preventDefault()
            onDone()
            editor.commands.focus()
          }
        }}
      />
      <PrimaryButton size="small" onClick={apply}>Apply</PrimaryButton>
      <TertiaryButton size="small" onClick={() => { onDone(); editor.commands.focus() }}>Cancel</TertiaryButton>
    </div>
  )
}

function Toolbar({ editor }: { editor: Editor }) {
  const [linking, setLinking] = useState(false)
  const state = useEditorState({
    editor,
    selector: ({ editor: current }) => ({
      block: current.isActive('heading', { level: 1 })
        ? 'h1'
        : current.isActive('heading', { level: 2 })
          ? 'h2'
          : current.isActive('heading', { level: 3 })
            ? 'h3'
            : 'p',
      bold: current.isActive('bold'),
      italic: current.isActive('italic'),
      underline: current.isActive('underline'),
      bullet: current.isActive('bulletList'),
      ordered: current.isActive('orderedList'),
      link: current.isActive('link'),
      inList: current.isActive('listItem'),
      inTable: current.isActive('table'),
      canInsertTable: current.can().insertTable(),
      canAddRow: current.can().addRowAfter(),
      canAddColumn: current.can().addColumnAfter(),
      canDeleteRow: current.can().deleteRow(),
      canDeleteColumn: current.can().deleteColumn(),
      canDeleteTable: current.can().deleteTable(),
      canSink: current.can().sinkListItem('listItem'),
      canLift: current.can().liftListItem('listItem'),
      align: (['center', 'right', 'justify'] as Align[]).find((value) => current.isActive({ textAlign: value })) ?? 'left',
    }),
  })

  function setBlock(block: string) {
    const chain = editor.chain().focus()
    if (block === 'p') chain.setParagraph().run()
    else chain.setHeading({ level: Number(block.slice(1)) as 1 | 2 | 3 }).run()
  }

  const align = (value: Align) => editor.chain().focus().setTextAlign(value).run()

  return (
    <>
    <div
      className="rich-text-toolbar"
      role="toolbar"
      aria-label="Formatting"
      onMouseDown={(event) => {
        if (!(event.target instanceof HTMLSelectElement)) event.preventDefault()
      }}
    >
      <select
        className="rich-text-block"
        aria-label="Text style"
        value={state.block}
        onChange={(event) => setBlock(event.target.value)}
      >
        <option value="p">Paragraph</option>
        <option value="h1">Heading 1</option>
        <option value="h2">Heading 2</option>
        <option value="h3">Heading 3</option>
      </select>
      <span className="rt-group">
        <ToolbarIconButton icon={boldIcon} aria-label="Bold" toggled={state.bold} onClick={() => editor.chain().focus().toggleBold().run()} />
        <ToolbarIconButton icon={italicsIcon} aria-label="Italic" toggled={state.italic} onClick={() => editor.chain().focus().toggleItalic().run()} />
        <ToolbarIconButton icon={underlineIcon} aria-label="Underline" toggled={state.underline} onClick={() => editor.chain().focus().toggleUnderline().run()} />
      </span>
      <span className="rich-text-divider" />
      <span className="rt-group">
        <ToolbarIconButton icon={unorderedListIcon} aria-label="Bulleted list" toggled={state.bullet} onClick={() => editor.chain().focus().toggleBulletList().run()} />
        <ToolbarIconButton icon={orderedListIcon} aria-label="Numbered list" toggled={state.ordered} onClick={() => editor.chain().focus().toggleOrderedList().run()} />
        <ToolbarIconButton icon={indentIcon} aria-label="Indent list item" disabled={!state.inList || !state.canSink} onClick={() => editor.chain().focus().sinkListItem('listItem').run()} />
        <ToolbarIconButton icon={removeIndentIcon} aria-label="Outdent list item" disabled={!state.inList || !state.canLift} onClick={() => editor.chain().focus().liftListItem('listItem').run()} />
      </span>
      <span className="rich-text-divider" />
      <span className="rt-group">
        <ToolbarIconButton icon={linkIcon} aria-label={state.link ? 'Edit link' : 'Add link'} toggled={state.link || linking} onClick={() => setLinking((value) => !value)} />
        <ToolbarIconButton icon={unlinkIcon} aria-label="Remove link" disabled={!state.link} onClick={() => editor.chain().focus().extendMarkRange('link').unsetLink().run()} />
      </span>
      <span className="rich-text-divider" />
      <span className="rt-group">
        <ToolbarIconButton icon={alignLeftIcon} aria-label="Align left" toggled={state.align === 'left'} onClick={() => align('left')} />
        <ToolbarIconButton icon={alignCenterIcon} aria-label="Align center" toggled={state.align === 'center'} onClick={() => align('center')} />
        <ToolbarIconButton icon={alignRightIcon} aria-label="Align right" toggled={state.align === 'right'} onClick={() => align('right')} />
        <ToolbarIconButton icon={justifyIcon} aria-label="Justify" toggled={state.align === 'justify'} onClick={() => align('justify')} />
      </span>
      <span className="rich-text-divider" />
      <span className="rt-group">
        <ToolbarIconButton
          icon={tableIcon}
          aria-label="Insert table"
          disabled={state.inTable || !state.canInsertTable}
          onClick={() => editor.chain().focus().insertTable({ rows: 5, cols: 2, withHeaderRow: true }).run()}
        />
      </span>
    </div>
    {linking ? <LinkBar editor={editor} onDone={() => setLinking(false)} /> : null}
    {state.inTable ? (
      <div
        className="rt-table-bar"
        role="toolbar"
        aria-label="Table"
        onMouseDown={(event) => event.preventDefault()}
      >
        <TertiaryButton size="small" disabled={!state.canAddRow} onClick={() => editor.chain().focus().addRowAfter().run()}>Add row</TertiaryButton>
        <TertiaryButton size="small" disabled={!state.canAddColumn} onClick={() => editor.chain().focus().addColumnAfter().run()}>Add column</TertiaryButton>
        <TertiaryButton size="small" disabled={!state.canDeleteRow} onClick={() => editor.chain().focus().deleteRow().run()}>Delete row</TertiaryButton>
        <TertiaryButton size="small" disabled={!state.canDeleteColumn} onClick={() => editor.chain().focus().deleteColumn().run()}>Delete column</TertiaryButton>
        <TertiaryButton size="small" disabled={!state.canDeleteTable} onClick={() => editor.chain().focus().deleteTable().run()}>Delete table</TertiaryButton>
      </div>
    ) : null}
    </>
  )
}
