import { describe, expect, it } from 'vitest';

import { securityHeaders } from '../scripts/headers.mjs';

describe('security headers', () => {
  const headers = securityHeaders() as Record<string, string>;

  it('CSP allows no inline code except the hashed theme script', () => {
    const csp = headers['content-security-policy']!;
    expect(csp).not.toMatch(/unsafe-inline|unsafe-eval/);
    expect(csp.match(/'sha256-/g)).toHaveLength(1);
  });

  it('fits in a CloudFront response headers policy (1783 characters)', () => {
    expect(headers['content-security-policy']!.length).toBeLessThanOrEqual(1783);
  });
});
