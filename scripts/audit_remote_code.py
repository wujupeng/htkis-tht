import paramiko
import os
import sys

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")

def main():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, username=USER, password=PASS)
    
    print("Reading remote server/notify.py...")
    stdin, stdout, stderr = client.exec_command("cat /home/debian/tht/server/notify.py")
    content = stdout.read().decode()
    print("-" * 20)
    print(content)
    print("-" * 20)
    
    if "s.ehlo()" in content and "SMTP_SSL" in content:
        print("CRITICAL: Found 's.ehlo()' with SMTP_SSL! This is likely the cause.")
    else:
        print("Code looks clean (no ehlo with SSL).")
        
    client.close()

if __name__ == "__main__":
    main()
