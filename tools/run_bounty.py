"""binding 直连模式跑悬赏通缉/学院交流会（调试用）。

用法：python tools/run_bounty.py [bounty|academy] [mode] [level]
默认：bounty 高架公路 第10关（入场后即返回，不开战）

控制流与 agent 子进程模式共用 bounty_flow.py，本文件只做框架基类包装。
模拟器参数可用环境变量覆盖（见 agent/device_config.py）。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "agent"))

from bounty_flow import clear_stages, enter_level  # noqa: E402
from device_config import adb_address, adb_path, controller_config  # noqa: E402
from stage_config import KINDS  # noqa: E402

from maa.custom_action import CustomAction  # noqa: E402


class ClearStages(CustomAction):
    """总控：业务区入口 → 模式 → 逐关（滚动搜索→入场→返回）。"""

    def run(self, context, argv):
        import json

        param = json.loads(argv.custom_action_param or "{}") or {}
        return clear_stages(context, param, argv.node_name)


class EnterLevel(CustomAction):
    def run(self, context, argv):
        import json

        param = json.loads(argv.custom_action_param or "{}") or {}
        return enter_level(context, param, argv.node_name)


def main():
    from maa.controller import AdbController
    from maa.resource import Resource
    from maa.tasker import Tasker
    from maa.toolkit import Toolkit

    kind = sys.argv[1] if len(sys.argv) > 1 else "bounty"
    mode = sys.argv[2] if len(sys.argv) > 2 else KINDS[kind]["modes"][0]
    prefix = "悬赏" if kind == "bounty" else "学院"
    raw_levels = sys.argv[3] if len(sys.argv) > 3 else "10"
    if raw_levels.lower() == "all":
        level_enabled = {str(i): True for i in range(1, KINDS[kind]["levels"] + 1)}
    else:
        level_enabled = {str(int(x)): True for x in raw_levels.split(",")}

    Toolkit.init_option("./")
    res = Resource()
    res.post_bundle("assets/resource").wait()

    res.register_custom_action("bounty_academy_clear", ClearStages())
    res.register_custom_action("stage_enter_level", EnterLevel())

    ctl = AdbController(
        adb_path=adb_path(),
        address=adb_address(),
        config=controller_config(),
    )
    ctl.post_connection().wait()
    tasker = Tasker()
    tasker.bind(res, ctl)

    overrides = {
        f"{prefix}_模式_{mode}": {"enabled": True},
        # 注意：post_task 的 pipeline_override 对 custom_action_param 是整体替换而非深合并，
        # 必须显式带 kind，否则 agent 侧默认 bounty、走错整条链
        f"{prefix}_总控": {
            "custom_action_param": {"kind": kind, "level_enabled": level_enabled}
        },
    }
    job = tasker.post_task(f"{prefix}_主流程", overrides)
    job.wait()
    st = job.status
    print("FINAL_RESULT succeeded:", st.succeeded, "failed:", st.failed, flush=True)


if __name__ == "__main__":
    main()
