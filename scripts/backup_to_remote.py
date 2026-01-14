import paramiko
import os
import tarfile
from datetime import datetime

def backup_to_remote():
    # Config
    HOST = "192.168.1.34"
    USER = "debian"
    PASS = "9090"
    REMOTE_DIR = "/home/debian/bak-tht"
    
    # Create local tarball
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    tar_filename = f"tht_backup_{timestamp}.tar.gz"
    
    print(f"Creating local backup: {tar_filename}...")
    with tarfile.open(tar_filename, "w:gz") as tar:
        # Add files relative to project root
        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        
        # Walk and add
        for root, dirs, files in os.walk(project_root):
            # Exclude patterns
            if ".venv" in dirs:
                dirs.remove(".venv")
            if "__pycache__" in dirs:
                dirs.remove("__pycache__")
            if ".git" in dirs:
                dirs.remove(".git")
            if "logs" in dirs:
                dirs.remove("logs")
                
            for file in files:
                if file.endswith(".pyc") or file == tar_filename:
                    continue
                    
                full_path = os.path.join(root, file)
                arcname = os.path.relpath(full_path, project_root)
                tar.add(full_path, arcname=arcname)
                
    print("Connecting to remote server...")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    
    try:
        client.connect(HOST, username=USER, password=PASS)
        
        # Create remote dir
        print(f"Creating remote directory {REMOTE_DIR}...")
        client.exec_command(f"mkdir -p {REMOTE_DIR}")
        
        # Upload
        sftp = client.open_sftp()
        remote_path = f"{REMOTE_DIR}/{tar_filename}"
        print(f"Uploading to {remote_path}...")
        sftp.put(tar_filename, remote_path)
        sftp.close()
        
        print("Backup success!")
        
        # Clean up local tar
        os.remove(tar_filename)
        print("Local cleanup done.")
        
    except Exception as e:
        print(f"Backup failed: {e}")
    finally:
        client.close()

if __name__ == "__main__":
    backup_to_remote()
