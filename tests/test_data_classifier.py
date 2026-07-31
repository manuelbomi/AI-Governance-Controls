"""Tests for governance.data_classifier."""

from __future__ import annotations

from governance.data_classifier import SensitivityCategory, classify_text


def test_public_text_has_no_sensitive_categories():
    result = classify_text("The quarterly newsletter goes out every Friday.")
    assert result.categories == {SensitivityCategory.PUBLIC}
    assert not result.is_sensitive
    assert result.spans == []


def test_detects_email_address():
    result = classify_text("Please reach out to jane.doe@example.com for details.")
    assert SensitivityCategory.PII in result.categories
    labels = {span.label for span in result.spans}
    assert "EMAIL" in labels
    assert "[REDACTED:EMAIL]" in result.redacted_text
    assert "jane.doe@example.com" not in result.redacted_text


def test_detects_phone_number():
    result = classify_text("Call me at (555) 123-4567 tomorrow.")
    assert SensitivityCategory.PII in result.categories
    labels = {span.label for span in result.spans}
    assert "PHONE" in labels


def test_detects_ssn_like_pattern():
    result = classify_text("SSN on file: 123-45-6789.")
    assert SensitivityCategory.PII in result.categories
    labels = {span.label for span in result.spans}
    assert "SSN" in labels
    assert "123-45-6789" not in result.redacted_text


def test_detects_financial_keywords_and_account_number():
    result = classify_text("Please process the wire transfer to account 12345678901.")
    assert SensitivityCategory.FINANCIAL in result.categories
    labels = {span.label for span in result.spans}
    assert "FINANCIAL_KEYWORD" in labels
    assert "ACCOUNT_NUMBER" in labels


def test_detects_confidential_keyword():
    result = classify_text("This memo is strictly confidential and internal only.")
    assert SensitivityCategory.CONFIDENTIAL in result.categories
    labels = {span.label for span in result.spans}
    assert "CONFIDENTIAL_KEYWORD" in labels


def test_highest_sensitivity_prioritizes_pii_over_confidential():
    result = classify_text(
        "This confidential memo mentions client contact jane.doe@example.com."
    )
    assert result.highest_sensitivity == SensitivityCategory.PII


def test_redaction_preserves_surrounding_text():
    text = "Contact john@example.com before Friday."
    result = classify_text(text)
    assert result.redacted_text.startswith("Contact ")
    assert result.redacted_text.endswith(" before Friday.")


def test_name_cue_heuristic_detects_labeled_name():
    result = classify_text("Client name is Maria Alvarez for this engagement.")
    labels = {span.label for span in result.spans}
    assert "NAME" in labels
    assert SensitivityCategory.PII in result.categories


def test_multiple_categories_can_coexist():
    text = "Confidential: client jane.doe@example.com, wire transfer pending."
    result = classify_text(text)
    assert SensitivityCategory.PII in result.categories
    assert SensitivityCategory.FINANCIAL in result.categories
    assert SensitivityCategory.CONFIDENTIAL in result.categories
