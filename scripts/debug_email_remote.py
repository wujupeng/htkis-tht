import smtplib
from email.message import EmailMessage
import sys

SMTP_HOST = "smtp.qq.com"
SMTP_PORT = 465
SMTP_USER = "168000537@qq.com"
SMTP_PASS = "sczywkuejarmcahb"
TO_EMAIL = "168000537@qq.com"

def test():
    print(f"Connecting to {SMTP_HOST}:{SMTP_PORT}...")
    try:
        m = EmailMessage()
        m["From"] = SMTP_USER
        m["To"] = TO_EMAIL
        m["Subject"] = "Test Email from THT"
        m.set_content("This is a test email sent from the remote server diagnostic script.")

        s = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=10)
        print("Connected. Logging in...")
        s.login(SMTP_USER, SMTP_PASS)
        print("Logged in. Sending...")
        s.send_message(m)
        s.quit()
        print("SUCCESS: Email sent.")
    except Exception as e:
        print(f"FAILURE: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test()
