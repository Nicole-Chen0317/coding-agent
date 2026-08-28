编程智能体（coding agent）—— 南京大学软件工程专业推免项目

一、Git 仓库地址
https://github.com/Nicole-Chen0317/coding-agent

二、如何运行
1. 环境：Python 3.10+；安装依赖：pip install -r requirements.txt
2. 配置：复制 .env.example 为 .env，填入 DEEPSEEK_API_KEY（凭据不入库）
3. 启动：
   python main.py                      # 进入交互对话
   python main.py --task "任务描述"     # 执行单条任务后退出
   python main.py --workdir 目录 --auto # 指定工作目录并自动批准写操作/命令

三、特色功能
1. 自研五个核心模块：上下文管理（token 预算 + 滑窗截断，system 首条永不裁剪）、
   工具定义与本地执行（read_file / write_file / run_shell）、模型输出解析、循环终止条件、
   错误处理（指数退避重试 + 工具错误回传让模型自行纠错）。
2. 自研 <<TOOL>> 文本标记工具协议：模型输出标记、外层解析后本地执行，
   未依赖原生 tool_calls，也未使用任何 agent 框架 / SDK。
3. 安全边界：路径越界拦截，写文件与命令执行默认人工确认（--auto 可跳过）。

四、设计说明
- 模型：DeepSeek（deepseek-chat）；语言：Python；交互形态：命令行 CLI
- 主循环：解析模型输出中的 <<TOOL>> 标记 → 本地执行 → 结果回填 → 再调模型；
  无标记 → 输出并终止；超轮次 → 强制终止。
