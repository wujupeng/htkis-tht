import httpx
import time

BASE_URL = "http://127.0.0.1:27315"
USERNAME = "admin"
PASSWORD = "admin123"

def test_config_update():
    print(f"Logging in as {USERNAME}...")
    try:
        # 1. Login
        resp = httpx.post(f"{BASE_URL}/api/login", json={"username": USERNAME, "password": PASSWORD})
        if resp.status_code != 200:
            print(f"Login failed: {resp.status_code} {resp.text}")
            return
        
        token = resp.json()["access_token"]
        print("Login successful. Token received.")
        
        # 2. Get current config
        headers = {"Authorization": f"Bearer {token}"}
        resp = httpx.get(f"{BASE_URL}/api/config", headers=headers)
        if resp.status_code != 200:
            print(f"Get config failed: {resp.status_code} {resp.text}")
            return
        
        current_config = resp.json()
        print(f"Current config: {current_config}")
        
        # 3. Update config (just change interval slightly)
        new_interval = 15 if current_config["sampling_interval_seconds"] == 10 else 10
        print(f"Attempting to set interval to {new_interval}...")
        
        payload = {
            "sampling_interval_seconds": new_interval
        }
        
        resp = httpx.post(f"{BASE_URL}/api/config", headers=headers, json=payload)
        
        if resp.status_code == 200:
            print("Config update successful!")
            print(f"Response: {resp.json()}")
        else:
            print(f"Config update failed: {resp.status_code}")
            print(f"Error: {resp.text}")
            
    except Exception as e:
        print(f"Exception: {e}")

if __name__ == "__main__":
    test_config_update()
