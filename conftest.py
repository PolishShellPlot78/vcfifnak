"""确保从仓库根目录可直接 import gateway 包（无需先安装）。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
