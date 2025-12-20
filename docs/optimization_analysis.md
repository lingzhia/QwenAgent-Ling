# QwenAgent-Ling 代码优化分析

## 发现的问题和优化建议

### 1. qwen-agent-cli.py 优化点

#### 1.1 代码结构优化
- **API 调用函数过长**：`call_qwen()` 函数包含了太多逻辑，可以用策略模式重构
- **全局变量使用**：配置变量在模块级别定义，可以封装在类中
- **硬编码值**：时间限制和最大步骤数等硬编码值应放在配置中

#### 1.2 错误处理改进
- 在 `call_qwen()` 函数中，不同 API 的错误处理逻辑相似，可以统一处理
- 缺少详细的错误日志记录，难以调试

#### 1.3 代码重复
- 三个 API 调用中都使用了相同的请求头和错误处理模式
- 可以抽象出通用的请求函数

#### 1.4 性能优化
- 每次 API 调用都重新构建 headers，可以预先设置
- 文件操作中重复创建 Path 对象

#### 1.5 可维护性改进
- 正则表达式可以预编译以提高性能
- 可以将解析动作的函数重构为类以支持扩展

### 2. test_config.py 优化点

#### 2.1 代码重复
- 两个文件中都包含相同的配置加载逻辑
- 可以提取到共享模块中

#### 2.2 可扩展性
- 测试 API 连接性时只测试一种消息格式
- 可以增加更多测试用例

### 3. 具体优化实现

下面展示一些关键优化的代码示例：

#### 优化 1: 重构 API 调用逻辑

```python
# 原来的 call_qwen 函数很长且逻辑复杂，可以重构为：

class APIClient:
    def __init__(self, config):
        self.config = config
        self.llm_config = config["llm_config"]
        self.api_url = self.llm_config["api_url"]
        self.model = self.llm_config["model"]
        self.api_key = os.getenv(self.llm_config.get("api_key_env_var", "DASHSCOPE_API_KEY"))
        
        if not self.api_key:
            raise ValueError(f"请设置环境变量 {self.llm_config.get('api_key_env_var', 'DASHSCOPE_API_KEY')}")
    
    def _make_request(self, payload, headers):
        """通用请求方法"""
        try:
            response = requests.post(self.api_url, headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"⚠️ API 调用失败: {e}", file=sys.stderr)
            return None
    
    def call(self, messages):
        """根据 API URL 类型调用相应的 API"""
        if "dashscope.aliyuncs.com" in self.api_url:
            return self._call_dashscope(messages)
        elif "api.openai.com" in self.api_url or "jeniya.cn" in self.api_url:
            return self._call_openai(messages)
        elif "api.anthropic.com" in self.api_url:
            return self._call_anthropic(messages)
        else:
            # 默认使用 OpenAI 格式
            return self._call_openai(messages)
    
    def _call_dashscope(self, messages):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "input": {
                "messages": messages
            },
            "parameters": self.llm_config.get("parameters", {"result_format": "message"})
        }
        
        data = self._make_request(payload, headers)
        if data:
            return data['output']['choices'][0]['message']['content']
        return None
    
    def _call_openai(self, messages):
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "messages": messages
        }
        
        # 添加配置中的其他参数
        params = self.llm_config.get("parameters", {})
        payload.update(params)
        
        data = self._make_request(payload, headers)
        if data:
            return data['choices'][0]['message']['content']
        return None
    
    def _call_anthropic(self, messages):
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # 转换消息格式
        anthropic_messages, system_message = self._convert_to_anthropic_format(messages)
        
        payload = {
            "model": self.model,
            "messages": anthropic_messages,
            "max_tokens": 1024
        }
        
        if system_message:
            payload["system"] = system_message
        
        data = self._make_request(payload, headers)
        if data:
            return "".join([block["text"] for block in data['content']])
        return None
    
    def _convert_to_anthropic_format(self, messages):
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
        
        return anthropic_messages, system_message
```

#### 优化 2: 预编译正则表达式

