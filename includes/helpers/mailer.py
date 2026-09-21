import logging
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings as dj_settings

logger = logging.getLogger(__name__)


class EmailService:
    @staticmethod
    def send_email(
        subject,
        template_name,
        context,
        to_emails,
        from_email=None,
        cc_emails=None,
        bcc_emails=None,
        reply_to=None,
        attachments=None,
        fail_silently=False,
    ):
        """
        Send an email with HTML and plain text alternatives using templates.

        Args:
            subject (str): Email subject
            template_name (str): Base name of the template (without extension)
            context (dict): Context data for template rendering
            to_emails (list): List of recipient email addresses
            from_email (str, optional): Sender email address
            cc_emails (list, optional): List of CC email addresses
            bcc_emails (list, optional): List of BCC email addresses
            reply_to (list, optional): List of reply-to email addresses
            attachments (list, optional): List of attachment tuples (filename, content, mimetype)
            fail_silently (bool): Whether to suppress exceptions

        Returns:
            bool: True if email was sent successfully, False otherwise
        """

        try:
            from_email = from_email or getattr(dj_settings, "DEFAULT_FROM_EMAIL", None)
            if not from_email:
                raise ValueError(
                    "No sender email provided and DEFAULT_FROM_EMAIL not set in settings"
                )

            html_content = render_to_string(template_name, context)

            text_content = strip_tags(html_content)

            msg = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=from_email,
                to=to_emails,
                cc=cc_emails,
                bcc=bcc_emails,
                reply_to=reply_to,
            )

            msg.attach_alternative(html_content, "text/html")

            if attachments:
                for attachment in attachments:
                    msg.attach(*attachment)

            msg.send(fail_silently=fail_silently)

            logger.info(
                f"Email sent successfully to {to_emails} with subject '{subject}'"
            )
            return True
        except Exception as e:
            logger.error(
                f"Failed to send email to {to_emails}: {str(e)}", exc_info=True
            )
            if not fail_silently:
                raise
            return False

    @classmethod
    def send_bulk_emails(
        cls,
        subject,
        template_name,
        contexts_and_recipients,
        from_email=None,
        cc_emails=None,
        bcc_emails=None,
        reply_to=None,
        fail_silently=False,
    ):
        """
        Send bulk emails with personalized content for each recipient.

        Args:
            subject (str): Email subject (can contain template variables)
            template_name (str): Base name of the template
            contexts_and_recipients (list): List of tuples (context_dict, recipient_email)
            from_email (str, optional): Sender email address
            fail_silently (bool): Whether to suppress exceptions

        Returns:
            tuple: (success_count, failure_count)
        """

        success_count = 0
        failure_count = 0

        for context, recipient_email in contexts_and_recipients:
            try:
                current_context = context.copy()
                current_context["recipient_email"] = recipient_email

                personalized_subject = subject.format(**current_context)

                if cls.send_email(
                    subject=personalized_subject,
                    template_name=template_name,
                    context=current_context,
                    to_emails=[recipient_email],
                    from_email=from_email,
                    cc_emails=cc_emails,
                    bcc_emails=bcc_emails,
                    reply_to=reply_to,
                    fail_silently=fail_silently,
                ):
                    success_count += 1
                else:
                    failure_count += 1

            except Exception as e:
                logger.error(
                    f"Failed to send email to {recipient_email}: {str(e)}",
                )
                failure_count += 1
                if not fail_silently:
                    raise

        logger.info(
            f"Bulk email sending completed: {success_count} succeeded, {failure_count} failed."
        )

        return success_count, failure_count
