import paramiko
import os
import sys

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
    return stdout.read().decode(errors="ignore").strip(), stderr.read().decode(errors="ignore").strip()

def main():
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(HOST, username=USER, password=PASS)
    except Exception as e:
        print(f"Connect failed: {e}")
        return

    print("\n=== 1. Collector Health API ===")
    out, err = run(client, "curl -s http://127.0.0.1:27315/api/collector/health")
    print(out)

    print("\n=== 2. Recent App Logs (Collector Errors) ===")
    out, err = run(client, "grep -i 'error' /home/debian/tht/logs/app.log | tail -n 20")
    print(out)
    
    print("\n=== 3. Network Route Check ===")
    out, err = run(client, "ip route")
    print(out)

    print("\n=== 4. Direct Device Ping/Curl Check ===")
    out, err = run(client, "curl -v --connect-timeout 5 http://192.168.65.201/data/th")
    print(err) # curl output is mostly in stderr

    client.close()

if __name__ == "__main__":
    main()
