import socket
import threading
import bcrypt
import ssl
import os
import redis
import json
import uuid

HOST = '0.0.0.0'
PORT = int(os.getenv('PORT', 6000))
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
SERVER_ID = str(uuid.uuid4())

r = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)

local_cli_db = {}
local_room_dic = {}

def get_db_password(username):
    return r.hget("users_db", username)

def set_db_password(username, hashed):
    r.hset("users_db", username, hashed)

def handle_redis_messages():
    """Listens for messages from other servers"""
    pubsub = r.pubsub()
    pubsub.subscribe('global_chat', 'force_logout')
    pubsub.psubscribe('room:*', 'user:*')

    for message in pubsub.listen():
        if message['type'] == 'pmessage':
            channel = message['channel']
            data = message['data']
            try:
                payload = json.loads(data)
            except:
                continue

            if channel.startswith('room:'):
                room_name = channel.split(':')[1]
                sender = payload.get('sender')
                msg_txt = payload.get('content')
                
                if payload.get('source') == SERVER_ID:
                    continue

                if room_name in local_room_dic:
                    for user in local_room_dic[room_name]:
                        if user in local_cli_db and user != sender:
                             try:
                                 local_cli_db[user].send(f"[{room_name}] {sender}: {msg_txt}".encode('utf-8'))
                             except:
                                 pass

            elif channel.startswith('user:'):
                tar_user = channel.split(':')[1]
                msg_txt = payload.get('content')
                
                if tar_user in local_cli_db:
                     try:
                         local_cli_db[tar_user].send(msg_txt.encode('utf-8'))
                     except:
                         pass

        elif message['type'] == 'message':
            if message['channel'] == 'force_logout':
                try:
                    payload = json.loads(message['data'])
                    tar_user = payload['user']
                    source_server = payload['source']
                    
                    if source_server == SERVER_ID:
                        continue 

                    if tar_user in local_cli_db:
                        sock = local_cli_db[tar_user]
                        try:
                            sock.send(b"LOGOUT: Logged in from another location.\n")
                            sock.close()
                        except:
                            pass
                except:
                    pass

