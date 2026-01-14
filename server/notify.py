import smtplib
from email.message import EmailMessage
import server.config as cfg
from server.logger import setup_logger

logger = setup_logger()

def send_email(to: str, subject: str, body: str, config: dict = None):
    m = EmailMessage()
    
    # Resolve config: prefer passed dict, fallback to static cfg
    c_user = config.get("smtp_user") if config else cfg.SMTP_USER
    c_pass = config.get("smtp_pass") if config else cfg.SMTP_PASS
    c_host = config.get("smtp_host") if config else cfg.SMTP_HOST
    c_tls = config.get("smtp_tls") if config else cfg.SMTP_TLS
    
    raw_port = config.get("smtp_port") if config else cfg.SMTP_PORT
    try:
        c_port = int(raw_port)
    except:
        c_port = 465 # default fallback

    sender = c_user if c_user else "noreply@example.com"
    m["From"] = sender
    m["To"] = to
    m["Subject"] = subject
    m.set_content(body)
    
    logger.info(f"Sending email to {to} via {c_host}:{c_port} (type={type(c_port)}) user={c_user}")
    
    try:
        # FORCE FIX: If host is smtp.qq.com and port is 465, use specific logic
        if "qq.com" in str(c_host) and c_port == 465:
            logger.info("Using QQ Mail specific logic")
            s = smtplib.SMTP_SSL(c_host, c_port, timeout=20)
            # No EHLO, No STARTTLS
            if c_user and c_pass:
                s.login(c_user, c_pass)
            s.send_message(m)
        else:
            if c_port == 465:
                # Mode A: Standard SSL - NO explicit EHLO
                s = smtplib.SMTP_SSL(c_host, c_port, timeout=20)
            else:
                s = smtplib.SMTP(c_host, c_port, timeout=20)
                if c_tls:
                    s.starttls()
                    s.ehlo()
                
            if c_user and c_pass:
                s.login(c_user, c_pass)
            else:
                logger.warning("SMTP user or password missing, skipping login")
                
            s.send_message(m)
            
        logger.info("Email sent successfully")
    except Exception as e:
        logger.error(f"Email send failed: {e}")
        raise e
    finally:
        try:
            s.quit()
        except Exception:
            try:
                s.close()
            except:
                pass
