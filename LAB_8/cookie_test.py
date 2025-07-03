import requests
import urllib3

# 禁用 InsecureRequestWarning 警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 服务器地址和端口
SERVER_URL = 'https://47.93.3.174:8080'
# 登录信息
login_data = {
    'username': 'user1',
    'password': 'password1'
}


# 未登录状态下访问 /profile 端点
def test_unauthenticated_profile():
    try:
        requests.get(f'{SERVER_URL}/profile', verify=False)
        print("未登录状态下尝试访问 /profile 端点")
    except requests.RequestException as e:
        print(f"未登录访问出错: {e}")


# 登录状态下访问 /profile 端点
def test_authenticated_profile():
    session = requests.Session()
    # 发送登录请求
    login_response = session.post(f'{SERVER_URL}/login', data=login_data, verify=False)
    if login_response.status_code == 200:
        print("登录成功")


if __name__ == "__main__":
    # 测试未登录状态
    test_unauthenticated_profile()
    print("\n---\n")
    # 测试登录状态
    session = requests.Session()
    test_authenticated_profile()
