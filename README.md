# CleanNest Official Homebrew Tap

Official [Homebrew](https://brew.sh/) tap for **[CleanNest](https://github.com/n9896027/CleanNest)** — on-device macOS AI runtime control plane and evidence-led storage governance.

## Install

```bash
brew tap n9896027/tap
brew trust n9896027/tap   # Required once on Homebrew 5+
brew install --cask n9896027/tap/cleannest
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

If you use fan control, turn it off in CleanNest and confirm that every fan
has returned to automatic mode before quitting normally. If you cannot
confirm this, keep CleanNest installed. The privileged helper
`com.zone.cleannest.thermal-helper` uses a recovery journal to return control
to AppleSMC after a crash. Never force-stop the helper or delete its journal.
For complete removal, [contact CleanNest support](https://github.com/n9896027/CleanNest/issues)
for help unregistering the helper **before** removing the app.

```bash
brew upgrade --cask n9896027/tap/cleannest
brew uninstall --cask n9896027/tap/cleannest
```

## Offline release check

Before publishing, pass a saved release JSON document to the Cask's own
livecheck strategy. Every asset needs a name. Exactly one must be an uploaded
`CleanNest-X.Y.Z-BUILD.pkg`, with a decimal build number in the filename.
The tag must be `vX.Y.Z`, both release flags must be false, and the package
needs a `sha256:` prefix followed by 64 lowercase hex digits. Its
`browser_download_url` must exactly match the Cask's download template
`https://dl.cleannest.si/releases/download/vX.Y.Z/CleanNest-X.Y.Z-BUILD.pkg`.

```bash
ruby scripts/check_livecheck.rb < test/fixtures/release.json
ruby -I. -e 'Dir["test/**/*_test.rb"].sort.each { |file| require file }'
HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_ANALYTICS=1 brew ruby test/homebrew_livecheck.rb
```

The first command prints `version,build` on success (exit 0). To track repeated
empty checks, log the first rejection from stderr (exit 1) for each saved
snapshot. Invalid JSON exits 2. This checks metadata only. The last command
uses Homebrew's internal APIs and a local response fixture. Its text-mode
`Unable to get versions` error for an unfinished upload is expected.
