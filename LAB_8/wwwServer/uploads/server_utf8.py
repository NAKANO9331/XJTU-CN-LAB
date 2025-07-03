# -*- coding: utf-8 -*-

import socket
import os

# Set server host and port
HOST = '0.0.0.0'
PORT = 8080

# Create a TCP socket
server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# Bind server address and port
server_socket.bind((HOST, PORT))

# Start listening for incoming connections (allow 1 connection in queue)
server_socket.listen(1)

print(f"Server is running, waiting for connection... (Listening at: {HOST}:{PORT})")

while True:
    # Wait for client connection
    conn, addr = server_socket.accept()
    print(f"Connection from {addr}")

    try:
        # Receive file name from client
        file_name = conn.recv(1024).decode()
        print(f"Client requested file: {file_name}")

        # Check if file exists
        if os.path.exists(file_name):
            # Send file size (in bytes)
            file_size = os.path.getsize(file_name)
            conn.sendall(f"{file_size}".encode())

            # Open and send file content
            with open(file_name, 'rb') as f:
                while True:
                    chunk = f.read(1024)
                    if not chunk:
                        break
                    conn.sendall(chunk)
            print(f"File '{file_name}' has been sent.")
        else:
            conn.sendall(b"File not found")

    except Exception as e:
        print(f"Error occurred: {e}")
        conn.sendall(b"Transfer failed")

    finally:
        # Close connection
        conn.close()
        print(f"Connection with {addr} closed.")
