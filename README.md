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

## Offline three-repository release gate

Run `scripts/check_ecosystem.py` with Python 3.9 or newer. It uses only the
standard library and reads local files. Point it at the app and site checkouts
and run it from this tap. Use `--tap-root PATH` to inspect another tap snapshot.

```bash
export CLEANNEST_ROOT=/path/to/CleanNest
export CLEANNEST_SITE_ROOT=/path/to/cleannest-site
python3 -I -B scripts/check_ecosystem.py --mode pre-bump
```

Use `--app-root PATH` and `--site-root PATH` to override the exported locations.

**Pre-bump** uses the site's official `release` object as the current reference.
All published values must agree, even while development still carries the
previous release. The telemetry preview follows that download version. It
switches to released copy at 0.19.0.

**Release-tag** requires independent inputs from the intended release. Supply
the version without a leading `v`, the positive decimal build and the final
installer's 64-character lowercase SHA-256. For example, with these values
already set in your shell, run

```bash
python3 -I -B scripts/check_ecosystem.py --mode release-tag "$VERSION" \
  --build "$BUILD" --sha256 "$PKG_SHA256"
```

Both modes check the app and helper plists, installer and package matcher,
cache and thermal recovery paths, the site's package and ZIP metadata,
checksums, local GitHub-format `public/releases/latest.json`, Cask download
and livecheck templates, and the uninstall and zap declarations. The app's
plists carry version and build. The installer digest is compared across the
site, manifest, docs, checksum list, tap and any supplied release pin.

The site must already have rendered `llms.txt` and all ten English and Chinese
Markdown files. The site's prerenderer writes them to `dist/`. A copy in
`public/` is also supported. Each detected set must be complete and current.
The gate does not build the site, execute repository code, fetch GitHub
metadata, or verify package bytes, signing or notarization. It expects the
current source declaration formats, including the flat literal `release`
object. Update the checks and fixtures together if these formats change.

Exit 0 means the local contracts agree. Exit 1 prints a `file:line` difference
table. Missing declarations point to their containing block or line 1.
Invalid arguments exit 2.

For regression tests, use an environment with pytest already installed.
The first command uses disposable checkouts. The second also checks the real
worktrees specified above and fails if the required inputs are absent.

```bash
python3 -B -m pytest -p no:cacheprovider -q test/test_ecosystem.py
python3 -B -m pytest -p no:cacheprovider -q test/test_ecosystem.py test/real_ecosystem.py
```
