"""一键校验：单元测试 + pipeline/interface 静态检查 + JSON Schema。

用法：python tools/check_all.py
CI 里另外还会跑 `npx @nekosu/maa-tools check`（见 .github/workflows/check.yml）。
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

STEPS = [
    (
        "单元测试 + 静态一致性",
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
    ),
    (
        "JSON Schema 校验",
        [
            sys.executable,
            "tools/validate_schema.py",
            "--schema-dir",
            "deps/tools",
            "--resource-dirs",
            "assets/resource",
            "--interface-files",
            "assets/interface.json",
        ],
    ),
]


def main() -> int:
    failed = []
    for name, command in STEPS:
        print(f"\n===== {name} =====", flush=True)
        code = subprocess.call(command, cwd=ROOT)
        if code != 0:
            failed.append(name)
    print("\n===== 汇总 =====")
    for name, _ in STEPS:
        print(f"{'✗' if name in failed else '✓'} {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
