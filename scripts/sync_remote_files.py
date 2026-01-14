import os
import posixpath
import sys
import time
import json
import paramiko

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
    host = os.getenv("HOST", "192.168.1.34") # UPDATED HOST from screenshot/context
    user = os.getenv("USER", "debian")
    password = os.getenv("PASSWORD", "9090")
    root_password = os.getenv("ROOT_PASSWORD", "9090")
    remote_dir = os.getenv("REMOTE_DIR", "/home/debian/tht")
    local_root = os.getcwd()
    
    # Updated list of files to sync
    files = [
        (os.path.join(local_root, "server", "main.py"), posixpath.join(remote_dir, "server", "main.py")),
        (os.path.join(local_root, "server", "schemas.py"), posixpath.join(remote_dir, "server", "schemas.py")),
        (os.path.join(local_root, "server", "routers", "data.py"), posixpath.join(remote_dir, "server", "routers", "data.py")),
        (os.path.join(local_root, "server", "tasks.py"), posixpath.join(remote_dir, "server", "tasks.py")),
        (os.path.join(local_root, "server", "notify.py"), posixpath.join(remote_dir, "server", "notify.py")),
        (os.path.join(local_root, "server", "config.py"), posixpath.join(remote_dir, "server", "config.py")),
        (os.path.join(local_root, "server", "models.py"), posixpath.join(remote_dir, "server", "models.py")),
        (os.path.join(local_root, "server", "database.py"), posixpath.join(remote_dir, "server", "database.py")),
        (os.path.join(local_root, "web", "dashboard.html"), posixpath.join(remote_dir, "web", "dashboard.html")),
        (os.path.join(local_root, "web", "settings.html"), posixpath.join(remote_dir, "web", "settings.html")),
        (os.path.join(local_root, "web", "chart.html"), posixpath.join(remote_dir, "web", "chart.html")),
        (os.path.join(local_root, "web", "index.html"), posixpath.join(remote_dir, "web", "index.html")),
    ]

    print(f"Connecting to {host}...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(hostname=host, username=user, password=password, look_for_keys=False)
    
    sftp = client.open_sftp()
    for local, remote in files:
        print(f"Uploading {local} -> {remote}")
        try:
            # Backup
            # run_cmd(client, f"bash -lc 'mv {remote} {remote}.bak || true'", sudo=False)
            sftp.put(local, remote)
        except Exception as e:
            print(f"Failed to upload {local}: {e}")
    sftp.close()

    print("Restarting service...")
    run_cmd(client, "systemctl daemon-reload", sudo=True, sudo_password=root_password)
    code_restart, out_restart, err_restart = run_cmd(client, "systemctl restart temperature.service", sudo=True, sudo_password=root_password)
    if code_restart != 0:
        print(f"Restart failed: {err_restart}")
    else:
        print("Service restarted successfully.")

    client.close()

if __name__ == "__main__":
    main()