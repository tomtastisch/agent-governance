#!/usr/bin/env python3
"""Deterministische Release-Metadaten-Validierung des Repositorys.

Fünf Modi — alle read-only:
  tree         Repository-/Tree-Konsistenz (VERSION, CHANGELOG, Dokumentlinks)
  docs-remote  Kanonische Dokumentziele auf GitHub main (benötigt Netzwerk und gh CLI)
  registry     Live-Registry-/Release-Verifikation (benötigt Netzwerk, npm und gh CLI)
  tag          Tag-Konsistenz (benötigt Git-Historie, Tag-Ref und optional erwarteten Commit)
  release      GitHub-Release-Konsistenz (benötigt Netzwerk und gh CLI)

Kein Modus erstellt Tags, Releases oder verändert das Repository.
"""

import base64
import binascii
from datetime import date as calendar_date
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from urllib.parse import quote, urlsplit

if __package__:
    from .sync_version import SEMVER_RE, _read_regular_bytes
else:
    from sync_version import SEMVER_RE, _read_regular_bytes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VALID_CATEGORIES = {"Added", "Changed", "Fixed", "Removed", "Deprecated", "Security"}
REQUIRED_CATEGORIES = {"Added", "Changed", "Fixed", "Removed"}

BREAKING_MARKER_RE = re.compile(r"\*\*Breaking changes:\*\*\s*(none|present)", re.IGNORECASE)
BREAKING_ENTRY_RE = re.compile(r"\*\*BREAKING:\*\*")
VERSION_HEADING_RE = re.compile(r"^##\s+\[(\d+\.\d+\.\d[^\]]*)\]\s*(?:—\s*(.+))?$", re.MULTILINE)
UNRELEASED_HEADING_RE = re.compile(r"^##\s+\[Unreleased\]", re.MULTILINE)
CATEGORY_HEADING_RE = re.compile(r"^###\s+(\w+)", re.MULTILINE)
SECTION_SPLIT_RE = re.compile(r"(?=^##\s+\[)", re.MULTILINE)
CHANGELOG_LINK_RE = re.compile(r"^\[(\d+\.\d+\.\d[^\]]*)\]:\s*(https?://\S+)", re.MULTILINE)
DOCUMENTATION_LINK_LINE_RE = re.compile(
    r"^- \[[\w ,./&-]+\]\(([^()\s]+)\)$"
)
DOCUMENTATION_SECTION_RE = re.compile(
    r"(?ms)^## (?:Documentation|Dokumentation)\s*$\n(?P<body>.*?)(?=^##\s|\Z)"
)

CANONICAL_DOCUMENT_PATHS = (
    "docs/installer-cli-reference.md",
    "docs/resume-checkpoints.md",
    "docs/work-items.md",
    "docs/harness-recipes.md",
    "docs/installer-architecture.md",
    "docs/installer-threat-model.md",
    "docs/installer-json-schemas.md",
    "CHANGELOG.md",
    "bundle/GOVERNANCE.md",
)
GITHUB_HOST = "github.com"
GITHUB_OWNER = "tomtastisch"
GITHUB_REPOSITORY = "agent-governance"
GITHUB_CURRENT_REF = "main"
PACKAGE_NAME = "@tomtastisch/agent-governance"

STATUS_OK = 0
STATUS_FAIL = 1

RELEASE_ALLOWED_SIGNERS_REL = os.path.join(
    ".github", "signing", "allowed_signers"
)
RELEASE_SIGNER_PRINCIPAL = "82227609+tomtastisch@users.noreply.github.com"
RELEASE_SIGNER_NAMESPACE = "git"
RELEASE_SIGNER_KEY_TYPE = "ssh-ed25519"
RELEASE_SIGNER_FINGERPRINT = (
    "SHA256:uyjvWTdBhXoi36eShLst/4GUNvvgOzUr2/B2XRFL1eM"
)
LEGACY_RELEASE_ALLOWED_SIGNERS_REL = os.path.join(
    ".github", "signing", "legacy_allowed_signers"
)
LEGACY_RELEASE_SIGNER_FINGERPRINT = (
    "SHA256:Ltw3DKt+a7felQ4r3C+iKSqeo3/4F9XyqO5sJMP1+TM"
)
LEGACY_RELEASE_MAX_VERSION = "1.9.3"

VENDORED_UPSTREAM_REL = os.path.join(
    "integrations", "microsoft-agent-governance-toolkit", "upstream"
)
VENDORED_UPSTREAM_SENTINELS = (
    os.path.join(
        "integrations", "microsoft-agent-governance-toolkit", "upstream.lock.toml"
    ),
    os.path.join(
        "integrations", "microsoft-agent-governance-toolkit", "snapshot.files.sha256"
    ),
)


class CheckResult:
    """Sammelt Fehler und Warnungen; ok=True wenn keine Fehler."""

    def __init__(self):
        self.errors = []
        self.warnings = []

    @property
    def ok(self):
        return len(self.errors) == 0

    def add_error(self, msg):
        self.errors.append(msg)

    def add_warning(self, msg):
        self.warnings.append(msg)

    def exit(self):
        for e in self.errors:
            print(f"FAIL: {e}", file=sys.stderr)
        for w in self.warnings:
            print(f"WARN: {w}", file=sys.stderr)
        if self.ok:
            print("OK: all release consistency checks passed")
            return STATUS_OK
        return STATUS_FAIL


# ── Injizierbare Abhängigkeiten ──


