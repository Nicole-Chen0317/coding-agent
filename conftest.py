"""让 pytest 能从项目根目录 import agent 包（`python -m pytest` 已自带，此文件兜底）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
