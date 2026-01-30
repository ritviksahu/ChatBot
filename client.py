import socket
import threading
import sys
import ssl

HOST = '127.0.0.1'
# If testing with Docker, you might map ports differently, e.g., 6000
PORT = 6001

def receive_messages(sock):
    while True:
        try:
            msg = sock.recv(1024).decode('utf-8')
            if not msg:
                print("\n[Disconnected]")
                sys.exit()
            print(msg)
        except:
            break
    sys.exit()

def main():
    # --- PART 7: TLS Setup ---
    # Create a context that doesn't verify the self-signed cert strictly for testing
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE

    raw_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    try:
        # Wrap the socket
        client = context.wrap_socket(raw_sock, server_hostname=HOST)
        client.connect((HOST, PORT))
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    print("--- SECURE CONNECTION ESTABLISHED ---")
    print("REGISTER <user> <pass> | LOGIN <user> <pass>")
    
    while True:
        command = input(">> ")
        try:
            client.send(command.encode('utf-8'))
            response = client.recv(1024).decode('utf-8')
            print(response.strip())
            if "OK: Welcome" in response:
                break
        except:
            return

    threading.Thread(target=receive_messages, args=(client,), daemon=True).start()
    
    while True:
        try:
            msg = input()
            client.send(msg.encode('utf-8'))
        except:
            break
    client.close()

if __name__ == "__main__":
    main()