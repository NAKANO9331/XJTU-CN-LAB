# -*- coding: GBK -*-
import socket
import threading
import os
import time
import urllib.parse
import ssl
import cgi
import io
import logging
import subprocess
import gzip
import uuid

# 缓存字典，键为请求路径，值为 (响应内容, 响应头, 存入时间)
cache = {}
# 缓存过期时间，单位为秒
CACHE_EXPIRATION_TIME = 60
# 模拟用户数据库，存储用户名和密码
users = {
    "user1": "password1",}
# 模拟用户信息数据库，存储用户名和对应的用户信息
user_info = {}
# 模拟会话数据库，存储会话 ID 和用户名
sessions = {}
# 用于缓存操作的锁，保证多线程下缓存操作的线程安全
cache_lock = threading.Lock()

# 服务器配置
HOST = "0.0.0.0"
PORT = 8080
WEB_ROOT = "./www"
UPLOAD_DIR = "./uploads"
AUTHOR = "DAFENG LIN"
CERT_FILE = "server.crt"
KEY_FILE = "server.key"
CGI_DIR = "./cgi-bin"
# 创建上传目录
os.makedirs(UPLOAD_DIR, exist_ok=True)

# 配置日志记录
logging.basicConfig(filename="server.log", level=logging.INFO, format="%(asctime)s - %(message)s")


def log_request(client_addr, request_line, status_code):
    """
    记录请求日志
    :param client_addr: 客户端地址
    :param request_line: 请求行
    :param status_code: 响应状态码
    """
    ip, port = client_addr
    log_entry = f"{ip}:{port} - {request_line.strip()} - {status_code}"
    logging.info(log_entry)


def parse_request(data):
    """
    解析客户端请求数据
    :param data: 客户端发送的请求数据
    :return: 解析后的请求方法、请求路径、请求头和协议版本
    """
    try:
        lines = data.split("\r\n")
        request_line = lines[0]
        method, path, version = request_line.split()
        path = urllib.parse.unquote(path)
        headers = {}
        for line in lines[1:]:
            if line:
                key, value = line.split(":", 1)
                headers[key.strip()] = value.strip()
        return method, path, headers, version
    except Exception as e:
        logging.error(f"解析请求出错: {e}")
        return None, None, None, None


def send_chunked_response(client_socket, response_body, version, client_addr, keep_alive=False, use_gzip=False):
    """
    以分块传输的方式发送响应
    :param client_socket: 客户端套接字
    :param response_body: 响应体
    :param version: 协议版本
    :param keep_alive: 是否保持连接
    :param use_gzip: 是否使用 gzip 压缩
    """
    # 准备带有分块传输编码的响应头
    response_header = f"{version} 200 OK\r\n" \
                      f"Transfer-Encoding: chunked\r\n" \
                      f"Server: {AUTHOR}\r\n"
    if use_gzip:
        response_header += "Content-Encoding: gzip\r\n"
    if not keep_alive:
        response_header += "Connection: Close\r\n"
    response_header += "\r\n"

    try:
        # 先发送响应头
        client_socket.sendall(response_header.encode())
        # 按块发送响应体
        chunk_size = 1024
        for i in range(0, len(response_body), chunk_size):
            chunk = response_body[i:i + chunk_size]
            client_socket.sendall(f"{len(chunk):X}\r\n".encode())
            client_socket.sendall(chunk)
            client_socket.sendall(b"\r\n")
        # 发送一个大小为 0 的块表示响应结束
        client_socket.sendall(b"0\r\n\r\n")
        log_request(client_addr, f"Response sent in chunks", 200)
    except Exception as e:
        logging.error(f"发送分块响应出错: {e}")


