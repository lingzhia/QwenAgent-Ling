#!/usr/bin/env python3
import os
import sys
import subprocess
import json
import time
import re
from pathlib import Path

import requests

# 配置
API_URL = "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation"
MODEL = "qwen-max"
API_KEY = os.getenv("DASHSCOPE_API_KEY")

if not API_KEY:
    print("❌ 请设置环境变量 DASHSCOPE_API_KEY", file=sys.stderr)
    sys.exit(1)

def call_qwen(messages):
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": MODEL,
        "input": {
            "messages": messages
        },
        "parameters": {
            "result_format": "message"
        }
    }
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        return data['output']['choices'][0]['message']['content']
    except Exception as e:
        print(f"⚠️ Qwen API 调用失败: {e}", file=sys.stderr)
        return None

def execute_command(cmd):
    """执行 shell 命令，返回 (stdout, stderr, returncode)"""
    print(f"🔧 执行命令: {cmd}")
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=90
        )
        stdout = result.stdout
        stderr = result.stderr
        code = result.returncode
        print(f"📤 命令执行结果:\nExit Code: {code}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")
        return stdout, stderr, code
    except subprocess.TimeoutExpired:
        error_msg = "命令执行超时"
        print(f"📤 命令执行结果:\nSTDERR:\n{error_msg}")
        return "", error_msg, -1
    except Exception as e:
        error_msg = str(e)
        print(f"📤 命令执行结果:\nSTDERR:\n{error_msg}")
        return "", error_msg, -1

def read_file(path):
    p = Path(path)
    if p.exists():
        content = p.read_text(encoding='utf-8')
        print(f"📖 读取文件: {path}\n内容:\n{content}")
        return content
    else:
        error_msg = f"❌ 文件不存在: {path}"
        print(error_msg)
        return error_msg

def write_file(path, content):
    p = Path(path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        msg = f"✅ 已写入文件: {path}"
        print(msg)
        return msg
    except Exception as e:
        error_msg = f"❌ 写入文件失败: {e}"
        print(error_msg)
        return error_msg

def parse_action(response):
    """
    从 Qwen 的回复中解析出操作指令
    返回: (action_type, action_content) 或 (None, None)
    """
    # 正则匹配三种操作
    shell_match = re.search(r"EXECUTE_SHELL:\s*(.+?)(?:\n|$)", response, re.IGNORECASE)
    read_match = re.search(r"READ_FILE:\s*(.+?)(?:\n|$)", response, re.IGNORECASE)
    write_match = re.search(r"WRITE_FILE:\s*(.+?)(?:\n|$)", response, re.IGNORECASE)

    if shell_match:
        return "shell", shell_match.group(1).strip()
    elif read_match:
        return "read", read_match.group(1).strip()
    elif write_match:
        return "write", write_match.group(1).strip()

    return None, None

def main():
    print("🚀 欢迎使用 Qwen Agent CLI 工具 v3")
    print("请输入你的任务描述（输入 'quit' 退出）：")

    # 对话历史
    conversation = [
        {
            "role": "system",
            "content": (
                "你是一个运行在 Ubuntu 无图形界面系统的智能代理。\n"
                "用户会给你一个任务，你需要规划并执行一系列操作来完成它。\n"
                "你可以执行以下操作：\n"
                "- EXECUTE_SHELL: command\n"
                "- READ_FILE: /path/to/file\n"
                "- WRITE_FILE: /path/to/file | content\n"
                "每次只执行一个操作。执行后，我会把结果返回给你。\n"
                "根据结果决定下一步行动。如果任务信息不足，请直接提问要求用户补充细节。\n"
                "当任务完全完成后，以 'TASK_COMPLETE: ' 开头说明结果。"
            )
        }
    ]

    while True:
        user_input = input("\n👤 你的任务: ").strip()
        if user_input.lower() in ('quit', 'exit'):
            print("👋 再见！")
            break
        if not user_input:
            continue

        conversation.append({"role": "user", "content": user_input})

        while True:
            # 调用 Qwen 获取下一步操作
            response = call_qwen(conversation)
            if not response:
                print("❌ 无法获取 Qwen 响应，中止当前任务。")
                break

            print(f"\n🧠 Qwen: {response}")
            conversation.append({"role": "assistant", "content": response})

            # 检查是否完成
            if response.strip().startswith("TASK_COMPLETE:"):
                print("✅ 任务已完成！")
                break

            # 检查是否是澄清问题
            action_type, action_content = parse_action(response)
            if action_type is None:
                # 视为需要用户澄清
                clarification = input("❓ 请补充信息: ").strip()
                conversation.append({"role": "user", "content": clarification})
                continue

            # 执行解析出的操作
            try:
                if action_type == "shell":
                    cmd = action_content
                    stdout, stderr, code = execute_command(cmd)
                    result_str = f"[SHELL_RESULT]\nExit Code: {code}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}"
                    conversation.append({"role": "user", "content": result_str})

                elif action_type == "read":
                    path = action_content
                    content = read_file(path)
                    result_str = f"[FILE_CONTENT]\nPath: {path}\nContent:\n{content}"
                    conversation.append({"role": "user", "content": result_str})

                elif action_type == "write":
                    parts = action_content.split('|', 1)
                    if len(parts) != 2:
                        result = "❌ WRITE_FILE 格式错误，应为: WRITE_FILE: /path | 内容"
                    else:
                        path, content = parts[0].strip(), parts[1].strip()
                        result = write_file(path, content)
                    result_str = f"[WRITE_RESULT]\n{result}"
                    conversation.append({"role": "user", "content": result_str})

                else:
                    error_msg = "⚠️ 解析出未知操作类型"
                    print(error_msg)
                    conversation.append({"role": "user", "content": error_msg})

            except Exception as e:
                error_msg = f"❌ 执行操作时出错: {e}"
                print(error_msg)
                conversation.append({"role": "user", "content": error_msg})

        # 一轮任务结束，等待新任务
        print("\n📌 请输入下一个任务（或 quit 退出）：")

if __name__ == "__main__":
    main()