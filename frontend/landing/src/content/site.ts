/**
 * Everything the landing page says. Edit here; the page has no hard-coded copy.
 * TODO(Tiago): replace the placeholders marked below.
 */
export interface Link {
  label: string;
  href: string;
  icon: 'linkedin' | 'github' | 'mail';
}

export interface Project {
  title: string;
  description: string;
  href?: string;
  tags: string[];
}

export const site = {
  name: 'Tiago Rodrigues',
  // Placeholder headline.
  headline: 'Engineer building things in the cloud.',
  welcome: 'Welcome to my corner of the web.',
  // Placeholder about text.
  about: [
    'I design and build software and cloud infrastructure, with a soft spot for things that are simple, fast and cheap to run.',
    'This site is one of them: a serverless portal on AWS, built in the open.',
  ],
  links: [
    // Placeholder: the real LinkedIn profile URL goes here.
    { label: 'LinkedIn', href: 'https://www.linkedin.com/', icon: 'linkedin' },
    { label: 'GitHub', href: 'https://github.com/TiagoSRodrigues', icon: 'github' },
  ] as Link[],
  projects: [
    {
      title: 'tiagosr.pt',
      description:
        'This portal: an Astro landing page and a React dashboard on AWS (CloudFront, Lambda, DynamoDB, Cognito), defined in CDK and costing under 3 EUR a month.',
      href: 'https://github.com/TiagoSRodrigues/tiagosr-pt',
      tags: ['AWS', 'CDK', 'Astro', 'FastAPI'],
    },
  ] satisfies Project[],
  // The dashboard (app.tiagosr.pt) arrives in Phase 2; the Sign in button shows then.
  signIn: { show: false, href: 'https://app.tiagosr.pt' },
  locale: 'en',
  description: 'Tiago Rodrigues: engineer. Portfolio, projects and how to get in touch.',
};
