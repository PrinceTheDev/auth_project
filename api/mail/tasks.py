from __future__ import annotations
from celery import shared_task
import smtplib
import logging

from django.conf import settings

from includes.helpers.mailer import EmailService


logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
    auto_retry_for=(smtplib.SMTPException, OSError),
)
def send_email_task(self, subject, template_name, context, to_emails, **kwargs):
    """
    Celery wrapper to send emails asynchronously
    """

    logger.info("send_email_task starting. to=%s, subject=%s", to_emails, subject)

    if not getattr(settings, "EMAILS_ENABLED", True):
        logger.info("EMAILS_ENABLED is false, skipping send_email_task")
        return {"skipped": True}

    try:
        EmailService.send_email(
            subject=subject,
            template_name=template_name,
            context=context,
            to_emails=to_emails,
            fail_silently=False,
            **kwargs,
        )
        logger.info(
            "send_email_task completed successfully. to=%s, subject=%s",
            to_emails,
            subject,
        )
        return {"status": "sent", "to": to_emails}
    except Exception:
        logger.exception(
            "send_email_task failed. to=%s, subject=%s", to_emails, subject
        )
        raise
