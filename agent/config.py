"""配置加载：API 凭据与运行参数，全部来自环境变量或未入库的 .env 文件。"""
import os
from dataclasses import dataclass

from .system_prompt import SYSTEM_PROMPT

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    api_key: str
    base_url: str
    model: str
    max_turns: int = 30              # 循环终止条件：最多多少轮模型调用
    max_context_tokens: int = 60000  # 上下文 token 预算（触发滑窗截断）
    tool_timeout: int = 120          # 单条命令超时（秒）

    @classmethod
    def from_env(cls) -> "Config":
        load_dotenv()  # 读取工作目录下未入库的 .env
        api_key = os.environ.get("DEEPSEEK_API_KEY")
        if not api_key:
            raise RuntimeError(
                "未找到 DEEPSEEK_API_KEY。请设置环境变量，"
                "或复制 .env.example 为 .env 并填入 key。"
            )
        return cls(
            api_key=api_key,
            base_url=os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
            model=os.environ.get("DEEPSEEK_MODEL", "deepseek-chat"),
            max_turns=int(os.environ.get("AGENT_MAX_TURNS", "30")),
            max_context_tokens=int(os.environ.get("AGENT_MAX_CONTEXT_TOKENS", "60000")),
            tool_timeout=int(os.environ.get("AGENT_TOOL_TIMEOUT", "120")),
        )
