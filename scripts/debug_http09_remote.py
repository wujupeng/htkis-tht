import socket
import sys

HOST = "192.168.65.201"
PORT = 80
PATH = "/data/th"

def test():
    print(f"Connecting to {HOST}:{PORT}...")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect((HOST, PORT))
        print("Connected.")
        
        req = f"GET {PATH}\r\n\r\n"
        print(f"Sending: {repr(req)}")
        s.sendall(req.encode())
        
        data = s.recv(4096)
        print(f"Received {len(data)} bytes:")
        print(repr(data))
        print("-" * 20)
        print(data.decode(errors="ignore"))
        print("-" * 20)
        s.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test()
