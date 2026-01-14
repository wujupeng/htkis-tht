import requests
import time
import sys

def check():
    base = "http://127.0.0.1:27315"
    try:
        # Check health
        r = requests.get(f"{base}/api/health", timeout=2)
        print(f"Health: {r.status_code} {r.text}")
        
        # Check latest data
        r = requests.get(f"{base}/api/latest", timeout=2)
        print(f"Latest: {r.status_code} {r.text}")
        
        # Check version
        r = requests.get(f"{base}/api/version", timeout=2)
        print(f"Version: {r.status_code} {r.text}")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check()
