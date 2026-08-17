# -*- coding: utf-8 -*-
"""
练习1：从"看懂"到"会写" —— 填空练习
=====================================
规则：
1. 打开 chat_assistant.py 对照着看（可以看，不算作弊）
2. 把下面 5 个 ____①____ 填上
3. 填完运行：py -3.11 练习1_填空.py
4. 能跑通 = 这些代码是你写的了

提示：所有空都跟 chat_assistant.py 里一模一样，照抄即可。
     抄完大声读一遍，再合上文件回忆一遍——这就是在练"写作词汇"。
"""

import json
import os
import sys
import httpx

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# ===== ① 配置区：API Key =====
API_KEY = os.environ.get("DEEPSEEK_API_KEY", "sk-在这里填你的Key")
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

# ===== ② 工具1：查时间 =====
def get_current_time():
    """返回当前日期和时间字符串"""
    from datetime import ____①____
    return datetime.now().strftime("____②____")

# ===== ③ 工具2：计算器 =====
def calculator(expression):
    """安全计算数学表达式"""
    allowed = set("0123456789+-*/(). ")
    if any(c not in allowed for c in expression):
        return "表达式包含非法字符"
    try:
        return str(____③____(expression, {"__builtins__": {}}, {}))
    except Exception as e:
        return f"计算失败: {e}"

# ===== ④ 工具清单（模型只看这个）=====
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "____④____",
            "description": "获取当前的日期和时间",
            "parameters": {"type": "object", "properties": {}, "required": []},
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
                    "expression": {"type": "string", "description": "数学表达式"},
                },
                "required": ["expression"],
            },
        },
    },
]

# ===== ⑤ 工具实现 =====
def run_tool(name, arguments):
    if name == "get_current_time":
        return get_current_time()
    if name == "calculator":
        return calculator(arguments.get("expression", ""))
    return f"未知工具: {name}"

# ===== ⑥ 调用API（支持流式）=====
def chat_once(messages, stream=True):
    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": TOOLS,
        "tool_choice": "auto",
        "stream": stream,
    }
    headers = {
        "____⑤____": f"Bearer {API_KEY}"
    }

    with httpx.Client(timeout=120) as client:
        with client.stream(
            "POST", f"{BASE_URL}/chat/completions",
            headers=headers, json=payload,
        ) as resp:
            resp.raise_for_status()

            full_content = []
            tool_calls = {}

            for line in resp.iter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                chunk = json.loads(data)
                if not chunk.get("choices"):
                    continue
                delta = chunk["choices"][0].get("delta", {})

                piece = delta.get("content")
                if piece:
                    full_content.append(piece)
                    print(piece, end="", flush=True)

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

            print()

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

# ===== ⑦ 主循环 =====
def main():
    if "在这里填" in API_KEY:
        print("❌ 还没配置 API Key！去 https://platform.deepseek.com 注册")
        return

    messages = [{"role": "system", "content": "你是一个乐于助人的AI助手。"}]
    print("🤖 练习版聊天助手已启动（输入 exit 退出）")

    while True:
        user = input("你: ").strip()
        if user.lower() in ("exit", "quit", "q"):
            break
        if not user:
            continue

        messages.append({"role": "user", "content": user})

        for _ in range(3):
            print("AI: ", end="", flush=True)
            msg = chat_once(messages)
            messages.append(msg)

            if not msg.get("tool_calls"):
                break

            for tc in msg["tool_calls"]:
                name = tc["function"]["name"]
                try:
                    arguments = json.loads(tc["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                result = run_tool(name, arguments)
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                })

if __name__ == "__main__":
    main()

# ============================================
# 答案（先自己填，实在不行再看）：
# ① datetime
# ② %Y-%m-%d %H:%M:%S
# ③ eval
# ④ get_current_time
# ⑤ Authorization
# ============================================
