from wechat_api import get_access_token

t = get_access_token()
print('API连接正常:', t[:10] + '...')
