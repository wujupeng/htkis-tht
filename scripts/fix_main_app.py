import paramiko
import os
import sys

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", "9090")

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

    # Check content of server/main.py
    print("Checking server/main.py content...")
    out, err = run(client, "cat /home/debian/tht/server/main.py")
    print(f"Length: {len(out)} chars")
    print("Head:\n" + "\n".join(out.splitlines()[:10]))
    print("Tail:\n" + "\n".join(out.splitlines()[-10:]))
    
    # Re-upload server/main.py just in case
    print("Re-uploading server/main.py...")
    sftp = client.open_sftp()
    sftp.put(os.path.join("server", "main.py"), "/home/debian/tht/server/main.py")
    sftp.close()
    
    # Restart service
    print("Restarting service...")
    run(client, "systemctl restart temperature.service", sudo=True)
    time.sleep(2)
    
    # Check status again
    print("Checking status...")
    out, err = run(client, "systemctl status temperature.service", sudo=True)
    print(out)
    
    client.close()

if __name__ == "__main__":
    import time
    main()
