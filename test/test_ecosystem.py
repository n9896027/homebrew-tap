"""Portable, offline CLI tests. Only pytest's temporary triplet is mutated."""

import json
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts/check_ecosystem.py"
SHA = "a1" * 32
ZIP_SHA = "b2" * 32
TAG = ["--mode", "release-tag", "0.19.0", "--build", "83", "--sha256", SHA]
PRE = ["--mode", "pre-bump"]
REPO = "https://github.com/n9896027/CleanNest"
MIRROR = "https://dl.cleannest.si/releases/download"
ROUTES = [lang + route for lang in ("", "zh/") for route in
          ("docs/install", "docs/cli-mcp", "docs/thermal", "compare", "preview/telemetry")]
INFO = "app/Resources/Info.plist"
DAEMON = "app/Resources/CleanNestThermalHelper-LaunchDaemon.plist"
INSTALLER = "app/scripts/build-installer.sh"
PATTERN = "app/scripts/release_checks.py"
UPDATE = "app/Sources/CleanNestCore/AppUpdate.swift"
TRUST = "app/Sources/CleanNestThermalContract/ThermalHelperContract.swift"
JOURNAL = "app/Sources/CleanNestThermalContract/ThermalRecoveryJournal.swift"
CONTENT = "site/src/content.ts"
SWITCH = "site/src/docsRoutes.ts"
LATEST = "site/public/releases/latest.json"
SUMS = "site/scripts/release-checksums.txt"
INDEX = "site/public/llms.txt"
CASK = "tap/Casks/cleannest.rb"


def write(root, relative, text):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def replace(root, relative, old, new):
    text = (root / relative).read_text(encoding="utf-8")
    assert old in text and old != new
    write(root, relative, text.replace(old, new, 1))
    return text.count("\n", 0, text.index(old)) + 1


