"""悬赏通缉/学院交流会 清剿总控（agent 子进程模式）。

控制流在 bounty_flow.py（无 maa 依赖），本文件只做框架基类包装与装饰注册，
与 tools/run_bounty.py、tools/maa_gui.py 共用同一份实现。
"""

import json

from bounty_flow import clear_stages, enter_level

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context


@AgentServer.custom_action("bounty_academy_clear")
class BountyAcademyClear(CustomAction):
    """业务区 → 入口 → 模式选择 → 逐关滚动搜索并入场。

    模式与关卡由 interface.json 的 option（select/checkbox）以
    pipeline_override 启用对应 pipeline 节点，本动作只负责控制流。
    """

    def run(self, context: Context, argv: CustomAction.RunArg) -> bool:
        param = json.loads(argv.custom_action_param or "{}") or {}
        return clear_stages(context, param, argv.node_name)


@AgentServer.custom_action("stage_enter_level")
class StageEnterLevel(CustomAction):
    """滚动搜索指定编号的关卡并点\"入场\"。param: {"kind": ..., "level": int}"""

    def run(self, context: Context, argv: CustomAction.RunArg) -> bool:
        param = json.loads(argv.custom_action_param or "{}") or {}
        return enter_level(context, param, argv.node_name)
