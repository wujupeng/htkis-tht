import os
import sys
import paramiko
import time

def run_cmd(client, cmd, sudo=False, sudo_password=None, timeout=300):
    if sudo:
        cmd = f"sudo -S -p '' {cmd}"
    print(f"REMOTE EXEC: {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    if sudo and sudo_password:
        stdin.write(sudo_password + "\n")
        stdin.flush()
    
    # Stream output
    while not stdout.channel.exit_status_ready():
        if stdout.channel.recv_ready():
            sys.stdout.write(stdout.channel.recv(1024).decode('utf-8', 'ignore'))
        if stderr.channel.recv_ready():
            sys.stderr.write(stderr.channel.recv(1024).decode('utf-8', 'ignore'))
        time.sleep(0.1)
    
    # Flush remaining
    sys.stdout.write(stdout.read().decode('utf-8', 'ignore'))
    sys.stderr.write(stderr.read().decode('utf-8', 'ignore'))
    
    return stdout.channel.recv_exit_status()

def main():
    host = os.getenv("HOST", "192.168.1.34")
    user = os.getenv("USER", "debian")
    password = os.getenv("PASSWORD", "9090")
    
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    print(f"Connecting to {host}...")
    client.connect(host, username=user, password=password)
    
    sftp = client.open_sftp()
    
    # 1. Upload build script
    local_script = os.path.join("scripts", "build_offline_pkg.sh")
    remote_script = "/tmp/build_offline_pkg.sh"
    print(f"Uploading {local_script} to {remote_script}...")
    sftp.put(local_script, remote_script)
    sftp.chmod(remote_script, 0o755)
    
    # 2. Run build script
    print("Running build script on remote server (this may take a while)...")
    # Dos2unix in case of windows line endings
    run_cmd(client, f"sed -i 's/\\r$//' {remote_script}")
    
    exit_code = run_cmd(client, remote_script, sudo=False) # The script handles sudo internally or we call it with sudo?
    # The script uses sudo inside for apt commands. The script itself is run as user.
    # However, running sudo inside script requires interactive password usually, or passwordless sudo.
    # My run_cmd handles sudo if I call the command *with* sudo.
    # But here the script calls sudo. This will fail if sudo asks for password.
    
    # Better approach: Run the whole script with sudo using run_cmd
    # exit_code = run_cmd(client, remote_script, sudo=True, sudo_password=password)
    
    # Actually, the script uses `sudo apt-get`. This will prompt for password on TTY.
    # run_cmd's sudo handling works by piping password to stdin of `sudo -S`.
    # But `sudo` inside a script won't read from the script's stdin easily if the script is running via ssh exec.
    
    # FIX: Run the script itself with sudo.
    print("Executing build script with sudo...")
    exit_code = run_cmd(client, f"bash {remote_script}", sudo=True, sudo_password=password, timeout=600)
    
    if exit_code != 0:
        print("Build failed!")
        sys.exit(exit_code)
        
    # 3. Download tarball
    remote_tar = "/home/debian/tht_offline_installer.tar.gz"
    local_tar = "tht_offline_installer.tar.gz"
    print(f"Downloading {remote_tar} to {local_tar}...")
    try:
        sftp.get(remote_tar, local_tar)
        print("Download successful!")
    except Exception as e:
        print(f"Download failed: {e}")
        
    sftp.close()
    client.close()

if __name__ == "__main__":
    main()
