# GeneSuite website

Public website: **https://psoerensen.github.io/genesuite/**

GeneSuite is a product for genetic analysis, genetic evaluation and breeding.
It uses the **gsuite ecosystem**, a collaborative research and software
development infrastructure that also supports other scientific applications.

This repository publishes the GeneSuite homepage and product guides for
standalone analyses, genetic evaluation, reporting and RStudio integration.
The [gsuite ecosystem site](https://psoerensen.github.io/gtools/gsuite/)
hosts the public R package catalogue, tutorials and source downloads.

## Responsibilities

- `site/` is the reviewed, deployable static website.
- `site-inventory.json` records its hashes and upstream gtools commit.
- `tools/build/export_site.py` applies the explicit product allowlist in
  `gsuite/website/product/publication.json` to the canonical, audited public
  snapshot. Product pages, navigation, search and legacy redirects are built
  independently of the ecosystem package catalogue.
- The `gsuite` integration repository maintains the public page sources and
  authoritative scientific capability guides. Method owners maintain the
  statistical and numerical contracts. [Ecosystem architecture](https://github.com/psoerensen/gsuite/blob/main/docs/architecture.md#ecosystem-and-product-boundaries)
- GeneSuite composes supported library and integration interfaces. Its
  breeding workflows and presentation are product-specific. Reports use the
  shared Analysis Report schema and renderer.
- Companion gsim, gact and gteach sites retain their own hosting.

The website's public availability does not change software licence terms.
Restricted standalone binaries, licence records, credentials, private requests
and user data are not part of this repository. Existing package and asset
licences and notices remain applicable.

## Update the site

Use an existing reviewed gtools checkout or a candidate produced by gsuite's
canonical public builder. Export the product preview from its `site/`
directory. The preview does not require updating the gtools checkout.

```sh
python tools/build/export_site.py --source ../gtools/site --gsuite ../gsuite --output build/candidate/site
python tools/validation/check_site.py build/candidate/site
python -m http.server 8000 --bind 127.0.0.1 --directory build/candidate/site
```

Review the candidate, including the scope of any Fast-REML claims, the
development status of the R interfaces and the legacy redirects to the
ecosystem site. Replace only this repository's `site/` and
`site-inventory.json` with the validated candidate, retaining a local backup of
the previous snapshot. Check the diff, then commit and push to `main` when
authorised. The Pages workflow validates and deploys `site/`; it runs no R,
Quarto, numerical code or private service. No cross-repository writes occur.

For `--source` pointing to an isolated gsuite candidate, provenance records
the gsuite source checkout's base commit. For a reviewed gtools checkout it
records that publishing commit. The input and output inventories bind the
exact snapshot contents independently of the producing checkout's state.

GitHub Pages is the initial host. The same `site/` tree can later be served by
Nginx on an AU/GHPC VM. No VM configuration or VM auto-update service has been
installed by this repository.
