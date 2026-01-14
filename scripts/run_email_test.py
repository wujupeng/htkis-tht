import paramiko
import os
import sys

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")

def main():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, username=USER, password=PASS)
    except Exception as e:
        print(f"Connect failed: {e}")
        return

    sftp = client.open_sftp()
    local_path = os.path.join("scripts", "debug_email_remote.py")
    remote_path = "/tmp/debug_email.py"
    sftp.put(local_path, remote_path)
    sftp.close()

    print(f"Running {remote_path} on {HOST}...")
    stdin, stdout, stderr = client.exec_command(f"python3 {remote_path}")
    print(stdout.read().decode())
    err = stderr.read().decode()
    if err:
        print(f"STDERR: {err}")
    
    client.close()

if __name__ == "__main__":
    main()
