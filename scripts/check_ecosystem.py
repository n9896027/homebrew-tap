#!/usr/bin/env python3
"""Offline CleanNest release contract. Parse local sources as data, never execute them."""

import argparse
import ast
from dataclasses import dataclass
import json
import os
from pathlib import Path
import plistlib
import re
from xml.parsers.expat import ExpatError


BUNDLE = "com.zone.cleannest"
HELPER = BUNDLE + ".thermal-helper"
CACHE = "CleanNest/Updates"
MIRROR = "https://dl.cleannest.si/releases"
REPO = "https://github.com/n9896027/CleanNest"
ORIGIN = "https://cleannest.si"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"
BUILD = r"[1-9][0-9]*"
SHA = r"[0-9a-f]{64}"
GUIDES = ("docs/install", "docs/cli-mcp", "docs/thermal", "compare", "preview/telemetry")


@dataclass(frozen=True)
class Release:
    version: str
    build: str
    sha: str

    @property
    def stem(self):
        return f"CleanNest-{self.version}-{self.build}"

    @property
    def download(self):
        return f"{MIRROR}/download/v{self.version}/{self.stem}"

    @property
    def verification(self):
        return f"{REPO}/blob/v{self.version}/docs/VERIFICATION-{self.version}.md"

    @property
    def preview(self):
        return tuple(map(int, self.version.split("."))) < (0, 19, 0)


class Source:
    """Keep diagnostics attached to the original file, including nested declarations."""

    def __init__(self, path, text, errors):
        self.path = path
        self.text = text
        self.errors = errors

    def line(self, position):
        return self.text.count("\n", 0, position) + 1

    def locate(self, needle, start=0):
        position = self.text.find(needle, start)
        return self.line(position if position >= 0 else start)

    def error(self, line, field, expected, found):
        self.errors.append((f"{self.path}:{line or 1}", field, expected, found))

    def check(self, line, field, expected, found):
        if type(found) is not type(expected) or found != expected:
            self.error(line, field, expected, found)

    def one(self, pattern, field, hint=None):
        matches = list(re.finditer(pattern, self.text, re.M))
        if len(matches) != 1:
            line = self.line(matches[1].start()) if matches else self.locate(hint or field)
            self.error(line, field, "one declaration", len(matches))
        return matches[0] if matches else None

    def declaration(self, pattern, field, expected):
        match = self.one(pattern, field)
        if match:
            self.check(self.line(match.start(1)), field, expected, match[1])

    def require(self, literal, hint=None):
        if literal not in self.text:
            self.error(self.locate(hint or literal), "required text", literal, "missing")


class Tree:
    def __init__(self, root, name, errors):
        self.root = root.resolve()
        self.name = name
        self.errors = errors

    def read(self, relative):
        path = self.root / relative
        label = f"{self.name}/{relative}"
        try:
            if self.root not in path.resolve().parents or not path.is_file():
                raise ValueError("missing or outside root")
            return Source(label, path.read_text(encoding="utf-8"), self.errors)
        except (OSError, ValueError, RuntimeError) as exc:
            self.errors.append((f"{label}:1", "input", "readable UTF-8 file", str(exc)))
            return Source(label, "", self.errors)


class DuplicateKey(ValueError):
    pass


class UniqueDict(dict):
    """Reject duplicate keys rather than quietly accepting the last release value."""

    def __setitem__(self, key, value):
        if key in self:
            raise DuplicateKey(key)
        super().__setitem__(key, value)


def unique_object(pairs):
    result = UniqueDict()
    for key, value in pairs:
        result[key] = value
    return result