def make_triplet(root, version="0.19.0", build="83", preview=False):
    bundle = "com.zone.cleannest"
    helper = bundle + ".thermal-helper"
    for name in ("", "LoginItem", "Scanner", "Widgets", "ThermalHelper"):
        path = f"app/Resources/CleanNest{name}-Info.plist" if name else INFO
        identifier = helper if name == "ThermalHelper" else bundle + ("." + name.lower() if name else "")
        write(root, path, plistlib.dumps({
            "CFBundleIdentifier": identifier, "CFBundleShortVersionString": version, "CFBundleVersion": build,
        }).decode())
    write(root, DAEMON, plistlib.dumps({
        "Label": helper, "BundleProgram": "Contents/Helpers/CleanNestThermalHelper", "MachServices": {helper: True},
    }).decode())
    write(root, INSTALLER, '''#!/bin/bash
VERSION="$(plutil -extract CFBundleShortVersionString raw Resources/Info.plist)"
BUILD_NUMBER="$(plutil -extract CFBundleVersion raw Resources/Info.plist)"
PKG_IDENTIFIER="com.zone.cleannest.pkg"
PKG_PATH="$OUT_DIR/CleanNest-$VERSION-$BUILD_NUMBER.pkg"
''')
    write(root, PATTERN, r'''def livecheck(data):
    pkg = data["assets"][0]
    match = re.fullmatch(r"CleanNest-([0-9]+\.[0-9]+\.[0-9]+)-([0-9]+)\.pkg", pkg["name"])
''')
    write(root, UPDATE, '''public enum AppUpdateCacheLocation {
    public static let officialMirrorDownloadHost = "dl.cleannest.si"
    static var updatesURL: URL? {
        FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first?
            .appendingPathComponent("CleanNest/Updates", isDirectory: true).standardizedFileURL
    }
}
''')
    write(root, TRUST, '''    public static let clientBundleID = "com.zone.cleannest"
    public static let helperBundleID = "com.zone.cleannest.thermal-helper"
''')
    write(root, JOURNAL, '''    public static let defaultDirectoryURL = URL(
        fileURLWithPath: "/var/db/com.zone.cleannest.thermal-helper", isDirectory: true)
    private static let fileName = "pending-fans.json"
''')

    stem = f"CleanNest-{version}-{build}"
    download = f"{MIRROR}/v{version}/{stem}"
    page = f"{REPO}/releases/tag/v{version}"
    verify = f"{REPO}/blob/v{version}/docs/VERIFICATION-{version}.md"
    write(root, CONTENT, f"""export const release = {{
  version: '{version}',
  build: '{build}',
  pkgUrl: '{download}.pkg',
  zipUrl: '{download}.zip',
  releaseUrl: '{page}',
  verificationUrl: '{verify}',
  pkgSha: '{SHA}',
  zipSha: '{ZIP_SHA}',
}}
export const copy = {{ historicalCaption: '0.14.7', version: '9.9.9' }}
""")
    write(root, SWITCH, """export function telemetryEdition(locale: Locale, version = release.version) {
  const [major, minor] = version.split('.').map(Number)
  const preview = major === 0 && minor < 19
  return { preview }
}
""")
    write(root, SUMS, f"{SHA}  {stem}.pkg\n{ZIP_SHA}  {stem}.zip\n")
    write(root, LATEST, json.dumps({
        "tag_name": "v" + version, "name": f"CleanNest v{version}", "html_url": page,
        "draft": False, "prerelease": False,
        "assets": [{
            "name": stem + ".pkg", "state": "uploaded", "digest": "sha256:" + SHA,
            "browser_download_url": download + ".pkg",
            "fallback_download_urls": [f"{REPO}/releases/download/v{version}/{stem}.pkg"],
        }],
    }, indent=2))
    facts = (f"CleanNest {version} (Build {build}) · macOS 14+\n"
             f"Verify: {verify}\n- [Release]({page})\n- .pkg SHA-256: {SHA}\n- .zip SHA-256: {ZIP_SHA}\n")
    index = "# CleanNest\n\n> " + facts
    for route in ROUTES:
        url = "https://cleannest.si/" + route
        title, note = route, ""
        if route.endswith("preview/telemetry"):
            if route.startswith("zh/"):
                title = "v0.19 遥测架构预览" if preview else "Pro 遥测交互演示"
                note = f"即将发布，当前下载仍为 v{version}。" if preview else f"当前下载为 v{version}。"
            else:
                title = "v0.19 telemetry architecture preview" if preview else "Interactive Pro telemetry"
                note = (f"Coming soon. The current download is still v{version}." if preview
                        else f"The current download is v{version}.")
        index += f"- [{title}]({url}.md)" + (" · " + note if note else "") + "\n"
        text = f"Canonical: {url}/\nRaw Markdown: {url}.md\nApplies To: {facts}\n# {title}\n\n{note}\n"
        if route.endswith("docs/install"):
            text += f"[{stem}.pkg]({download}.pkg)\n[{stem}.zip]({download}.zip)\n"
        write(root, f"site/public/{route}.md", text)
    write(root, INDEX, index)

    cask = (ROOT / "Casks/cleannest.rb").read_text()
    cask = re.sub(r'^  version ".*"$', f'  version "{version},{build}"', cask, flags=re.M)
    cask = re.sub(r'^  sha256 ".*"$', f'  sha256 "{SHA}"', cask, flags=re.M)
    write(root, CASK, cask)
    return root


@pytest.fixture
def repos(tmp_path):
    return make_triplet(tmp_path)


def run(root, args=TAG, code=0):
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(CLI), "--app-root", str(root / "app"),
         "--site-root", str(root / "site"), "--tap-root", str(root / "tap"), *args],
        capture_output=True, text=True, cwd=root, timeout=10,
    )
    assert result.returncode == code, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    if code == 1:
        assert "file:line | contract | expected | actual" in result.stdout
    if code == 0:
        assert "PASS " in result.stdout
    return result.stdout + result.stderr


def rejected(root, relative, line=None, args=TAG):
    output = run(root, args, 1)
    prefix, filename = relative.split("/", 1)
    label = {"app": "CleanNest", "site": "cleannest-site", "tap": "homebrew-tap"}[prefix]
    number = str(line) if line else "[1-9][0-9]*"
    assert re.search(rf"^{label}/{re.escape(filename)}:{number} \|", output, re.M), output
    return output


def test_release_tag_0190_passes(repos):
    output = run(repos)
    assert "CleanNest 0.19.0 (Build 83)" in output
    assert "telemetry=released" in output
    assert f"{MIRROR}/v0.19.0/CleanNest-0.19.0-83.pkg  sha256:{SHA}" in output


@pytest.mark.parametrize("version,preview", [("0.18.1", True), ("0.19.0", False), ("0.19.1", False),
                                             ("0.20.0", False), ("1.0.0", False)])
