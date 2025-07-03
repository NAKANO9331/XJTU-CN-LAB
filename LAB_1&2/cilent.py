import socket

def start_client(server_ip, server_port):
    # 创建一个 TCP 套接字
    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    # 连接到服务器
    client_socket.connect((server_ip, server_port))
    print(f"Connected to server {server_ip}:{server_port}")
    
    while True:
        message = input("Enter message to send to server (or 'exit' to quit): ")
        if message.lower() == 'exit':
            break
        
        # 发送消息到服务器
        client_socket.sendall(message.encode())
        
        # 接收来自服务器的响应
        response = client_socket.recv(1024)
        print(f"Received from server: {response.decode()}")
    
    # 关闭连接
    client_socket.close()
    print("Client closed.")

# 启动客户端，连接到本地服务器的 127.0.0.1 IP 地址和 8888 端口
start_client('127.0.0.1', 8888)
