import paramiko
import os
import sys
import re
import time

HOST = os.getenv("DEPLOY_HOST", "192.168.1.34")
USER = os.getenv("DEPLOY_USER", "debian")
PASS = os.getenv("DEPLOY_PASS", "9090")
ROOT_PASS = os.getenv("ROOT_PASS", "9090")
DEVICE_URL = os.getenv("NEW_BASE_URL", "http://192.168.65.201/data/th")
APP_PORT = os.getenv("APP_PORT", "27315")

def run(client, cmd, sudo=False, password=None):
    print(f"> {cmd}")
    if sudo:
        cmd = f"sudo -S -k {cmd}"
    stdin, stdout, stderr = client.exec_command(cmd)
    if sudo and password:
        stdin.write(password + "\n")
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

    print("\n=== 1. Network Config ===")
    run(client, "ip addr")
    route_out, _ = run(client, "ip route")
    
    # Check current route
    gw = ""
    dev = ""
    for line in route_out.splitlines():
        if line.startswith("default"):
            m = re.search(r"via ([\d\.]+) dev (\S+)", line)
            if m:
                gw, dev = m.groups()
                break

    if gw and dev:
        print(f"Found default gateway: {gw} on {dev}")
        if "192.168.65.0/24" not in route_out:
            print("Adding static route for 192.168.65.0/24...")
            run(client, f"ip route add 192.168.65.0/24 via {gw} dev {dev}", sudo=True, password=ROOT_PASS)
        else:
            print("Route for 192.168.65.0/24 already exists.")
            
        # Persist route
        print("Persisting route via /etc/network/if-up.d/tht-route...")
        script = f"""#!/bin/sh
if [ "$IFACE" = "{dev}" ]; then
    ip route add 192.168.65.0/24 via {gw} dev {dev} 2>/dev/null || true
fi
"""
        sftp = client.open_sftp()
        f = sftp.file("/tmp/tht-route", "w")
        f.write(script)
        f.close()
        sftp.close()
        
        run(client, "mv /tmp/tht-route /etc/network/if-up.d/tht-route", sudo=True, password=ROOT_PASS)
        run(client, "chmod +x /etc/network/if-up.d/tht-route", sudo=True, password=ROOT_PASS)
    else:
        print("Could not determine default gateway. Skipping route fix.")

    print("\n=== 2. Testing Connectivity to Device ===")
    curl_out, curl_err = run(client, f"curl -v --connect-timeout 5 {DEVICE_URL}")
    
    if "HTTP/1.1 200" in curl_err or "HTTP/1.0 200" in curl_err or '"Temprature"' in curl_out or '"Temperature"' in curl_out or "Received HTTP/0.9" in curl_err:
        print("SUCCESS: Device is reachable.")
    else:
        print("FAILURE: Device unreachable.")

    print("\n=== 3. Restarting Service to Pick Up Network Changes ===")
    run(client, "systemctl restart temperature.service", sudo=True, password=ROOT_PASS)
    time.sleep(5)

    print("\n=== 4. Verifying Data Collection ===")
    mysql_cmd = "mysql -uroot -p'Htkis&0011' -e \"SELECT COUNT(*) FROM tht.sensor_data; SELECT * FROM tht.sensor_data ORDER BY created_at DESC LIMIT 3;\""
    run(client, mysql_cmd)

    client.close()

if __name__ == "__main__":
    main()
