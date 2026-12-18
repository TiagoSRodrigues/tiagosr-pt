import type { Note } from '@tiagosr/api-client';
import { Pin } from 'lucide-react';
import { useId, useState, type FormEvent } from 'react';

import { Alert, Button, Chip, Switch, TextArea, TextField } from '../../components/ui.tsx';
import type { ListApp } from '../lists/types.ts';
import { Markdown } from './Markdown.tsx';

const PREVIEW_CHARS = 600;

/** "travel, Porto 2027 ,travel" gives ["travel", "porto 2027"]: the API tidies tags the
 * same way, this only saves a round trip. */
export function parseTags(text: string): string[] {
  const tags: string[] = [];
  for (const raw of text.split(',')) {
    const tag = raw.trim().toLowerCase();
    if (tag && !tags.includes(tag)) tags.push(tag);
  }
  return tags.slice(0, 10);
}

export function NoteSummary({ data }: { data: Note }) {
  const [open, setOpen] = useState(false);
  const bodyId = useId();
  const body = data.body ?? '';
  const long = body.length > PREVIEW_CHARS;
  return (
    <div className="flex min-w-0 flex-col gap-2">
      <p className="flex items-center gap-2 text-title-md">
        {data.pinned && (
          <>
            <Pin aria-hidden className="size-4 shrink-0 fill-current text-accent-vivid" />
            <span className="sr-only">Pinned:</span>
          </>
        )}
        {data.title}
      </p>
      {data.tags && data.tags.length > 0 && (
        <ul className="flex flex-wrap gap-1" aria-label="Tags">
          {data.tags.map((tag) => (
            <li key={tag}>
              <Chip className="bg-secondary-container text-on-secondary-container">{tag}</Chip>
            </li>
          ))}
        </ul>
      )}
      {body && (
        <div id={bodyId}>
          <Markdown>{open || !long ? body : `${body.slice(0, PREVIEW_CHARS).trimEnd()}…`}</Markdown>
        </div>
      )}
      {long && (
        <Button
          variant="text"
          aria-expanded={open}
          aria-controls={bodyId}
          onClick={() => setOpen((o) => !o)}
        >
          {open ? 'Show less' : 'Show all'}
        </Button>
      )}
    </div>
  );
}

export function NoteEditor({
  initial,
  submitLabel,
  busy,
  error,
  onSubmit,
  onCancel,
}: Parameters<ListApp<Note>['Editor']>[0]) {
  const [draft, setDraft] = useState<Note>(initial ?? { title: '', body: '' });
  const [tags, setTags] = useState((initial?.tags ?? []).join(', '));
  const [preview, setPreview] = useState(false);
  const set = (changes: Partial<Note>) => setDraft((d) => ({ ...d, ...changes }));

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit({ ...draft, title: draft.title.trim(), tags: parseTags(tags) });
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <TextField
        label="Title"
        value={draft.title}
        onChange={(e) => set({ title: e.target.value })}
        required
        maxLength={200}
      />
      <div className="flex gap-2" role="group" aria-label="Editor mode">
        <Button
          variant={preview ? 'text' : 'tonal'}
          aria-pressed={!preview}
          onClick={() => setPreview(false)}
        >
          Write
        </Button>
        <Button
          variant={preview ? 'tonal' : 'text'}
          aria-pressed={preview}
          onClick={() => setPreview(true)}
        >
          Preview
        </Button>
      </div>
      {preview ? (
        <section
          aria-label="Preview"
          className="min-h-40 rounded-md border border-outline-variant p-3"
        >
          {draft.body ? (
            <Markdown>{draft.body}</Markdown>
          ) : (
            <p className="text-body-md text-on-surface-variant">Nothing to preview yet.</p>
          )}
        </section>
      ) : (
        <TextArea
          label="Body"
          hint="Markdown: **bold**, _italic_, # headings, - lists, - [ ] tasks, [links](https://…)."
          rows={12}
          value={draft.body ?? ''}
          onChange={(e) => set({ body: e.target.value })}
          maxLength={20000}
          className="font-mono"
        />
      )}
      <TextField
        label="Tags"
        hint="Separate with commas, up to 10."
        value={tags}
        onChange={(e) => setTags(e.target.value)}
        maxLength={330}
      />
      <Switch
        label="Pin to the top"
        checked={draft.pinned ?? false}
        onChange={(pinned) => set({ pinned })}
      />
      {error && <Alert tone="error">{error}</Alert>}
      <div className="flex gap-2">
        <Button type="submit" busy={busy} disabled={!draft.title.trim()}>
          {submitLabel}
        </Button>
        {onCancel && (
          <Button variant="text" onClick={onCancel}>
            Cancel
          </Button>
        )}
      </div>
    </form>
  );
}

export const notesApp: ListApp<Note> = {
  key: 'notes',
  title: 'Notes',
  lead: 'Notebooks in markdown, private or shared with friends.',
  noun: 'note',
  api: (client) => client.notes,
  first: (data) => data.pinned === true,
  Summary: NoteSummary,
  Editor: NoteEditor,
};
