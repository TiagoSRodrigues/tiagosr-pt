/**
 * The dashboard's building blocks, styled only with design tokens (see /styleguide).
 * Each control has a visible label, a focus ring and a 44px touch target.
 */
import { LoaderCircle } from 'lucide-react';
import {
  useId,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react';

type Variant = 'filled' | 'tonal' | 'outlined' | 'text' | 'danger';

const VARIANTS: Record<Variant, string> = {
  filled: 'bg-primary text-on-primary hover:shadow-1',
  tonal: 'bg-secondary-container text-on-secondary-container hover:shadow-1',
  outlined: 'border border-outline text-primary hover:bg-primary/8',
  text: 'text-primary hover:bg-primary/8',
  danger: 'bg-error text-on-error hover:shadow-1',
};

export function Button({
  variant = 'filled',
  busy = false,
  icon,
  children,
  className = '',
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  busy?: boolean;
  icon?: ReactNode;
}) {
  return (
    <button
      type="button"
      {...props}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      className={`inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 text-label-lg transition-shadow duration-150 disabled:cursor-not-allowed disabled:opacity-60 ${VARIANTS[variant]} ${className}`}
    >
      {busy ? <LoaderCircle aria-hidden className="size-4 animate-spin" /> : icon}
      {children}
    </button>
  );
}

export function Card({
  title,
  children,
  className = '',
}: {
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const id = useId();
  return (
    <section
      aria-labelledby={title ? id : undefined}
      className={`rounded-xl border border-outline-variant bg-surface-container-low p-6 ${className}`}
    >
      {title && (
        <h2 id={id} className="mb-4 text-title-lg">
          {title}
        </h2>
      )}
      {children}
    </section>
  );
}

const FIELD =
  'min-h-11 w-full rounded-md border border-outline bg-surface px-3 text-body-lg text-on-surface aria-[invalid=true]:border-error';

export function TextField({
  label,
  hint,
  error,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & {
  label: string;
  hint?: string | undefined;
  error?: string | undefined;
}) {
  const id = useId();
  const described = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-label-lg">
        {label}
      </label>
      <input
        id={id}
        {...props}
        aria-invalid={error ? true : undefined}
        aria-describedby={described}
        className={FIELD}
      />
      {hint && !error && (
        <p id={`${id}-hint`} className="text-body-sm text-on-surface-variant">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${id}-error`} className="text-body-sm text-error">
          {error}
        </p>
      )}
    </div>
  );
}

export function SelectField({
  label,
  options,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & {
  label: string;
  options: { value: string; label: string }[];
}) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-label-lg">
        {label}
      </label>
      <select id={id} {...props} className={FIELD}>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export function Switch({
  label,
  checked,
  onChange,
  disabled,
}: {
  label: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <label className="flex min-h-11 cursor-pointer items-center justify-between gap-4">
      <span className="text-body-lg">{label}</span>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`relative h-8 w-13 shrink-0 rounded-full border-2 transition-colors ${
          checked ? 'border-primary bg-primary' : 'border-outline bg-surface-container-highest'
        }`}
      >
        <span
          aria-hidden
          className={`absolute top-1/2 size-5 -translate-y-1/2 rounded-full transition-all ${
            checked ? 'left-6 bg-on-primary' : 'left-1 bg-outline'
          }`}
        />
      </button>
    </label>
  );
}

type Tone = 'error' | 'success' | 'info';
const TONES: Record<Tone, string> = {
  error: 'bg-error-container text-on-error-container',
  success: 'bg-success-container text-on-success-container',
  info: 'bg-secondary-container text-on-secondary-container',
};

export function Alert({ tone = 'info', children }: { tone?: Tone; children: ReactNode }) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`rounded-md px-4 py-3 text-body-md ${TONES[tone]}`}
    >
      {children}
    </div>
  );
}

export function Spinner({ label = 'Loading' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center gap-2 text-on-surface-variant">
      <LoaderCircle aria-hidden className="size-5 animate-spin" />
      <span>{label}…</span>
    </div>
  );
}

export function PageTitle({ children, lead }: { children: ReactNode; lead?: ReactNode }) {
  return (
    <header className="mb-8">
      <h1 className="text-headline-lg">{children}</h1>
      {lead && <p className="mt-2 max-w-prose text-body-lg text-on-surface-variant">{lead}</p>}
    </header>
  );
}

export function TextArea({
  label,
  hint,
  className = '',
  ...props
}: TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; hint?: string | undefined }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-label-lg">
        {label}
      </label>
      <textarea
        id={id}
        rows={3}
        {...props}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={`w-full rounded-md border border-outline bg-surface px-3 py-2 text-body-lg text-on-surface ${className}`}
      />
      {hint && (
        <p id={`${id}-hint`} className="text-body-sm text-on-surface-variant">
          {hint}
        </p>
      )}
    </div>
  );
}

export function Chip({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-3 py-0.5 text-label-md ${className}`}
    >
      {children}
    </span>
  );
}
