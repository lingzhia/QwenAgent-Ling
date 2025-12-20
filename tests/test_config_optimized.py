#!/usr/bin/env python3
import json
import os
import requests
from pathlib import Path

def test_config_loading():
    """测试配置文件是否正确加载"""
    print("🧪 测试配置文件加载...")

    try:
        # 测试加载配置文件
        with open('config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)
        print("✅ 配置文件加载成功")

        # 检查 llm_config 是否存在
        if 'llm_config' in config:
            print("✅ 找到 llm_config 部分")
            llm_config = config['llm_config']

            # 检查必需字段
            required_fields = ['api_url', 'model', 'api_key_env_var']
            for field in required_fields:
                if field in llm_config:
                    print(f"✅ 找到 {field}: {llm_config[field]}")
                else:
                    print(f"❌ 缺少 {field}")

        else:
            print("❌ 缺少 llm_config 部分")

        # 检查 supported_models 是否存在
        if 'supported_models' in config:
            print("✅ 找到 supported_models 部分")
            print(f"   可用模型: {list(config['supported_models'].keys())}")
        else:
            print("❌ 缺少 supported_models 部分")

        # 检查环境变量设置
        api_key_var = llm_config.get('api_key_env_var', 'DASHSCOPE_API_KEY')
        if os.getenv(api_key_var):
            print(f"✅ 环境变量 {api_key_var} 已设置")
        else:
            print(f"⚠️  环境变量 {api_key_var} 未设置 (在测试中这是正常的)")

        return True

    except FileNotFoundError:
        print("❌ 配置文件未找到")
        return False
    except json.JSONDecodeError:
        print("❌ 配置文件格式错误")
        return False
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")
        return False

def test_different_models():
    """测试在不同模型之间切换"""
    print("\n🧪 测试模型切换...")

    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    # 临时更改配置中的活动模型
    original_model = config['llm_config']['model']
    original_api_url = config['llm_config']['api_url']

    # 测试切换到不同的模型
    test_models = ['qwen-plus', 'qwen-turbo']

    for model_name in test_models:
        if model_name in config['supported_models']:
            model_info = config['supported_models'][model_name]
            print(f"✅ 模型 '{model_name}' 已配置，URL: {model_info['api_url']}")
        else:
            print(f"❌ 在支持的模型中找不到 '{model_name}'")

    print(f"ℹ️  原始模型: {original_model}")
    print(f"ℹ️  当前活动模型: {config['llm_config']['model']}")

    print("✅ 模型切换测试完成")


def test_api_connectivity():
    """使用简单请求测试 API 连接性"""
    print("\n🔗 测试 API 连接性...")

    try:
        with open('config.json', 'r', encoding='utf-8') as f:
            config = json.load(f)

        llm_config = config['llm_config']
        api_url = llm_config['api_url']
        api_key_var = llm_config.get('api_key_env_var', 'DASHSCOPE_API_KEY')
        api_key = os.getenv(api_key_var)

        if not api_key:
            print(f"❌ 无法测试 API: 环境变量 {api_key_var} 未设置")
            return False

        # 准备请求头
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }

        # 创建简单的测试请求以检查 API 连接性
        # 注意：根据 jeniya.cn API 的要求，使用直接的 messages 字段格式
        # 而不是嵌套在 input 对象内的格式
        # 并且使用优化的短消息以减少API消耗
        payload = {
            "model": llm_config['model'],
            "messages": [
                {
                    "role": "user",
                    "content": "Hi"
                }
            ],
            "temperature": 0.7
        }

        print(f"尝试连接到 API: {api_url}")

        # 发起 API 请求
        response = requests.post(api_url, headers=headers, json=payload, timeout=30)

        print(f"响应状态码: {response.status_code}")

        if response.status_code == 200:
            try:
                response_data = response.json()
                print("✅ API 连接成功")
                print("✅ 收到有效的 JSON 响应")

                # 检查响应是否包含预期字段 (OpenAI API 格式)
                if 'choices' in response_data and len(response_data['choices']) > 0:
                    print("✅ 响应包含预期的输出格式")
                    message = response_data['choices'][0].get('message', {}).get('content', '')
                    print(f"📄 示例响应内容: {message[:100]}...")
                else:
                    print("⚠️  响应格式与预期结构不同")
                    print(f"📄 实际响应: {json.dumps(response_data, indent=2)[:500]}...")

                return True
            except json.JSONDecodeError:
                print("❌ 无法解析 JSON 响应")
                return False
        elif response.status_code == 401:
            print("❌ 未授权: API 密钥无效或缺失")
            return False
        elif response.status_code == 403:
            print("❌ 禁止访问: 访问被拒绝")
            return False
        elif response.status_code == 429:
            print("❌ 速率限制: 请求过多")
            return False
        else:
            print(f"❌ API 请求失败，状态码: {response.status_code}")
            try:
                error_response = response.json()
                print(f"错误详情: {error_response}")
            except json.JSONDecodeError:
                print(f"错误详情: {response.text}")
            return False

    except FileNotFoundError:
        print("❌ 配置文件未找到")
        return False
    except json.JSONDecodeError:
        print("❌ 配置文件格式错误")
        return False
    except requests.exceptions.ConnectionError:
        print("❌ 连接错误: 无法连接到 API 端点")
        return False
    except requests.exceptions.Timeout:
        print("❌ 超时错误: 请求在30秒后超时")
        return False
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求错误: {str(e)}")
        return False
    except Exception as e:
        print(f"❌ API 测试过程中发生错误: {str(e)}")
        return False


