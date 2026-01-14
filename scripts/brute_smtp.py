import smtplib
from email.message import EmailMessage
import sys

HOST = "smtp.qq.com"
PORT = 465
USER = "168000537@qq.com"
PASS = "sczywkuejarmcahb"
TO = "168000537@qq.com"

def try_send(mode_name, func):
    print(f"\n=== Testing {mode_name} ===")
    try:
        m = EmailMessage()
        m["From"] = USER
        m["To"] = TO
        m["Subject"] = f"Test {mode_name}"
        m.set_content("Test body")
        
        func(m)
        print("SUCCESS")
        return True
    except Exception as e:
        print(f"FAILED: {e}")
        return False

def mode_a(m):
    # Standard: Let SMTP_SSL handle EHLO
    s = smtplib.SMTP_SSL(HOST, PORT, timeout=10)
    # s.set_debuglevel(1)
    s.login(USER, PASS)
    s.send_message(m)
    s.quit()

def mode_b(m):
    # Explicit EHLO
    s = smtplib.SMTP_SSL(HOST, PORT, timeout=10)
    s.ehlo()
    s.login(USER, PASS)
    s.send_message(m)
    s.quit()

def mode_c(m):
    # Explicit HELO
    s = smtplib.SMTP_SSL(HOST, PORT, timeout=10)
    s.helo()
    s.login(USER, PASS)
    s.send_message(m)
    s.quit()

if __name__ == "__main__":
    print("Starting brute force SMTP test...")
    if try_send("Mode A (Standard)", mode_a): sys.exit(0)
    if try_send("Mode B (Explicit EHLO)", mode_b): sys.exit(0)
    if try_send("Mode C (Explicit HELO)", mode_c): sys.exit(0)
    print("All modes failed.")
