"""模型输出解析：把一次 completion 转成 (文本, 工具调用列表)，并对参数做规范化。"""
import json


def parse_message(message) -> tuple[str | None, list[dict]]:
    """从 OpenAI 响应 message 中解析文本内容与工具调用。

    工具调用统一整理成可直接回传给 API 的格式：
    {"id", "type": "function", "function": {"name", "arguments"(json 字符串)}}
    """
    content = message.content
    calls = []
    for tc in message.tool_calls or []:
        calls.append(
            {
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": _normalize_arguments(tc.function.arguments),
                },
            }
        )
    return content, calls


def _normalize_arguments(raw: str) -> str:
    """校验并规范化参数 JSON；非法时原样返回，交由执行器报错并回传给模型。"""
    try:
        return json.dumps(json.loads(raw), ensure_ascii=False)
    except (json.JSONDecodeError, TypeError):
        return raw
