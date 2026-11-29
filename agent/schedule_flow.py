"""日程跨区域清券控制流（纯逻辑，agent / binding 共用）。

对应 HANDOVER"下一步计划"里的"日程页偶发 abort 的重试优化"：
原实现打开"全部日程"面板失败两次就直接 return False，会让整个每日任务判失败；
现在按区域做有限重试（唤醒→打开→失败关面板），仍失败则跳过该区域继续，
只有连续多个区域都打不开才整体放弃，避免一次转场动画抖动拖死整条日常。
"""

from card_config import CARD_ORDER, MAX_AREAS
from flow_core import task_succeeded

OPEN_ATTEMPTS = 3  # 单个区域打开面板的最大尝试次数
OPEN_FAIL_LIMIT = 3  # 连续多少个区域打不开就整体放弃
EMPTY_AREA_LIMIT = 3  # 连续多少个区域零执行判定为券尽
REWIND_ATTEMPTS = 12  # 向左归位到首个区域的点击上限


def _open_panel(context, log):
    """打开全部日程面板：失败时先唤醒再关掉可能的残留面板，最多试 OPEN_ATTEMPTS 次。"""
    for attempt in range(1, OPEN_ATTEMPTS + 1):
        result = context.run_task("日程_打开全部日程")
        if task_succeeded(result):
            return True
        if attempt < OPEN_ATTEMPTS:
            log(
                f"[schedule_clear] open panel retry {attempt}/{OPEN_ATTEMPTS - 1}",
                flush=True,
            )
            context.run_task("日程_唤醒屏幕")
            context.run_task("日程_收尾_关信息面板")
    return False


def clear_all_areas(context, *, log=print, max_areas: int = MAX_AREAS) -> bool:
    """遍历全部日程区域清券，券尽/遍历结束即收尾回主界面。"""
    # 视图分发已由 pipeline 完成（日程_视图分发），此处必在地图视图
    # 清掉上次中断可能残留的日程信息面板
    context.run_task("日程_收尾_关信息面板")
    # 先按左箭头归位到第一个区域（沙勒业务区），再向右遍历
    for _ in range(REWIND_ATTEMPTS):
        context.run_task("日程_切上一区域")
    log("[schedule_clear] at leftmost area", flush=True)

    empty_area_streak = 0
    open_fail_streak = 0
    executed_total = 0

    for area in range(max_areas):
        log(f"[schedule_clear] === area {area + 1}/{max_areas} ===", flush=True)

        # 屏保唤醒：看板状态（UI 全消失）点顶部空白即恢复，正常状态无副作用
        context.run_task("日程_唤醒屏幕")

        if not _open_panel(context, log):
            # 单个区域打不开不整体 abort：关掉残留面板，跳到下一区域继续
            open_fail_streak += 1
            log(
                f"[schedule_clear] open panel FAILED, skip area "
                f"({open_fail_streak}/{OPEN_FAIL_LIMIT})",
                flush=True,
            )
            context.run_task("日程_收尾_关列表面板")
            if open_fail_streak >= OPEN_FAIL_LIMIT:
                log("[schedule_clear] too many areas failed to open, abort", flush=True)
                context.run_task("日程_收尾_home")
                return False
            if area < max_areas - 1:
                context.run_task("日程_切下一区域")
            continue
        open_fail_streak = 0

        # 逐卡片尝试：失败（含券尽灰按钮）只关掉可能开着的面板，继续下一张
        executed = 0
        for name in CARD_ORDER:
            result = context.run_task(f"日程_卡_{name}")
            if task_succeeded(result):
                executed += 1
                log(f"[schedule_clear] {name}: DONE", flush=True)
            else:
                # 兜底关闭可能停在日程信息面板的画面（未打开时空转）
                context.run_task("日程_收尾_关信息面板")
                log(f"[schedule_clear] {name}: SKIP/FAIL", flush=True)

        context.run_task("日程_收尾_关列表面板")
        executed_total += executed

        # 券尽判定：连续多个区域没有任何日程被执行
        empty_area_streak = empty_area_streak + 1 if executed == 0 else 0
        if empty_area_streak >= EMPTY_AREA_LIMIT:
            log(
                f"[schedule_clear] {EMPTY_AREA_LIMIT} areas with zero execution "
                "=> tickets exhausted",
                flush=True,
            )
            context.run_task("日程_收尾_home")
            return True

        if area < max_areas - 1:
            context.run_task("日程_切下一区域")

    log(
        f"[schedule_clear] all areas visited, executed {executed_total} schedule(s)",
        flush=True,
    )
    context.run_task("日程_收尾_home")
    return True