def plist(source, fields):
    try:
        data = plistlib.loads(source.text.encode(), dict_type=UniqueDict)
    except DuplicateKey as exc:
        key = str(exc)
        source.error(source.line(source.text.rfind(f"<key>{key}</key>")), key, "unique key", "duplicate")
        return
    # Older plistlib versions raise AttributeError for bad dates and IndexError
    # for stray keys. Both are invalid input, not a CLI crash.
    except (ValueError, TypeError, ExpatError, plistlib.InvalidFileException,
            AttributeError, IndexError, OverflowError, RecursionError) as exc:
        source.error(getattr(exc, "lineno", 1), "plist", "valid XML plist", str(exc))
        return
    if not isinstance(data, dict):
        source.error(1, "plist", "dictionary", type(data).__name__)
        return
    for key, expected in fields.items():
        match = re.search(r"<key>" + re.escape(key) + r"</key>\s*(?=<)", source.text)
        line = source.line(match.end()) if match else 1
        actual = data.get(key)
        if key == "MachServices":
            if not isinstance(actual, dict) or list(actual) != list(expected) or actual.get(HELPER) is not True:
                source.error(line, key, expected, actual)
        else:
            source.check(line, key, expected, actual)


def check_package_pattern(source):
    # Inspect the livecheck assignment, not comments or unrelated string constants.
    try:
        module = ast.parse(source.text)
    except (SyntaxError, ValueError, RecursionError) as exc:
        source.error(getattr(exc, "lineno", 1), "release_checks", "valid Python", str(exc))
        return
    functions = [node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == "livecheck"]
    if len(functions) != 1:
        source.error(source.locate("def livecheck"), "livecheck", "one function", len(functions))
        return
    assignments = [node for node in functions[0].body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "match" for target in node.targets)]
    expected = r'match = re.fullmatch(r"CleanNest-([0-9]+\.[0-9]+\.[0-9]+)-([0-9]+)\.pkg", pkg["name"])'
    if len(assignments) != 1:
        source.error(functions[0].lineno, "pkg matcher", "one assignment", len(assignments))
    elif ast.dump(assignments[0]) != ast.dump(ast.parse(expected).body[0]):
        source.error(assignments[0].lineno, "pkg matcher", expected, ast.get_source_segment(source.text, assignments[0]))


def check_app(app, release):
    for component, suffix in (("", ""), ("LoginItem", ".loginitem"), ("Scanner", ".scanner"),
                              ("Widgets", ".widgets"), ("ThermalHelper", ".thermal-helper")):
        filename = f"CleanNest{component}-Info.plist" if component else "Info.plist"
        plist(app.read("Resources/" + filename), {
            "CFBundleIdentifier": BUNDLE + suffix,
            "CFBundleShortVersionString": release.version,
            "CFBundleVersion": release.build,
        })
    plist(app.read("Resources/CleanNestThermalHelper-LaunchDaemon.plist"), {
        "Label": HELPER,
        "BundleProgram": "Contents/Helpers/CleanNestThermalHelper",
        "MachServices": {HELPER: True},
    })
    installer = app.read("scripts/build-installer.sh")
    for field, value in {
        "VERSION": "$(plutil -extract CFBundleShortVersionString raw Resources/Info.plist)",
        "BUILD_NUMBER": "$(plutil -extract CFBundleVersion raw Resources/Info.plist)",
        "PKG_IDENTIFIER": BUNDLE + ".pkg",
        "PKG_PATH": "$OUT_DIR/CleanNest-$VERSION-$BUILD_NUMBER.pkg",
    }.items():
        installer.declaration(rf"^[ \t]*{field}=(.*)$", field, f'"{value}"')
    check_package_pattern(app.read("scripts/release_checks.py"))

    update = app.read("Sources/CleanNestCore/AppUpdate.swift")
    update.declaration(r"^ +static var updatesURL: URL\? \{\n +(.+)$", "updatesURL",
                       "FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first?")
    update.declaration(r'^ +static var updatesURL: URL\? \{\n +.+\n +(.+)$', "updatesURL",
                       f'.appendingPathComponent("{CACHE}", isDirectory: true).standardizedFileURL')
    update.declaration(r'^ +public static let officialMirrorDownloadHost = "([^"]+)"$',
                       "officialMirrorDownloadHost", "dl.cleannest.si")
    thermal = "Sources/CleanNestThermalContract/"
    contract = app.read(thermal + "ThermalHelperContract.swift")
    for key, expected in (("clientBundleID", BUNDLE), ("helperBundleID", HELPER)):
        contract.declaration(rf'^ +public static let {key} = "([^"]+)"$', key, expected)
    journal = app.read(thermal + "ThermalRecoveryJournal.swift")
    journal.declaration(r'defaultDirectoryURL = URL\(\s*fileURLWithPath: "([^"]+)"', "defaultDirectoryURL",
                        "/var/db/" + HELPER)
    journal.declaration(r'^ +private static let fileName = "([^"]+)"$', "fileName", "pending-fans.json")


