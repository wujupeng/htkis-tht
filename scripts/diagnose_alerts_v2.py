import os
import paramiko
import time
import json

def run_cmd(client, cmd, sudo=False, sudo_password=None, timeout=60):
    if sudo:
        cmd = f"sudo -S -p '' {cmd}"
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    if sudo and sudo_password is not None:
        stdin.write(sudo_password + "\n")
        stdin.flush()
    out = stdout.read().decode("utf-8", "ignore")
    err = stderr.read().decode("utf-8", "ignore")
    code = stdout.channel.recv_exit_status()
    return code, out, err

def main():
    host = os.getenv("HOST", "192.168.1.34")
    user = os.getenv("USER", "debian")
    password = os.getenv("PASSWORD", "9090")
    
    print(f"Connecting to {host}...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(hostname=host, username=user, password=password, look_for_keys=False)
    
    print("\n=== 1. Checking Logs (Last 100 lines - Raw) ===")
    # Just get the last 100 lines, we will read them here
    cmd = "journalctl -u temperature.service -n 100 --no-pager"
    code, out, err = run_cmd(client, cmd)
    print(out[-2000:]) # Print last 2000 chars to avoid overwhelming output
    
    print("\n=== 2. Checking DB with correct password ===")
    # Try root with Htkis&0011
    sql = "SELECT id, created_at, temperature, humidity, sent_status, error_msg FROM tht.alert_logs ORDER BY created_at DESC LIMIT 5;"
    cmd = f"mysql -uroot -p'Htkis&0011' -e \"{sql}\""
    code, out, err = run_cmd(client, cmd)
    if code == 0:
        print(out)
    else:
        print(f"DB Error (root): {err}")
        # Try admin
        cmd = f"mysql -uadmin -p'admin888' -e \"{sql}\""
        code, out, err = run_cmd(client, cmd)
        print(out)
        if err: print(f"DB Error (admin): {err}")

    client.close()

if __name__ == "__main__":
    main()
