import logging, smtplib
from email.message import EmailMessage
from ..config import SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS
from ..models import Notification, AgentLog

log = logging.getLogger("notify")

class NotificationAgent:
    name = "NotificationAgent"
    def notify(self, db, email, subject, body):
        if not email: return None
        row = Notification(recipient_email=email, channel="in-app", subject=subject, body=body)
        db.add(row); db.flush()
        db.add(AgentLog(agent="NotificationAgent", action="notify",
                        detail=f"in-app (+email) -> {email}: {subject}", item_id="", match_id=""))
        log.info("[in-app] %s | %s | %s", email, subject, body)
        # email channel: real SMTP if configured, else mock logger (demo-safe)
        if SMTP_HOST:
            try:
                msg = EmailMessage(); msg["Subject"] = subject; msg["From"] = SMTP_USER or "no-reply@campus.local"
                msg["To"] = email; msg.set_content(body)
                with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as s:
                    if SMTP_USER: s.starttls(); s.login(SMTP_USER, SMTP_PASS)
                    s.send_message(msg)
                db.add(Notification(recipient_email=email, channel="email", subject=subject, body=body))
            except Exception as e:
                log.warning("SMTP failed, mock-logged: %s", e)
                db.add(Notification(recipient_email=email, channel="email(mock)", subject=subject, body=body))
        else:
            db.add(Notification(recipient_email=email, channel="email(mock)", subject=subject, body=body))
            log.info("[email-mock] to=%s subject=%s body=%s", email, subject, body)
        return row

    def match_found(self, db, lost, found, score):
        self.notify(db, lost.reporter_email, "Possible match for your lost item",
                    f"We found a possible match ({score:.0f}% confidence): '{found.title}'. "
                    "Open the app to compare and verify ownership. Your contact details stay private until verification passes.")
    def verified(self, db, lost, found):
        self.notify(db, lost.reporter_email, "Ownership verified — arrange pickup",
                    f"Your claim for '{found.title}' was verified. Check the app to pick a handover time.")
        self.notify(db, found.reporter_email, "Item verified for return",
                    f"The owner of '{found.title}' passed verification. Please coordinate handover at the security desk.")
    def handover(self, db, lost, found, code):
        self.notify(db, lost.reporter_email, "Handover scheduled",
                    f"Pickup code {code} for '{found.title}'. Show it at the desk. Never share this code.")
        self.notify(db, found.reporter_email, "Handover scheduled",
                    f"code {code} will be presented for '{found.title}'. Verify it at handover.")
