import paramiko
import os
import sys
import time

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", "9090")
REMOTE_DIR = "/home/debian/tht"

FILES = [
    ("server/notify.py", f"{REMOTE_DIR}/server/notify.py"),
]

def run(client, cmd, sudo=False):
    print(f"> {cmd}")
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

    print("Stopping service...")
    run(client, "systemctl stop temperature.service", sudo=True)
    
    print("Killing lingering processes...")
    run(client, "pkill -9 -f uvicorn", sudo=True)
    run(client, "pkill -9 -f python3", sudo=True)
    
    print("Cleaning pycache...")
    run(client, f"find {REMOTE_DIR} -name '__pycache__' -type d -exec rm -rf {{}} +", sudo=False)
    
    sftp = client.open_sftp()
    for local_rel, remote_abs in FILES:
        local_path = os.path.join(os.getcwd(), local_rel)
        print(f"Re-uploading {local_rel}...")
        sftp.put(local_path, remote_abs)
    sftp.close()
    
    print("Verifying remote file content...")
    out, _ = run(client, f"grep 's.ehlo()' {REMOTE_DIR}/server/notify.py")
    if out.strip():
        print("CRITICAL: s.ehlo() STILL FOUND in remote file!")
    else:
        print("Remote file looks clean (no ehlo).")

    print("Starting service...")
    run(client, "systemctl start temperature.service", sudo=True)
    time.sleep(2)
    
    print("Status:")
    out, _ = run(client, "systemctl status temperature.service", sudo=True)
    print(out)
    
    client.close()

if __name__ == "__main__":
    main()
