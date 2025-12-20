# Qwen Agent CLI - 配置说明

## 概述

本项目现在支持通过配置文件使用不同的大语言模型 API。配置文件 `config.json` 允许您轻松切换不同提供商的模型。

## 配置文件结构

```json
{
  "llm_config": {
    "api_url": "https://jeniya.cn/v1/chat/completions",
    "model": "gpt-3.5-turbo",
    "api_key_env_var": "JENIYA_API_KEY",
    "parameters": {
      "temperature": 0.7
    }
  },
  "supported_models": {
    "qwen-max": {
      "api_url": "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
      "model": "qwen-max"
    },
    "qwen-plus": {
      "api_url": "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
      "model": "qwen-plus"
    },
    "qwen-turbo": {
      "api_url": "https://dashscope.aliyuncs.com/api/v1/services/aigc/text-generation/generation",
      "model": "qwen-turbo"
    },
    "openai-gpt-4": {
      "api_url": "https://api.openai.com/v1/chat/completions",
      "model": "gpt-4",
      "api_key_env_var": "OPENAI_API_KEY"
    },
    "openai-gpt-3.5-turbo": {
      "api_url": "https://api.openai.com/v1/chat/completions",
      "model": "gpt-3.5-turbo",
      "api_key_env_var": "OPENAI_API_KEY"
    },
    "claude-3": {
      "api_url": "https://api.anthropic.com/v1/messages",
      "model": "claude-3-opus-20240229",
      "api_key_env_var": "ANTHROPIC_API_KEY"
    },
    "jeniya-gpt-3.5-turbo": {
      "api_url": "https://jeniya.cn/v1/chat/completions",
      "model": "gpt-3.5-turbo",
      "api_key_env_var": "JENIYA_API_KEY"
    }
  }
}
```

## 如何切换模型

### 方法1：修改活动配置

编辑 `llm_config` 部分以更改当前活动的模型：

```json
"llm_config": {
  "api_url": "https://jeniya.cn/v1/chat/completions",
  "model": "gpt-3.5-turbo",
  "api_key_env_var": "JENIYA_API_KEY",
  "parameters": {
    "temperature": 0.7
  }
}
```

同时确保设置了正确的环境变量：
```bash
export JENIYA_API_KEY=your_jeniya_api_key_here
```

### 方法2：使用支持的模型预设

从 `supported_models` 中选择一个，并更新 `llm_config` 部分。

## 支持的模型和 API 提供商

1. **阿里云通义千问系列**:
   - `qwen-max`
   - `qwen-plus`
   - `qwen-turbo`

2. **OpenAI**:
   - `gpt-4`
   - `gpt-3.5-turbo`

3. **Anthropic**:
   - `claude-3`

4. **Jeniya (兼容 OpenAI 格式)**:
   - `gpt-3.5-turbo` (通过 jeniya-gpt-3.5-turbo 预设)

## 环境变量

根据所选的模型，您需要设置相应的环境变量：

- `DASHSCOPE_API_KEY` - 阿里云通义千问 API 密钥
- `OPENAI_API_KEY` - OpenAI API 密钥
- `ANTHROPIC_API_KEY` - Anthropic API 密钥
- `JENIYA_API_KEY` - Jeniya.cn API 密钥

## 测试配置

您可以运行测试脚本来验证配置：

```bash
python3 test_config.py
```