import os
import paramiko
import time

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
    
    print("\n=== Checking /etc/temperature.env permissions ===")
    code, out, err = run_cmd(client, "ls -l /etc/temperature.env")
    print(out.strip())
    
    print("\n=== Checking web/settings.html content (grep Debug) ===")
    code, out, err = run_cmd(client, "grep 'Debug' /home/debian/tht/web/settings.html")
    if out.strip():
        print("Found Debug tag: " + out.strip())
    else:
        print("Debug tag NOT FOUND in remote file!")
        
    print("\n=== Checking Service Logs (Last 50 lines) ===")
    code, out, err = run_cmd(client, "journalctl -u temperature.service -n 50 --no-pager")
    print(out)
    
    client.close()

if __name__ == "__main__":
    main()
