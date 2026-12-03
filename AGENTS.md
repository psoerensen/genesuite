# GeneSuite website repository

Use the primary checkout on `main`. Check branch, HEAD, staged and unstaged
changes before Git operations. Preserve unrelated work. Do not create or switch
branches or worktrees without explicit user approval. Commit and push only
when requested; pushes changing the website trigger public deployment.

This repository owns the reviewed website snapshot and its export/publishing
tools. Scientific methods and authoritative documentation remain in gsuite and
the owning computational repositories. Read README.md before updates.

Use the audited exporter; do not copy private `_site` output or hand-edit
generated HTML. Keep the existing gtools website unchanged unless the user
explicitly requests a separate change there. Never include credentials,
private submissions, licence records or restricted standalone binaries.

Run the focused Python tests and snapshot/link check before publishing.
No numerical builds or Docker/WSL setup are required. Docker/WSL work remains
stopped at the user's request.
