"""P0 验证：只跑一键日常（不耗券），验证 唤醒/弹窗链/认证链/蒙版/邮件兜底。

用法：python tools/run_daily_only.py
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
runner_common.ensure_game_running(tasker)

start = time.time()
job = tasker.post_task("每日_主流程", {})
job.wait()
succeeded = bool(job.status and job.status.succeeded)
print(f"每日_主流程 -> {'OK' if succeeded else 'FAIL'} ({time.time() - start:.0f}s)")
