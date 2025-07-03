import socket

def get_external_ip():
    """尝试获取用于对外通信的本机IP地址（可能是公网IP）"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # 不需要实际发送数据，只是用来确定路由路径
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception as e:
        print(f"获取对外 IP 失败: {e}")
        ip = "无法获取"
    finally:
        s.close()
    return ip

# 设置服务器的主机和端口
HOST = '0.0.0.0'  # 监听所有网络接口
PORT = 8080

# 创建 TCP 套接字
server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

# 绑定服务器地址和端口
server_socket.bind((HOST, PORT))

# 开始监听客户端连接，最多允许1个连接排队
server_socket.listen(1)

print(f"服务器正在运行，等待连接... (监听地址: {HOST}:{PORT})")

# 获取对外通信用 IP（可能是公网 IP，也可能是内网 IP）
external_ip = get_external_ip()
print(f"服务器对外 IP 地址: {external_ip}")

while True:
    # 等待客户端连接
    conn, addr = server_socket.accept()
    print(f"连接来自 {addr}")

    try:
        # 发送服务器 IP 地址信息给客户端
        message = f"服务器对外 IP 地址: {external_ip}"
        conn.sendall(message.encode())

    except Exception as e:
        print(f"发生错误: {e}")

    finally:
        conn.close()
        print(f"与 {addr} 的连接已关闭。")
