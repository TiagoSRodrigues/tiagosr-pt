import { Plus, Trash2 } from 'lucide-react';
import { useState } from 'react';

import {
  Alert,
  Button,
  Card,
  PageTitle,
  SelectField,
  Spinner,
  Switch,
  TextField,
} from '../components/ui.tsx';

/* Literal class names, so Tailwind generates them. Each pair passes WCAG AA (tested in the
   design-tokens package); switch the theme to check dark mode. */
const COLOURS: { name: string; swatch: string }[] = [
  { name: 'primary / on-primary', swatch: 'bg-primary text-on-primary' },
  { name: 'primary-container', swatch: 'bg-primary-container text-on-primary-container' },
  { name: 'secondary-container', swatch: 'bg-secondary-container text-on-secondary-container' },
  { name: 'tertiary-container', swatch: 'bg-tertiary-container text-on-tertiary-container' },
  { name: 'accent-vivid (orange, sparingly)', swatch: 'bg-accent-vivid text-on-accent-vivid' },
  { name: 'surface', swatch: 'bg-surface text-on-surface border border-outline-variant' },
  { name: 'surface-container', swatch: 'bg-surface-container text-on-surface' },
  { name: 'surface-container-highest', swatch: 'bg-surface-container-highest text-on-surface' },
  { name: 'error-container', swatch: 'bg-error-container text-on-error-container' },
  { name: 'success-container', swatch: 'bg-success-container text-on-success-container' },
  { name: 'warning-container', swatch: 'bg-warning-container text-on-warning-container' },
  { name: 'inverse-surface', swatch: 'bg-inverse-surface text-inverse-on-surface' },
];

const TYPE: { name: string; className: string }[] = [
  { name: 'display-sm', className: 'text-display-sm' },
  { name: 'headline-lg', className: 'text-headline-lg' },
  { name: 'headline-sm', className: 'text-headline-sm' },
  { name: 'title-lg', className: 'text-title-lg' },
  { name: 'title-md', className: 'text-title-md' },
  { name: 'body-lg', className: 'text-body-lg' },
  { name: 'body-md', className: 'text-body-md' },
  { name: 'label-lg', className: 'text-label-lg' },
  { name: 'label-sm', className: 'text-label-sm' },
];

const STATUS: { name: string; className: string }[] = [
  { name: 'Watched', className: 'bg-status-watched text-on-status-watched' },
  { name: 'To watch', className: 'bg-status-to-watch text-on-status-to-watch' },
  { name: 'Visited', className: 'bg-status-visited text-on-status-visited' },
  { name: 'To visit', className: 'bg-status-to-visit text-on-status-to-visit' },
];

export function Styleguide() {
  const [on, setOn] = useState(true);
  return (
    <>
      <PageTitle lead="The design tokens and components every app uses. Material Design 3 roles, blue leading, orange as an accent.">
        Style guide
      </PageTitle>
      <div className="flex flex-col gap-8">
        <Card title="Colour roles">
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {COLOURS.map(({ name, swatch }) => (
              <li
                key={name}
                className={`flex min-h-16 items-end rounded-md p-3 text-label-lg ${swatch}`}
              >
                {name}
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Type scale">
          <ul className="flex flex-col gap-3">
            {TYPE.map(({ name, className }) => (
              <li key={name} className="flex flex-wrap items-baseline gap-x-4">
                <span className="w-28 text-label-sm text-on-surface-variant">{name}</span>
                <span className={className}>Cosy, sober, clear</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Buttons">
          <div className="flex flex-wrap gap-3">
            <Button icon={<Plus aria-hidden className="size-5" />}>Filled</Button>
            <Button variant="tonal">Tonal</Button>
            <Button variant="outlined">Outlined</Button>
            <Button variant="text">Text</Button>
            <Button variant="danger" icon={<Trash2 aria-hidden className="size-5" />}>
              Delete
            </Button>
            <Button busy>Saving</Button>
            <Button disabled>Disabled</Button>
          </div>
        </Card>
        <Card title="Fields">
          <div className="grid max-w-xl gap-5">
            <TextField label="Title" placeholder="Dune: Part Two" hint="As shown on the poster." />
            <TextField label="Year" defaultValue="20x5" error="Enter a year like 2025." />
            <SelectField
              label="Status"
              options={[
                { value: 'to-watch', label: 'To watch' },
                { value: 'watched', label: 'Watched' },
              ]}
            />
            <Switch label="Share with friends" checked={on} onChange={setOn} />
          </div>
        </Card>
        <Card title="Feedback">
          <div className="flex flex-col gap-3">
            <Alert>Information: suggestions wait for your answer.</Alert>
            <Alert tone="success">Saved.</Alert>
            <Alert tone="error">Could not save. Try again.</Alert>
            <Spinner />
          </div>
        </Card>
        <Card title="Status chips">
          <ul className="flex flex-wrap gap-2">
            {STATUS.map(({ name, className }) => (
              <li key={name} className={`rounded-full px-3 py-1 text-label-md ${className}`}>
                {name}
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  );
}
