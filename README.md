# Chat Bot Server

**Course:** Internet Architecture and Protocols [CS60008]  
**Language:** Python 3.9+  
**Tech Stack:** Sockets, Threading, Redis, Docker, TLS/SSL, Bcrypt

A robust, multi-threaded chat application built from scratch. This project moves beyond basic networking to implement a scalable, secure, and distributed architecture. It supports multiple server instances synchronized via Redis, secure TLS communication, and advanced messaging features like Chat Rooms and Publish-Subscribe.

---

## Key Features

 **1. Thread-Based Concurrency:** Uses `threading` to handle multiple clients simultaneously with blocking I/O (replaces `asyncio`).

 **2. Secure Authentication:**
    * Passwords securely hashed using `bcrypt`.
    * Force Logout Policy:** If a user logs in from a new location, the previous session is immediately terminated.

 **3. Advanced Messaging:**
    * **Chat Rooms:** Users can create and join rooms (`/join <room>`).
    * **Pub/Sub:** Users can subscribe to specific publishers (`/subscribe <user>`) to receive private broadcasts.

**4. Distributed Architecture (Redis):**
    * State (users, rooms) is offloaded to a **Redis** database.
    * **Cross-Server Communication:** Uses Redis Pub/Sub so users connected to *Server A* can chat with users on *Server B*.

**5. Security (TLS):** All traffic is encrypted using TLS/SSL (Self-signed certificates).

 **6. Docker Deployment:** Fully containerized setup using `docker-compose` for instant reproduction.

---

##  Project Structure

```text
├── client.py            # The client application
├── server.py            # The server application 
├── Dockerfile           # Instructions to build the server image
├── docker-compose.yml   # Redis + 2 Server Instances
├── server.crt           # SSL Certificate (Generated)
├── server.key           # SSL Private Key (Generated)
└── README.md            # Project Documentation

```

## Getting Started

### Prerequisites
* **Docker Desktop** (Installed and running).
* **OpenSSL** (To generate certificates).

### 1. Generate TLS Certificates
Before running the server, you must generate the self-signed certificates required for the secure connection. Run this command in the project root:

```bash
openssl req -new -newkey rsa:2048 -days 365 -nodes -x509 -keyout server.key -out server.crt
```

### 2. Start the Cluster
Use Docker Compose to spin up Redis and two Chat Server instances automatically.
```bash
docker compose up --build
```

Wait until you see the log message: `Secure Redis-Chat Server running on 0.0.0.0:6000`.

* **Server 1** is listening on `localhost:6000`
* **Server 2** is listening on `localhost:6001`
* **Redis** is listening on `localhost:6379`

## How to Use

### Connecting Clients

You need to run the client script locally. Open separate terminal windows for different users.

**User A (Connects to Server 1):**

```bash
# Ensure PORT = 6000 inside client.py
python3 client.py
```

**User B (Connects to Server 2):**

```bash
# Change PORT = 6001 inside client.py
python3 client.py
```

## Supported Commands

| Category | Command | Description |
|----------|---------|-------------|
| **Auth** | `REGISTER <user> <pass>` | Create a new account. |
| | `LOGIN <user> <pass>` | Log in to an existing account. |
| **Chat Rooms** | `/join <room_name>` | Join a specific chat room (e.g., `/join sports`). |
| | `/leave` | Leave the current room and return to the lobby. |
| | `/rooms` | List all active rooms. |
| **Pub/Sub** | `/subscribe <user>` | Subscribe to receive updates from a specific user. |
| | `/unsubscribe <user>` | Stop receiving updates from a user. |
| | `/publish <message>` | Send a message to only your subscribers. |
| | `/list` | List users you are subscribed to. |

##  Testing Scenarios

To verify the distributed nature and security of the system:

### 1. Distributed Chat

* Connect Alice to Port `6000` and Bob to Port `6001`.
* Have both `/join general`.
* When Alice types, Bob should receive the message via Redis Pub/Sub routing.

### 2. Duplicate Login (Force Logout)

* Login as Alice on Port `6000`.
* Open a new terminal and login as Alice on Port `6001`.
* The first Alice (on Port 6000) will immediately receive a `LOGOUT` message and disconnect.

### 3. Persistence

* Register a user, then stop the Docker cluster (`Ctrl+C`).
* Restart the cluster (`docker compose up`).
* Since Redis persists data (volume configuration dependent) or is running in memory, note that restarting Docker Compose without volumes usually wipes the Redis RAM. You may need to re-register.

## Architecture Design

* **Socket Layer**: Raw TCP sockets wrapped in `ssl.SSLContext`.
* **Protocol**: Custom text-based protocol (e.g., `LOGIN user pass`, `[room] user: msg`).
* **State Management**:
  * **Local State**: `local_cli_db` dictionary maps usernames to open socket connections.
  * **Global State (Redis)**: `users_db` (hashes), `active_users` (set), `room_members` (set).
* **Concurrency**: One thread per client (`handle_client`) + One thread for Redis subscription events (`handle_redis_messages`).

## License

This project is part of the CS60008 coursework.