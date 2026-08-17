"""
第6周项目：AI聊天助手（Function Calling + 流式输出）
用法:
    1. 设置环境变量: set DEEPSEEK_API_KEY=sk-你的key
       或者直接把下面 API_KEY 改成你的 key
    2. 运行: python chat_assistant.py
"""

import json
import os
import sys
import httpx

# 解决 Windows 控制台中文乱码
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ============ 配置区 ============
# Key 从 .env 或环境变量读取，绝不硬编码在代码里
def _load_api_key():
    # 优先读 .env 文件（本地，不提交到GitHub）
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DEEPSEEK_API_KEY="):
                    return line.split("=", 1)[1].strip()
    # 其次读系统环境变量
    return os.environ.get("DEEPSEEK_API_KEY", "sk-在这里填你的Key")

API_KEY = _load_api_key()
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"
# ================================

SYSTEM_PROMPT = "你是一个乐于助人的AI助手。需要实时信息时，请使用提供的工具。"

# ------------------------------------------------------------
# ① 定义工具（模型只看到"名字+描述+参数格式"，看不到你的 Python 代码）
# ------------------------------------------------------------
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询城市天气，返回简短文字（wttr.in 免费API，不需要Key）",
            "parameters": {
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名（英文，如 Beijing）"},
                },
                "required": ["city"],
            },
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "获取当前的日期和时间",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "计算数学表达式，例如 '12*5+3'",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "数学表达式，如 12*5+3"},
                },
                "required": ["expression"],
            },
        },
    },
]


# ------------------------------------------------------------
# ② 工具实现（真正干活的是你，不是模型）
# ------------------------------------------------------------
def run_tool(name, arguments):
    """执行工具，返回结果字符串。模型只给名字+参数，执行权在你手里。"""
    if name == "get_current_time":
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if name == "calculator":
        expr = arguments.get("expression", "")
        # 安全求值：只允许数字和基本运算符
        allowed = set("0123456789+-*/(). ")
        if any(c not in allowed for c in expr):
            return "表达式包含非法字符"
        try:
            # 用空命名空间 eval，防止表达式访问系统函数
            return str(eval(expr, {"__builtins__": {}}, {}))
        except Exception as e:
            return f"计算失败: {e}"
    if name == "get_weather": return get_weather(arguments.get("city", ""))

    return f"未知工具: {name}"
def get_weather(city):
    """查询城市天气，返回简短文字（wttr.in 免费API，不需要Key）"""
    # URL规律：https://wttr.in/城市名?format=3
    url = "https://wttr.in/{city}?format=3"   # ①填域名 ②填城市
    resp = httpx.get(url, timeout=30)
    resp.raise_for_status()                # 如果请求失败会报错，方便排查
    return resp.text   
   
# ------------------------------------------------------------
# ③ 调用 API（支持流式：边收边打印）
# ------------------------------------------------------------
def chat_once(messages, stream=True):
    """调用一次 API，返回 assistant 消息。stream=True 时文字边收边打印。"""
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "stream": stream,
    }
    headers = {"Authorization": f"Bearer {API_KEY}"}

    with httpx.Client(timeout=120) as client:
        with client.stream(
            "POST", f"{BASE_URL}/chat/completions",
            headers=headers, json=payload,
        ) as resp:
            resp.raise_for_status()

            full_content = []
            tool_calls = {}  # index -> {id, name, arguments}

            for line in resp.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":          # 流式结束标记
                    break
                chunk = json.loads(data)
                if not chunk.get("choices"):
                    continue
                delta = chunk["choices"][0].get("delta", {})

                # 文字增量：直接打印
                piece = delta.get("content")
                if piece:
                    full_content.append(piece)
                    print(piece, end="", flush=True)

                # 工具调用增量：需要拼接（参数是分段到达的）
                for tc in delta.get("tool_calls") or []:
                    idx = tc.get("index", 0)
                    slot = tool_calls.setdefault(idx, {"id": "", "name": "", "arguments": ""})
                    if tc.get("id"):
                        slot["id"] = tc["id"]
                    fn = tc.get("function", {})
                    if fn.get("name"):
                        slot["name"] = fn["name"]
                    if fn.get("arguments"):
                        slot["arguments"] += fn["arguments"]

            print()  # 换行

            msg = {"role": "assistant", "content": "".join(full_content)}
            if tool_calls:
                msg["tool_calls"] = [
                    {
                        "id": slot["id"],
                        "type": "function",
                        "function": {"name": slot["name"], "arguments": slot["arguments"]},
                    }
                    for slot in tool_calls.values()
                ]
            return msg


# ------------------------------------------------------------
# ④ 主循环：问答 + 工具调用闭环（最多循环 3 轮）
# ------------------------------------------------------------
def main():
    if "在这里填" in API_KEY:
        print("❌ 还没配置 API Key！")
        print("   方式1: set DEEPSEEK_API_KEY=sk-你的key  (推荐)")
        print("   方式2: 打开代码，把 API_KEY 改成 'sk-你的key'")
        print("   Key 获取: https://platform.deepseek.com 注册 → API Keys → 创建")
        return

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    print("🤖 AI 聊天助手已启动（支持流式输出 + 工具调用）")
    print("   试试：现在几点了？ | 计算 12*5+3 | 你好")
    print("   输入 exit 退出\n")

    while True:
        user = input("你: ").strip()
        if user.lower() in ("exit", "quit", "q"):
            print("👋 再见！")
            break
        if not user:
            continue

        messages.append({"role": "user", "content": user})

        for _ in range(3):  # 工具调用最多 3 轮，防止死循环
            print("AI: ", end="", flush=True)
            msg = chat_once(messages)
            messages.append(msg)

            # 模型没要求调工具 → 回答结束
            if not msg.get("tool_calls"):
                break

            # 模型要求调工具 → 执行 → 结果回传
            for tc in msg["tool_calls"]:
                name = tc["function"]["name"]
                try:
                    arguments = json.loads(tc["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                print(f"  🔧 调用工具: {name}({arguments})")
                result = run_tool(name, arguments)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                })

        # 防上下文膨胀：只保留 system + 最近 20 条
        if len(messages) > 21:
            messages = messages[:1] + messages[-20:]


if __name__ == "__main__":
    main()
# -*- coding: utf-8 -*-
