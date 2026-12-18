# GeneSuite website repository

Use the primary checkout on `main`. Check branch, HEAD, staged and unstaged
changes before Git operations. Preserve unrelated work. Do not create or switch
branches or worktrees without explicit user approval. Commit and push only
when requested; pushes changing the website trigger public deployment.

GeneSuite is a product for genetic analysis, genetic evaluation and breeding,
built with the gsuite ecosystem. This repository owns the reviewed GeneSuite
website snapshot and its export and publishing tools. Product guides describe
GeneSuite workflows. Scientific definitions and capability evidence remain in
`gsuite` and the owning libraries.

Use supported ecosystem interfaces and the shared Analysis Report engine for
product features. Breeding terminology, configuration and presentation belong
in product content. Qualify integrated operation separately from scientific
validation and numerical qualification. Read [README.md](README.md) before
updates. Website builds and runtime use the public sources.

## Ecosystem development preflight

Before substantial development, even within this checkout, follow the
[Gfactory task preflight](../gfactory/docs/task-preflight.md) and
[agent overview](../gfactory/docs/agent-overview.md). Use the Codex hook's context
when available or run `node ../gfactory/tools/reuse-preflight.cjs "task description"`
from this root. Before editing, record the prior research and maintained
implementation checked, the reuse decision, compatible downstream callers,
and a bounded check through the normal entry point. Read the applicable
`AGENTS.md` before editing each affected repository. Keep simple local tasks
local. Discovery does not expand edit authorization.

## Product website scope

Use the explicit product allowlist. Keep general R package documentation,
tutorials and downloads on the ecosystem site, with stable references or
redirects from the product website. Describe the availability of GeneSuite R
and RStudio interfaces explicitly.

## Fast-REML publication boundary

Use **GeneSuite Fast-REML (F-REML)** for the new implementation in public
material. Describe models, the statistical target, stochastic approximation,
convergence evidence, performance, qualification and release limits. Keep
unpublished derivations and implementation details in private documentation
and evidence until approved. Retain the existing internal names and contracts.

Use the audited exporter; do not copy private `_site` output or hand-edit
generated HTML. Keep the existing gtools website unchanged unless the user
explicitly requests a separate change there. Never include credentials,
private submissions, licence records or restricted standalone binaries.

Run the focused Python tests and snapshot/link check before publishing.
No numerical builds or Docker/WSL setup are required. Docker/WSL work remains
stopped at the user's request.
