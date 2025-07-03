import socket

def main():
    server_address = ('202.117.10.144', 8888)  # 服务器IP和端口
    try:
        # 创建TCP socket
        client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        # 连接到服务器
        client_socket.connect(server_address)
        print(f"已连接到服务器 {server_address[0]}:{server_address[1]}")

        # 获取用户输入，并发送每行信息后显示服务器返回
        while True:
            # 获取用户输入
            message = input("请输入信息（输入 'q' 退出）：")
            if message.lower() == 'q':  # 如果输入 'q'，退出循环并断开连接
                print("正在断开连接...")
                break
            
            # 发送输入信息
            client_socket.sendall(message.encode('utf-8'))  # 发送信息

            # 接收并显示服务器的返回内容
            data = client_socket.recv(1024)  # 接收服务器返回的数据
            if data:
                print(f"服务器返回的内容: {data.decode('utf-8')}")
            else:
                print("服务器没有返回数据.")
                break

    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        # 关闭连接
        client_socket.close()
        print("连接已关闭.")

if __name__ == '__main__':
    main()
