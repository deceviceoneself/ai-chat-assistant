# 🤖 第6周项目实战：AI聊天助手（Function Calling + 流式）

> 目标：从"知道原理"到"跑通代码"。按步骤抄，每步都能运行、能看到结果。
> 环境：Python 3.8 + httpx（已装好，不用再装任何包）

---

## 为什么"知道原理却动不了手"？

因为缺一个**最小可运行闭环**。原理是散的（API、消息、工具），代码是整的。
本教程把闭环拆成 4 个台阶，每个台阶都能跑、都能看到输出，爬完就通了。

**先解决一件最重要的事：搞到一个 API Key（没有它项目跑不起来）。**

推荐 **DeepSeek**（国内直连、便宜、兼容 OpenAI 格式）：
1. 打开 https://platform.deepseek.com 注册（手机号即可）
2. 登录后左侧找「API Keys」→ 创建 Key（形如 `sk-xxxxxxxx`）
3. 充值几块钱就够练习（很便宜，一次对话几分钱）

拿到 Key 后，在命令行设置（每次打开新窗口都要设，或写入系统环境变量）：

```bat
set DEEPSEEK_API_KEY=sk-你的key
```

> 你有 OpenAI/其他兼容 Key 也可以，教程最后有切换说明。

---

## 台阶1：5 行代码跑通第一次对话（核心闭环）

先别管工具和流式，**能问一句、答一句** 就是胜利。

新建 `step1.py`，内容照抄：

```python
import httpx

API_KEY = "sk-你的key"           # 填你的 Key
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

resp = httpx.post(
    f"{BASE_URL}/chat/completions",
    headers={"Authorization": f"Bearer {API_KEY}"},
    json={
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "你是一个乐于助人的AI助手。"},
            {"role": "user", "content": "用一句话介绍你自己"},
        ],
    },
    timeout=60,
)
print(resp.json()["choices"][0]["message"]["content"])
```

运行：

```bat
python step1.py
```

**你看到了什么**：AI 回了一段自我介绍。

**原理（背下来，面试要讲）**：
- `messages` 是对话历史列表，`system` 设定角色，`user` 是提问
- 整个请求本质是 `POST {BASE_URL}/chat/completions` + 一个 JSON
- 返回 JSON 里 `choices[0].message.content` 就是回答
- LLM 是**无状态的**——它不记得上次对话，多轮对话靠你每次把全部历史发过去

---

## 台阶2：加多轮对话（理解 messages 是"记账本"）

把 messages 放到循环外面，每次把新问题 append 进去，再整个发过去。

新建 `step2.py`：

```python
import httpx

API_KEY = "sk-你的key"
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

messages = [{"role": "system", "content": "你是一个乐于助人的AI助手。"}]

while True:
    user = input("你: ").strip()
    if user.lower() in ("exit", "quit", "q"):
        break
    messages.append({"role": "user", "content": user})   # 记账：记下用户说的话

    resp = httpx.post(
        f"{BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {API_KEY}"},
        json={"model": MODEL, "messages": messages},
        timeout=60,
    )
    reply = resp.json()["choices"][0]["message"]["content"]
    messages.append({"role": "assistant", "content": reply})  # 记账：记下AI说的话
    print(f"AI: {reply}")
```

**原理**：
- 每次请求 = 把**完整对话历史**（messages 列表）发给模型
- 模型根据全部历史生成下一句 → 把回答也 append 进历史 → 下一轮继续
- 这就是"记忆"的本质：**不是模型记得，是你帮它记**

---

## 台阶3：加流式输出（streaming/SSE）

用户不用干等，AI 一个字一个字蹦出来。原理是 HTTP 长连接逐行推送（SSE）。

新建 `step3.py`：

```python
import json
import httpx

API_KEY = "sk-你的key"
BASE_URL = "https://api.deepseek.com"
MODEL = "deepseek-chat"

messages = [{"role": "system", "content": "你是一个乐于助人的AI助手。"}]
user = input("你: ").strip()
messages.append({"role": "user", "content": user})

with httpx.Client(timeout=120) as client:
    with client.stream(
        "POST", f"{BASE_URL}/chat/completions",
        headers={"Authorization": f"Bearer {API_KEY}"},
        json={"model": MODEL, "messages": messages, "stream": True},
    ) as resp:
        print("AI: ", end="", flush=True)
        full = []
        for line in resp.iter_lines():
            if not line or not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":          # 结束标记
                break
            chunk = json.loads(data)
            piece = chunk["choices"][0]["delta"].get("content")
            if piece:
                full.append(piece)
                print(piece, end="", flush=True)   # 边收边打印
print()
```

