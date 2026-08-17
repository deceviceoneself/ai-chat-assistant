# -*- coding: utf-8 -*-
"""
练习2：给聊天助手加"查天气"工具
================================
步骤：
1. 先在浏览器打开  https://wttr.in/Beijing?format=3  看看返回什么
2. 填下面的空（①~③）
3. 运行：py -3.11 练习2_加天气工具.py
4. 分别测试：Beijing（英文城市名最稳）、Tokyo、London

提示：
- 所有空都在 chat_assistant.py 或本文件里能找到答案
- 城市名建议用英文（Beijing / Shanghai / Tokyo），中文需要额外编码，先不碰
"""

import httpx

def get_weather(city):
    """查询城市天气，返回简短文字（wttr.in 免费API，不需要Key）"""
    # URL规律：https://wttr.in/城市名?format=3
    url = "https://wttr.in/{city}?format=3"   # ①填域名 ②填城市
    resp = httpx.get(url, timeout=30)
    resp.raise_for_status()                # 如果请求失败会报错，方便排查
    return resp.text                  # ③填 .text（拿文本）还是 .json()（拿数据）？

# ============ 测试区 ============
if __name__ == "__main__":
    city = input("输入城市（英文，如 Beijing）: ").strip()
    if not city:
        city = "Beijing"
    try:
        result = get_weather(city)
        print(f"🌤 {city} 的天气: {result}")
    except Exception as e:
        print(f"❌ 查询失败: {e}")
        print("   检查：城市名是不是英文？网络通不通？")

# ============================================
# 答案（先自己填，实在不行再看）：
# ① https://wttr.in
# ② {city}   （注意是花括号，f-string 才能填变量）
# ③ .text    （format=3 返回的是纯文本，不是JSON）
# ============================================
