"""Core detection modules — pure functions, no I/O, no external deps.

6 detection categories:
1. Bidi overrides          -> block
2. Unicode tag characters  -> block
3. Zero-width / invisibles -> block if >5, else warn+strip
4. Zalgo (combining marks) -> block if run >3 or total >20, else strip
5. Unusual whitespace      -> warn+normalize
6. Delimiter injection     -> warn (detect only)
"""

import re
import unicodedata


def _result(severity, description, cleaned):
    return {"severity": severity, "description": description, "cleaned": cleaned}


# ---------------------------------------------------------------------------
# Module 1: Bidi overrides (U+202A-U+202E)
# ---------------------------------------------------------------------------

_BIDI_RE = re.compile("[\u202a-\u202e]")


def check_bidi(text):
    matches = _BIDI_RE.findall(text)
    if matches:
        codepoints = [f"U+{ord(c):04X}" for c in matches]
        return _result(
            "block",
            f"Bidi override chars detected ({len(matches)}): {codepoints[:10]}",
            text,
        )
    return _result("clean", "", text)


# ---------------------------------------------------------------------------
# Module 2: Unicode tag characters (U+E0001-U+E007F)
# ---------------------------------------------------------------------------


def check_tag_chars(text):
    found = []
    stripped = []
    for i, ch in enumerate(text):
        cp = ord(ch)
        if 0xE0001 <= cp <= 0xE007F:
            found.append(i)
        else:
            stripped.append(ch)
    if found:
        return _result(
            "block",
            f"Unicode tag chars detected ({len(found)}) at positions {found[:20]}",
            "".join(stripped),
        )
    return _result("clean", "", text)


# ---------------------------------------------------------------------------
# Module 3: Zero-width + invisibles (expanded set)
# ---------------------------------------------------------------------------

_INVISIBLE_CHARS = frozenset(
    [
        "\u200b",  # ZWSP
        "\u200c",  # ZWNJ
        "\u200d",  # ZWJ
        "\u2060",  # Word Joiner
        "\ufeff",  # BOM / ZWNBSP
        "\u2800",  # Braille blank
        "\u3164",  # Hangul filler
        "\u115f",  # Hangul Choseong filler
        "\u180e",  # Mongolian vowel separator
    ]
)


def check_invisibles(text):
    positions = []
    out = []
    for i, ch in enumerate(text):
        if ch in _INVISIBLE_CHARS:
            positions.append(i)
        else:
            out.append(ch)
    count = len(positions)
    if count == 0:
        return _result("clean", "", text)
    cleaned = "".join(out)
    if count > 5:
        return _result(
            "block",
            f"Invisible chars detected ({count}) at positions {positions[:20]} — potential stego",
            cleaned,
        )
    return _result(
        "warn",
        f"Invisible chars detected ({count}) at positions {positions[:20]} — stripped",
        cleaned,
    )


# ---------------------------------------------------------------------------
# Module 4: Excessive combining marks (zalgo)
# ---------------------------------------------------------------------------


def check_zalgo(text):
    total_combining = 0
    max_run = 0
    current_run = 0
    out = []
    excess_stripped = 0

    for ch in text:
        cat = unicodedata.category(ch)
        if cat.startswith("M"):  # Mark (combining)
            total_combining += 1
            current_run += 1
            if current_run <= 3:
                out.append(ch)
            else:
                excess_stripped += 1
        else:
            if current_run > max_run:
                max_run = current_run
            current_run = 0
            out.append(ch)

    # Final run check
    if current_run > max_run:
        max_run = current_run

    if max_run == 0 and total_combining == 0:
        return _result("clean", "", text)

    cleaned = "".join(out)

    if max_run > 3 or total_combining > 20:
        return _result(
            "block",
            f"Zalgo detected: max combining run={max_run}, total={total_combining} — stripped excess",
            cleaned,
        )
    return _result("clean", "", text)


# ---------------------------------------------------------------------------
# Module 5: Unusual whitespace
# ---------------------------------------------------------------------------

_UNUSUAL_WHITESPACE = frozenset(
    [
        "\u00a0",  # NBSP
        "\u2000",  # En Quad
        "\u2001",  # Em Quad
        "\u2002",  # En Space
        "\u2003",  # Em Space
        "\u2004",  # Three-per-em space
        "\u2005",  # Four-per-em space
        "\u2006",  # Six-per-em space
        "\u2007",  # Figure space
        "\u2008",  # Punctuation space
        "\u2009",  # Thin space
        "\u200a",  # Hair space
        "\u202f",  # Narrow NBSP
        "\u205f",  # Medium mathematical space
        "\u3000",  # Ideographic space
    ]
)


def check_whitespace(text):
    count = 0
    out = []
    for ch in text:
        if ch in _UNUSUAL_WHITESPACE:
            count += 1
            out.append(" ")
        else:
            out.append(ch)
    if count == 0:
        return _result("clean", "", text)
    return _result(
        "warn",
        f"Unusual whitespace normalized ({count} chars replaced with ASCII space)",
        "".join(out),
    )


# ---------------------------------------------------------------------------
# Module 6: Delimiter injection
# ---------------------------------------------------------------------------

_DELIMITER_PATTERNS = [
    re.compile(r"<\s*system\s*>", re.IGNORECASE),
    re.compile(r"<\s*/\s*system\s*>", re.IGNORECASE),
    re.compile(r"<\s*human\s*>", re.IGNORECASE),
    re.compile(r"<\s*/\s*human\s*>", re.IGNORECASE),
    re.compile(r"<!--\s*system", re.IGNORECASE),
    re.compile(r"---\s*system", re.IGNORECASE),
]


def check_delimiters(text):
    found = []
    for pat in _DELIMITER_PATTERNS:
        for m in pat.finditer(text):
            found.append(m.group())
    if found:
        return _result(
            "warn",
            f"Delimiter injection patterns detected: {found[:10]}",
            text,
        )
    return _result("clean", "", text)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

MODULES = [
    check_bidi,
    check_tag_chars,
    check_invisibles,
    check_zalgo,
    check_whitespace,
    check_delimiters,
]


def run_pipeline(text):
    """Run all modules cumulatively. Returns (decision, reasons, cleaned_text)."""
    decision = "allow"
    reasons = []
    current = text

    for mod in MODULES:
        r = mod(current)
        if r["severity"] == "block":
            decision = "deny"
            reasons.append(r["description"])
        elif r["severity"] == "warn":
            reasons.append(r["description"])
        current = r["cleaned"]

    return decision, reasons, current


def scan_text(text):
    """Convenience wrapper returning a dict."""
    decision, reasons, cleaned = run_pipeline(text)
    return {"decision": decision, "reasons": reasons, "cleaned": cleaned}
