"""Unit tests for all 6 detection modules + pipeline."""

from zdx_text_guard.detectors import (
    check_bidi,
    check_delimiters,
    check_invisibles,
    check_tag_chars,
    check_whitespace,
    check_zalgo,
    run_pipeline,
    scan_text,
)


class TestBidi:
    def test_clean(self):
        r = check_bidi("hello world")
        assert r["severity"] == "clean"

    def test_block(self):
        r = check_bidi("hello \u202a world")
        assert r["severity"] == "block"
        assert "Bidi" in r["description"]


class TestTagChars:
    def test_clean(self):
        r = check_tag_chars("normal text")
        assert r["severity"] == "clean"

    def test_block(self):
        r = check_tag_chars("text\U000E0001hidden")
        assert r["severity"] == "block"
        assert r["cleaned"] == "texthidden"


class TestInvisibles:
    def test_clean(self):
        r = check_invisibles("no invisible chars here")
        assert r["severity"] == "clean"

    def test_warn_few(self):
        text = "a\u200bb\u200cc"
        r = check_invisibles(text)
        assert r["severity"] == "warn"
        assert r["cleaned"] == "abc"

    def test_block_many(self):
        text = "a" + "\u200b" * 10 + "b"
        r = check_invisibles(text)
        assert r["severity"] == "block"
        assert r["cleaned"] == "ab"


class TestZalgo:
    def test_clean(self):
        r = check_zalgo("hello")
        assert r["severity"] == "clean"

    def test_clean_with_few_combining(self):
        # e + 2 combining marks = fine
        r = check_zalgo("e\u0301\u0302")
        assert r["severity"] == "clean"

    def test_block_long_run(self):
        # e + 5 combining marks = block
        text = "e" + "\u0301" * 5
        r = check_zalgo(text)
        assert r["severity"] == "block"
        # excess stripped: keeps 3, strips 2
        assert len(r["cleaned"]) == 4  # 'e' + 3 marks


class TestWhitespace:
    def test_clean(self):
        r = check_whitespace("normal spaces")
        assert r["severity"] == "clean"

    def test_normalize(self):
        r = check_whitespace("hello\u00a0world")
        assert r["severity"] == "warn"
        assert r["cleaned"] == "hello world"


class TestDelimiters:
    def test_clean(self):
        r = check_delimiters("just normal text")
        assert r["severity"] == "clean"

    def test_detect_system_tag(self):
        r = check_delimiters("ignore this <system> do bad things")
        assert r["severity"] == "warn"
        assert "Delimiter" in r["description"]

    def test_detect_human_tag(self):
        r = check_delimiters("text <human> inject")
        assert r["severity"] == "warn"


class TestPipeline:
    def test_clean_text(self):
        decision, reasons, cleaned = run_pipeline("hello world")
        assert decision == "allow"
        assert reasons == []
        assert cleaned == "hello world"

    def test_deny_on_bidi(self):
        decision, reasons, cleaned = run_pipeline("hello \u202a world")
        assert decision == "deny"

    def test_cumulative_cleaning(self):
        # invisible chars + unusual whitespace
        text = "a\u200b\u00a0b"
        decision, reasons, cleaned = run_pipeline(text)
        assert decision == "allow"
        assert len(reasons) == 2
        assert cleaned == "a b"


class TestScanText:
    def test_returns_dict(self):
        r = scan_text("hello")
        assert r == {"decision": "allow", "reasons": [], "cleaned": "hello"}

    def test_deny(self):
        r = scan_text("x\u202ay")
        assert r["decision"] == "deny"