def test_pre_bump_follows_the_download_not_historical_copy(tmp_path, version, preview):
    root = make_triplet(tmp_path, version, "82", preview)
    assert ("telemetry=preview" if preview else "telemetry=released") in run(root, PRE)


def test_current_public_release_cannot_pass_as_0190(tmp_path):
    root = make_triplet(tmp_path, "0.18.1", "82", True)
    output = rejected(root, CONTENT, 2)
    assert "Resources/Info.plist:" in output and "Casks/cleannest.rb:2" in output
    assert "cleannest-site/public/zh/docs/thermal.md:3" in output


def test_checks_both_prerendered_and_public_sets(repos):
    shutil.copytree(repos / "site/public", repos / "site/dist")
    assert "public, dist" in run(repos)
    relative = "site/dist/zh/compare.md"
    replace(repos, relative, "Build 83", "Build 82")
    rejected(repos, relative, 3)


def test_pre_bump_with_only_prerendered_docs(tmp_path):
    root = make_triplet(tmp_path, "0.18.1", "82", preview=True)
    # The site keeps the source manifest in public/ but generates the guides in dist/.
    for path in ["llms.txt"] + [route + ".md" for route in ROUTES]:
        target = root / "site/dist" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        (root / "site/public" / path).rename(target)
    output = run(root, PRE)
    assert "dist  llms.txt + 10 Markdown  telemetry=preview" in output


def test_stale_rendered_manifest_cannot_hide_behind_current_source(repos):
    rendered = "site/dist/releases/latest.json"
    write(repos, rendered, (repos / LATEST).read_text())
    line = replace(repos, rendered, SHA, ZIP_SHA)
    rejected(repos, rendered, line, PRE)


@pytest.mark.parametrize("relative,old,new", [
    (INFO, "0.19.0", "0.18.1"),
    (INFO, ">83<", ">82<"),
    (INFO, ">83<", ">83.0<"),
    (INFO, "com.zone.cleannest", "com.zone.another"),
    ("app/Resources/CleanNestLoginItem-Info.plist", ".loginitem", ".login"),
    ("app/Resources/CleanNestWidgets-Info.plist", ">83<", ">82<"),
    ("app/Resources/CleanNestScanner-Info.plist", "0.19.0", "0.18.1"),
    ("app/Resources/CleanNestThermalHelper-Info.plist", ".thermal-helper", ".helper"),
    (DAEMON, "Contents/Helpers", "Contents/Resources"),
    (DAEMON, "thermal-helper", "helper"),
    (INSTALLER, "$BUILD_NUMBER.pkg", "$BUILD_NUMBER.PKG"),
    (INSTALLER, "$VERSION-$BUILD_NUMBER", "$BUILD_NUMBER-$VERSION"),
    (INSTALLER, "com.zone.cleannest.pkg", "com.zone.other.pkg"),
    (INSTALLER, "CFBundleVersion", "CFBundleShortVersionString"),
    (INSTALLER, "CFBundleShortVersionString", "CFBundleVersion"),
    (PATTERN, "re.fullmatch", "re.search"),
    (PATTERN, r"\.pkg", r"\.zip"),
    (PATTERN, r"([0-9]+)\.pkg", r"(.*)\.pkg"),
    (PATTERN, 'pkg["name"]', 'pkg["tag"]'),
    (UPDATE, "CleanNest/Updates", "CleanNest/Temp"),
    (UPDATE, ".cachesDirectory", ".documentDirectory"),
    (UPDATE, ".userDomainMask", ".localDomainMask"),
    (UPDATE, "dl.cleannest.si", "example.org"),
    (TRUST, "thermal-helper", "renamed"),
    (TRUST, 'com.zone.cleannest"', 'com.zone.other"'),
    (JOURNAL, "/var/db/", "/tmp/"),
    (JOURNAL, "pending-fans.json", "lost.json"),
    (CONTENT, "0.19.0", "0.18.1"),
    (CONTENT, "'83'", "'82'"),
    (CONTENT, SHA, ZIP_SHA),
    (CONTENT, SHA, SHA.upper()),
    (CONTENT, SHA, SHA[:-1]),
    (CONTENT, SHA, "sha256:" + SHA),
    (CONTENT, ZIP_SHA, SHA),
    (CONTENT, ZIP_SHA, ZIP_SHA + "f"),
    (CONTENT, "dl.cleannest.si", "dl.cleannest.si.example.org"),
    (CONTENT, "83.pkg", "82.pkg"),
    (CONTENT, "83.zip", "83.pkg"),
    (CONTENT, "/tag/v0.19.0", "/tag/v0.18.1"),
    (CONTENT, "VERIFICATION-0.19.0", "VERIFICATION-0.18.1"),
    (SWITCH, "minor < 19", "minor <= 19"),
    (SWITCH, "version.split", "'0.18.1'.split"),
    (SWITCH, "version = release.version", "version = '0.18.1'"),
    (SUMS, SHA, ZIP_SHA),
    (SUMS, ZIP_SHA, SHA),
    (LATEST, '"v0.19.0"', '"v0.18.1"'),
    (LATEST, '"uploaded"', '"starter"'),
    (LATEST, '"draft": false', '"draft": 0'),
    (LATEST, '"prerelease": false', '"prerelease": true'),
    (LATEST, "83.pkg", "82.pkg"),
    (LATEST, "sha256:", "SHA256:"),
    (LATEST, SHA, ZIP_SHA),
    (LATEST, "https://dl.cleannest.si", "http://dl.cleannest.si"),
    (LATEST, "dl.cleannest.si", "dl.cleannest.si@evil.test"),
    (LATEST, "83.pkg\",", "83.zip\","),
    (CASK, "0.19.0,83", "0.19.0,82"),
    (CASK, "0.19.0,83", "0.18.1,83"),
    (CASK, SHA, ZIP_SHA),
    (CASK, "dl.cleannest.si", "cleannest.si"),
    (CASK, "version.csv.second", "version.csv.first"),
    (CASK, 'pkg "CleanNest-', 'pkg "Other-'),
    (CASK, "/latest.json", "/latest2.json"),
    (CASK, "browser_download_url", "url"),
    (CASK, "!= expected_url", "== expected_url"),
    (CASK, "match[1]}/#{asset", "match[2]}/#{asset"),
    (CASK, "com.zone.cleannest.pkg", "com.zone.cleannest.app"),
    (CASK, "com.zone.cleannest.loginitem", "com.zone.cleannest.thermal-helper"),
    (CASK, 'Caches/CleanNest",', 'Caches/CleanNest"'),
    (CONTENT, "build: '83',", "build: '83'"),
    (CASK, "~/Library/Caches/CleanNest", "/var/db/com.zone.cleannest.thermal-helper"),
    (CASK, "~/Library/Caches/com.zone.cleannest", "~/Library/Caches/*"),
    (CASK, "~/Library/Preferences/", "~/Library/Caches/"),
    (CASK, "~/Library/Application Support/CleanNest", "~/Library/Application Support/Other"),
    (CASK, ".savedState", ".old"),
])
def test_drift_pinpoints_changed_line(repos, relative, old, new):
    line = replace(repos, relative, old, new)
    rejected(repos, relative, line)