class GitRunner:
    """Wrapper für git-CLI-Aufrufe — in Tests austauschbar."""

    @staticmethod
    def run(args, root, timeout=15):
        result = subprocess.run(
            ["git"] + args, cwd=root, capture_output=True, text=True, timeout=timeout
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode

    @staticmethod
    def peel_to_commit(tag_ref, root):
        """Löst Tag auf den zugrunde liegenden Commit auf (annotierte Tags peelen)."""
        out, err, code = GitRunner.run(
            ["rev-parse", f"{tag_ref}^{{commit}}"], root
        )
        if code == 0:
            return out, ""
        return "", f"Cannot peel '{tag_ref}' to commit: {err}"

    @staticmethod
    def verify_signature(tag_ref, root):
        """Prüft die Signatur eines Tags. Gibt (success: bool, detail: str)."""
        tag_name = tag_ref.removeprefix("refs/tags/")
        legacy = (
            tag_name.startswith("v")
            and _is_valid_semver(tag_name[1:])
            and _semver_cmp(tag_name[1:], LEGACY_RELEASE_MAX_VERSION) <= 0
        )
        allowed_signers, trust_error = _validate_release_trust_anchor(root, legacy=legacy)
        if trust_error:
            return False, trust_error

        out, err, code = GitRunner.run(
            [
                "-c",
                f"gpg.ssh.allowedSignersFile={allowed_signers}",
                "tag",
                "-v",
                tag_ref,
            ],
            root,
        )
        if code == 0:
            return True, out or err
        return False, err[:200]


class GhRunner:
    """Wrapper für gh-CLI-Aufrufe — in Tests austauschbar."""

    @staticmethod
    def release_view(tag, root, timeout=30):
        """Read-only: gh release view --json. Gibt (data: dict|None, error: str|None)."""
        try:
            result = subprocess.run(
                ["gh", "release", "view", tag,
                 "--json", "tagName,targetCommitish,isDraft,isPrerelease"],
                cwd=root, capture_output=True, text=True, timeout=timeout
            )
        except FileNotFoundError:
            return None, "gh CLI nicht verfügbar"
        except subprocess.TimeoutExpired:
            return None, f"gh release view {tag}: Timeout"

        if result.returncode != 0:
            return None, f"GitHub-Release '{tag}' nicht gefunden: {result.stderr.strip()[:120]}"

        try:
            return json.loads(result.stdout), None
        except json.JSONDecodeError:
            return None, f"gh release view {tag}: ungültige JSON-Antwort"

    @staticmethod
    def api_content(endpoint, root, timeout=30):
        """Read-only: gibt das geparste GitHub-Contents-Objekt oder einen Fehler zurück."""
        try:
            result = subprocess.run(
                ["gh", "api", endpoint],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except FileNotFoundError:
            return None, "gh CLI nicht verfügbar"
        except subprocess.TimeoutExpired:
            return None, f"gh api {endpoint}: Timeout"
        except OSError as error:
            return None, f"gh api {endpoint}: nicht ausführbar: {error}"

        if result.returncode != 0:
            detail = result.stderr.strip()[:200] or f"Exit {result.returncode}"
            return None, f"gh api {endpoint}: {detail}"
        try:
            return json.loads(result.stdout), None
        except json.JSONDecodeError:
            return None, f"gh api {endpoint}: ungültige JSON-Antwort"

    @staticmethod
    def latest_release(root, timeout=30):
        """Read-only: gh api releases/latest. Gibt (data: dict|None, error: str|None)."""
        endpoint = f"repos/{GITHUB_OWNER}/{GITHUB_REPOSITORY}/releases/latest"
        return GhRunner.api_content(endpoint, root, timeout=timeout)


class NpmRunner:
    """Wrapper für npm-registry-Aufrufe — in Tests austauschbar."""

    @staticmethod
    def view(args, root, timeout=30):
        """Read-only: npm view --json. Gibt (stdout, stderr, returncode)."""
        try:
            result = subprocess.run(
                ["npm", "view", PACKAGE_NAME, *args, "--json"],
                cwd=root, capture_output=True, text=True, timeout=timeout
            )
        except FileNotFoundError:
            return "", "npm CLI nicht verfügbar", 1
        except subprocess.TimeoutExpired:
            return "", f"npm view {PACKAGE_NAME}: Timeout", 1
        return result.stdout.strip(), result.stderr.strip(), result.returncode


# ── Hilfsfunktionen ──


def _read(rel, root):
    with open(os.path.join(root, rel), encoding="utf-8") as fh:
        return fh.read()


def _exists(rel, root):
    return os.path.exists(os.path.join(root, rel))


def _validate_release_trust_anchor(root, *, legacy=False):
    """Validiert genau einen gepinnten, aktiven oder historischen SSH-Signierer."""
    relative_path = LEGACY_RELEASE_ALLOWED_SIGNERS_REL if legacy else RELEASE_ALLOWED_SIGNERS_REL
    expected_fingerprint = LEGACY_RELEASE_SIGNER_FINGERPRINT if legacy else RELEASE_SIGNER_FINGERPRINT
    allowed_signers = os.path.abspath(os.path.join(root, relative_path))

    try:
        file_stat = os.lstat(allowed_signers)
    except OSError:
        return "", f"Release trust anchor fehlt: {relative_path}"

    if stat.S_ISLNK(file_stat.st_mode) or not stat.S_ISREG(file_stat.st_mode):
        return "", "Release trust anchor muss eine reguläre Nicht-Symlink-Datei sein"

    try:
        with open(allowed_signers, encoding="utf-8") as fh:
            active_lines = [
                line.strip()
                for line in fh
                if line.strip() and not line.lstrip().startswith("#")
            ]
    except (OSError, UnicodeError):
        return "", "Release trust anchor ist nicht lesbar"

    if len(active_lines) != 1:
        return "", "Release trust anchor muss genau einen aktiven Signer enthalten"

    fields = active_lines[0].split()
    if len(fields) != 4:
        return "", "Release trust anchor muss exakt vier Felder enthalten"

    principal, options, key_type, key_blob = fields
    if principal != RELEASE_SIGNER_PRINCIPAL:
        return "", "Release trust anchor enthält nicht den genehmigten Principal"
    if options != f'namespaces="{RELEASE_SIGNER_NAMESPACE}"':
        return "", "Release trust anchor enthält nicht exakt den Git-Namespace"
    if key_type != RELEASE_SIGNER_KEY_TYPE:
        return "", "Release trust anchor enthält nicht den genehmigten Key-Typ"

    try:
        decoded_key = base64.b64decode(key_blob, validate=True)
    except (binascii.Error, ValueError):
        return "", "Release trust anchor enthält kein gültiges Base64-Keyblob"

    fingerprint = "SHA256:" + base64.b64encode(
        hashlib.sha256(decoded_key).digest()
    ).decode("ascii").rstrip("=")
    if fingerprint != expected_fingerprint:
        return "", "Release trust anchor stimmt nicht mit dem genehmigten Fingerprint überein"

    return allowed_signers, ""


def _is_valid_semver(v):
    return bool(SEMVER_RE.fullmatch(v))


def _split_changelog_sections(changelog):
    """Teilt CHANGELOG-Text in Abschnitte: [(heading_line, body), ...]."""
    parts = SECTION_SPLIT_RE.split(changelog)
    sections = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        lines = part.split("\n")
        heading = lines[0].strip()
        body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
        sections.append((heading, body))
    return sections


def _parse_section(heading, body):
    """Parst einen CHANGELOG-Abschnitt und gibt Metadaten zurück."""
    cats = set(CATEGORY_HEADING_RE.findall(body))
    breaking_marker = BREAKING_MARKER_RE.search(body)
    has_breaking_entries = bool(BREAKING_ENTRY_RE.search(body))
    marker_value = breaking_marker.group(1).lower() if breaking_marker else None
    return {"categories": cats, "marker": marker_value, "has_breaking_entries": has_breaking_entries}


# ═══════════════════════════════════════════════════════════════════════
# Tree-Konsistenz
# ═══════════════════════════════════════════════════════════════════════

def check_tree(root=None):
    if root is None:
        root = ROOT
    r = CheckResult()

    version = _check_version_release_metadata(root, r)
    if version is None:
        return r

    document_links = _check_document_links(root)
    r.errors.extend(document_links.errors)
    r.warnings.extend(document_links.warnings)

    return r


def _check_version_release_metadata(root, r):
    """Validates VERSION projections and its unique current changelog release read-only."""
    if not _exists("VERSION", root):
        r.add_error("VERSION fehlt — autoritative SemVer-Quelle erforderlich")
        return None

    with open(os.path.join(root, "VERSION"), encoding="utf-8", newline="") as handle:
        version_raw = handle.read()
    if version_raw.endswith("\n"):
        version_raw = version_raw[:-1]
    if "\n" in version_raw or "\r" in version_raw or not _is_valid_semver(version_raw):
        r.add_error("VERSION muss exakt SemVer oder SemVer mit einem finalen LF enthalten")
        return None

    version = version_raw

    _check_version_projections(root, version, r)
    _check_no_competing_source(root, r)

    if not _exists("CHANGELOG.md", root):
        r.add_error("CHANGELOG.md fehlt — aktueller CHANGELOG erforderlich")
    else:
        release_date = _check_changelog_sections(root, version, r)
        _check_citation(root, version, release_date, r)
    return version


def _citation_scalar(value):
    """Validiert einen Skalar aus der bewusst begrenzten YAML-Teilmenge."""
    if value.startswith("'"):
        valid = re.fullmatch(r"'(?:[^']|'')*'(?: +#.*)? *", value) is not None
    elif value.startswith('"'):
        try:
            parsed, end = json.JSONDecoder().raw_decode(value)
            valid = (
                isinstance(parsed, str)
                and not any(0xD800 <= ord(char) <= 0xDFFF for char in parsed)
                and re.fullmatch(r"(?: +#.*)? *", value[end:]) is not None
            )
        except ValueError:
            valid = False
    else:
        valid = bool(value) and value[0] not in "!&*[]{}|>%@`,?:-" and not re.search(r":(?:\s|$)", value)
    if not valid:
        raise ValueError("CITATION.cff: ungültiger oder nicht unterstützter YAML-Skalar")


def citation_fields(source):
    """Validiert die CFF-Layout-Teilmenge ohne allgemeine YAML-Konstruktion.

    Eindeutige Root-Skalare, Textblöcke, Autoren-Mappings und Keyword-Listen.
    Nicht unterstützte Strukturen scheitern geschlossen; keine Schema-Authority.
    """
    if any((ord(char) < 32 and char not in "\r\n") or 127 <= ord(char) <= 159 or char in "\u2028\u2029\ufffe\uffff" for char in source):
        raise ValueError("CITATION.cff: nicht unterstütztes Steuerzeichen")
    fields = {}
    current = None
    author_keys = None
    block_indent = None
    for line in source.splitlines():
        if not line.strip():
            continue
        if fields.get(current) in {">", ">-", "|", "|-"} and line.startswith("  "):
            indent = len(line) - len(line.lstrip(" "))
            if block_indent is None:
                block_indent = indent
            if indent < block_indent:
                raise ValueError("CITATION.cff: inkonsistente Textblock-Einrückung")
            continue
        if line.lstrip().startswith("#"):
            if fields.get(current) in {">", ">-", "|", "|-"}:
                current = None
            continue
        if line.startswith(" "):
            value = fields.get(current)
            if current == "keywords" and value == "" and line.startswith("  - "):
                _citation_scalar(line[4:].lstrip(" "))
                continue
            if current == "authors" and value == "":
                if line.startswith("  - "):
                    author_keys = set()
                elif not line.startswith("    ") or author_keys is None:
                    raise ValueError("CITATION.cff: ungültige Autorenstruktur")
                match = re.fullmatch(r"([a-z][a-z0-9-]*): +(.+)", line[4:])
                if not match or match[1] in author_keys:
                    raise ValueError("CITATION.cff: ungültiger oder doppelter Autorenschlüssel")
                author_keys.add(match[1])
                _citation_scalar(match[2])
                continue
            raise ValueError("CITATION.cff: unerlaubte Einrückung oder Feldfortsetzung")
        match = re.fullmatch(r"([a-z][a-z0-9-]*):(?: +(.*))?", line)
        if not match or match[1] in fields:
            raise ValueError("CITATION.cff: ungültiger oder doppelter Root-Schlüssel")
        current = match[1]
        value = match[2] or ""
        fields[current] = value
        author_keys = None
        block_indent = None
        if value == "" and current in {"authors", "keywords"}:
            continue
        if value in {">", ">-", "|", "|-"} and current not in {"version", "date-released", "commit"}:
            continue
        _citation_scalar(value)
    for key in ("version", "date-released", "commit"):
        if key not in fields:
            if key == "commit":
                continue
            raise ValueError(f"CITATION.cff: {key} fehlt")
        scalar = re.fullmatch(r"(?:'([^'\r\n]*)'|\"([^\"\\\r\n]*)\"|([A-Za-z0-9.+-]+))(?:[ \t]+#.*)?[ \t]*", fields[key])
        if scalar is None:
            raise ValueError(f"CITATION.cff: {key} benötigt einen einfachen einzeiligen Skalar")
        fields[key] = next(value for value in scalar.groups() if value is not None)
    return fields


def _check_citation(root, version, release_date, r):
    try:
        content, _identity = _read_regular_bytes(Path(root) / "CITATION.cff")
        source = content.decode("utf-8")
    except (OSError, UnicodeError, ValueError) as error:
        r.add_error(f"CITATION.cff: {error}")
        return
    _check_citation_values(source, version, release_date, r)


def _check_citation_values(source, version, release_date, r):
    try:
        fields = citation_fields(source)
    except ValueError as error:
        r.add_error(str(error))
        return
    if fields["version"] != version:
        r.add_error(f"CITATION.cff.version weicht von VERSION ({version}) ab")
    if release_date is not None and fields["date-released"] != release_date:
        r.add_error(f"CITATION.cff.date-released weicht vom CHANGELOG-Datum ({release_date}) ab")
    if "commit" in fields:
        r.add_error("CITATION.cff darf kein commit-Feld enthalten")


def _check_version_projections(root, version, r):
    """Checks every npm projection independently from the write-only synchronizer."""
    for rel in ("package.json", "package-lock.json"):
        if not _exists(rel, root):
            r.add_error(f"{rel} fehlt — VERSION-Projektion erforderlich")
            continue
        try:
            data = json.loads(_read(rel, root))
        except (json.JSONDecodeError, OSError):
            r.add_error(f"{rel}: ungültiges JSON für VERSION-Abgleich")
            continue
        if not isinstance(data, dict):
            r.add_error(f"{rel}: JSON-Objekt für VERSION-Abgleich erforderlich")
            continue
        if data.get("version") != version:
            r.add_error(f"{rel}-Version ({data.get('version')}) weicht von VERSION ({version}) ab")
        if rel == "package-lock.json":
            packages = data.get("packages")
            root_package = packages.get("") if isinstance(packages, dict) else None
            if not isinstance(root_package, dict):
                r.add_error("package-lock.json Root-Paketstruktur packages[\"\"] fehlt oder ist ungültig")
            elif root_package.get("version") != version:
                r.add_error(
                    f"package-lock.json Root-Paketversion ({root_package.get('version')}) "
                    f"weicht von VERSION ({version}) ab"
                )


def _check_no_competing_source(root, r):
    authority = {"VERSION", "CHANGELOG.md"}
    authoritative_version = _read("VERSION", root).strip()
    vendored_root = os.path.abspath(os.path.join(root, VENDORED_UPSTREAM_REL))
    vendored_materialized = all(_exists(path, root) for path in VENDORED_UPSTREAM_SENTINELS)
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in {".git", "tests", ".github", "node_modules", "dist"}]
        if vendored_materialized:
            dirs[:] = [
                directory
                for directory in dirs
                if os.path.abspath(os.path.join(base, directory)) != vendored_root
            ]
        for name in files:
            rel = os.path.relpath(os.path.join(base, name), root)
            if rel in authority:
                continue
            if name.endswith(".toml"):
                txt = _read(rel, root)
                if re.search(r'(?m)^version\s*=\s*"\d+\.\d+\.\d+', txt):
                    r.add_error(f"{rel}: konkurrierende version-Deklaration")
            elif name.endswith(".json"):
                if rel in {"package.json", "package-lock.json"}:
                    continue
                txt = _read(rel, root)
                if re.search(r'"version"\s*:\s*"\d+\.\d+\.\d+', txt):
                    r.add_error(f"{rel}: konkurrierende version-Deklaration")
            elif name.lower() in ("version.txt", "version", ".version"):
                r.add_error(f"{rel}: parallele Versionsdatei neben VERSION")


def _check_changelog_sections(root, version, r, changelog=None):
    """Abschnittsweise CHANGELOG-Validierung (Greptile-Finding #2)."""
    if changelog is None:
        changelog = _read("CHANGELOG.md", root)
    sections = _split_changelog_sections(changelog)

    if not sections:
        r.add_error("CHANGELOG enthält weder [Unreleased] noch einen versionierten Eintrag")
        return

    # Prüfe Release-Links: dürfen nur für existierende Releases existieren
    links = dict(CHANGELOG_LINK_RE.findall(changelog))
    release_tags_present = bool(
        subprocess.run(["git", "tag", "-l", f"v{version}"], cwd=root,
                       capture_output=True, text=True).stdout.strip()
    )
    if not release_tags_present:
        # Kein Release-Tag → keine Release-Links in CHANGELOG
        if links:
            r.add_error(f"CHANGELOG enthält Release-Links ({sorted(links.keys())}), "
                        "aber kein v<VERSION>-Tag existiert. Links erst nach Release hinzufügen.")

    # Klassifiziere Abschnitte
    unreleased_sections = []
    release_sections = []
    for heading, body in sections:
        if UNRELEASED_HEADING_RE.match(heading):
            unreleased_sections.append((heading, body))
        else:
            m = VERSION_HEADING_RE.match(heading)
            if m:
                release_sections.append((m.group(1), m.group(2) or "", body))
            # Andernfalls ignorieren (Preamble etc.)

    # ── [Unreleased]-Prüfungen ──

    if len(unreleased_sections) == 0:
        r.add_error("[Unreleased]-Abschnitt fehlt")
    elif len(unreleased_sections) > 1:
        r.add_error(f"{len(unreleased_sections)} [Unreleased]-Abschnitte — genau einer erlaubt")
    elif release_sections and sections and unreleased_sections:
        # Finde den ersten ##-Abschnitt (nach Preamble) und prüfe ob es [Unreleased] ist
        first_heading_section = next(
            (s for s in sections if UNRELEASED_HEADING_RE.match(s[0]) or VERSION_HEADING_RE.match(s[0])),
            None
        )
        if first_heading_section and first_heading_section != unreleased_sections[0]:
            r.add_error("[Unreleased] muss vor versionierten Abschnitten stehen")

    for heading, body in unreleased_sections:
        meta = _parse_section(heading, body)
        missing = REQUIRED_CATEGORIES - meta["categories"]
        if missing:
            r.add_error(f"[Unreleased] fehlen erforderliche Kategorien: {sorted(missing)}. "
                        f"Leere Kategorien mit '- Keine.' füllen.")
        unknown = meta["categories"] - VALID_CATEGORIES
        if unknown:
            r.add_error(f"[Unreleased] enthält unbekannte Kategorien: {sorted(unknown)}")
        if meta["marker"] is None:
            r.add_error("[Unreleased] fehlt der Marker '**Breaking changes:** none' oder '**Breaking changes:** present'")
        elif meta["marker"] == "present" and not meta["has_breaking_entries"]:
            r.add_error("[Unreleased]: '**Breaking changes:** present' gesetzt, "
                        "aber kein Eintrag mit '**BREAKING:**' Präfix gefunden")

    # ── Release-Abschnitt-Prüfungen ──

    seen = {}
    prev_version = None
    for ver, date, body in release_sections:
        if ver in seen:
            r.add_error(f"CHANGELOG: doppelte Versionsüberschrift [{ver}]")
        seen[ver] = True

        if not _is_valid_semver(ver):
            r.add_error(f"CHANGELOG: '[{ver}]' ist kein gültiges SemVer")

        # SemVer-Reihenfolge: höhere Versionen müssen VOR niedrigeren stehen
        if prev_version is not None:
            if _semver_cmp(prev_version, ver) <= 0:
                r.add_error(f"CHANGELOG: [{prev_version}] vor [{ver}] — "
                            f"Versionen müssen absteigend (neueste zuerst) stehen")
        prev_version = ver

        meta = _parse_section("", body)
        unknown = meta["categories"] - VALID_CATEGORIES
        if unknown:
            r.add_error(f"[{ver}]: unbekannte Kategorien {sorted(unknown)}")
        if meta["marker"] is None:
            r.add_error(f"[{ver}] fehlt der Marker '**Breaking changes:** none' oder '**Breaking changes:** present'")
        elif meta["marker"] == "present" and not meta["has_breaking_entries"]:
            r.add_error(f"[{ver}]: '**Breaking changes:** present' ohne '**BREAKING:**' Eintrag")

    current_sections = [(ver, section_date, body) for ver, section_date, body in release_sections if ver == version]
    if len(current_sections) != 1:
        r.add_error(
            f"CHANGELOG muss genau einen aktuellen Abschnitt [{version}] enthalten; gefunden: {len(current_sections)}"
        )
        return

    current_version, current_date, current_body = current_sections[0]
    if not release_sections or release_sections[0][0] != current_version:
        r.add_error(f"[{version}] muss der erste versionierte CHANGELOG-Abschnitt sein")
    if not current_date or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", current_date):
        r.add_error(f"[{version}] benötigt ein gültiges ISO-Datum (YYYY-MM-DD)")
    else:
        try:
            calendar_date.fromisoformat(current_date)
        except ValueError:
            r.add_error(f"[{version}] benötigt ein gültiges ISO-Datum (YYYY-MM-DD)")

    current_meta = _parse_section("", current_body)
    missing = REQUIRED_CATEGORIES - current_meta["categories"]
    if missing:
        r.add_error(f"[{version}] fehlen erforderliche Kategorien: {sorted(missing)}")
    if current_meta["marker"] is None:
        r.add_error(f"[{version}] fehlt der Marker '**Breaking changes:** none' oder '**Breaking changes:** present'")

    return current_date if r.ok else None


def _semver_cmp(a, b):
    """Vergleicht zwei SemVer-Strings. >0 wenn a > b, 0 wenn gleich, <0 wenn a < b."""
    def parts(v):
        without_build = v.split("+", 1)[0]
        core, separator, prerelease = without_build.partition("-")
        return tuple(int(x) for x in core.split(".")), (
            prerelease.split(".") if separator else None
        )

    (core_a, pre_a), (core_b, pre_b) = parts(a), parts(b)
    if core_a != core_b:
        return 1 if core_a > core_b else -1
    if pre_a is None or pre_b is None:
        if pre_a is None and pre_b is None:
            return 0
        return 1 if pre_a is None else -1

    for identifier_a, identifier_b in zip(pre_a, pre_b):
        if identifier_a == identifier_b:
            continue
        numeric_a, numeric_b = identifier_a.isdigit(), identifier_b.isdigit()
        if numeric_a and numeric_b:
            return 1 if int(identifier_a) > int(identifier_b) else -1
        if numeric_a != numeric_b:
            return -1 if numeric_a else 1
        return 1 if identifier_a > identifier_b else -1

    if len(pre_a) == len(pre_b):
        return 0
    return 1 if len(pre_a) > len(pre_b) else -1


def _check_document_links(root):
    """Prüft den exakten README-Linkvertrag vollständig offline."""
    r = CheckResult()
    root_real = os.path.realpath(os.path.abspath(root))

    if os.path.lexists(os.path.join(root_real, "INSTALL.md")):
        r.add_error("INSTALL.md muss nach abgeschlossener Inhaltsmigration entfernt sein")
    if os.path.lexists(os.path.join(root_real, "docs", "images")):
        r.add_error("veralteter Pfad docs/images muss entfernt sein")

    for path in CANONICAL_DOCUMENT_PATHS:
        _check_confined_regular_file(root_real, path, r)

    if not _check_confined_regular_file(root_real, "README.md", r):
        return r

    readme = _read("README.md", root_real)
    section = DOCUMENTATION_SECTION_RE.search(readme)
    if section is None:
        r.add_error("README.md: Abschnitt 'Documentation' fehlt")
        return r

    seen = {path: 0 for path in CANONICAL_DOCUMENT_PATHS}
    urls = []
    for line in section.group("body").splitlines():
        if not line.strip():
            continue
        link = DOCUMENTATION_LINK_LINE_RE.fullmatch(line)
        if link is None:
            r.add_error(
                "README.md: Dokumentationsabschnitt verletzt die geschlossene Markdown-Grammatik"
            )
            continue
        urls.append(link.group(1))
    for url in urls:
        path = _validate_current_document_url(url, r)
        if path in seen:
            seen[path] += 1

    for path, count in seen.items():
        if count == 0:
            r.add_error(f"README.md: kanonischer Dokumentlink fehlt: {path}")
        elif count > 1:
            r.add_error(f"README.md: kanonischer Dokumentlink ist mehrfach vorhanden: {path}")
    return r


def _check_confined_regular_file(root_real, path, r):
    """Lehnt Root-Escape, fehlende Pfade, Symlinks und Nicht-Dateien ab."""
    candidate = os.path.join(root_real, *path.split("/"))
    target_real = os.path.realpath(candidate)
    try:
        confined = os.path.commonpath((root_real, target_real)) == root_real
    except ValueError:
        confined = False
    if not confined:
        r.add_error(f"{path}: lokales Ziel verlässt das Repository")
        return False
    try:
        file_stat = os.lstat(candidate)
    except OSError:
        r.add_error(f"{path}: lokales Ziel fehlt oder ist keine reguläre Datei")
        return False
    if stat.S_ISLNK(file_stat.st_mode):
        r.add_error(f"{path}: lokales Ziel darf kein Symlink sein")
        return False
    if not stat.S_ISREG(file_stat.st_mode):
        r.add_error(f"{path}: lokales Ziel ist keine reguläre Datei")
        return False
    return True


def _validate_current_document_url(url, r):
    """Validiert genau eine URL aus dem README-Dokumentationsabschnitt."""
    try:
        parsed = urlsplit(url)
    except ValueError as error:
        r.add_error(f"README.md: ungültige Dokument-URL '{url}': {error}")
        return None

    if parsed.scheme != "https":
        r.add_error(f"README.md: Dokumentlink verwendet nicht https: {url}")
        return None
    if parsed.netloc != GITHUB_HOST:
        r.add_error(f"README.md: Dokumentlink hat unerwarteten Host: {url}")
        return None
    if parsed.query or parsed.fragment:
        r.add_error(f"README.md: Dokumentlink enthält unerlaubtes Query/Fragment: {url}")
        return None
    if "%" in parsed.path or "\\" in parsed.path:
        r.add_error(f"README.md: Dokumentlink enthält einen kodierten oder ungültigen Pfad: {url}")
        return None

    parts = parsed.path.split("/")
    if any(part in {".", ".."} for part in parts):
        r.add_error(f"README.md: Dokumentlink enthält Pfadtraversal: {url}")
        return None
    if len(parts) < 6 or parts[0] != "":
        r.add_error(f"README.md: Dokumentlink hat eine ungültige GitHub-Pfadform: {url}")
        return None
    if parts[1:3] != [GITHUB_OWNER, GITHUB_REPOSITORY]:
        r.add_error(f"README.md: Dokumentlink hat unerwartetes Owner/Repository: {url}")
        return None
    if parts[3] != "blob":
        r.add_error(f"README.md: Dokumentlink verwendet nicht die GitHub-blob-Ansicht: {url}")
        return None
    if parts[4] != GITHUB_CURRENT_REF:
        r.add_error(f"README.md: Dokumentlink verwendet nicht den main-Ref: {url}")
        return None

    repo_path = "/".join(parts[5:])
    if repo_path not in CANONICAL_DOCUMENT_PATHS:
        r.add_error(f"README.md: unerwarteter Dokumentpfad: {repo_path}")
        return None
    return repo_path


def _contents_endpoint(path):
    """Baut einen argument-sicheren GitHub-Contents-Endpunkt aus dem geschlossenen Pfadsatz."""
    if path not in CANONICAL_DOCUMENT_PATHS:
        raise ValueError(f"unerwarteter Dokumentpfad: {path}")
    encoded_path = "/".join(quote(part, safe="") for part in path.split("/"))
    return (
        f"repos/{GITHUB_OWNER}/{GITHUB_REPOSITORY}/contents/"
        f"{encoded_path}?ref={GITHUB_CURRENT_REF}"
    )


def check_docs_remote(root=None, gh=None, timeout=30):
    """Prüft den geschlossenen kanonischen Dokumentpfadsatz auf GitHub main."""
    if root is None:
        root = ROOT
    runner = gh or GhRunner
    r = CheckResult()
    for path in CANONICAL_DOCUMENT_PATHS:
        endpoint = _contents_endpoint(path)
        data, error = runner.api_content(endpoint, root, timeout=timeout)
        if error:
            r.add_error(f"Remote-Dokumentziel fehlt oder ist nicht prüfbar ({path}): {error}")
        elif not isinstance(data, dict):
            r.add_error(f"Remote-Dokumentziel ist kein GitHub-Contents-Dateiobjekt ({path})")
        elif data.get("type") != "file":
            r.add_error(f"Remote-Dokumentziel hat nicht type 'file' ({path})")
        elif data.get("path") != path:
            r.add_error(f"Remote-Dokumentziel hat nicht den erwarteten path ({path})")
    return r


# ═══════════════════════════════════════════════════════════════════════
# Tag-Konsistenz
# ═══════════════════════════════════════════════════════════════════════

def _git_show_commit_file(commit, rel, root):
    """Liest eine Datei aus dem Tree eines Commits. Gibt (content|None, error|None)."""
    out, err, code = GitRunner.run(["show", f"{commit}:{rel}"], root)
    if code != 0:
        return None, f"Tag-Tree '{rel}' nicht lesbar: {err[:120]}"
    return out, None


def _check_tag_citation(root, commit, version, r):
    sources = {}
    for rel in ("CITATION.cff", "CHANGELOG.md"):
        entry, error, code = GitRunner.run(["ls-tree", commit, "--", rel], root)
        match = re.fullmatch(r"100(?:644|755) blob ([0-9a-f]{40})\t" + re.escape(rel), entry)
        if code or match is None:
            r.add_error(f"Tag-Tree {rel}: regulärer Blob fehlt oder ist ungültig")
            continue
        result = subprocess.run(["git", "cat-file", "blob", match[1]], cwd=root, capture_output=True, timeout=15)
        try:
            if result.returncode:
                raise ValueError("Blob nicht lesbar")
            sources[rel] = result.stdout.decode("utf-8")
        except (ValueError, UnicodeError) as error:
            r.add_error(f"Tag-Tree {rel}: {error}")
    if len(sources) == 2:
        tag_result = CheckResult()
        release_date = _check_changelog_sections(root, version, tag_result, sources["CHANGELOG.md"])
        _check_citation_values(sources["CITATION.cff"], version, release_date, tag_result)
        r.errors.extend(f"Tag-Tree: {error}" for error in tag_result.errors)


def check_tag(root=None, tag_ref=None, expected_commit=None, verifier=None):
    """Prüft Konsistenz eines Git-Tags gegen VERSION.

    Args:
        root: Repository-Root
        tag_ref: Tag-Name. Wenn None → deterministisch v{VERSION}
        expected_commit: Erwarteter Commit-SHA. Wenn None, muss der Tag-Commit
            von HEAD (geschützte main-Historie) erreichbar sein.
        verifier: Callable(tag_ref, root) → (ok: bool, detail: str).
                  Wenn None → GitRunner.verify_signature.
    """
    if root is None:
        root = ROOT
    r = CheckResult()

    version = _check_version_release_metadata(root, r)
    if version is None or not r.ok:
        return r
    expected_tag = f"v{version}"

    # ── Tag deterministisch wählen (Greptile-Finding #1) ──
    if tag_ref is None:
        tag_ref = expected_tag
    if tag_ref != expected_tag:
        r.add_error(f"Tag-Name '{tag_ref}' entspricht nicht 'v{{VERSION}}' = '{expected_tag}'")

    # ── Tag existiert? ──
    out, err, code = GitRunner.run(["tag", "-l", tag_ref], root)
    if code != 0 or not out.strip():
        r.add_error(f"Tag '{tag_ref}' nicht gefunden")
        return r

    # ── Tag-Commit via peel (Greptile-Finding #3) ──
    tag_commit, peel_err = GitRunner.peel_to_commit(tag_ref, root)
    if peel_err:
        r.add_error(f"Tag '{tag_ref}' nicht auf Commit auflösbar: {peel_err}")
        return r

    if expected_commit is None:
        # Immutable Release-Commit-Bindung: Der Tag-Commit muss Teil der
        # geschützten main-Historie sein (von HEAD erreichbar), statt dem
        # beweglichen main-Tip zu entsprechen. Ein bereits signierter
        # Release-Tag bleibt so nach einem Workflow-only-Hotfix publizierbar,
        # während fremde/divergente Tags weiterhin blockiert werden.
        head_out, head_err, head_code = GitRunner.run(["rev-parse", "HEAD"], root)
        if head_code != 0:
            r.add_error(f"HEAD nicht auflösbar: {head_err}")
            return r
        head = head_out.strip()
        _, anc_err, anc_code = GitRunner.run(
            ["merge-base", "--is-ancestor", tag_commit, head], root
        )
        if anc_code != 0:
            r.add_error(
                f"Tag '{tag_ref}' zeigt auf {tag_commit[:12]}, "
                f"das nicht von HEAD ({head[:12]}) aus erreichbar ist"
            )
    elif tag_commit != expected_commit:
        r.add_error(f"Tag '{tag_ref}' zeigt auf {tag_commit[:12]}, erwartet {expected_commit[:12]}")

    # ── Tag-Tree-Version: Der zu veröffentlichende Tag-Inhalt muss exakt der
    # autoritativen VERSION entsprechen, nicht nur der Name v{VERSION}. Sonst
    # könnte ein signierter Tag auf einem älteren Vorfahren mit abweichenden
    # Versionsprojektionen den Release-Tag-Gate passieren.
    tag_version_out, tv_err = _git_show_commit_file(tag_commit, "VERSION", root)
    if tv_err:
        r.add_error(tv_err)
    else:
        tag_version = (
            tag_version_out[:-1] if tag_version_out.endswith("\n") else tag_version_out
        )
        if tag_version != version:
            r.add_error(
                f"Tag '{tag_ref}' Tree-VERSION ({tag_version!r}) weicht von VERSION ({version}) ab"
            )

    tag_pkg_out, tp_err = _git_show_commit_file(tag_commit, "package.json", root)
    if tp_err:
        r.add_error(tp_err)
    else:
        try:
            tag_pkg = json.loads(tag_pkg_out)
        except json.JSONDecodeError:
            r.add_error(f"Tag '{tag_ref}' Tree package.json ist kein gültiges JSON")
        else:
            if tag_pkg.get("version") != version:
                r.add_error(
                    f"Tag '{tag_ref}' Tree package.json-Version ({tag_pkg.get('version')}) "
                    f"weicht von VERSION ({version}) ab"
                )

    _check_tag_citation(root, tag_commit, version, r)

    # ── Signaturprüfung (blockierend wenn README signierten Tag verlangt) ──
    vf = verifier or GitRunner.verify_signature
    sig_ok, sig_detail = vf(tag_ref, root)
    if not sig_ok:
        r.add_error(f"Tag '{tag_ref}' Signaturprüfung fehlgeschlagen: {sig_detail[:200]}")

    return r


# ═══════════════════════════════════════════════════════════════════════
# GitHub-Release-Konsistenz
# ═══════════════════════════════════════════════════════════════════════

def check_release(root=None, tag_ref=None, gh=None, verifier=None):
    """Prüft Konsistenz eines GitHub-Releases gegen Tag und VERSION.

    Args:
        root: Repository-Root
        tag_ref: Tag-Name. Wenn None → v{VERSION}
        gh: GhRunner-artiges Objekt mit release_view(tag, root) → (dict|None, str|None).
            Wenn None → GhRunner.release_view.
        verifier: Callable(tag_ref, root) → (ok: bool, detail: str).
            Wenn None → GitRunner.verify_signature.
    """
    if root is None:
        root = ROOT
    r = CheckResult()

    version = _check_version_release_metadata(root, r)
    if version is None or not r.ok:
        return r
    expected_tag = f"v{version}"

    if tag_ref is None:
        tag_ref = expected_tag
    if tag_ref != expected_tag:
        r.add_error(f"Release-Tag '{tag_ref}' entspricht nicht 'v{{VERSION}}' = '{expected_tag}'")

    # ── Release-Daten via gh ──
    gh_runner = gh or GhRunner
    data, error = gh_runner.release_view(tag_ref, root)
    if error:
        r.add_error(error)
        return r
    if data is None:
        r.add_error(f"GitHub-Release '{tag_ref}': keine Daten")
        return r

    # ── tagName ──
    release_tag_name = data.get("tagName", "")
    if release_tag_name != tag_ref:
        r.add_error(f"Release-tagName '{release_tag_name}' != erwartet '{tag_ref}'")

    # ── Draft ──
    if data.get("isDraft", False):
        r.add_error(f"GitHub-Release '{tag_ref}' ist ein Draft — muss published sein")

    expected_prerelease = SEMVER_RE.match(version).group(4) is not None
    if data.get("isPrerelease") is not expected_prerelease:
        r.add_error(
            f"GitHub-Release '{tag_ref}' Prerelease-Flag "
            f"({data.get('isPrerelease')}) entspricht nicht VERSION ({version})"
        )

    # ── Commit-Vergleich (Greptile-Finding #4) ──
    # Peeling: lokalen Tag auf Commit auflösen
    local_commit, peel_err = GitRunner.peel_to_commit(tag_ref, root)
    if peel_err:
        r.add_error(f"Lokaler Tag '{tag_ref}' nicht auf Commit auflösbar: {peel_err}")
        return r

    _check_tag_citation(root, local_commit, version, r)
    vf = verifier or GitRunner.verify_signature
    sig_ok, sig_detail = vf(tag_ref, root)
    if not sig_ok:
        r.add_error(f"Tag '{tag_ref}' Signaturprüfung fehlgeschlagen: {sig_detail[:200]}")

    target = data.get("targetCommitish", "")
    resolved, resolve_err = _resolve_target_commitish(target, root)
    if resolve_err:
        r.add_error(f"targetCommitish '{target}' nicht auflösbar: {resolve_err}")
    elif resolved != local_commit:
        r.add_error(f"Release-targetCommitish '{target}' ({resolved[:12]}) "
                    f"weicht von Tag-Commit ({local_commit[:12]}) ab")

    return r


def _resolve_target_commitish(target, root):
    """Löst targetCommitish deterministisch auf einen Commit-SHA auf.

    Priorität:
      1. 40-stelliger Hex-SHA (direkt)
      2. refs/heads/<target>
      3. refs/remotes/origin/<target>
      4. <target> (normaler Git-Ref)

    Jede Auflösung endet mit git rev-parse ref^{commit} (Peeling).
    Gibt (sha: str, error: str|None).
    """
    if re.match(r"^[0-9a-f]{40}$", target):
        return target, None

    for ref in (f"refs/heads/{target}", f"refs/remotes/origin/{target}", target):
        out, err, code = GitRunner.run(["rev-parse", f"{ref}^{{commit}}"], root)
        if code == 0 and out.strip():
            return out.strip(), None

    return "", f"'{target}' nicht auflösbar (weder SHA, refs/heads/, refs/remotes/origin/ noch Bare-Ref)"


# ═══════════════════════════════════════════════════════════════════════
# Registry-/Release-Verifikation (Level B, live)
# ═══════════════════════════════════════════════════════════════════════

def _parse_npm_scalar(output, field, r):
    """Parst einen npm-view String oder dessen eindeutige npm-12-Liste fail-closed."""
    try:
        value = json.loads(output)
    except json.JSONDecodeError:
        r.add_error(f"npm {field} ist kein gültiges JSON")
        return None
    # npm 12 verpackt auch eine einzelne Feldantwort in eine JSON-Liste.
    if isinstance(value, list) and len(value) == 1:
        value = value[0]
    if not isinstance(value, str) or not value.strip():
        r.add_error(f"npm {field} muss ein nichtleerer String sein")
        return None
    return value


def check_registry(root=None, npm=None, gh=None):
    """Bestimmt den öffentlichen Veröffentlichungszustand live gegen die npm-Registry.

    Read-only. Liest die tatsächlich veröffentlichte `dist-tags.latest`-Version, die
    veröffentlichte Versionsliste und das aktuelle GitHub Latest Release und prüft die lokale
    `VERSION` fail-closed dagegen. Die Zielversion darf niemals ausschließlich aus dem lokalen
    `package.json` stammen und darf weder bereits veröffentlicht noch nicht größer als die
    veröffentlichte stabile Version sein.
    """
    if root is None:
        root = ROOT
    r = CheckResult()
    version = _check_version_release_metadata(root, r)
    if version is None or not r.ok:
        return r

    npm_runner = npm or NpmRunner

    latest_out, latest_err, latest_code = npm_runner.view(["dist-tags.latest"], root)
    if latest_code != 0:
        r.add_error(f"npm dist-tags.latest nicht auflösbar: {latest_err[:160]}")
        return r
    latest = _parse_npm_scalar(latest_out, "dist-tags.latest", r)
    if latest is None:
        return r
    latest_valid = _is_valid_semver(latest)
    if not latest_valid:
        r.add_error(f"npm dist-tags.latest ist kein gültiges SemVer: {latest}")

    versions_out, versions_err, versions_code = npm_runner.view(["versions"], root)
    if versions_code != 0:
        r.add_error(f"npm versions nicht auflösbar: {versions_err[:160]}")
    else:
        try:
            parsed = json.loads(versions_out)
        except json.JSONDecodeError:
            r.add_error("npm versions ist kein gültiges JSON")
        else:
            if not isinstance(parsed, list):
                r.add_error("npm versions muss eine JSON-Liste sein")
            else:
                published = [str(item) for item in parsed]
                if version in published:
                    r.add_error(f"Version {version} ist bereits auf npm veröffentlicht")

    if latest_valid and _semver_cmp(version, latest) <= 0:
        r.add_error(
            f"Version {version} ist nicht größer als die veröffentlichte npm-Version {latest}"
        )

    gh_runner = gh or GhRunner
    release_data, release_error = gh_runner.latest_release(root)
    if release_error:
        r.add_error(f"GitHub Latest Release nicht auflösbar: {release_error[:160]}")
    elif not isinstance(release_data, dict):
        r.add_error("GitHub Latest Release ist kein JSON-Objekt")
    else:
        tag_name = release_data.get("tag_name")
        if not isinstance(tag_name, str) or not tag_name:
            r.add_error("GitHub Latest Release besitzt keinen tag_name")

    return r


# ═══════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════

def main():
    if len(sys.argv) < 2:
        print("usage: python3 tools/release_check.py tree", file=sys.stderr)
        print("       python3 tools/release_check.py docs-remote", file=sys.stderr)
        print("       python3 tools/release_check.py registry", file=sys.stderr)
        print("       python3 tools/release_check.py tag [TAG_NAME] [EXPECTED_COMMIT]", file=sys.stderr)
        print("       python3 tools/release_check.py release [TAG_NAME]", file=sys.stderr)
        return STATUS_FAIL

    mode = sys.argv[1]
    if mode == "tree":
        result = check_tree()
    elif mode == "docs-remote":
        result = check_docs_remote()
    elif mode == "registry":
        result = check_registry()
    elif mode == "tag":
        tag_ref = sys.argv[2] if len(sys.argv) > 2 else None
        expected_commit = sys.argv[3] if len(sys.argv) > 3 else None
        result = check_tag(tag_ref=tag_ref, expected_commit=expected_commit)
    elif mode == "release":
        tag_ref = sys.argv[2] if len(sys.argv) > 2 else None
        result = check_release(tag_ref=tag_ref)
    else:
        print(f"unknown mode: {mode}", file=sys.stderr)
        return STATUS_FAIL

    return result.exit()


if __name__ == "__main__":
    sys.exit(main())