```python
# 在模块级别预编译正则表达式
SHELL_PATTERN = re.compile(r"EXECUTE_SHELL:\s*(.+?)(?:\n|$)", re.IGNORECASE | re.DOTALL)
READ_PATTERN = re.compile(r"READ_FILE:\s*(.+?)(?:\n|$)", re.IGNORECASE | re.DOTALL)
WRITE_PATTERN = re.compile(r"WRITE_FILE:\s*(.+?)(?:\n|$)", re.IGNORECASE | re.DOTALL)
COMPLETE_PATTERN = re.compile(r"TASK_COMPLETE:\s*(.*)", re.IGNORECASE | re.DOTALL)

def parse_action(response):
    """
    从 Qwen 的回复中解析出操作指令
    返回: (action_type, action_content) 或 (None, None)
    """
    if not response or not response.strip():
        return None, None

    # 使用预编译的正则表达式
    complete_match = COMPLETE_PATTERN.search(response)
    if complete_match:
        return "complete", complete_match.group(1).strip()
    
    shell_match = SHELL_PATTERN.search(response)
    if shell_match:
        return "shell", shell_match.group(1).strip()
    
    read_match = READ_PATTERN.search(response)
    if read_match:
        return "read", read_match.group(1).strip()
    
    write_match = WRITE_PATTERN.search(response)
    if write_match:
        return "write", write_match.group(1).strip()

    return None, None
```

#### 优化 3: 配置管理类

```python
class ConfigManager:
    def __init__(self, config_path="config.json"):
        self.config_path = config_path
        self.config = self.load_config()
        self.llm_config = self.config["llm_config"]
        
    def load_config(self):
        """加载配置文件"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"❌ 配置文件 {self.config_path} 未找到", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError:
            print(f"❌ 配置文件 {self.config_path} 格式错误", file=sys.stderr)
            sys.exit(1)
    
    def get_api_client(self):
        """获取 API 客户端实例"""
        return APIClient(self.config)
```

#### 优化 4: 统一的文件操作和日志记录

```python
class FileManager:
    @staticmethod
    def read_file(path, session_id):
        """读取文件内容"""
        p = Path(path)
        start_time = time.time()
        
        if not p.exists():
            error_msg = f"❌ 文件不存在: {path}"
            duration = round(time.time() - start_time, 3)
            print(error_msg)
            log_action(session_id, "read", path, "", None, False, duration)
            return error_msg
        
        try:
            content = p.read_text(encoding='utf-8')
            duration = round(time.time() - start_time, 3)
            print(f"📖 读取文件: {path}\n内容:\n{content}")
            log_action(session_id, "read", path, "", None, True, duration)
            return content
        except Exception as e:
            error_msg = f"❌ 读取文件失败: {e}"
            duration = round(time.time() - start_time, 3)
            print(error_msg)
            log_action(session_id, "read", path, "", None, False, duration)
            return error_msg
    
    @staticmethod
    def write_file(path, content, session_id):
        """写入文件内容"""
        p = Path(path)
        start_time = time.time()
        
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding='utf-8')
            msg = f"✅ 已写入文件: {path}"
            duration = round(time.time() - start_time, 3)
            print(msg)
            log_action(session_id, "write", path, 
                      content[:100] + "..." if len(content) > 100 else content, 
                      None, True, duration)
            return msg
        except Exception as e:
            error_msg = f"❌ 写入文件失败: {e}"
            duration = round(time.time() - start_time, 3)
            print(error_msg)
            log_action(session_id, "write", path, "", None, False, duration)
            return error_msg
```

### 4. 其他建议

1. **添加类型提示**：为函数参数和返回值添加类型提示
2. **配置验证**：添加配置文件验证逻辑
3. **日志系统**：使用 Python 的 logging 模块而非 print 语句
4. **异步支持**：对于 API 调用可以考虑异步处理
5. **配置外部化**：将硬编码的参数（如超时时间、最大步骤数）移到配置文件中
6. **单元测试**：为关键功能添加单元测试
7. **文档字符串**：完善文档字符串，使用标准格式

这些优化将提高代码的可维护性、可扩展性和健壮性。