**原理（面试必问）**：
- 请求里加 `"stream": True`，响应变成 SSE 格式：一行 `data: {...}` + 一行空行
- 每个 `data:` 行是**一个 token 增量**（delta），逐行解析、逐行展示
- 最后一行 `data: [DONE]` 表示结束
- 前端（Chainlit/Streamlit）就是靠这个实现打字机效果

---

## 台阶4：加 Function Calling（本周核心！）

### 先理解闭环（4步，面试就考这个）

```
你问："现在几点？"
   │
① 发消息 + 工具清单  →  模型
   │
② 模型决定：调用 get_current_time 工具，参数 {}
   （返回 tool_calls，而不是直接回答）
   │
③ 你执行工具，拿到真实结果 "2026-08-15 11:30:00"
   │
④ 把结果作为 role=tool 的消息回传 → 模型
   │
⑤ 模型基于结果生成最终回答："现在是 2026年8月15日 11:30"
```

**关键认知**：模型**不会真的执行**任何代码，它只负责"决定调哪个工具、参数填什么"，**执行权永远在你手里**。这保证了安全（比如模型永远不会真的删你的文件，除非你的工具允许）。

### 完整可运行代码

我已经把台阶1-4 整合成了完整版 `chat_assistant.py`（本目录下），直接用：

```bat
python chat_assistant.py
```

代码里做了这几件事（对着代码看）：
1. **定义工具**（TOOLS 列表）：`get_current_time`（查时间）、`calculator`（算表达式）
2. **工具实现**（run_tool 函数）：模型只给"名字+参数"，真正干活的是你的 Python 函数
3. **工具调用循环**：模型要求调工具 → 执行 → 结果回传 → 模型再回答，最多循环 3 轮
4. **流式**：文字部分边收边打印；工具调用增量（delta.tool_calls）单独拼接
5. **防膨胀**：对话太长时只保留 system + 最近 20 条

### 试试问它

```
你: 现在几点了？
   🔧 调用工具: get_current_time({})
AI: 现在是 2026年8月15日 11:30

你: 计算 12*5+3
   🔧 调用工具: calculator({'expression': '12*5+3'})
AI: 结果是 63

你: 你好
AI: （直接回答，不调工具）
```

**注意观察**：只有需要工具时才调工具，普通聊天直接答——这就是 `tool_choice: "auto"` 的作用。

---

## 面试怎么讲这个项目（30秒版）

> "我实现了一个支持 Function Calling 和流式输出的 AI 聊天助手。
> 核心是把工具清单通过 tools 参数传给模型，模型决定调用哪个工具并给出参数，
> 我在本地执行后把结果作为 tool 消息回传，模型再基于真实结果回答。
> 这样模型就能获取实时数据——比如当前时间、计算结果——而不只是靠训练数据里的旧知识。
> 流式输出用 SSE 逐 token 返回，体验上首字延迟更低。
> 这让我真正理解了 Agent 的原理：Agent 本质上就是'模型决策 + 工具执行'的循环。"

---

## 常见报错排查

| 报错 | 原因 | 解决 |
|---|---|---|
| `401 Authentication Fails` | Key 错或没设 | 检查 `set DEEPSEEK_API_KEY=sk-xxx`，重启命令行再试 |
| `Connection error` | 网络不通 | 确认能访问 api.deepseek.com；挂代理的试试关掉 |
| `402 Insufficient Balance` | 余额不足 | 去 DeepSeek 平台充值几块钱 |
| 中文乱码 | 控制台编码 | 代码顶部已加 `sys.stdout.reconfigure(encoding="utf-8")` |

## 用 OpenAI / 其他兼容 Key 怎么切换

把代码顶部这三行改掉即可（OpenAI 官方要钱且国内访问不稳定，不推荐）：

```python
API_KEY  = "sk-你的key"                    # 换成你的 key
BASE_URL = "https://api.deepseek.com"      # OpenAI 用 https://api.openai.com/v1
MODEL    = "deepseek-chat"                 # OpenAI 用 gpt-4o-mini
```

---

## 完成后自测（对照打卡）

- [ ] 台阶1-4 都跑通，能看到输出
- [ ] 能说清 Function Calling 的 4 步闭环（面试原题）
- [ ] 能说清流式输出是怎么实现的（SSE / delta / [DONE]）
- [ ] 能解释"模型为什么不直接执行代码，执行权在哪"
- [ ] 进阶：把 get_current_time 换成查天气/查汇率 API，思路完全一样
