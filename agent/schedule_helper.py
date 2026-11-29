"""蔚蓝档案日程清券：卡片可执行判定（自定义识别）+ 总控（自定义动作）。

判定逻辑（对应"全部日程"面板上的日程卡片）：
- 绿勾（亮绿色成簇像素）出现在第一个学生头像右上角 => 该日程今日已执行，跳过
- 爱心数字徽章（粉色圆）在第一个学生头像右下角 => 该日程已安排学生，可执行
- 可执行 = 无绿勾 且 有徽章；其余情况返回未命中

坐标表与像素判定集中在 card_config.py，控制流集中在 schedule_flow.py；
本文件只保留 agent 子进程模式需要的装饰注册，binding 调试脚本复用同一份逻辑。
"""

import json
import os

from card_config import CARDS, card_executable
from schedule_flow import clear_all_areas

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.custom_recognition import CustomRecognition
from maa.context import Context

# AgentServer 装饰注册仅在 agent 子进程模式（agent/main.py）下生效；
# binding 直连模式（调试脚本）由调用方 register 到 Resource，避免上下文冲突
_AGENT_MODE = os.environ.get("MAA_AGENT_MODE") == "1"


def _as_recognition(name):
    def wrapper(cls):
        return AgentServer.custom_recognition(name)(cls) if _AGENT_MODE else cls

    return wrapper


def _as_action(name):
    def wrapper(cls):
        return AgentServer.custom_action(name)(cls) if _AGENT_MODE else cls

    return wrapper


@_as_recognition("schedule_card_executable")
class ScheduleCardExecutable(CustomRecognition):
    def analyze(
        self,
        context: Context,
        argv: CustomRecognition.AnalyzeArg,
    ) -> CustomRecognition.AnalyzeResult:

        param = json.loads(argv.custom_recognition_param or "{}") or {}
        name = param.get("name")
        cfg = CARDS.get(name)
        if not cfg:
            print(f"[schedule_card_executable] 未知卡片: {name}")
            return CustomRecognition.AnalyzeResult(box=None)

        if not card_executable(argv.image, name):
            return CustomRecognition.AnalyzeResult(box=None)

        return CustomRecognition.AnalyzeResult(
            box=list(cfg["click"]), detail={"name": name}
        )


@_as_action("schedule_clear_all_areas")
class ScheduleClearAllAreas(CustomAction):
    """跨区域清券总控（在选择日程地图页调用）。

    遍历 11 个日程区域：每个区域打开"全部日程"面板，逐卡片尝试执行
    （单卡片链为 pipeline 的 日程_卡_X → 日程_面板_开始日程 → 日程_报告确认），
    全部区域处理完或券耗尽（可执行卡片的"开始日程"变灰）后结束。
    控制流见 schedule_flow.clear_all_areas（含面板打开重试与单区域跳过）。
    """

    def run(self, context, argv):
        return clear_all_areas(context)