def handle_client(client_socket):
    username = None
    current_room = "lobby"
    
    try:
        while True:
            data = client_socket.recv(1024).decode('utf-8')
            if not data: return
            parts = data.split()
            cmd = parts[0].upper()

            if cmd == "REGISTER" and len(parts) == 3:
                user, pwd = parts[1], parts[2]
                if get_db_password(user):
                    client_socket.send(b"ERROR: User exists.\n")
                else:
                    hashed = bcrypt.hashpw(pwd.encode('utf-8'), bcrypt.gensalt())
                    set_db_password(user, hashed.decode('utf-8'))
                    client_socket.send(b"OK: Registered.\n")

            elif cmd == "LOGIN" and len(parts) == 3:
                user, pwd = parts[1], parts[2]
                stored = get_db_password(user)
                
                if stored and bcrypt.checkpw(pwd.encode('utf-8'), stored.encode('utf-8')):
                    if user in local_cli_db:
                        old_socket = local_cli_db[user]
                        try:
                            old_socket.send(b"LOGOUT: Logged in from another location.\n")
                            old_socket.close()
                        except:
                            pass
                        del local_cli_db[user]

                    logout_payload = json.dumps({"user": user, "source": SERVER_ID})
                    r.publish('force_logout', logout_payload)
                    
                    username = user
                    local_cli_db[username] = client_socket
                    r.sadd("active_users", username)
                    
                    client_socket.send(b"OK: Welcome!\n")
                    break
                else:
                    client_socket.send(b"ERROR: Invalid credentials.\n")

        if "lobby" not in local_room_dic: local_room_dic["lobby"] = set()
        local_room_dic["lobby"].add(username)
        r.sadd(f"room_members:lobby", username)
    
        while True:
            msg = client_socket.recv(1024).decode('utf-8')
            if not msg: break
            
            if msg.startswith('/'):
                parts = msg.split()
                cmd = parts[0].lower()
                
                if cmd == '/join' and len(parts) > 1:
                    new_room = parts[1]
                    
                    if current_room in local_room_dic:
                        local_room_dic[current_room].discard(username)
                    r.srem(f"room_members:{current_room}", username)
                    
                    current_room = new_room
                    if current_room not in local_room_dic: local_room_dic[current_room] = set()
                    local_room_dic[current_room].add(username)
                    r.sadd(f"room_members:{current_room}", username)
                    
                    client_socket.send(f"Joined {new_room}\n".encode('utf-8'))

                elif cmd == '/leave':
                    if current_room != "lobby":
                        if current_room in local_room_dic:
                            local_room_dic[current_room].discard(username)
                        r.srem(f"room_members:{current_room}", username)
                        
                        current_room = "lobby"
                        if "lobby" not in local_room_dic: local_room_dic["lobby"] = set()
                        local_room_dic["lobby"].add(username)
                        r.sadd("room_members:lobby", username)
                        
                        client_socket.send(b"Returned to lobby.\n")
                    else:
                        client_socket.send(b"You are already in the lobby.\n")

                elif cmd == '/rooms':
                    keys = r.keys("room_members:*")
                    room_names = [k.split(":")[1] for k in keys]
                    active_list = ", ".join(room_names)
                    client_socket.send(f"Active rooms: {active_list}\n".encode('utf-8'))

                elif cmd == '/subscribe' and len(parts) > 1:
                    target = parts[1]
                    if r.hexists("users_db", target):
                        r.sadd(f"subscribers:{target}", username)
                        r.sadd(f"subscriptions:{username}", target)
                        client_socket.send(f"Subscribed to {target}.\n".encode('utf-8'))
                    else:
                        client_socket.send(b"User not found.\n")

                elif cmd == '/unsubscribe' and len(parts) > 1:
                    target = parts[1]
                    r.srem(f"subscribers:{target}", username)
                    r.srem(f"subscriptions:{username}", target)
                    client_socket.send(f"Unsubscribed from {target}.\n".encode('utf-8'))

                elif cmd == '/publish':
                    content = msg[9:]
                    subscribers = r.smembers(f"subscribers:{username}")
                    formatted_msg = f"[PUB][{username}] {content}"
                    
                    for sub in subscribers:
                        payload = json.dumps({"content": formatted_msg})
                        r.publish(f"user:{sub}", payload)
                    
                    client_socket.send(b"[Published]\n")

                elif cmd == '/list':
                    my_subs = r.smembers(f"subscriptions:{username}")
                    if my_subs:
                        formatted_list = ", ".join(my_subs)
                        client_socket.send(f"You are subscribed to: {formatted_list}\n".encode('utf-8'))
                    else:
                        client_socket.send(b"You have no subscriptions.\n")

                else:
                    client_socket.send(b"Unknown command.\n")
            else:
                payload = json.dumps({"sender": username, "content": msg, "source": SERVER_ID})
                r.publish(f"room:{current_room}", payload)

    except Exception as e:
        print(f"Error: {e}")
    finally:
        if username:
            if username in local_cli_db and local_cli_db[username] == client_socket:
                del local_cli_db[username]
            if current_room in local_room_dic:
                local_room_dic[current_room].discard(username)
            r.srem("active_users", username)
            r.srem(f"room_members:{current_room}", username)
        client_socket.close()

def start_server():
    context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    context.load_cert_chain(certfile="server.crt", keyfile="server.key")

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    
    print(f"Secure Redis-Chat Server running on {HOST}:{PORT}")
    print(f"Server Instance ID: {SERVER_ID}")

    threading.Thread(target=handle_redis_messages, daemon=True).start()

    while True:
        raw_socket, addr = server.accept()
        try:
            conn = context.wrap_socket(raw_socket, server_side=True)
            threading.Thread(target=handle_client, args=(conn,)).start()
        except ssl.SSLError as e:
            print(f"SSL Error: {e}")

if __name__ == "__main__":
    start_server()