def read_release(source, target):
    # The published metadata is a flat literal. Exclude translations and preview copy.
    block = source.one(r"^export const release = \{\n([\s\S]*?)^\};?[ \t]*$", "export const release")
    values, lines = {}, {}
    start = source.line(block.start()) if block else 1
    if block:
        entries = block[1].splitlines()
        for line, text in enumerate(entries, start + 1):
            if not text.strip() or text.lstrip().startswith("//"):
                continue
            field = re.fullmatch(r"""\s*(\w+):\s*(['"])(.*?)\2,?\s*""", text)
            if not field or field[2] in field[3] or (line < start + len(entries) and not text.rstrip().endswith(",")):
                source.error(line, "release", "a string literal property", text)
                continue
            key = field[1]
            if key in values:
                source.error(line, key, "unique property", "duplicate")
            values[key], lines[key] = field[3], line

    def expect(key, expected):
        source.check(lines.get(key, start), key, expected, values.get(key))

    for key, pattern in (("version", VERSION), ("build", BUILD), ("pkgSha", SHA), ("zipSha", SHA)):
        if not re.fullmatch(pattern, values.get(key, "")):
            source.error(lines.get(key, start), key, pattern, values.get(key))
    if not target:
        if any(not values.get(key) for key in ("version", "build", "pkgSha")):
            return None, None
        target = Release(values["version"], values["build"], values["pkgSha"])
    expect("version", target.version)
    expect("build", target.build)
    expect("pkgSha", target.sha)
    expect("pkgUrl", target.download + ".pkg")
    expect("zipUrl", target.download + ".zip")
    expect("releaseUrl", f"{REPO}/releases/tag/v{target.version}")
    expect("verificationUrl", target.verification)
    if values.get("zipSha") == target.sha:
        source.error(lines["zipSha"], "zipSha", "distinct from pkgSha", target.sha)
    return target, values.get("zipSha", "")


def check_manifest(source, release):
    try:
        manifest = json.loads(source.text, object_pairs_hook=unique_object)
    except DuplicateKey as exc:
        key = str(exc)
        source.error(source.line(source.text.rfind(json.dumps(key))), key, "unique key", "duplicate")
        return
    except (ValueError, RecursionError) as exc:
        source.error(getattr(exc, "lineno", 1), "latest.json", "unique JSON fields", str(exc))
        return
    if not isinstance(manifest, dict):
        source.error(1, "latest.json", "object", type(manifest).__name__)
        return
    for key, expected in (
        ("tag_name", "v" + release.version), ("name", "CleanNest v" + release.version),
        ("html_url", f"{REPO}/releases/tag/v{release.version}"), ("draft", False), ("prerelease", False),
    ):
        source.check(source.locate(json.dumps(key)), key, expected, manifest.get(key))
    assets = manifest.get("assets")
    if not isinstance(assets, list) or len(assets) != 1 or not isinstance(assets[0], dict):
        source.error(source.locate('"assets"'), "assets", "one package object",
                     len(assets) if isinstance(assets, list) else type(assets).__name__)
        return
    start = source.text.find('"assets"')
    for key, expected in (
        ("name", release.stem + ".pkg"), ("state", "uploaded"),
        ("digest", "sha256:" + release.sha), ("browser_download_url", release.download + ".pkg"),
        ("fallback_download_urls", [f"{REPO}/releases/download/v{release.version}/{release.stem}.pkg"]),
    ):
        source.check(source.locate(json.dumps(key), start), "asset." + key, expected, assets[0].get(key))


