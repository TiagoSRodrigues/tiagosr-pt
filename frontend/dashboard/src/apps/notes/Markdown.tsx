import ReactMarkdown, { type Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';

const components: Components = {
  // Task list boxes are read-only; give each a name so screen readers say what it is.
  input: ({ type, checked, disabled }) => (
    <input
      type={type}
      checked={checked}
      disabled={disabled}
      readOnly
      aria-label={checked ? 'Done' : 'To do'}
    />
  ),
  // Links leave the portal in a new tab, without a referrer or a handle back to this page.
  // An unsafe link (javascript:, data:) comes through with no href: show plain text.
  a: ({ href, title, children }) =>
    !href ? (
      <span>{children}</span>
    ) : (
      <a href={href} title={title} target="_blank" rel="noopener noreferrer nofollow">
        {children}
        <span className="sr-only"> (opens in a new tab)</span>
      </a>
    ),
};

/**
 * Markdown as people write it in notes, with GitHub extras (tables, task lists, strike).
 * Raw HTML is never rendered (react-markdown's default), unsafe link protocols are dropped
 * by its URL transform, and images are left out: the CSP would block outside images, and a
 * note should not be able to load trackers.
 */
export function Markdown({ children }: { children: string }) {
  return (
    <div className="markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={components}
        disallowedElements={['img']}
        unwrapDisallowed
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}
