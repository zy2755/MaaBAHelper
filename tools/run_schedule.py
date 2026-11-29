"""binding 直连模式跑日程清券（调试用）。

不 import agent_server（与 framework 二进制互斥）；
自定义识别/动作继承 framework 侧基类并注册到 Resource。
通用 UI/正式包走 agent 子进程模式（agent/schedule_helper.py），逻辑共用
agent/card_config.py 与 agent/schedule_flow.py。

用法：python tools/run_schedule.py
模拟器参数可用环境变量覆盖（见 agent/device_config.py）。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "agent"))

from card_config import CARDS, card_executable  # noqa: E402
from device_config import adb_address, adb_path, controller_config  # noqa: E402
from schedule_flow import clear_all_areas  # noqa: E402

from maa.custom_action import CustomAction  # noqa: E402
from maa.custom_recognition import CustomRecognition  # noqa: E402


class CardExecutable(CustomRecognition):
    def analyze(self, context, argv):
        import json

        param = json.loads(argv.custom_recognition_param or "{}") or {}
        name = param.get("name")
        if not card_executable(argv.image, name):
            return CustomRecognition.AnalyzeResult(box=None)
        return CustomRecognition.AnalyzeResult(
            box=list(CARDS[name]["click"]), detail={"name": name}
        )


class ClearAllAreas(CustomAction):
    def run(self, context, argv):
        return clear_all_areas(context)


def main():
    from maa.controller import AdbController
    from maa.resource import Resource
    from maa.tasker import Tasker
    from maa.toolkit import Toolkit

    Toolkit.init_option("./")
    res = Resource()
    res.post_bundle("assets/resource").wait()

    res.register_custom_recognition("schedule_card_executable", CardExecutable())
    res.register_custom_action("schedule_clear_all_areas", ClearAllAreas())

    ctl = AdbController(
        adb_path=adb_path(),
        address=adb_address(),
        config=controller_config(),
    )
    ctl.post_connection().wait()
    tasker = Tasker()
    tasker.bind(res, ctl)

    job = tasker.post_task("日程_主流程")
    job.wait()
    st = job.status
    print("FINAL_RESULT succeeded:", st.succeeded, "failed:", st.failed, flush=True)


if __name__ == "__main__":
    main()
