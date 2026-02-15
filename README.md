# zdx-text-guard

Unicode and delimiter injection detection for Claude Code hooks.

Detects 6 categories of suspicious text manipulation:

1. **Bidi overrides** (U+202A-U+202E) — block
2. **Unicode tag characters** (U+E0001-U+E007F) — block
3. **Zero-width / invisibles** — block if >5, else warn + strip
4. **Zalgo (combining marks)** — block if run >3 or total >20, else strip
5. **Unusual whitespace** — warn + normalize to ASCII space
6. **Delimiter injection** (`<system>`, `<human>`, etc.) — warn

## Install

```bash
pip install zdx-text-guard
```

Or from source:

```bash
pip install -e /path/to/zdx-text-guard
```

## Claude Code Hook Setup

```bash
# Install hooks into ~/.claude/
zdx-text-guard install

# Toggle on/off without removing config
zdx-text-guard enable
zdx-text-guard disable

# Remove hooks entirely
zdx-text-guard uninstall
```

## Standalone Scan

```bash
# Scan a string
zdx-text-guard scan "hello world"

# Scan from stdin
echo "suspicious text" | zdx-text-guard scan -
```

Exit code 0 = allow, 1 = deny.

## Python API

```python
from zdx_text_guard import scan_text

result = scan_text("hello world")
# {"decision": "allow", "reasons": [], "cleaned": "hello world"}
```

Or use the lower-level pipeline:

```python
from zdx_text_guard import run_pipeline

decision, reasons, cleaned = run_pipeline(text)
```

## No Dependencies

Stdlib only. Requires Python 3.9+.
