# Branch Sync and Auto-Draft Workflow Rule (`SENTRYRADAR`)

Apply this workflow strictly whenever working in this repository (`develop` feature/UI work vs automated Python `main` PRs):

1. **Automated Content Drafts (`main`-based PRs)**:
   - GitHub Actions content pipelines (`auto-macro/*`, `auto-ai-news/*`) branch directly off `main` and open Pull Requests targeting `main`.
   - Do not divert automated draft PRs to `develop`; merged draft branches are cleaned up automatically.

2. **UI, Layout, Script & Feature Development (`develop` branch)**:
   - Always implement UI, styling, canvas animations, templates, and pipeline script modifications on the `develop` branch, then merge into `main` via Pull Request.

3. **Mandatory Sync Before Work & Before `develop -> main` PR**:
   - Before starting new edits on `develop` AND before opening or merging a `develop -> main` PR, always sync `main` updates into `develop` first:
     ```bash
     git fetch origin
     git merge origin/main
     ```
   - Never leave `develop` behind `main` when editing shared files like `index.html`, `sitemap.xml`, or `data/*_index.json`.

4. **Resolving `AUTO-DATA` Index Conflicts Cleanly**:
   - If `index.html` encounters a merge conflict inside `/* AUTO-DATA-START */ ... /* AUTO-DATA-END */`, keep `main`'s latest `data/*_index.json` / `data/reported_*.json` and run `python scripts/build_index.py` to deterministically regenerate `index.html` and `sitemap.xml`.
