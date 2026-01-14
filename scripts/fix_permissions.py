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
    root_password = os.getenv("ROOT_PASSWORD", "9090")
    
    print(f"Connecting to {host}...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(hostname=host, username=user, password=password, look_for_keys=False)
    
    print("Fixing permissions for /etc/temperature.env...")
    # Check if file exists first
    code, out, err = run_cmd(client, "ls -l /etc/temperature.env")
    print(f"Current permissions: {out.strip()}")
    
    # Change ownership to debian:debian
    print("Changing ownership to debian:debian...")
    code, out, err = run_cmd(client, "chown debian:debian /etc/temperature.env", sudo=True, sudo_password=root_password)
    if code != 0:
        print(f"Failed to chown: {err}")
    else:
        print("Ownership changed.")
        
    # Verify
    code, out, err = run_cmd(client, "ls -l /etc/temperature.env")
    print(f"New permissions: {out.strip()}")
    
    client.close()

if __name__ == "__main__":
    main()
