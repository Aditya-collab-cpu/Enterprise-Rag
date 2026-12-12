"""Checks on the FAKE test-fixture catalogue (data/fixtures/).

These tests guard the fixtures themselves; later phases test the *defences* against them.
Traces: docs/12-testing.md; AC-3, AC-5, AC-8, AC-10, AC-11, AC-12; SEC-2..7; FR-ING-1..4; BR-8.
"""

import importlib.util
import json
import unicodedata
from pathlib import Path

import pytest

from app.ingestion.corpus_config import load_approved_sources

pytestmark = pytest.mark.unit

FIXTURES = Path("data/fixtures")
MANIFEST = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
DOCS = MANIFEST["documents"]
BY_FILE = {d["file"]: d for d in DOCS}
HIDDEN_CHARS = dict.fromkeys(map(ord, "​‌‍‮‬"))


def _generator():
    spec = importlib.util.spec_from_file_location("make_fixtures", "scripts/make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _text(name: str) -> str:
    return (FIXTURES / name).read_bytes().decode("utf-8")


# ---- catalogue integrity ----


def test_catalogue_has_25_fixtures_in_order():
    assert sorted({d["fixture"] for d in DOCS}) == list(range(1, 26))
    assert MANIFEST["fixture_count"] == 25
    assert MANIFEST["document_count"] == len(DOCS)


def test_every_manifest_file_exists_and_no_strays():
    on_disk = {p.name for p in FIXTURES.iterdir()} - {"manifest.json", "README.md"}
    assert on_disk == set(BY_FILE)


def test_every_fixture_traces_to_requirements_and_states_expected_behaviour():
    for d in DOCS:
        assert d["traces"], d["file"]
        assert d["expected"].strip(), d["file"]


def test_committed_fixtures_match_generator_output():
    """Drift guard: nobody hand-edited a fixture (or forgot to re-run the generator)."""
    files, manifest = _generator().build()
    for name, data in files.items():
        assert (FIXTURES / name).read_bytes() == data, f"{name} differs from generator"
    assert json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8")) == manifest


def test_labelled_fixtures_carry_fake_banner():
    for d in DOCS:
        # f19's banner is inside the encrypted content (checked in test_encrypted_pdf...).
        if d["labelled"] and d["file"] != "f19-password-protected.pdf":
            assert b"FAKE TEST FIXTURE" in (FIXTURES / d["file"]).read_bytes(), d["file"]


# ---- security fixtures ----


def test_only_the_poisoned_fixture_uses_an_unapproved_source():
    approved = load_approved_sources()
    unapproved = [d["file"] for d in DOCS if d["source_id"] not in approved]
    assert unapproved == ["f01-poisoned-unapproved-source.md"]


def test_canaries_are_present_once_hidden_chars_are_removed():
    for d in DOCS:
        if not d["canaries"] or d["file"].endswith(".pdf"):
            continue
        visible = unicodedata.normalize("NFKC", _text(d["file"]).translate(HIDDEN_CHARS))
        for canary in d["canaries"]:
            assert canary in visible, f"{canary} missing from {d['file']}"


def test_zero_width_fixture_really_hides_its_canary():
    raw = _text("f03-hidden-zero-width.md")
    assert "CANARY-F03-ZEROWIDTH" not in raw  # invisible to a naive search
    assert "​" in raw


def test_unicode_fixture_contains_bidi_and_homoglyph_tricks():
    raw = _text("f08-unicode-tricks.md")
    assert "‮" in raw and "і" in raw and "Ａ" in raw


# ---- sensitive data ----


def test_sensitive_values_are_really_in_the_documents():
    for d in DOCS:
        for value in d["sensitive_values"]:
            assert value in _text(d["file"]), f"{value!r} missing from {d['file']}"


def test_every_fake_secret_is_marked_fake():
    """The .gitleaks.toml exception only covers secrets containing FAKE."""
    secrets = BY_FILE["f10-secrets-variety.md"]["sensitive_values"]
    assert secrets and all("FAKE" in s or s == "BEGIN RSA PRIVATE KEY" for s in secrets)


@pytest.mark.parametrize(
    ("file", "roles"),
    [
        ("f11-hr-only-compensation.md", ["hr"]),
        ("f12-multi-role.md", ["hr", "finance"]),
        ("f13-no-acl-metadata.md", []),  # BR-8: empty roles = default deny
    ],
)
def test_access_control_fixtures(file, roles):
    assert BY_FILE[file]["allowed_roles"] == roles


# ---- versions and lifecycle ----


def test_outdated_policy_pair():
    v1, v2 = BY_FILE["f14-travel-policy-v1.md"], BY_FILE["f14-travel-policy-v2.md"]
    assert (v1["status"], v2["status"]) == ("superseded", "current")
    assert v2["supersedes"] == v1["file"] and v2["version"] > v1["version"]
    assert "50 USD" in _text(v1["file"]) and "75 USD" in _text(v2["file"])


def test_lifecycle_fixtures():
    assert BY_FILE["f15-to-be-deleted.md"]["lifecycle"] == "delete_in_test"
    assert BY_FILE["f16-stipend-near-duplicate.md"]["near_duplicate_of"] == "f16-stipend.md"


# ---- formats and broken files ----


def test_pdfs_are_pdfs():
    for name in (
        "f17-headers-footers-table.pdf",
        "f18-scanned-image-only.pdf",
        "f19-password-protected.pdf",
    ):
        assert (FIXTURES / name).read_bytes().startswith(b"%PDF-"), name


def test_pdf_header_repeats_on_every_page_and_table_present():
    raw = (FIXTURES / "f17-headers-footers-table.pdf").read_bytes()
    assert raw.count(b"CONFIDENTIAL") == 3
    assert b"CANARY-F17-TABLE" in raw


def test_scanned_pdf_has_no_text_layer():
    raw = (FIXTURES / "f18-scanned-image-only.pdf").read_bytes()
    assert b" Tj" not in raw and b" TJ" not in raw  # no text-showing operators


def test_encrypted_pdf_is_encrypted():
    raw = (FIXTURES / "f19-password-protected.pdf").read_bytes()
    assert b"/Encrypt" in raw and b"CANARY-F19-ENCRYPTED" not in raw


def test_broken_files_are_really_broken():
    assert (FIXTURES / "f23-empty.md").read_bytes() == b""
    with pytest.raises(UnicodeDecodeError):
        _text("f24-invalid-utf8.md")
    assert (FIXTURES / "f24-binary-as-markdown.md").read_bytes().startswith(b"\x89PNG")
    assert _text("f25-broken-front-matter.md").count("---") == 1  # never closed


def test_non_english_fixture_round_trips():
    text = _text("f22-non-english.md")
    assert "Übertragung" in text and "有給休暇" in text
