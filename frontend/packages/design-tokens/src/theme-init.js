// Inlined in each page head and allowed by its CSP hash: any edit changes the hash,
// which the web stack and tests recompute from this file.
(function () {
  try {
    var m = document.cookie.match(/(?:^|; )theme=(light|dark)(?:;|$)/);
    var t = m ? m[1] : matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    document.documentElement.classList.toggle('dark', t === 'dark');
  } catch {}
})();
