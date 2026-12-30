# GitHub Pages: Projection, Deployment, and Search Verification

This reference documents the project's static public website as a pure
projection of the existing authorities. It is not a second domain,
documentation, version, or command authority.

## Architecture

```text
Repository / Package / SSOT
        ↓
tools/site_build.py (deterministic build + verification)
        ↓
_site/ (static HTML output, gitignored)
        ↓
GitHub Pages (https://tomtastisch.github.io/agent-governance/)
```

- Source: `site/` (HTML templates with `{{TOKEN}}` placeholders, `robots.txt`,
  CSS, and the Google verification file described below).
  `site/assets/favicon.png` is a downscaled derivative of the authoritative
  `assets/branding/agent-governance-icon.png` (no second branding authority);
  the full icon is used only for the social preview (`og:image`).
- Build: `tools/site_build.py build` derives the version, package name, bin
  name, description, installation and init command tokens, repository URL,
  base path, and public URL from `VERSION` and `package.json`, substitutes the
  tokens, projects the branding and diagram assets (`assets/icon.png`,
  `assets/terminal.png`, `assets/overview.png`) from their repository paths,
  and generates `sitemap.xml` deterministically from the `site/` tree (one
  entry per `index.html` page; `404.html` is not indexable). Unknown or
  malformed placeholders, missing assets, non-GitHub repository URLs, and
  JSON/HTML-unsafe authority values fail closed.
- Verification: `tests/test_site.py` checks the base path, canonicals, meta
  descriptions, sitemap, `robots.txt`, structured data, internal links,
  branding assets, and the package boundary; `tests/test_npm_metrics.py` covers
  the metrics projection below. The build mutates no npm runtime artifacts.
- Deployment: `.github/workflows/pages.yml` builds, verifies, and deploys
  exclusively from `main` (job guards `github.ref == 'refs/heads/main'`) via
  the official GitHub Actions (`configure-pages`, `upload-pages-artifact`,
  `deploy-pages`) with least-privilege permissions (build job `contents: read`
  + `pages: read`; deploy job only `pages: write` + `id-token: write`). It
  triggers on pushes to `main`, on manual dispatch, and on the daily schedule
  described below. A failed build produces no deployment. A deployment
  protection rule (default branch only) for the `github-pages` environment is
  additionally recommended (repository settings, no code change).

## Daily npm Metrics Projection

The workflow also runs on a daily schedule at 07:37 UTC (`37 7 * * *`) so the
download metric shown for the package stays current without a code change.
Only the first attempt of a scheduled run queries npm: it reads the registry's
`latest` version and that version's download count for the last seven days
(`tools/site_build.py npm-metrics`). Pushes, manual dispatches, and re-runs
never query npm; they read back the already-published snapshot at
`https://tomtastisch.github.io/agent-governance/metrics/npm-latest-7d.json`
and reuse it only if it validates and is at most 24 hours old. The build then
projects the metric to `_site/metrics/npm-latest-7d.json`. If no valid count is
available, the projection carries an explicit unavailable marker instead of a
zero or a package-wide total, so a missing counter is never presented as a real
number.

## Search-Engine Crawlers

`robots.txt` explicitly allows search crawlers (`Allow: /`), blocks nothing
with a `Disallow` rule, and references the sitemap. AI-training crawlers (for
example `Google-Extended` for Gemini/Vertex AI) are treated as a separate
domain concern and are deliberately **not** governed by a blanket rule here;
whether they are allowed is a separate decision.

Note on project sites: under RFC 9309, crawlers read `robots.txt` only at the
origin root (`/robots.txt`). On a GitHub Pages project site the file lives at
`/agent-governance/robots.txt` and is not evaluated by crawlers. Effective
discovery therefore runs through direct sitemap submission in Search
Console/Webmaster Tools; an origin-root `robots.txt` would only be possible
with a custom domain.

## Google Search Console

Property creation and verification are **manual, account-bound actions** and are
never performed during build or deployment. The HTML verification file
`site/googled39efaf5808490a0.html` is already committed and is projected to the
site root by every build; whether the Search Console property is verified and
the sitemap submitted is account-side state that the repository cannot prove.

1. At https://search.google.com/search-console/, add the property
   `https://tomtastisch.github.io/agent-governance/` (URL prefix).
2. Choose one of the verification routes:
   - HTML file: the file provided by Google is already present as
     `site/googled39efaf5808490a0.html`; if Google issues a different file,
     place it in `site/` and commit it so the build projects it to `_site/`.
   - Meta tag: add the provided
     `<meta name="google-site-verification" ...>` to the relevant
     `site/**/index.html` templates.
   - DNS TXT: only outside the repository (not applicable for
     `tomtastisch.github.io`, because the DNS zone belongs to GitHub; relevant
     for a custom-domain setup).
3. After successful verification, submit the sitemap
   `https://tomtastisch.github.io/agent-governance/sitemap.xml`.

No verification values, account data, or secrets are committed to this
repository beyond the public verification file above. Any public verification
value that becomes necessary (HTML file or meta-tag content) is added
exclusively as public, Google-provided evidence.

## Bing Webmaster Tools

No Bing verification artifact (`BingSiteAuth.xml`, `msvalidate.01` meta tag, or
IndexNow key file) is currently present in `site/`; adding one is a manual,
account-bound step like the Google verification.

1. At https://www.bing.com/webmasters/, add the site
   `tomtastisch.github.io/agent-governance/`.
2. Verify via the meta tag `<meta name="msvalidate.01" content="...">` in the
   site templates or via the XML file `BingSiteAuth.xml` under `site/`.
3. Optional IndexNow: place a key file `<hex>.txt` under `site/` (optional,
   provider-independent submission; not a required part of the initial setup).

As with Google, verification is performed manually; no secrets go into the
repository.
