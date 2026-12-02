# CleanNest Official Homebrew Tap

Official [Homebrew](https://brew.sh/) tap for **[CleanNest](https://github.com/n9896027/CleanNest)** — on-device macOS AI runtime control plane and evidence-led storage governance.

## Install

```bash
brew install --cask n9896027/tap/cleannest
```

Or in two steps:

```bash
brew tap n9896027/tap
brew install --cask cleannest
```

## What Gets Installed

- `/Applications/CleanNest.app` — Universal 2 (`arm64 + x86_64`), Developer ID signed, Apple notarized & stapled.
- `cleannest` on your `PATH` (linked to `CleanNest.app/Contents/Helpers/cleannest`) — 100% read-only terminal diagnostics:
  ```bash
  cleannest status --json
  cleannest ports --worktrees-only
  cleannest containers --json
  cleannest orphans --json
  cleannest doctor
  ```

## Upgrade & Uninstall

```bash
brew upgrade --cask n9896027/tap/cleannest
brew uninstall --cask n9896027/tap/cleannest
```
