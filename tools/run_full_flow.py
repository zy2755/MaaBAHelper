"""完整日常流程 runner（与 MXU 相同的任务栈）：一键日常 → 悬赏(全刷) → 学院(第1关)。

每阶段打印状态；每个阶段前重启游戏进程，避免 v3.0.2.78 输入通道在任务中途冻结
（HANDOVER 坑 #36；原来注释写了"每个任务前重启"，实际只在开头重启了一次）。

用法：python tools/run_full_flow.py
模拟器参数可用环境变量覆盖（见 agent/device_config.py）。
"""

import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "agent"))
sys.path.insert(0, str(ROOT / "tools"))

import run_bounty  # noqa: E402
import run_schedule  # noqa: E402
import runner_common  # noqa: E402
from device_config import adb_address, adb_path, controller_config  # noqa: E402
from maa.controller import AdbController  # noqa: E402
from maa.resource import Resource  # noqa: E402
from maa.tasker import Tasker  # noqa: E402
from maa.toolkit import Toolkit  # noqa: E402

Toolkit.init_option("./")
res = Resource()
res.post_bundle(str(ROOT / "assets" / "resource")).wait()
res.register_custom_recognition(
    "schedule_card_executable", run_schedule.CardExecutable()
)
res.register_custom_action("schedule_clear_all_areas", run_schedule.ClearAllAreas())
res.register_custom_action("bounty_academy_clear", run_bounty.ClearStages())
res.register_custom_action("stage_enter_level", run_bounty.EnterLevel())

ctl = AdbController(
    adb_path=adb_path(),
    address=adb_address(),
    config=controller_config(),
)
ctl.post_connection().wait()

tasker = Tasker()
tasker.bind(res, ctl)

PHASES = [
    ("一键日常", "每日_主流程", {}),
    (
        "悬赏通缉·第10关·全刷",
        "悬赏_主流程",
        {
            "悬赏_模式_高架公路": {"enabled": True},
            "悬赏_总控": {
                "custom_action_param": {"kind": "bounty", "level_enabled": {"10": True}}
            },
            "悬赏_快战_最大值": {"enabled": True},
        },
    ),
    (
        "学院交流会·崔尼蒂第1关",
        "学院_主流程",
        {
            "学院_模式_崔尼蒂": {"enabled": True},
            "学院_总控": {
                "custom_action_param": {"kind": "academy", "level_enabled": {"1": True}}
            },
        },
    ),
]

results = []
for name, entry, overrides in PHASES:
    print(f"\n===== 阶段开始: {name} ({entry}) =====", flush=True)
    runner_common.ensure_game_running(tasker)
    start = time.time()
    job = tasker.post_task(entry, overrides)
    job.wait()
    status = job.status
    succeeded = bool(status and status.succeeded)
    duration = time.time() - start
    results.append((name, succeeded, duration))
    print(
        f"===== 阶段结束: {name} -> {'OK' if succeeded else 'FAIL'} ({duration:.0f}s) =====",
        flush=True,
    )

print("\n===== 汇总 =====")
for name, succeeded, duration in results:
    print(f"{'✓' if succeeded else '✗'} {name} ({duration:.0f}s)")
