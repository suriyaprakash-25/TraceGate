from app.security.redaction import (
    redact_data,
    redact_evidence_record,
    redact_text,
    redact_text_with_stats,
)


def test_redacts_api_keys_and_tokens():
    samples = [
        "Failed request using sk-proj1234567890abcdef123456",
        "Google key AIzaSyD1234567890abcdefghijklmno",
        "AWS key AKIAIOSFODNN7EXAMPLE leaked",
        "GitHub ghp_1234567890abcdefghijklmnopqrstuv",
        "Slack token xoxb-1234567890-abcdef123456",
        "JWT eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
    ]
    for sample in samples:
        redacted = redact_text(sample)
        assert "[REDACTED_" in redacted
        assert "sk-proj1234567890abcdef123456" not in redacted
        assert "AIzaSyD1234567890abcdefghijklmno" not in redacted
        assert "AKIAIOSFODNN7EXAMPLE" not in redacted
        assert "ghp_1234567890abcdefghijklmnopqrstuv" not in redacted
        assert "xoxb-1234567890-abcdef123456" not in redacted
        assert "dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U" not in redacted


def test_redacts_bearer_tokens_and_preserves_context():
    text = "HTTP 401 Authorization: Bearer secret_token_value_12345 on /v1/orders"
    redacted, counts = redact_text_with_stats(text)
    assert "secret_token_value_12345" not in redacted
    assert "Authorization: Bearer [REDACTED_BEARER_TOKEN]" in redacted
    assert "HTTP 401" in redacted
    assert "on /v1/orders" in redacted
    assert counts["bearer_token"] == 1


def test_redacts_private_key_block():
    text = (
        "Config error:\n"
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEAt0fakekeydata\n"
        "-----END RSA PRIVATE KEY-----\n"
        "Pipeline stopped."
    )
    redacted, counts = redact_text_with_stats(text)
    assert "MIIEowIBAAKCAQEAt0fakekeydata" not in redacted
    assert "[REDACTED_PRIVATE_KEY]" in redacted
    assert "Config error:" in redacted
    assert "Pipeline stopped." in redacted
    assert counts["private_key"] == 1


def test_redacts_database_connection_strings():
    text = "Cannot connect to postgresql://admin:SuperP4ss!@db.internal:5432/prod_db"
    redacted, counts = redact_text_with_stats(text)
    assert "admin:SuperP4ss!" not in redacted
    assert "SuperP4ss!" not in redacted
    assert "postgresql://[REDACTED_CONNECTION_STRING]@db.internal:5432/prod_db" in redacted
    assert counts["connection_string"] == 1


def test_redacts_credential_assignments():
    text = 'DB init failed password="mySecretPassword1" api_key=abc123def456 secret=topsecret'
    redacted = redact_text(text)
    assert "mySecretPassword1" not in redacted
    assert "abc123def456" not in redacted
    assert "topsecret" not in redacted
    assert 'password="[REDACTED_PASSWORD]"' in redacted
    assert "api_key=[REDACTED_API_KEY]" in redacted
    assert "secret=[REDACTED_SECRET]" in redacted


def test_redacts_conservative_pii_email_and_phone():
    text = "Contact alice.smith@example.com or +1 (415) 555-0199 / 415-555-0142 for rerun"
    redacted, counts = redact_text_with_stats(text)
    assert "alice.smith@example.com" not in redacted
    assert "415" not in redacted
    assert "[REDACTED_EMAIL]" in redacted
    assert redacted.count("[REDACTED_PHONE]") == 2
    assert counts["email"] == 1
    assert counts["phone"] == 2


def test_avoids_false_positives_on_operational_values():
    text = (
        "Incident INC-001 at 2026-12-20T10:42:00Z failed in customer_etl "
        "run_id=550e8400-e29b-41d4-a716-446655440000 host=10.0.12.45 "
        "version=2.4.1 epoch=1703068920 token_count=128"
    )
    redacted, counts = redact_text_with_stats(text)
    assert redacted == text
    assert counts == {}


def test_redact_data_and_evidence_record_do_not_mutate_input():
    original = {
        "evidence_id": "EV-0001",
        "source_type": "application_log",
        "source_name": "logs",
        "observation": "Login failed for bob@example.com with password=hunter2",
        "metadata": {
            "component": "auth_service",
            "details": ["token=xyz987654", {"nested": "ok"}],
        },
    }
    redacted = redact_evidence_record(original)

    assert "hunter2" in original["observation"]
    assert "hunter2" not in redacted["observation"]
    assert "bob@example.com" not in redacted["observation"]
    assert "xyz987654" not in redacted["metadata"]["details"][0]
    assert redacted["metadata"]["redacted"] is True
    assert redacted["metadata"]["redaction_counts"]["password"] == 1
    assert redacted["metadata"]["redaction_counts"]["email"] == 1
    assert redacted["metadata"]["redaction_counts"]["token"] == 1

    # Double-redacting is idempotent.
    second_pass, second_counts = redact_data(redacted["observation"])
    assert second_pass == redacted["observation"]
    assert second_counts == {}