@pytest.mark.parametrize("route", ROUTES)
def test_each_document_rejects_a_stale_build(repos, route):
    relative = f"site/public/{route}.md"
    replace(repos, relative, "Build 83", "Build 82")
    rejected(repos, relative, 3)


@pytest.mark.parametrize("relative,old,new", [
    (INDEX, "0.19.0", "0.18.1"),
    (INDEX, SHA, ZIP_SHA),
    (INDEX, "/zh/docs/thermal.md", "/zh/docs/old.md"),
    (INDEX, "Interactive Pro telemetry", "v0.19 telemetry architecture preview"),
    ("site/public/zh/preview/telemetry.md", "当前下载为", "即将发布，当前下载仍为"),
    ("site/public/preview/telemetry.md", "The current download is", "Coming soon. The current download is still"),
    ("site/public/docs/install.md", MIRROR, "https://example.org"),
    ("site/public/zh/docs/install.md", ".zip SHA-256:", ".pkg SHA-256:"),
    ("site/public/compare.md", SHA, ZIP_SHA),
    ("site/public/zh/compare.md", "Canonical:", "Obsolete:"),
    ("site/public/docs/cli-mcp.md", "Raw Markdown:", "Raw:"),
    (CASK, '    "~/Library/Caches/CleanNest",\n', ""),
    (CASK, "com.zone.cleannest.thermal-helper", "com.zone.cleannest.helper"),
    (CASK, "recovery journal", "state"),
    (CASK, "AppleSMC", "controller"),
    (CASK, "Do not force-stop", "Force-stop"),
    (CASK, "unregister", "kill"),
    (CASK, "pkgutil:", 'launchctl: "com.zone.cleannest.thermal-helper",\n            pkgutil:'),
    (CASK, "uninstall quit:", "uninstall delete:"),
    (CASK, "pkgutil:", 'trash: "/var/db",\n            pkgutil:'),
    (CASK, "  EOS", "  BROKEN"),
    (CASK, "\nend\n", "\n"),
    (CONTENT, "  build: '83',", "  build: '83',\n  build: '82',"),
    (LATEST, '"assets": [', '"assets": [{"name":"extra.PKG"},'),
    (LATEST, '"tag_name":', '"tag_name":"wrong", "tag_name":'),
    (LATEST, '"fallback_download_urls": [', '"fallback_download_urls": ["https://example.org",'),
    (INFO, "<dict>", "<dict><key>CFBundleVersion</key><string>82</string>"),
])
def test_missing_ambiguous_or_unsafe_contracts(repos, relative, old, new):
    replace(repos, relative, old, new)
    rejected(repos, relative)


