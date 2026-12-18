/** Runtime settings, read from /config.json so one build serves local and AWS. */
export type AuthConfig =
  | { mode: 'local' }
  | {
      mode: 'cognito';
      /** The user pool issuer, https://cognito-idp.<region>.amazonaws.com/<poolId>. */
      authority: string;
      clientId: string;
      /** The Managed Login domain, auth.tiagosr.pt. */
      signInDomain: string;
    };

export interface AppConfig {
  apiUrl: string;
  auth: AuthConfig;
}

export function parseConfig(value: unknown): AppConfig {
  const config = value as Partial<AppConfig> | null;
  const auth = config?.auth;
  if (typeof config?.apiUrl !== 'string' || !auth) throw new Error('config.json is not valid');
  if (auth.mode === 'cognito') {
    for (const key of ['authority', 'clientId', 'signInDomain'] as const) {
      if (typeof auth[key] !== 'string' || !auth[key]) throw new Error(`config.json: ${key}`);
    }
  } else if (auth.mode !== 'local') {
    throw new Error('config.json: auth.mode must be local or cognito');
  }
  return { apiUrl: config.apiUrl, auth };
}

export async function loadConfig(): Promise<AppConfig> {
  const response = await fetch('/config.json', { cache: 'no-store' });
  if (!response.ok) throw new Error('Could not load config.json');
  return parseConfig(await response.json());
}
