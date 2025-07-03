import socket

def start_server(host, port):
    # 创建一个 TCP 套接字
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    # 绑定地址和端口
    server_socket.bind((host, port))
    
    # 启动监听，最多允许 1 个连接
    server_socket.listen(1)
    print(f"Server listening on {host}:{port}...")
    
    # 等待客户端连接
    client_socket, client_address = server_socket.accept()
    print(f"Connection established with {client_address}")
    
    # 处理客户端请求
    while True:
        # 接收客户端消息
        data = client_socket.recv(1024)
        if not data:
            break  # 如果客户端断开连接，退出循环
        
        print(f"Received from client: {data.decode()}")
        
        # 将接收到的消息原样发送回客户端
        client_socket.sendall(data)
    
    # 关闭连接
    client_socket.close()
    server_socket.close()
    print("Server closed.")

# 启动服务器，监听 127.0.0.1（本地）上的 8888 端口
start_server('127.0.0.1', 8888)