def handle_post_request(client_socket, headers, version, client_addr):
    """
    处理 POST 请求
    :param client_socket: 客户端套接字
    :param headers: 请求头
    :param version: 协议版本
    :param client_addr: 客户端地址
    """
    content_length = int(headers.get("Content-Length", 0))
    content_type = headers.get("Content-Type", "")
    # 检查 Content-Type 是否为 multipart/form-data
    if "multipart/form-data" not in content_type:
        response = f"{version} 400 Bad Request\r\n\r\nInvalid Content-Type"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 400 响应出错: {e}")
        log_request(client_addr, "POST Invalid Content-Type", 400)
        return
    # 获取 boundary
    boundary = content_type.split("boundary=")[-1]
    body = b""
    try:
        # 接收完整的请求体
        while len(body) < content_length:
            body += client_socket.recv(min(content_length - len(body), 1024))
        # 解析 multipart/form-data 数据
        environ = {
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": content_type
        }
        fs = cgi.FieldStorage(fp=io.BytesIO(body), environ=environ)
        if "file" in fs:
            file_item = fs["file"]
            filename = file_item.filename
            filepath = os.path.join(UPLOAD_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(file_item.file.read())
            response_body = f"File uploaded: {filename}"
            response = f"{version} 200 OK\r\n" \
                       f"Content-Length: {len(response_body)}\r\n" \
                       f"Content-Type: text/plain\r\n" \
                       f"Server: {AUTHOR}\r\n\r\n" \
                       f"{response_body}"
            try:
                client_socket.sendall(response.encode())
            except Exception as e:
                logging.error(f"发送 200 响应出错: {e}")
            log_request(client_addr, f"POST {filename} Upload Success", 200)
        else:
            response = f"{version} 400 Bad Request\r\nContent-Length: 0\r\n\r\nNo file found"
            try:
                client_socket.sendall(response.encode())
            except Exception as e:
                logging.error(f"发送 400 响应出错: {e}")
            log_request(client_addr, "POST No file found", 400)
    except Exception as e:
        logging.error(f"处理 POST 请求出错: {e}")
        response = f"{version} 500 Internal Server Error\r\nContent-Length: 0\r\n\r\n"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 500 响应出错: {e}")
        log_request(client_addr, f"POST Error - {e}", 500)


def handle_cgi_script(client_socket, path, headers, version, client_addr):
    """
    处理 CGI 脚本请求
    :param client_socket: 客户端套接字
    :param path: 请求路径
    :param headers: 请求头
    :param version: 协议版本
    :param client_addr: 客户端地址
    """
    script_path = os.path.join(CGI_DIR, path[len("/cgi-bin/"):])
    if not os.path.exists(script_path) or not os.path.isfile(script_path):
        response = f"{version} 404 Not Found\r\nContent-Type: text/html\r\n\r\nScript not found"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 404 响应出错: {e}")
        log_request(client_addr, f"GET {path} - Script not found", 404)
        return
    try:
        # 设置 CGI 环境变量
        env = {
            "REQUEST_METHOD": "GET",
            "SCRIPT_NAME": path,
            "QUERY_STRING": urllib.parse.urlparse(path).query
        }
        environ = {key: os.getenv(key, '') for key in ["REQUEST_METHOD", "QUERY_STRING", "SCRIPT_NAME"]}
        # 执行 CGI 脚本
        result = subprocess.run(["python3", script_path], capture_output=True, text=True, env=environ)
        if result.returncode == 0:
            response_body = result.stdout
            use_gzip = "gzip" in headers.get("Accept-Encoding", "")
            if use_gzip:
                response_body = gzip.compress(response_body.encode())
                response = f"{version} 200 OK\r\n" \
                           f"Content-Length: {len(response_body)}\r\n" \
                           f"Content-Type: text/html\r\n" \
                           f"Content-Encoding: gzip\r\n" \
                           f"Server: {AUTHOR}\r\n\r\n"
            else:
                response = f"{version} 200 OK\r\n" \
                           f"Content-Length: {len(response_body)}\r\n" \
                           f"Content-Type: text/html\r\n" \
                           f"Server: {AUTHOR}\r\n\r\n" \
                           f"{response_body}"
            with cache_lock:
                cache[path] = (response_body, response, time.time())
            try:
                client_socket.sendall(response.encode())
                if use_gzip:
                    client_socket.sendall(response_body)
            except Exception as e:
                logging.error(f"发送 CGI 响应出错: {e}")
            log_request(client_addr, f"GET {path} - Script executed successfully", 200)
        else:
            response = f"{version} 500 Internal Server Error\r\nContent-Length: 0\r\n\r\n"
            try:
                client_socket.sendall(response.encode())
            except Exception as e:
                logging.error(f"发送 500 响应出错: {e}")
            log_request(client_addr, f"GET {path} - Script execution failed", 500)
    except Exception as e:
        logging.error(f"执行 CGI 脚本出错: {e}")
        response = f"{version} 500 Internal Server Error\r\nContent-Length: 0\r\n\r\n"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 500 响应出错: {e}")
        log_request(client_addr, f"ERROR - {e}", 500)


def handle_large_file(client_socket, file_path, version, client_addr, keep_alive=False):
    """
    处理大文件请求，使用分块传输
    :param client_socket: 客户端套接字
    :param file_path: 文件路径
    :param version: 协议版本
    :param client_addr: 客户端地址
    :param keep_alive: 是否保持连接
    """
    try:
        with open(file_path, 'rb') as file:
            response_body = file.read()
        use_gzip = "gzip" in headers.get("Accept-Encoding", "")
        if use_gzip:
            response_body = gzip.compress(response_body)
        send_chunked_response(client_socket, response_body, version, client_addr, keep_alive, use_gzip)
        with cache_lock:
            cache[file_path] = (response_body, f"{version} 200 OK\r\n"
                                            f"Transfer-Encoding: chunked\r\n"
                                            f"Server: {AUTHOR}\r\n"
                                            f"Content-Encoding: {'gzip' if use_gzip else ''}\r\n"
                                            f"Connection: {'Close' if not keep_alive else 'Keep-Alive'}\r\n"
                                            f"\r\n", time.time())
    except Exception as e:
        logging.error(f"处理大文件请求出错: {e}")
        response = f"{version} 500 Internal Server Error\r\nContent-Length: 0\r\n"
        if not keep_alive:
            response += "Connection: Close\r\n"
        response += "\r\n"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 500 响应出错: {e}")
        log_request(client_addr, f"ERROR - {e}", 500)


def get_content_type(file_ext):
    """
    根据文件扩展名获取 Content-Type
    :param file_ext: 文件扩展名
    :return: Content-Type
    """
    content_types = {
        ".html": "text/html",
        ".css": "text/css",
        ".js": "application/javascript",
        ".jpg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif"
    }
    return content_types.get(file_ext.lower(), "application/octet-stream")


def handle_login(client_socket, headers, version, client_addr):
    """
    处理登录请求
    :param client_socket: 客户端套接字
    :param headers: 请求头
    :param version: 协议版本
    :param client_addr: 客户端地址
    """
    content_length = int(headers.get("Content-Length", 0))
    body = client_socket.recv(content_length).decode("utf-8")
    params = urllib.parse.parse_qs(body)
    username = params.get("username", [None])[0]
    password = params.get("password", [None])[0]
    if username in users and users[username] == password:
        # 生成会话 ID
        session_id = str(uuid.uuid4())
        sessions[session_id] = username
        response_body = "Login successful"
        response = f"{version} 200 OK\r\n" \
                   f"Set-Cookie: session_id={session_id}; Path=/\r\n" \
                   f"Content-Length: {len(response_body)}\r\n" \
                   f"Content-Type: text/plain\r\n" \
                   f"Server: {AUTHOR}\r\n\r\n" \
                   f"{response_body}"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送登录成功响应出错: {e}")
        log_request(client_addr, f"POST /login - Login successful", 200)
    else:
        response = f"{version} 401 Unauthorized\r\nContent-Length: 0\r\n\r\n"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 401 响应出错: {e}")
        log_request(client_addr, f"POST /login - Login failed", 401)


def validate_cookie(headers):
    """
    验证 Cookie 是否有效
    :param headers: 请求头
    :return: 验证结果
    """
    cookie_header = headers.get("Cookie")
    if cookie_header:
        cookies = cookie_header.split("; ")
        for cookie in cookies:
            key, value = cookie.split("=")
            if key == "session_id" and value in sessions:
                return True
    return False


def handle_profile(client_socket, headers, version, client_addr):
    """
    处理 /profile 端点请求
    :param client_socket: 客户端套接字
    :param headers: 请求头
    :param version: 协议版本
    :param client_addr: 客户端地址
    """
    if not validate_cookie(headers):
        response = f"{version} 401 Unauthorized\r\nContent-Length: 0\r\n\r\n"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 401 响应出错: {e}")
        log_request(client_addr, f"GET /profile - Unauthorized", 401)
        return
    cookie_header = headers.get("Cookie")
    session_id = [cookie.split("=")[1] for cookie in cookie_header.split("; ") if cookie.startswith("session_id=")][0]
    username = sessions[session_id]
    user_info_data = user_info.get(username, {})
    import json
    response_body = json.dumps(user_info_data)
    use_gzip = "gzip" in headers.get("Accept-Encoding", "")
    if use_gzip:
        response_body = gzip.compress(response_body.encode())
        response = f"{version} 200 OK\r\n" \
                   f"Content-Length: {len(response_body)}\r\n" \
                   f"Content-Type: application/json\r\n" \
                   f"Content-Encoding: gzip\r\n" \
                   f"Server: {AUTHOR}\r\n\r\n"
    else:
        response = f"{version} 200 OK\r\n" \
                   f"Content-Length: {len(response_body)}\r\n" \
                   f"Content-Type: application/json\r\n" \
                   f"Server: {AUTHOR}\r\n\r\n" \
                   f"{response_body}"
    try:
        client_socket.sendall(response.encode())
        if use_gzip:
            client_socket.sendall(response_body)
    except Exception as e:
        logging.error(f"发送 /profile 响应出错: {e}")
    log_request(client_addr, f"GET /profile - User info served successfully", 200)


def handle_client(client_socket, client_addr):
    """
    处理客户端请求
    :param client_socket: 客户端套接字
    :param client_addr: 客户端地址
    """
    global headers
    try:
        keep_alive = False
        data = client_socket.recv(1024).decode("utf-8")
        if not data:
            return
        method, path, headers, version = parse_request(data)
        if "Connection" in headers:
            if headers["Connection"].lower() == "keep-alive":
                keep_alive = True
        elif version.startswith("HTTP/1.1"):
            keep_alive = True
        # 检查缓存
        if method == "GET" and path in cache:
            with cache_lock:
                response_body, response_header, stored_time = cache[path]
                if time.time() - stored_time < CACHE_EXPIRATION_TIME:
                    try:
                        client_socket.sendall(response_header.encode())
                        client_socket.sendall(response_body)
                    except Exception as e:
                        logging.error(f"从缓存发送响应出错: {e}")
                    log_request(client_addr, f"GET {path} - File served from cache", 200)
                    if not keep_alive:
                        client_socket.close()
                    return
                else:
                    # 缓存过期，从缓存中移除
                    del cache[path]
        # 处理登录请求
        if method == "POST" and path == "/login":
            handle_login(client_socket, headers, version, client_addr)
            return
        # 仅在请求 /profile 时验证 Cookie
        if path == "/profile" and not validate_cookie(headers):
            response = f"{version} 401 Unauthorized\r\nContent-Length: 0\r\n\r\n"
            try:
                client_socket.sendall(response.encode())
            except Exception as e:
                logging.error(f"发送 401 响应出错: {e}")
            log_request(client_addr, f"{method} {path} - Unauthorized", 401)
            return
        # 处理上传文件列表请求
        if method == "GET" and path == "/uploads-files":
            try:
                files = os.listdir(UPLOAD_DIR)
                response_body = ", ".join(files)
                use_gzip = "gzip" in headers.get("Accept-Encoding", "")
                if use_gzip:
                    response_body = gzip.compress(response_body.encode())
                    response = f"{version} 200 OK\r\n" \
                               f"Content-Length: {len(response_body)}\r\n" \
                               f"Content-Type: text/plain\r\n" \
                               f"Content-Encoding: gzip\r\n" \
                               f"Server: {AUTHOR}\r\n\r\n"
                else:
                    response = f"{version} 200 OK\r\n" \
                               f"Content-Length: {len(response_body)}\r\n" \
                               f"Content-Type: text/plain\r\n" \
                               f"Server: {AUTHOR}\r\n\r\n" \
                               f"{response_body}"
                with cache_lock:
                    cache[path] = (response_body, response, time.time())
                try:
                    client_socket.sendall(response.encode())
                    if use_gzip:
                        client_socket.sendall(response_body)
                except Exception as e:
                    logging.error(f"发送上传文件列表响应出错: {e}")
                log_request(client_addr, f"GET {path} - File list served successfully", 200)
            except Exception as e:
                logging.error(f"处理上传文件列表请求出错: {e}")
                response = f"{version} 500 Internal Server Error\r\nContent-Length: 0\r\n"
                if not keep_alive:
                    response += "Connection: Close\r\n"
                response += "\r\n"
                try:
                    client_socket.sendall(response.encode())
                except Exception as e:
                    logging.error(f"发送 500 响应出错: {e}")
                log_request(client_addr, f"ERROR - {e}", 500)
        # 处理 POST 请求
        elif method == "POST":
            handle_post_request(client_socket, headers, version, client_addr)
        # 处理 CGI 脚本请求
        elif method == "GET" and path.startswith("/cgi-bin/"):
            handle_cgi_script(client_socket, path, headers, version, client_addr)
        # 处理 /profile 端点请求
        elif method == "GET" and path == "/profile":
            handle_profile(client_socket, headers, version, client_addr)
        # 处理 GET 请求
        elif method == "GET":
            if path == "/":
                path = "/index.html"
            file_path = os.path.join(WEB_ROOT, path.lstrip('/'))
            if os.path.isfile(file_path):
                try:
                    if os.path.getsize(file_path) > 1024 * 1024:  # 文件大于 1MB 时使用分块
                        handle_large_file(client_socket, file_path, version, client_addr, keep_alive)
                    else:
                        with open(file_path, 'rb') as file:
                            content = file.read()
                        file_ext = os.path.splitext(file_path)[1]
                        content_type = get_content_type(file_ext)
                        use_gzip = "gzip" in headers.get("Accept-Encoding", "")
                        if use_gzip:
                            content = gzip.compress(content)
                            response = f"{version} 200 OK\r\n" \
                                       f"Content-Length: {len(content)}\r\n" \
                                       f"Content-Type: {content_type}\r\n" \
                                       f"Content-Encoding: gzip\r\n" \
                                       f"Server: {AUTHOR}\r\n"
                        else:
                            response = f"{version} 200 OK\r\n" \
                                       f"Content-Length: {len(content)}\r\n" \
                                       f"Content-Type: {content_type}\r\n" \
                                       f"Server: {AUTHOR}\r\n"
                        if not keep_alive:
                            response += "Connection: Close\r\n"
                        response += "\r\n"
                        with cache_lock:
                            cache[path] = (content, response, time.time())
                        try:
                            client_socket.sendall(response.encode())
                            client_socket.sendall(content)
                        except Exception as e:
                            logging.error(f"发送文件响应出错: {e}")
                        log_request(client_addr, f"GET {path} - File served successfully", 200)
                except Exception as e:
                    logging.error(f"处理文件请求出错: {e}")
                    response = f"{version} 500 Internal Server Error\r\nContent-Length: 0\r\n"
                    if not keep_alive:
                        response += "Connection: Close\r\n"
                    response += "\r\n"
                    try:
                        client_socket.sendall(response.encode())
                    except Exception as e:
                        logging.error(f"发送 500 响应出错: {e}")
                    log_request(client_addr, f"ERROR - {e}", 500)
            else:
                response = f"{version} 404 Not Found\r\nContent-Length: 0\r\n"
                if not keep_alive:
                    response += "Connection: Close\r\n"
                response += "\r\n"
                try:
                    client_socket.sendall(response.encode())
                except Exception as e:
                    logging.error(f"发送 404 响应出错: {e}")
                log_request(client_addr, f"GET {path} - File not found", 404)
        # 处理 HEAD 请求
        elif method == "HEAD":
            if path == "/":
                path = "/index.html"
            file_path = os.path.join(WEB_ROOT, path.lstrip('/'))
            if os.path.isfile(file_path):
                file_ext = os.path.splitext(file_path)[1]
                content_type = get_content_type(file_ext)
                content_length = os.path.getsize(file_path)
                response = f"{version} 200 OK\r\n" \
                           f"Content-Length: {content_length}\r\n" \
                           f"Content-Type: {content_type}\r\n" \
                           f"Server: {AUTHOR}\r\n"
                if not keep_alive:
                    response += "Connection: Close\r\n"
                response += "\r\n"
                try:
                    client_socket.sendall(response.encode())
                except Exception as e:
                    logging.error(f"发送 HEAD 响应出错: {e}")
                log_request(client_addr, f"HEAD {path} - Headers served successfully", 200)
            else:
                response = f"{version} 404 Not Found\r\nContent-Length: 0\r\n"
                if not keep_alive:
                    response += "Connection: Close\r\n"
                response += "\r\n"
                try:
                    client_socket.sendall(response.encode())
                except Exception as e:
                    logging.error(f"发送 404 响应出错: {e}")
                log_request(client_addr, f"HEAD {path} - File not found", 404)
        else:
            response = f"{version} 405 Method Not Allowed\r\nContent-Length: 0\r\n"
            if not keep_alive:
                response += "Connection: Close\r\n"
            response += "\r\n"
            try:
                client_socket.sendall(response.encode())
            except Exception as e:
                logging.error(f"发送 405 响应出错: {e}")
            log_request(client_addr, data.split("\r\n")[0], 405)
        if not keep_alive:
            client_socket.close()
    except Exception as e:
        logging.error(f"处理客户端请求出错: {e}")
        response = "HTTP/1.1 500 Internal Server Error\r\nContent-Length: 0\r\n\r\n"
        try:
            client_socket.sendall(response.encode())
        except Exception as e:
            logging.error(f"发送 500 响应出错: {e}")
        log_request(client_addr, "ERROR", 500)
        client_socket.close()


def start_server():
    """
    启动服务器
    """
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen(5)
    print(f"Server running at https://{HOST}:{PORT}")
    # SSL 上下文配置
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=CERT_FILE, keyfile=KEY_FILE)
    try:
        while True:
            client_socket, client_addr = server_socket.accept()
            ssl_client_socket = context.wrap_socket(client_socket, server_side=True)
            threading.Thread(target=handle_client, args=(ssl_client_socket, client_addr)).start()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        server_socket.close()


if __name__ == "__main__":
    start_server()
    