import paramiko
import os
import sys

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", "9090")

# New email config
SMTP_USER = "168000537@qq.com"
SMTP_PASS = "sczywkuejarmcahb"

def run(client, cmd, sudo=False):
    if sudo:
        cmd = f"sudo -S -k {cmd}"
    stdin, stdout, stderr = client.exec_command(cmd)
    if sudo:
        stdin.write(ROOT_PASS + "\n")
        stdin.flush()
    return stdout.read().decode(), stderr.read().decode()

def main():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, username=USER, password=PASS)
    except Exception as e:
        print(f"Connect failed: {e}")
        return

    print("Updating /etc/temperature.env...")
    # Read existing env
    out, _ = run(client, "cat /etc/temperature.env", sudo=True)
    new_lines = []
    seen_keys = set()
    
    # Update or append keys
    updates = {
        "SMTP_USER": SMTP_USER,
        "SMTP_PASS": SMTP_PASS,
        "SMTP_HOST": "smtp.qq.com",
        "SMTP_PORT": "465",
        "SMTP_TLS": "1",
        "EMAIL_ENABLE": "1",
        "ALERT_EMAIL": SMTP_USER # Default alert to self
    }

    for line in out.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            k = k.strip()
            if k in updates:
                new_lines.append(f"{k}={updates[k]}")
                seen_keys.add(k)
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)
    
    for k, v in updates.items():
        if k not in seen_keys:
            new_lines.append(f"{k}={v}")

    new_content = "\n".join(new_lines)
    
    # Write back
    sftp = client.open_sftp()
    f = sftp.file("/tmp/temp.env", "w")
    f.write(new_content)
    f.close()
    sftp.close()
    
    run(client, "cp /tmp/temp.env /etc/temperature.env", sudo=True)
    
    print("Restarting service...")
    run(client, "systemctl restart temperature.service", sudo=True)
    
    print("Done. Service restarted with new credentials.")
    client.close()

if __name__ == "__main__":
    main()
