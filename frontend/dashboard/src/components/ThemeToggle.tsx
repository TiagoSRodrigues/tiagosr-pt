import { setTheme, storedTheme, type ThemeChoice } from '@tiagosr/design-tokens/theme';
import { Monitor, Moon, Sun } from 'lucide-react';
import { useState } from 'react';

const NEXT: Record<ThemeChoice, ThemeChoice> = { system: 'light', light: 'dark', dark: 'system' };
const ICON = { system: Monitor, light: Sun, dark: Moon };

/** Cycles system, light, dark. Shares the .tiagosr.pt cookie with the landing page. */
export function ThemeToggle({ onChange }: { onChange?: (choice: ThemeChoice) => void }) {
  const [choice, setChoice] = useState<ThemeChoice>(() => storedTheme());
  const Icon = ICON[choice];
  const next = NEXT[choice];
  return (
    <button
      type="button"
      onClick={() => {
        setTheme(next);
        setChoice(next);
        onChange?.(next);
      }}
      aria-label={`Theme: ${choice}. Switch to ${next}`}
      title={`Theme: ${choice}`}
      className="inline-flex size-11 items-center justify-center rounded-full text-on-surface-variant hover:bg-on-surface/8"
    >
      <Icon aria-hidden className="size-5" />
    </button>
  );
}
