import paramiko
import os
import sys

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", "9090")
REMOTE_DIR = os.getenv("DEPLOY_DIR", "/home/debian/tht")

FILES = [
    ("server/tasks.py", f"{REMOTE_DIR}/server/tasks.py"),
]

def main():
    print(f"Connecting to {HOST}...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, username=USER, password=PASS)
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    sftp = client.open_sftp()
    for local_rel, remote_abs in FILES:
        local_path = os.path.join(os.getcwd(), local_rel)
        print(f"Uploading {local_rel} -> {remote_abs}")
        sftp.put(local_path, remote_abs)
    sftp.close()

    print("Restarting service...")
    stdin, stdout, stderr = client.exec_command("sudo -S -k systemctl restart temperature.service")
    stdin.write(ROOT_PASS + "\n")
    stdin.flush()
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err:
        print(f"STDERR: {err}")

    print("Verifying status...")
    stdin, stdout, stderr = client.exec_command("systemctl status temperature.service")
    print(stdout.read().decode())
    
    client.close()

if __name__ == "__main__":
    main()
