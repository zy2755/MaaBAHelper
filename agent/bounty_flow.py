"""悬赏通缉 / 学院交流会 清剿控制流（纯逻辑，agent / binding 共用）。

原来同一套控制流在 agent/bounty_helper.py、tools/run_bounty.py、
tools/maa_gui.py 各有一份拷贝，修一处要改三遍，且已经出现行为漂移。
这里收敛为唯一实现，三个入口只做"继承框架基类 + 调用本模块"的薄包装。
"""

import time

from flow_core import pick_entry_button, resolve_kind, select_levels, task_succeeded
from stage_config import KINDS


def _prefix(kind: str) -> str:
    return "悬赏" if kind == "bounty" else "学院"


def _back_to_lobby(context, prefix: str) -> None:
    """从关卡列表/编队页返回主界面，到位即停。

    不能盲点 4 次：收尾点击的 (1225,8) 在主界面是菜单键，会点开弹窗给下个任务留雷
    （HANDOVER 坑 #23）。
    """
    for _ in range(4):
        context.run_task(f"{prefix}_收尾_返回")
        if task_succeeded(context.run_task("主界面_判定")):
            return


def clear_stages(context, param: dict, node_name: str, *, log=print) -> bool:
    """业务区 → 入口 → 模式选择 → 逐关滚动搜索并入场。"""
    kind = resolve_kind(param, node_name)
    cfg = KINDS[kind]
    prefix = _prefix(kind)

    levels = select_levels(cfg, (param or {}).get("level_enabled", {}))
    log(f"[{kind}] 目标关卡: {levels}", flush=True)

    # 回主界面保障：任务可能从任意页面启动（上个任务结束的残留页面）。
    # 先清弹窗队列（登录后 通知/沙勒新闻 等排队弹窗会盖屏且挡住后续识别）
    for _ in range(10):
        if not task_succeeded(context.run_task("通用_弹窗返回键")):
            break
    # 登录态超时自恢复（认证信息已超时→确认→重进），蒙版兜底未知蒙版弹窗
    context.run_task("通用_认证超时")
    context.run_task("通用_蒙版弹窗")
    for _ in range(6):
        if task_succeeded(context.run_task("主界面_判定")):
            break
        context.run_task("通用_按返回")
    # 主界面闲置息屏会让 UI 淡出，先点一下顶部空白唤醒，否则后续识别全落空
    context.run_task("通用_唤醒屏幕")

    # 唤醒后必须再确认一次主界面：弹窗链里的返回键/外部点击可能把页面带偏
    # （2026-11-29 真机就落到过邮箱页，随后进业务区 20s 空转）
    for _ in range(6):
        if task_succeeded(context.run_task("主界面_判定")):
            break
        context.run_task("通用_按返回")
    if not task_succeeded(context.run_task("主界面_判定")):
        log(f"[{kind}] 唤醒后仍不在主界面，放弃本阶段", flush=True)
        return False

    # 业务区入口：进业务区的 next 链内已处理剧情警告弹窗和点入口，勿重复调用
    # （重复调用会在模式页空烧剧情警告 2s + 点入口超时 5s，即"停 30 秒"的组成部分）
    context.run_task(f"{prefix}_进业务区")

    # 模式选择：两轮机会，每轮点击后验证真的进入了关卡列表
    entered_list = False
    for round_index in range(2):
        hit = False
        for mode in cfg["modes"]:
            if task_succeeded(context.run_task(f"{prefix}_模式_{mode}")):
                hit = True
        if hit and task_succeeded(context.run_task("通用_列表页判定")):
            entered_list = True
            break
        if hit:
            log(f"[{kind}] 点击了模式但未进入列表，重试 {round_index + 1}/2", flush=True)

    if not entered_list:
        # 没进列表就不能报 OK（旧实现在这里一律 return True，真机 0 关却显示成功）
        log(f"[{kind}] 未进入关卡列表，判定本阶段失败", flush=True)
        _back_to_lobby(context, prefix)
        return False

    # 逐关（只跑勾选的）：关卡节点内部完成 滚动搜索→入场→快速战斗
    fail_streak = 0
    done = 0
    for level in levels:
        if task_succeeded(context.run_task(f"{prefix}_关卡_第{level}关")):
            fail_streak = 0
            done += 1
            log(f"[{kind}] level {level}: DONE", flush=True)
        else:
            fail_streak += 1
            log(f"[{kind}] level {level}: SKIP/FAIL", flush=True)
            if fail_streak >= 3:
                log(f"[{kind}] 连续3关未命中（券尽或界面异常），收尾", flush=True)
                break

    # 收尾：从关卡列表/编队页返回主界面，到位即停
    _back_to_lobby(context, prefix)
    log(f"[{kind}] finished, {done}/{len(levels)} level(s) done", flush=True)
    if levels and done == 0:
        # 进了列表却一关没打成：券尽/购券弹窗拦截，不能报 success（旧实现一律 True）
        log(f"[{kind}] 无任何关卡完成（券尽或购券拦截）", flush=True)
        return False
    return True


def enter_level(
    context, param: dict, node_name: str, *, log=print, sleep=time.sleep
) -> bool:
    """滚动搜索指定编号的关卡并点\"入场\"。param: {"kind": ..., "level": int}"""
    kind = resolve_kind(param, node_name)
    prefix = _prefix(kind)
    level = int((param or {}).get("level", 1))

    # 先滚回列表顶部
    for _ in range(3):
        context.run_task(f"{prefix}_列表滑到顶")

    # 向下逐屏搜索
    for _ in range(4):
        result = context.run_task(f"{prefix}_找关卡_第{level}关")
        if task_succeeded(result):
            recognition = result.nodes[-1].recognition
            box = recognition.box if recognition else None
            if not box:
                continue
            sleep(1.2)  # 等列表滚动惯性停止，否则点击打在移动目标上
            # 同帧 OCR 的 all_results 里取与编号行 y 对齐的"入场"按钮。
            # 注意 run_action 不执行识别，roi 覆盖无效，必须直接传 box
            button_box = pick_entry_button(
                box, getattr(recognition, "all_results", None)
            )
            clicked = False
            if button_box:
                action = context.run_action(f"{prefix}_点入场", box=button_box)
                clicked = bool(action and action.success)
            if not clicked:
                # 兜底：run_task 会跑识别，行对齐 roi 防止点中相邻行
                fallback = context.run_task(
                    f"{prefix}_点入场",
                    pipeline_override={
                        f"{prefix}_点入场": {
                            "roi": [1000, max(80, box[1] - 25), 280, 80]
                        }
                    },
                )
                clicked = task_succeeded(fallback)
            if clicked:
                log(f"[{kind}] level {level}: entered at {box}", flush=True)
                return True
            log(f"[{kind}] level {level}: 入场点击失败", flush=True)
            return False
        context.run_task(f"{prefix}_列表下滑")

    log(f"[{kind}] level {level}: not found", flush=True)
    return False
