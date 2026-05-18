---
name: git-frontend-release-notes
description: Generate summarized frontend release notes from a Git repository URL or local repo. Use when Codex needs to identify the latest frontend version, inspect tags or package manifests such as package.json, collect commit messages included in the current release range, summarize those commit messages into user-facing version release notes, and keep the raw commit list as supporting evidence for a web/frontend project.
---

# Git Frontend Release Notes

## Overview

Use this skill to turn a frontend Git repository into a concise release note for the latest version. Prefer the bundled script for deterministic Git inspection and first-pass summarization, then refine the generated version notes for the user's audience.

## Workflow

1. Collect the repository source from the user: Git URL, branch, local path, or current working directory.
2. Run `scripts/generate_release_notes.py` whenever Git access is available.
3. Review the script output for version detection, commit range, commit message list, and generated version summary.
4. Rewrite the final release note from the commit messages rather than publishing the raw list alone.
5. Mention any uncertainty, especially when no semantic version tag or package manifest version can be found.

## Script Usage

Run from any directory:

```bash
python3 /path/to/skill/scripts/generate_release_notes.py <git-url-or-local-path>
```

Useful options:

```bash
python3 scripts/generate_release_notes.py <repo> --branch main
python3 scripts/generate_release_notes.py <repo> --version v1.2.3
python3 scripts/generate_release_notes.py <repo> --from v1.2.2 --to v1.2.3
python3 scripts/generate_release_notes.py <repo> --frontend-path apps/web
python3 scripts/generate_release_notes.py <repo> --language zh
python3 scripts/generate_release_notes.py <repo> --summary-only
python3 scripts/generate_release_notes.py <repo> --format json
```

The script clones remote repositories into a temporary directory, fetches tags, detects the latest version, lists commits in the release range, summarizes the commit messages, and emits a Markdown release note draft.

## Version Detection

Prefer the newest semantic version Git tag, including forms such as `v1.2.3`, `frontend-v1.2.3`, and `web@1.2.3`.

When tags are missing, inspect frontend manifests in this order:

1. `package.json` at `--frontend-path` when provided
2. root `package.json`
3. common frontend package paths such as `apps/web/package.json`, `packages/web/package.json`, `frontend/package.json`, and `web/package.json`

If neither tags nor manifest versions are available, treat `HEAD` as the current release and use recent commits as a draft-only range.

## Release Note Shape

Return a concise release note with:

- Version and date
- Source repository and commit range
- Version summary synthesized from the commit messages
- Highlights grouped by likely intent: Features, Fixes, Refactors, Docs, Chores, Tests, Build/CI, Breaking Changes
- Raw commit message list with short SHAs as supporting evidence
- Notes about detection confidence or missing data

Use commit prefixes and conventional commit types when present. Summarize repeated low-level commits into user-facing changes, but do not invent product changes that are not supported by commit messages.
