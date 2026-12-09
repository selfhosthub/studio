// ui/app/(authenticated)/infrastructure/components/QueueTagsInput.tsx

'use client';

import { useId, useState, type KeyboardEvent } from 'react';
import { X } from 'lucide-react';

interface QueueTagsInputProps {
  value: string[];
  onChange: (queues: string[]) => void;
  /** Offered in the dropdown, in order; chosen ones are left out. */
  suggestions: string[];
  /** Shown as one-click buttons. */
  installed: string[];
}

/** Queue names as pills: pick from the dropdown or type one; Enter, comma or Tab adds it. */
export function QueueTagsInput({ value, onChange, suggestions, installed }: QueueTagsInputProps) {
  const [text, setText] = useState('');
  const listId = useId();

  const add = (raw: string) => {
    const queue = raw.trim();
    setText('');
    if (queue && !value.includes(queue)) onChange([...value, queue]);
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' || e.key === ',') {
      e.preventDefault();
      add(text);
    } else if (e.key === 'Backspace' && text === '' && value.length > 0) {
      onChange(value.slice(0, -1));
    }
  };

  const open = suggestions.filter((q) => !value.includes(q));
  const quick = installed.filter((q) => !value.includes(q));

  return (
    <div className="space-y-2">
      <div className="input flex flex-wrap gap-1.5 items-center min-h-[42px]">
        {value.map((queue) => (
          <span
            key={queue}
            className="inline-flex items-center gap-1 px-2 py-0.5 bg-surface text-primary border border-primary text-sm rounded-md"
          >
            {queue}
            <button
              type="button"
              aria-label={`Remove ${queue}`}
              onClick={() => onChange(value.filter((q) => q !== queue))}
              className="text-muted hover:text-danger"
            >
              <X size={14} />
            </button>
          </span>
        ))}
        <input
          type="text"
          list={listId}
          aria-label="Queues"
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={() => add(text)}
          className="flex-1 min-w-[120px] bg-transparent border-none outline-none text-sm text-primary placeholder:text-muted"
          placeholder={value.length === 0 ? 'Queues' : ''}
        />
        <datalist id={listId}>
          {open.map((q) => (
            <option key={q} value={q} />
          ))}
        </datalist>
      </div>
      {quick.length > 0 && (
        <div className="flex flex-wrap gap-1">
          <span className="text-xs text-secondary mr-1">Installed:</span>
          {quick.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => add(q)}
              className="px-2 py-0.5 text-xs bg-card hover:bg-input text-secondary rounded border border-primary"
            >
              {q}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