@pytest.mark.parametrize("relative,old,new", [
    (CONTENT, SHA, "g" * 64), (CONTENT, "/download/", "/path/"),
    (LATEST, "dl.cleannest.si", "other.invalid"), (CASK, SHA, ZIP_SHA),
    (CASK, "Caches/CleanNest", "Caches/Other"), (INFO, "com.zone.", "org.example."),
    (PATTERN, "CleanNest-", "renamed-"), (INSTALLER, ".pkg\"", ".mpkg\""),
    (INDEX, "Build 83", "Build 84"), (JOURNAL, "/var/db", "/var/tmp"),
])
def test_pre_bump_does_not_disable_contract_checks(repos, relative, old, new):
    replace(repos, relative, old, new)
    rejected(repos, relative, args=PRE)


@pytest.mark.parametrize("relative,invalid", [
    (INFO, b"<plist><dict>"), (INFO, b"not XML"), (INFO, b"\xff"),
    (INFO, b"<plist><dict><key>a</key><date>x</date></dict></plist>"),
    (INFO, b"<plist><key>a</key></plist>"),
    (PATTERN, b"def livecheck("), (CASK, b"cask ???"), (CONTENT, b"export const release = {"),
    (CONTENT, b"\x00"), (LATEST, b"{"), (LATEST, b"[]"), (LATEST, b"null"),
    (LATEST, b'{"assets":[42]}'), (LATEST, b'{"assets":null}'),
])
def test_corrupt_sources_fail_without_tracebacks(repos, relative, invalid):
    (repos / relative).write_bytes(invalid)
    rejected(repos, relative)


@pytest.mark.parametrize("relative", [INFO, INSTALLER, JOURNAL, CASK, CONTENT, LATEST, INDEX,
                                      "site/public/docs/install.md", "site/public/zh/docs/thermal.md"])
def test_missing_file_is_a_hard_error(repos, relative):
    (repos / relative).unlink()
    rejected(repos, relative, 1)


@pytest.mark.parametrize("args", [
    ["--mode", "release-tag"], TAG[:-2], TAG[:3] + TAG[5:], PRE + ["0.19.0"],
    TAG[:2] + ["v0.19.0"] + TAG[3:], TAG[:4] + ["83.0"] + TAG[5:], TAG[:-1] + [SHA.upper()],
])
def test_usage_errors_are_distinct(repos, args):
    assert "error:" in run(repos, args, 2)


def test_wrong_but_well_formed_cli_digest_reports_every_repository_with_a_digest(repos):
    output = rejected(repos, CONTENT, args=TAG[:-1] + ["f" * 64])
    for path in ("latest.json", "llms.txt", "release-checksums.txt", "Casks/cleannest.rb", "compare.md"):
        assert path + ":" in output


@pytest.mark.parametrize("text", [
    "Previous 0.18.1", "Package CleanNest-0.19.0-82.pkg", "Build 82", "Other .pkg SHA-256: " + ZIP_SHA,
])
def test_valid_header_cannot_hide_stale_examples(repos, text):
    relative = "site/public/zh/docs/cli-mcp.md"
    original = (repos / relative).read_text()
    write(repos, relative, original + text)
    rejected(repos, relative, len(original.splitlines()) + 1)


def test_realpath_escape_is_rejected(repos, tmp_path):
    path = repos / CASK
    outside = tmp_path / "outside.rb"
    path.rename(outside)
    path.symlink_to(outside)
    assert "outside root" in rejected(repos, CASK, 1)