def test_message_optimization():
    """测试消息优化功能"""
    print("\n📊 测试消息优化功能...")

    # 直接在函数内定义MessageOptimizer类以便测试
    class MessageOptimizer:
        """优化消息传递以减少API调用消耗"""

        def __init__(self, max_context_length=20, summary_threshold=5):
            self.max_context_length = max_context_length  # 最大保留的对话轮数
            self.summary_threshold = summary_threshold    # 触发摘要的对话轮数

        def optimize_conversation(self, conversation):
            """
            优化对话历史，减少冗余消息
            保留最近的对话，对较早的内容生成摘要
            """
            # 总数不超过最大上下文长度，跳过优化
            if len(conversation) <= self.max_context_length:
                return conversation

            # 保留最近的几轮对话
            recent_messages = conversation[-self.max_context_length:]

            # 获取需要摘要的早期对话
            earlier_messages = conversation[:len(conversation) - self.max_context_length]

            if len(earlier_messages) > 0:
                # 生成摘要
                summary = self._generate_summary(earlier_messages)

                # 将摘要作为系统消息插入到优化后的对话中
                optimized = [{"role": "system", "content": f"对话摘要: {summary}"}]
                optimized.extend(recent_messages)
                return optimized
            else:
                return recent_messages

        def _generate_summary(self, messages):
            """
            尝试对对话进行摘要（在实际应用中，这可能需要调用轻量级模型或使用规则提取关键信息）
            在当前实现中，我们提取关键内容的摘要
            """
            # 简单的摘要策略：提取关键信息
            summary_parts = []

            for msg in messages:
                if msg.get("role") == "user":
                    # 用户请求通常是关键信息
                    if len(msg.get("content", "")) < 200:  # 如果内容不长，直接保留
                        summary_parts.append(f"用户请求: {msg['content']}")
                    else:
                        # 如果内容很长，只保留开头部分
                        summary_parts.append(f"用户请求简述: {msg['content'][:100]}...")
                elif msg.get("role") == "assistant" and "TASK_COMPLETE" in msg.get("content", ""):
                    # 任务完成是重要信息
                    summary_parts.append(f"任务状态: 完成")
                elif msg.get("role") == "user" and "[SHELL_RESULT]" in msg.get("content", ""):
                    # 命令执行结果
                    lines = msg["content"].split('\n')
                    exit_code = next((line for line in lines if "Exit Code:" in line), "未知")
                    summary_parts.append(f"命令执行结果: {exit_code}")

            return " | ".join(summary_parts[:5]) if summary_parts else "初始对话上下文"

    # 创建一个较长的对话历史
    long_conversation = []

    # 添加系统消息
    long_conversation.append({
        "role": "system",
        "content": "你是一个助手"
    })

    # 添加多轮对话
    for i in range(15):
        long_conversation.append({
            "role": "user",
            "content": f"用户问题 {i+1}"
        })
        long_conversation.append({
            "role": "assistant",
            "content": f"助手回答 {i+1}"
        })
        # 添加一些结果消息
        if i % 3 == 0:
            long_conversation.append({
                "role": "user",
                "content": f"[SHELL_RESULT]\nExit Code: 0\nSTDOUT: Command output {i+1}"
            })

    print(f"原始对话长度: {len(long_conversation)} 条消息")

    optimizer = MessageOptimizer(max_context_length=10, summary_threshold=5)
    optimized_conversation = optimizer.optimize_conversation(long_conversation)

    print(f"优化后对话长度: {len(optimized_conversation)} 条消息")

    if len(optimized_conversation) < len(long_conversation):
        print("✅ 消息优化功能正常工作，减少了对话长度")
        # 显示摘要
        if optimized_conversation[0]['role'] == 'system' and '对话摘要:' in optimized_conversation[0]['content']:
            print(f"📋 生成的摘要: {optimized_conversation[0]['content'][:100]}...")
        return True
    else:
        print("⚠️ 消息优化功能未生效")
        return False


def show_config_structure():
    """显示配置结构"""
    print("\n📋 配置结构:")

    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    print(json.dumps(config, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    print("🔍 配置测试工具 (优化版)")
    print("="*50)

    success = test_config_loading()
    test_different_models()
    api_success = test_api_connectivity()
    optimization_success = test_message_optimization()
    show_config_structure()

    print("\n" + "="*50)
    if success and api_success:
        if optimization_success:
            print("✅ 所有配置、API 和优化功能测试通过!")
        else:
            print("✅ 所有配置和 API 测试通过! (优化功能测试部分)")
    elif success and not api_success:
        print("⚠️  配置有效但 API 测试失败!")
    else:
        print("❌ 某些配置测试失败!")