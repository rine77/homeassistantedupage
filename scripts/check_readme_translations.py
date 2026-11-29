#!/usr/bin/env python3
"""Check localized READMEs against the English source.

Run from any directory with Python 3; no third-party packages are required.
The source blob is the Git SHA-1 of README.md without the language selector.
When updating translations, record the source commit and the new source blob.
A matching blob and structural checks do not establish translation accuracy;
review the translated prose separately.

This validator targets the Markdown conventions used by these READMEs:
ATX headings, triple-backtick fences and simple inline links.
"""

from collections import Counter
import hashlib
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {
    "en": ("English", "README.md"),
    "sk": ("Slovenčina", "README.sk.md"),
    "pl": ("Polski", "README.pl.md"),
    "de": ("Deutsch", "README.de.md"),
}
FENCES = re.compile(r"^```[^\n]*\n.*?^```[ \t]*$", re.MULTILINE | re.DOTALL)
HEADINGS = re.compile(r"^(#{1,6}) (.+)$", re.MULTILINE)
INLINE = re.compile(r"`([^`\n]+)`")
LINKS = re.compile(r"\]\(([^)\s]+)\)")
METADATA = re.compile(
    r"\A<!--\nTranslation: (?P<language>[a-z]{2})\nSource: README\.md\n"
    r"Source commit: (?P<commit>[0-9a-f]{7,40})\n"
    r"Source blob: (?P<blob>[0-9a-f]{40})\n-->\n\n"
)


def language_selector(active: str) -> str:
    """Return the common navigation with only the active language in bold."""
    items = []
    for language, (name, filename) in LANGUAGES.items():
        if language == active:
            items.append(f"  <b>{name}</b>")
        else:
            items.append(f'  <a href="{filename}">{name}</a>')
    return '<p align="center">\n' + " |\n".join(items) + "\n</p>\n\n"


def git_blob(text: str) -> str:
    data = text.encode("utf-8")
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def without_fences(text: str) -> str:
    return FENCES.sub("", text)


def heading_slug(title: str) -> str:
    """GitHub-style anchors for the plain headings used in these files."""
    return re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")


def anchor_positions(text: str) -> list[int]:
    prose = without_fences(text)
    anchors = [heading_slug(title) for _, title in HEADINGS.findall(prose)]
    if len(set(anchors)) != len(anchors):
        raise ValueError("duplicate heading anchors are not supported")
    positions = []
    for link in LINKS.findall(prose):
        if link.startswith("#"):
            anchor = link[1:]
            if anchor not in anchors:
                raise ValueError(f"unresolved heading link: {link}")
            positions.append(anchors.index(anchor))
    return positions


def external_links(text: str) -> Counter:
    """Exclude translated heading links and links back to the English README."""
    return Counter(
        link
        for link in LINKS.findall(text)
        if not link.startswith("#") and link != "README.md"
    )


def section_signature(text: str) -> list[tuple]:
    """Compare heading levels, literals, links and list/table sizes by section."""
    prose = without_fences(text)
    sections = HEADINGS.split(prose)
    result = []
    for level, _title, body in zip(sections[1::3], sections[2::3], sections[3::3]):
        result.append((
            len(level),
            Counter(INLINE.findall(body)),
            external_links(body),
            len(re.findall(r"^[ \t]*[-+*] ", body, re.MULTILINE)),
            len(re.findall(r"^[ \t]*\d+\. ", body, re.MULTILINE)),
            len(re.findall(r"^\|.*\|$", body, re.MULTILINE)),
        ))
    return result


def validate() -> int:
    errors = []
    try:
        english = (ROOT / LANGUAGES["en"][1]).read_text(encoding="utf-8")
        selector = language_selector("en")
        if english.count(selector) != 1:
            raise ValueError("missing or incorrect English language selector")
        source = english.replace(selector, "", 1)
        blob = git_blob(source)
        examples = FENCES.findall(source)
        if len(re.findall(r"^```", source, re.MULTILINE)) != 2 * len(examples):
            raise ValueError("unbalanced or unsupported English code fences")
        source_prose = without_fences(source)
        positions = anchor_positions(source)
        signature = section_signature(source)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"README.md: {exc}", file=sys.stderr)
        return 1

    for language, (_, filename) in LANGUAGES.items():
        if language == "en":
            continue
        file_errors = []
        try:
            text = (ROOT / filename).read_text(encoding="utf-8")
            metadata = METADATA.match(text)
            if not metadata or metadata["language"] != language:
                file_errors.append("missing or invalid translation metadata")
            elif metadata["blob"] != blob:
                file_errors.append("English source changed; update translation and source metadata")

            selector = language_selector(language)
            if text.count(selector) != 1:
                file_errors.append("missing or incorrect language selector")
            text = text.replace(selector, "", 1)
            if FENCES.findall(text) != examples:
                file_errors.append("fenced code examples differ from English")
            if len(re.findall(r"^```", text, re.MULTILINE)) != 2 * len(examples):
                file_errors.append("unbalanced or unsupported code fences")
            prose = without_fences(text)
            if Counter(INLINE.findall(prose)) != Counter(INLINE.findall(source_prose)):
                file_errors.append("inline code differs from English")
            if external_links(prose) != external_links(source_prose):
                file_errors.append("Markdown link destinations differ from English")
            if Counter(re.findall(r'(?:href|src)="([^"]+)"', prose)) != Counter(
                re.findall(r'(?:href|src)="([^"]+)"', source_prose)
            ):
                file_errors.append("HTML link or image destinations differ from English")
            if section_signature(text) != signature:
                file_errors.append("section structure, lists, tables, literals or links differ")
            if anchor_positions(text) != positions:
                file_errors.append("heading links point to different sections")
        except (OSError, UnicodeError, ValueError) as exc:
            file_errors.append(str(exc))

        if file_errors:
            errors.extend(f"{filename}: {error}" for error in file_errors)
        else:
            print(f"{filename}: OK ({len(signature)} headings, {len(examples)} code blocks)")

    if errors:
        print("\n".join(errors), file=sys.stderr)
        print(f"Current English source blob: {blob}", file=sys.stderr)
        return 1
    print(f"All README translations passed. Source blob: {blob}")
    return 0


if __name__ == "__main__":
    sys.exit(validate())
