// ui/shared/ui/MarkdownEditor.tsx

'use client';

import { useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkDirective from 'remark-directive';
import { isSafeHref, remarkPageExtras } from '@/shared/lib/markdown/page-plugins';

interface MarkdownEditorProps {
  id?: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  rows?: number;
  /** Shows Insert button and Highlight controls and previews them, for public page copy. */
  pageExtras?: boolean;
}

const PAGE_PLUGINS = [remarkGfm, remarkDirective, remarkPageExtras];
const PLAIN_PLUGINS = [remarkGfm];

export function MarkdownEditor({ id, value, onChange, placeholder, rows = 20, pageExtras = false }: MarkdownEditorProps) {
  const [showPreview, setShowPreview] = useState(false);
  const [buttonForm, setButtonForm] = useState<{ label: string; href: string } | null>(null);
  const textarea = useRef<HTMLTextAreaElement>(null);

  // Replaces the selection with text built from it, keeping the caret after the insert.
  const insert = (make: (selected: string) => string) => {
    const el = textarea.current;
    const start = el?.selectionStart ?? value.length;
    const end = el?.selectionEnd ?? value.length;
    const text = make(value.slice(start, end));
    onChange(value.slice(0, start) + text + value.slice(end));
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(start + text.length, start + text.length);
    });
  };

  const addButton = () => {
    if (!buttonForm || !buttonForm.label.trim() || !isSafeHref(buttonForm.href)) return;
    const { label, href } = buttonForm;
    insert(() => `\n\n::button[${label.trim().replace(/[[\]]/g, '')}]{href=${href.trim()}}\n\n`);
    setButtonForm(null);
  };

  return (
    <div className="space-y-2">
      {/* Toggle buttons */}
      <div className="flex border border-primary rounded-md w-fit">
        <button
          type="button"
          onClick={() => setShowPreview(false)}
          className={`px-4 py-1.5 text-sm font-medium rounded-l-md transition-colors ${
            !showPreview ? 'toggle-btn-active' : 'toggle-btn-inactive'
          }`}
        >
          Edit
        </button>
        <button
          type="button"
          onClick={() => setShowPreview(true)}
          className={`px-4 py-1.5 text-sm font-medium rounded-r-md transition-colors ${
            showPreview ? 'toggle-btn-active' : 'toggle-btn-inactive'
          }`}
        >
          Preview
        </button>
      </div>
      {pageExtras && !showPreview && (
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="btn-secondary-sm" onClick={() => setButtonForm({ label: 'Start your free trial', href: '/pricing' })}>
            Insert button
          </button>
          <button type="button" className="btn-secondary-sm" onClick={() => insert((t) => `==${t || 'highlighted text'}==`)}>
            Highlight
          </button>
          {buttonForm && (
            <>
              <input
                aria-label="Button label"
                className="form-input w-48 py-1 text-sm"
                value={buttonForm.label}
                onChange={(e) => setButtonForm({ ...buttonForm, label: e.target.value })}
              />
              <input
                aria-label="Button link"
                className="form-input w-40 py-1 text-sm"
                value={buttonForm.href}
                onChange={(e) => setButtonForm({ ...buttonForm, href: e.target.value })}
              />
              <button type="button" className="btn-primary-sm" onClick={addButton} disabled={!buttonForm.label.trim() || !isSafeHref(buttonForm.href)}>
                Add
              </button>
              <button type="button" className="btn-cancel py-1 text-sm" onClick={() => setButtonForm(null)}>
                Cancel
              </button>
            </>
          )}
        </div>
      )}

      {/* Editor or Preview */}
      {showPreview ? (
        <div className="card-section min-h-[400px] overflow-auto">
          {value ? (
            <div className="prose prose-sm dark:prose-invert max-w-none prose-semantic-sm">
              <ReactMarkdown remarkPlugins={pageExtras ? PAGE_PLUGINS : PLAIN_PLUGINS}>{value}</ReactMarkdown>
            </div>
          ) : (
            <p className="text-muted italic">No content to preview</p>
          )}
        </div>
      ) : (
        <textarea
          ref={textarea}
          id={id}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          rows={rows}
          className="form-textarea font-mono text-sm"
          placeholder={placeholder}
        />
      )}
    </div>
  );
}
