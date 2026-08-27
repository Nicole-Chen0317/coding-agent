"""模型输出解析：从模型纯文本中提取 <<TOOL>> 工具调用标记。"""
import json
import re

TOOL_RE = re.compile(r"<<TOOL>>\s*(.*?)\s*<</TOOL>>", re.DOTALL)


def parse_response(text: str) -> tuple[str, list[dict]]:
    """把模型文本拆成 (纯文本说明, 工具调用列表)。

    工具调用统一为 {"name": str, "args": dict}；JSON 非法的标记被跳过，
    由主循环检测到「有标记但解析不出调用」后提示模型重发。
    """
    calls: list[dict] = []
    for raw in TOOL_RE.findall(text):
        try:
            # strict=False：允许 content 等字符串里出现裸换行/制表符，
            # 因为模型写多行代码时不会逐行转义 \n。
            obj = json.loads(raw, strict=False)
        except json.JSONDecodeError:
            continue
        name = obj.get("name")
        args = obj.get("args", {})
        if isinstance(name, str) and isinstance(args, dict):
            calls.append({"name": name, "args": args})

    prose = TOOL_RE.sub("", text).strip()
    return prose, calls