def check_document(source, release, zip_sha, route=None):
    header = "Applies To: " if route else "> "
    source.declaration("^" + header + r"(.*?) · .+$", header, f"CleanNest {release.version} (Build {release.build})")
    source.require(release.verification, "VERIFICATION-")
    source.require(f"{REPO}/releases/tag/v{release.version}", "/releases/tag/")
    if route:
        source.declaration(r"^Canonical: (\S+)[ \t]*$", "Canonical", f"{ORIGIN}/{route}/")
        source.declaration(r"^Raw Markdown: (\S+)[ \t]*$", "Raw Markdown", f"{ORIGIN}/{route}.md")
    for kind, checksum in (("pkg", release.sha), ("zip", zip_sha)):
        source.declaration(rf"^- \.{kind} SHA-256: (.*)$", f".{kind} SHA-256", checksum)
        if route and route.endswith("docs/install"):
            source.require(f"[{release.stem}.{kind}]({release.download}.{kind})", f".{kind}](")
    # Also catch stale examples below a correct heading, including receipt and CLI examples.
    for number, text in enumerate(source.text.splitlines(), 1):
        for version, build in re.findall(r"([0-9]+\.[0-9]+\.[0-9]+)(?:[,-]([0-9]+))?", text):
            source.check(number, "version", release.version, version)
            if build:
                source.check(number, "package build", release.build, build)
        for build in re.findall(r"\bBuild\s+(\d+)", text, re.I):
            source.check(number, "Build", release.build, build)
        for kind, digest in re.findall(r"\.(pkg|zip) SHA-256:\s*(\S+)", text):
            source.check(number, f".{kind} SHA-256", release.sha if kind == "pkg" else zip_sha, digest)


def telemetry(release, zh):
    v = release.version
    if release.preview:
        if zh:
            return "v0.19 遥测架构预览", f"即将发布，当前下载仍为 v{v}。"
        return "v0.19 telemetry architecture preview", f"Coming soon. The current download is still v{v}."
    if zh:
        return "Pro 遥测交互演示", f"当前下载为 v{v}。"
    return "Interactive Pro telemetry", f"The current download is v{v}."


def check_docs(site, release, zip_sha):
    routes = site.read("src/docsRoutes.ts")
    routes.declaration(r"^export function telemetryEdition\(locale: Locale, version = (.+)\) \{$",
                       "telemetryEdition", "release.version")
    routes.declaration(r"^ +const \[major, minor\] = (.*)$", "[major, minor]", "version.split('.').map(Number)")
    routes.declaration(r"^ +const preview = (.*)$", "const preview", "major === 0 && minor < 19")
    # The site prerenders dist/. Audit public/ too if it contains any published docs.
    paths = [prefix + guide for prefix in ("", "zh/") for guide in GUIDES]
    outputs = [base for base in ("public", "dist")
               if any((site.root / base / path).exists() for path in ["llms.txt"] + [p + ".md" for p in paths])]
    for base in outputs or ["dist"]:
        index = site.read(base + "/llms.txt")
        check_document(index, release, zip_sha)
        for route in paths:
            doc = site.read(f"{base}/{route}.md")
            check_document(doc, release, zip_sha, route)
            link = f"]({ORIGIN}/{route}.md)"
            index.one(r"^- \[[^\]]+" + re.escape(link) + ".*$", "index link " + route, route)
            if route.endswith("preview/telemetry"):
                title, status = telemetry(release, route.startswith("zh/"))
                doc.declaration(r"^# (.*)$", "telemetry title", title)
                doc.require(status, "当前下载" if route.startswith("zh/") else "current download")
                index.require(f"[{title}{link} · {status}", route)
                if not release.preview:
                    for item in (index, doc):
                        stale = re.search(r"Coming soon|即将发布|v0\.19 (?:遥测架构预览|telemetry architecture preview)", item.text)
                        if stale:
                            item.error(item.line(stale.start()), "telemetry", "released", stale[0])
    return outputs


