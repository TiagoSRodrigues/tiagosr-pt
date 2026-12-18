import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';

import { Button, Switch, TextField } from '../src/components/ui.tsx';

describe('ui', () => {
  it('a switch toggles and reports its state', async () => {
    function Harness() {
      const [on, setOn] = useState(false);
      return <Switch label="Share" checked={on} onChange={setOn} />;
    }
    render(<Harness />);
    const control = screen.getByRole('switch', { name: 'Share' });
    expect(control).toHaveAttribute('aria-checked', 'false');
    await userEvent.click(control);
    expect(control).toHaveAttribute('aria-checked', 'true');
  });

  it('a field links its error for screen readers', () => {
    render(<TextField label="Year" error="Enter a year." />);
    const input = screen.getByLabelText('Year');
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input).toHaveAccessibleDescription('Enter a year.');
  });

  it('a busy button is disabled and says so', () => {
    render(<Button busy>Save</Button>);
    const button = screen.getByRole('button', { name: 'Save' });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute('aria-busy', 'true');
  });
});
