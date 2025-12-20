#!/usr/bin/env python3
import os
import sys
import subprocess
import json
import time
import re
import csv
from datetime import datetime
from pathlib import Path

import requests


def load_config(config_path="config.json"):
    """Load configuration from JSON file"""
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        return config
    except FileNotFoundError:
        print(f"❌ 配置文件 {config_path} 未找到", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"❌ 配置文件 {config_path} 格式错误", file=sys.stderr)
        sys.exit(1)


# Load configuration
config = load_config()
llm_config = config["llm_config"]
API_URL = llm_config["api_url"]
MODEL = llm_config["model"]
API_KEY_ENV_VAR = llm_config.get("api_key_env_var", "DASHSCOPE_API_KEY")
API_KEY = os.getenv(API_KEY_ENV_VAR)

if not API_KEY:
    print(f"❌ 请设置环境变量 {API_KEY_ENV_VAR}", file=sys.stderr)
    sys.exit(1)

def call_qwen(messages):
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    # Determine API format based on the API URL
    if "dashscope.aliyuncs.com" in API_URL:
        # Aliyun DashScope format
        payload = {
            "model": MODEL,
            "input": {
                "messages": messages
            },
            "parameters": llm_config.get("parameters", {"result_format": "message"})
        }
        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            return data['output']['choices'][0]['message']['content']
        except Exception as e:
            print(f"⚠️ DashScope API 调用失败: {e}", file=sys.stderr)
            return None

    elif "api.openai.com" in API_URL or "jeniya.cn" in API_URL:
        # OpenAI compatible format (including jeniya.cn)
        payload = {
            "model": MODEL,
            "messages": messages
        }

        # Add any parameters from config (like temperature)
        params = llm_config.get("parameters", {})
        payload.update(params)

        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['message']['content']
        except Exception as e:
            print(f"⚠️ OpenAI/jeniya.cn API 调用失败: {e}", file=sys.stderr)
            return None

    elif "api.anthropic.com" in API_URL:
        # Anthropic Claude format
        # Convert messages to Anthropic format
        anthropic_messages = []
        system_message = None

        for msg in messages:
            if msg["role"] == "system":
                system_message = msg["content"]
            else:
                anthropic_messages.append({
                    "role": "user" if msg["role"] == "user" else "assistant",
                    "content": [{"type": "text", "text": msg["content"]}]
                })

        payload = {
            "model": MODEL,
            "messages": anthropic_messages,
            "max_tokens": 1024
        }

        if system_message:
            payload["system"] = system_message

        headers["x-api-key"] = API_KEY  # Anthropic uses x-api-key header
        del headers["Authorization"]  # Remove Authorization header for Anthropic

        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            return "".join([block["text"] for block in data['content']])
        except Exception as e:
            print(f"⚠️ Anthropic API 调用失败: {e}", file=sys.stderr)
            return None

    else:
        # Default to DashScope format for other APIs
        payload = {
            "model": MODEL,
            "input": {
                "messages": messages
            },
            "parameters": llm_config.get("parameters", {"result_format": "message"})
        }
        try:
            response = requests.post(API_URL, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            data = response.json()
            return data['output']['choices'][0]['message']['content']
        except Exception as e:
            print(f"⚠️ API 调用失败: {e}", file=sys.stderr)
            return None

def execute_command(cmd, session_id):
    """执行 shell 命令，返回 (stdout, stderr, returncode)，并记录操作"""
    print(f"🔧 执行命令: {cmd}")
    
    start_time = time.time()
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
        duration = round(time.time() - start_time, 3)
        
        print(f"📤 命令执行结果:\nExit Code: {code}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}")
        
        # 记录操作到 CSV
        log_action(session_id, "shell", "-", cmd, code, code == 0, duration)
        
        return stdout, stderr, code
    except subprocess.TimeoutExpired:
        error_msg = "命令执行超时"
        duration = round(time.time() - start_time, 3)
        print(f"📤 命令执行结果:\nSTDERR:\n{error_msg}")
        
        # 记录超时操作
        log_action(session_id, "shell", "-", cmd, -1, False, duration)
        
        return "", error_msg, -1
    except Exception as e:
        error_msg = str(e)
        duration = round(time.time() - start_time, 3)
        print(f"📤 命令执行结果:\nSTDERR:\n{error_msg}")
        
        # 记录异常操作
        log_action(session_id, "shell", "-", cmd, -1, False, duration)
        
        return "", error_msg, -1

def read_file(path, session_id):
    p = Path(path)
    start_time = time.time()
    if p.exists():
        content = p.read_text(encoding='utf-8')
        duration = round(time.time() - start_time, 3)
        print(f"📖 读取文件: {path}\n内容:\n{content}")
        
        # 记录操作
        log_action(session_id, "read", path, "", None, True, duration)
        
        return content
    else:
        error_msg = f"❌ 文件不存在: {path}"
        duration = round(time.time() - start_time, 3)
        print(error_msg)
        
        # 记录失败操作
        log_action(session_id, "read", path, "", None, False, duration)
        
        return error_msg

def write_file(path, content, session_id):
    p = Path(path)
    start_time = time.time()
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        msg = f"✅ 已写入文件: {path}"
        duration = round(time.time() - start_time, 3)
        print(msg)
        
        # 记录操作
        log_action(session_id, "write", path, content[:100] + "..." if len(content) > 100 else content, None, True, duration)
        
        return msg
    except Exception as e:
        error_msg = f"❌ 写入文件失败: {e}"
        duration = round(time.time() - start_time, 3)
        print(error_msg)
        
        # 记录失败操作
        log_action(session_id, "write", path, "", None, False, duration)
        
        return error_msg

def log_action(session_id, action_type, target, command_or_content, exit_code, success, duration_sec):
    """记录操作到 CSV 文件"""
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    # 使用会话ID生成操作日志文件名
    actions_file = logs_dir / f"actions_{session_id}.csv"
    
    # 如果文件不存在，写入表头
    write_header = not actions_file.exists()
    
    with open(actions_file, mode='a', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['timestamp', 'action_type', 'target', 'command_or_content', 'exit_code', 'success', 'duration_sec', 'session_id']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        if write_header:
            writer.writeheader()
        
        writer.writerow({
            'timestamp': datetime.now().isoformat(),
            'action_type': action_type,
            'target': target,
            'command_or_content': command_or_content.replace('\n', '\\n'),  # 避免换行破坏CSV格式
            'exit_code': exit_code,
            'success': success,
            'duration_sec': duration_sec,
            'session_id': session_id
        })

def log_conversation(session_id, role, content):
    """记录对话到 JSONL 文件"""
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    
    session_file = logs_dir / f"session_{session_id}.jsonl"
    
    with open(session_file, mode='a', encoding='utf-8') as f:
        f.write(json.dumps({"role": role, "content": content}, ensure_ascii=False) + '\n')

def parse_action(response):
    """
    从 Qwen 的回复中解析出操作指令
    返回: (action_type, action_content) 或 (None, None)
    """
    if not response or not response.strip():
        return None, None
        
    # 正则匹配三种操作
    shell_match = re.search(r"EXECUTE_SHELL:\s*(.+?)(?:\n|$)", response, re.IGNORECASE | re.DOTALL)
    read_match = re.search(r"READ_FILE:\s*(.+?)(?:\n|$)", response, re.IGNORECASE | re.DOTALL)
    write_match = re.search(r"WRITE_FILE:\s*(.+?)(?:\n|$)", response, re.IGNORECASE | re.DOTALL)
    complete_match = re.search(r"TASK_COMPLETE:\s*(.*)", response, re.IGNORECASE | re.DOTALL)

    if complete_match:
        return "complete", complete_match.group(1).strip()
    elif shell_match:
        return "shell", shell_match.group(1).strip()
    elif read_match:
        return "read", read_match.group(1).strip()
    elif write_match:
        return "write", write_match.group(1).strip()

    return None, None

def main():
    print("🚀 欢迎使用 Qwen Agent CLI 工具 v5")
    print("请输入你的任务描述（输入 'quit' 退出）：")

    # 生成会话ID（时间戳）
    session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 初始化对话历史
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
    
    # 记录初始系统消息
    log_conversation(session_id, "system", conversation[0]["content"])

    while True:
        user_input = input("\n👤 你的任务: ").strip()
        if user_input.lower() in ('quit', 'exit'):
            print("👋 再见！")
            break
        if not user_input:
            continue

        conversation.append({"role": "user", "content": user_input})
        log_conversation(session_id, "user", user_input)

        max_steps = 20  # 防止无限循环的步骤限制
        step_count = 0
        
        while step_count < max_steps:
            step_count += 1
            print(f"\n🔄 步骤 #{step_count}")
            
            # 调用 Qwen 获取下一步操作
            response = call_qwen(conversation)
            if not response:
                print("❌ 无法获取 Qwen 响应，中止当前任务。")
                break

            print(f"\n🧠 Qwen: {response}")
            conversation.append({"role": "assistant", "content": response})
            log_conversation(session_id, "assistant", response)

            # 解析操作
            action_type, action_content = parse_action(response)
            
            if action_type == "complete":
                print(f"✅ 任务已完成！结果: {action_content}")
                break
            elif action_type == "shell":
                cmd = action_content
                stdout, stderr, code = execute_command(cmd, session_id)
                result_str = f"[SHELL_RESULT]\nExit Code: {code}\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}"
                conversation.append({"role": "user", "content": result_str})
                log_conversation(session_id, "user", result_str)
            elif action_type == "read":
                path = action_content
                content = read_file(path, session_id)
                result_str = f"[FILE_CONTENT]\nPath: {path}\nContent:\n{content}"
                conversation.append({"role": "user", "content": result_str})
                log_conversation(session_id, "user", result_str)
            elif action_type == "write":
                parts = action_content.split('|', 1)
                if len(parts) != 2:
                    result = "❌ WRITE_FILE 格式错误，应为: WRITE_FILE: /path | 内容"
                else:
                    path, content = parts[0].strip(), parts[1].strip()
                    result = write_file(path, content, session_id)
                result_str = f"[WRITE_RESULT]\n{result}"
                conversation.append({"role": "user", "content": result_str})
                log_conversation(session_id, "user", result_str)
            else:
                # 无法解析操作，可能是澄清问题或解释性文字
                print("🤔 Qwen 似乎没有提供明确的操作指令，询问用户是否需要继续...")
                user_choice = input("是否继续等待 Qwen 指令？(y/n，默认y): ").strip().lower()
                if user_choice == 'n':
                    print("手动终止当前任务。")
                    break
                else:
                    # 将当前响应作为信息反馈，让 Qwen 知道它需要提供操作
                    feedback = "请提供下一步操作指令，或以 TASK_COMPLETE: 开头说明任务完成。"
                    conversation.append({"role": "user", "content": feedback})
                    log_conversation(session_id, "user", feedback)

        if step_count >= max_steps:
            print(f"⚠️ 达到最大步骤限制 ({max_steps})，终止当前任务。")

        # 一轮任务结束，等待新任务
        print("\n📌 请输入下一个任务（或 quit 退出）：")

if __name__ == "__main__":
    main()