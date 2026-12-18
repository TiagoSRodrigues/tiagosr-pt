import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { Markdown } from '../src/apps/notes/Markdown.tsx';
import { parseTags } from '../src/apps/notes/notes.tsx';

describe('Markdown', () => {
  it('renders markdown and task lists', () => {
    render(<Markdown>{'# Trip\n\n- [x] **passport**\n- [ ] flights'}</Markdown>);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Trip');
    expect(screen.getAllByRole('checkbox')).toHaveLength(2);
    expect(screen.getByText('passport').tagName).toBe('STRONG');
  });

  it('never renders raw HTML, images or script links', () => {
    const { container } = render(
      <Markdown>
        {'<script>alert(1)</script>\n\n<b>bold?</b>\n\n![x](https://evil.example/t.png)\n\n' +
          '[click](javascript:alert(1)) [ok](https://tiagosr.pt)'}
      </Markdown>,
    );
    expect(container.querySelector('script, b, img')).toBeNull();
    // The javascript: link becomes plain text.
    expect([...container.querySelectorAll('a')].map((a) => a.getAttribute('href'))).toEqual([
      'https://tiagosr.pt',
    ]);
    expect(screen.getByText('click').tagName).toBe('SPAN');
    expect(screen.getByRole('link')).toHaveAttribute('rel', 'noopener noreferrer nofollow');
  });
});

describe('parseTags', () => {
  it('trims, lowercases and drops repeats', () => {
    expect(parseTags('travel, Porto 2027 ,travel,, ')).toEqual(['travel', 'porto 2027']);
  });
});