def check_site(site, release, zip_sha):
    check_manifest(site.read("public/releases/latest.json"), release)
    if (site.root / "dist/releases/latest.json").exists():
        check_manifest(site.read("dist/releases/latest.json"), release)
    sums = site.read("scripts/release-checksums.txt")
    for kind, checksum in (("pkg", release.sha), ("zip", zip_sha)):
        sums.declaration(rf"^(.*\.{kind})$", f".{kind}", f"{checksum}  {release.stem}.{kind}")
    return check_docs(site, release, zip_sha)


def check_cask(source, release):
    package = "CleanNest-#{version.csv.first}-#{version.csv.second}.pkg"
    url = MIRROR + "/download/v#{version.csv.first}/" + package
    source.one(r'^cask "cleannest" do$', "cask")
    for key, expected in (
        ("version", f"{release.version},{release.build}"), ("sha256", release.sha),
        ("url", url), ("pkg", package), ("binary", "#{appdir}/CleanNest.app/Contents/Helpers/cleannest"),
    ):
        source.declaration(rf'^  {key} "(.*)"$', key, expected)
    source.declaration(r'^    url "(.*)"$', "livecheck", MIRROR + "/latest.json")
    source.declaration(r"^    regex\((.*)\)$", "regex", r"/\ACleanNest-(\d+\.\d+\.\d+)-(\d+)\.pkg\z/")
    source.declaration(r'^      expected_url = "(.*)"$', "expected_url",
                       MIRROR + '/download/v#{match[1]}/#{asset["name"]}')
    source.declaration(r'^ +next reject_release\.call\("invalid pkg download URL"\) (.*)$',
                       "browser_download_url", 'if asset["browser_download_url"] != expected_url')
    source.one(r"^    strategy :json do .+$", "strategy")
    source.one(r"^  livecheck do$", "livecheck")
    source.one(r"^  depends_on macos: :sonoma$", "depends_on")
    source.one(r"^    end\n  end$", "strategy end")
    source.one(r"^end\n?\Z", "cask end")
    uninstall = source.one(r"^  uninstall\b", "uninstall")
    quit_block = source.one(r"^  uninstall quit: +\[\n([\s\S]*?)^ +\],$", "quit")
    if quit_block:
        processes = quit_block[1].splitlines()
        first_line = source.line(quit_block.start(1))
        source.check(first_line, "quit count", 2, len(processes))
        for offset, process in enumerate((BUNDLE, BUNDLE + ".loginitem")):
            if offset < len(processes):
                source.check(first_line + offset, "quit", f'"{process}",', processes[offset].strip())
    source.declaration(r'^ +pkgutil: "(.*)"$', "pkgutil", BUNDLE + ".pkg")
    zap = source.one(r"^  zap trash: \[\n([\s\S]*?)^  \]$", "zap")
    source.one(r"^  zap\b", "zap")
    if uninstall and zap:
        block = source.text[uninstall.start():zap.start()]
        for option in re.finditer(r"\b(\w+):", block):
            if option[1] not in ("quit", "pkgutil"):
                line = source.line(uninstall.start() + option.start())
                source.error(line, "uninstall", "quit and pkgutil only", option[1])
    if zap:
        paths = {
            "~/Library/Application Support/CleanNest",
            "~/Library/Caches/" + CACHE.split("/")[0],
            "~/Library/Caches/" + BUNDLE,
            f"~/Library/Preferences/{BUNDLE}.plist",
            f"~/Library/Saved Application State/{BUNDLE}.savedState",
        }
        entries = zap[1].splitlines()
        for offset, text in enumerate(entries):
            line = source.line(zap.start(1)) + offset
            entry = re.fullmatch(r'\s*"([^"]+)",?\s*', text)
            if offset < len(entries) - 1 and not text.rstrip().endswith(","):
                source.error(line, "zap", "comma between paths", text.strip())
            if not entry or entry[1] not in paths:
                source.error(line, "zap", "unique CleanNest user path", text.strip())
            else:
                paths.remove(entry[1])
        for path in sorted(paths):
            source.error(source.line(zap.start()), "zap", path, "missing")

    note = source.one(r"^  caveats <<~EOS\n([\s\S]*?)^  EOS$", "caveats")
    if note:
        for phrase in (HELPER, "all fans are back in automatic mode", "recovery journal",
                       "return fan control to AppleSMC automatically",
                       "Do not force-stop the helper or delete its journal",
                       "unregister the helper before uninstalling"):
            if phrase not in " ".join(note[1].split()):
                source.error(source.line(note.start()), "caveats", phrase, "missing")
        if "launchctl" in note[1]:
            source.error(source.locate("launchctl", note.start()), "caveats", "no force stop", "launchctl")


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--mode", required=True, choices=("pre-bump", "release-tag"))
    parser.add_argument("version", nargs="?", metavar="X.Y.Z")
    parser.add_argument("--build")
    parser.add_argument("--sha256")
    parser.add_argument("--app-root", type=Path, default=os.environ.get("CLEANNEST_ROOT") or None,
                        help="CleanNest checkout (default: CLEANNEST_ROOT)")
    parser.add_argument("--site-root", type=Path, default=os.environ.get("CLEANNEST_SITE_ROOT") or None,
                        help="site checkout with rendered docs (default: CLEANNEST_SITE_ROOT)")
    parser.add_argument("--tap-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args(argv)
    if not args.app_root or not args.site_root:
        parser.error("provide --app-root and --site-root or set CLEANNEST_ROOT and CLEANNEST_SITE_ROOT")
    pins = [args.version, args.build, args.sha256]
    if args.mode == "release-tag":
        if not all(pins):
            parser.error("release-tag requires X.Y.Z --build N --sha256 HEX")
        for field, value, pattern in zip(("version", "build", "sha256"), pins, (VERSION, BUILD, SHA)):
            if not re.fullmatch(pattern, value):
                parser.error("invalid " + field)
    elif any(pin is not None for pin in pins):
        parser.error("pre-bump reads the current release from src/content.ts and takes no pins")
    return args


def main(argv=None):
    args = arguments(argv)
    errors = []
    app = Tree(args.app_root, "CleanNest", errors)
    site = Tree(args.site_root, "cleannest-site", errors)
    tap = Tree(args.tap_root, "homebrew-tap", errors)
    target = Release(args.version, args.build, args.sha256) if args.mode == "release-tag" else None
    release, zip_sha = read_release(site.read("src/content.ts"), target)
    if release and re.fullmatch(VERSION, release.version):
        check_app(app, release)
        outputs = check_site(site, release, zip_sha)
        check_cask(tap.read("Casks/cleannest.rb"), release)

    if errors:
        rows = dict.fromkeys(f"{path} | {field} | {expected!r} | {actual!r}"
                             for path, field, expected, actual in errors)
        print(f"FAIL {args.mode} ({len(rows)} differences)")
        print("file:line | contract | expected | actual")
        for row in rows:
            print(row)
        return 1
    print(f"PASS {args.mode}  CleanNest {release.version} (Build {release.build})")
    print(f"CleanNest  {BUNDLE}  {release.stem}.pkg  {CACHE}  {HELPER}")
    print(f"cleannest-site  {', '.join(outputs)}  llms.txt + {2 * len(GUIDES)} Markdown  "
          f"telemetry={'preview' if release.preview else 'released'}")
    print(f"homebrew-tap  {release.download}.pkg  sha256:{release.sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
