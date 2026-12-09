import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from senders.email_sender import EmailSender


def _config(**overrides):
    config = {
        "NOTIFICATION_MODE": "real",
        "SMTP_HOST": "smtp.example.com",
        "SMTP_PORT": 587,
        "SMTP_USER": "notifications@example.com",
        "SMTP_PASSWORD": "app-password",
        "SMTP_FROM": "notifications@example.com",
    }
    config.update(overrides)
    return config


def test_real_mode_sends_email_over_starttls_with_authentication():
    with patch("senders.email_sender.smtplib.SMTP") as smtp_factory:
        smtp = smtp_factory.return_value.__enter__.return_value

        EmailSender(_config()).send(
            "customer@example.com", "Delivery update", "Your parcel was delivered."
        )

    smtp_factory.assert_called_once_with("smtp.example.com", 587, timeout=20)
    smtp.starttls.assert_called_once()
    smtp.login.assert_called_once_with(
        "notifications@example.com", "app-password"
    )
    message = smtp.send_message.call_args.args[0]
    assert message["From"] == "notifications@example.com"
    assert message["To"] == "customer@example.com"
    assert message["Subject"] == "Delivery update"
    assert message.get_content().strip() == "Your parcel was delivered."


def test_real_mode_rejects_missing_smtp_host_or_sender():
    for missing in ("SMTP_HOST", "SMTP_FROM"):
        config = _config(**{missing: ""})
        with pytest.raises(ValueError, match="SMTP_HOST et SMTP_FROM"):
            EmailSender(config).send("customer@example.com", "Subject", "Body")


def test_real_mode_requires_password_when_smtp_user_is_set():
    with pytest.raises(ValueError, match="SMTP_PASSWORD"):
        EmailSender(_config(SMTP_PASSWORD="")).send(
            "customer@example.com", "Subject", "Body"
        )


def test_real_mode_removes_grouping_whitespace_from_app_password():
    with patch("senders.email_sender.smtplib.SMTP") as smtp_factory:
        EmailSender(_config(SMTP_PASSWORD="app\u00a0password")).send(
            "customer@example.com", "Subject", "Body"
        )

    smtp = smtp_factory.return_value.__enter__.return_value
    smtp.login.assert_called_once_with("notifications@example.com", "apppassword")


def test_mock_mode_does_not_connect_to_smtp():
    with patch("senders.email_sender.smtplib.SMTP") as smtp_factory:
        EmailSender(_config(NOTIFICATION_MODE="mock")).send(
            "customer@example.com", "Subject", "Body"
        )

    smtp_factory.assert_not_called()
