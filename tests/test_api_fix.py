#!/usr/bin/env python3
import json
import os
import requests
from pathlib import Path

def test_with_correct_format():
    """测试使用正确的 API 请求格式"""
    print("🔧 测试修正后的 API 请求格式...")

    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)

    llm_config = config['llm_config']
    api_url = llm_config['api_url']
    api_key_var = llm_config.get('api_key_env_var', 'DASHSCOPE_API_KEY')
    api_key = os.getenv(api_key_var)

    if not api_key:
        print(f"❌ 无法测试 API: 环境变量 {api_key_var} 未设置")
        return False

    # 使用正确的格式，与您的 curl 命令保持一致
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }

    # 修正后的载荷 - 直接使用 messages 字段，而不是嵌套在 input 内
    payload = {
        "model": llm_config['model'],
        "messages": [  # 直接使用 messages，而不是放在 input 内
            {
                "role": "user",
                "content": "Hello, this is a connectivity test using correct format."
            }
        ],
        "temperature": 0.7,
        "max_tokens": 100
    }

    print(f"尝试连接到 API: {api_url}")
    print(f"使用的模型: {llm_config['model']}")
    
    try:
        response = requests.post(api_url, headers=headers, json=payload, timeout=30)
        print(f"响应状态码: {response.status_code}")

        if response.status_code == 200:
            try:
                response_data = response.json()
                print("✅ API 连接成功")
                print("✅ 收到有效的 JSON 响应")
                
                # 尝试输出响应的第一部分
                if 'choices' in response_data and len(response_data['choices']) > 0:
                    message = response_data['choices'][0].get('message', {}).get('content', '无内容')
                    print(f"📄 响应内容示例: {message[:100]}...")
                else:
                    print(f"📄 完整响应: {json.dumps(response_data, indent=2)[:500]}...")
                    
                return True
            except json.JSONDecodeError:
                print("❌ 无法解析 JSON 响应")
                print(f"响应内容: {response.text}")
                return False
        else:
            print(f"❌ API 请求失败，状态码: {response.status_code}")
            try:
                error_response = response.json()
                print(f"错误详情: {error_response}")
            except json.JSONDecodeError:
                print(f"错误详情: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求错误: {str(e)}")
        return False
    except Exception as e:
        print(f"❌ API 测试过程中发生错误: {str(e)}")
        return False

def test_current_config_implementation():
    """测试当前配置文件中的特定实现"""
    print("\n🔍 测试配置文件中为 jeniya.cn 配置的具体实现...")
    
    with open('config.json', 'r', encoding='utf-8') as f:
        config = json.load(f)
        
    # 检查是否有 jeniya-gpt-3.5-turbo 配置
    if 'jeniya-gpt-3.5-turbo' in config['supported_models']:
        jeniya_config = config['supported_models']['jeniya-gpt-3.5-turbo']
        print(f"✅ 发现 jeniya-gpt-3.5-turbo 配置:")
        print(f"   - API URL: {jeniya_config['api_url']}")
        print(f"   - Model: {jeniya_config['model']}")
        print(f"   - API Key Var: {jeniya_config.get('api_key_env_var', 'JENIYA_API_KEY')}")
        
        # 尝试使用这个配置进行测试
        api_key_var = jeniya_config.get('api_key_env_var', 'JENIYA_API_KEY')
        api_key = os.getenv(api_key_var)
        
        if api_key:
            print("✅ API 密钥已设置")
            
            # 测试使用 gpt-3.5-turbo 模型
            headers = {
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json'
            }
            
            payload = {
                "model": jeniya_config['model'],  # 使用 gpt-3.5-turbo
                "messages": [
                    {
                        "role": "user",
                        "content": "Hello, testing jeniya gpt-3.5-turbo model."
                    }
                ],
                "temperature": 0.7
            }
            
            try:
                response = requests.post(jeniya_config['api_url'], headers=headers, json=payload, timeout=30)
                print(f"响应状态码: {response.status_code}")
                
                if response.status_code == 200:
                    print("✅ jeniya-gpt-3.5-turbo 模型测试成功")
                    return True
                else:
                    print(f"❌ jeniya-gpt-3.5-turbo 模型测试失败: {response.status_code}")
                    return False
            except Exception as e:
                print(f"❌ jeniya-gpt-3.5-turbo 模型测试异常: {str(e)}")
                return False
        else:
            print(f"⚠️  jeniya-gpt-3.5-turbo 配置的 API 密钥未设置: {api_key_var}")
    else:
        print("❌ 未找到 jeniya-gpt-3.5-turbo 的特定配置")
        
    return False

if __name__ == "__main__":
    print("🔧 测试 API 连接问题修复方案")
    print("="*60)
    
    # 测试修正后的请求格式
    success1 = test_with_correct_format()
    
    # 测试 jeniya 特定配置
    success2 = test_current_config_implementation()
    
    print("\n" + "="*60)
    if success1:
        print("✅ 修正后的 API 格式测试成功！")
    else:
        print("❌ 修正后的 API 格式测试失败")
        
    if success2:
        print("✅ jeniya 特定配置测试成功！")
    else:
        print("❌ jeniya 特定配置测试失败")
        
    if success1 or success2:
        print("\n💡 解决方案: 需要修改 test_config.py 和主程序中的 API 请求格式")
        print("   将 payload 中的 'input' 包装层移除，并直接使用 'messages' 字段")
    else:
        print("\n❌ 需要进一步调查 API 接口格式")