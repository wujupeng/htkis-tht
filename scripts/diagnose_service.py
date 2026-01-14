import paramiko
import os
import time

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", "9090")

def run(client, cmd, sudo=False):
    print(f"> {cmd}")
    if sudo:
        cmd = f"sudo -S -k {cmd}"
    stdin, stdout, stderr = client.exec_command(cmd)
    if sudo:
        stdin.write(ROOT_PASS + "\n")
        stdin.flush()
    out = stdout.read().decode(errors="ignore").strip()
    err = stderr.read().decode(errors="ignore").strip()
    if out: print(out)
    if err: print(f"ERR: {err}")
    return out, err

def main():
    print(f"Connecting to {HOST}...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, username=USER, password=PASS, timeout=10)
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    print("\n=== 1. Service Status ===")
    run(client, "systemctl status temperature.service", sudo=True)

    print("\n=== 2. Recent Logs (Last 50 lines) ===")
    run(client, "journalctl -u temperature.service -n 50 --no-pager", sudo=True)

    print("\n=== 3. Port Check ===")
    run(client, "netstat -tuln | grep 27315 || ss -tuln | grep 27315", sudo=True)

    print("\n=== 4. Syntax Check ===")
    run(client, "/home/debian/tht/.venv/bin/python -m py_compile /home/debian/tht/server/tasks.py")
    
    client.close()

if __name__ == "__main__":
    main()
