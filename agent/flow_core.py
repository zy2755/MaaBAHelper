"""共享控制流基元（纯逻辑，不导入 maa，agent / binding 两种模式共用）。

为什么要独立成模块：binding 直连脚本不能 import 任何触碰 maa.agent 的模块
（框架二进制与 agent_server 互斥，见 HANDOVER 坑 #5），而 agent 子进程又必须
用 maa.agent 的基类。把"算哪些关、怎么判断成功、点哪个入场按钮"这类纯逻辑
放在无 maa 依赖的模块里，两边才能真正共用同一份实现。
"""


def task_succeeded(result) -> bool:
    """判断 context.run_task 的返回值是否成功。

    MaaFW 的 TaskDetail 在节点未命中时 nodes 为空，这里统一按"有节点且 status
    成功"判定，避免各处重复写四层 and 判断。
    """
    return bool(result and result.nodes and result.status and result.status.succeeded)


def resolve_kind(param: dict, node_name: str) -> str:
    """推导悬赏/学院类型。

    框架对 custom_action_param 是整体替换（非深合并），interface/override 可能
    丢掉 kind（HANDOVER 坑 #20），因此用节点名前缀兜底。
    """
    kind = (param or {}).get("kind")
    if kind in ("bounty", "academy"):
        return kind
    return "bounty" if str(node_name).startswith("悬赏") else "academy"


def select_levels(cfg: dict, level_enabled: dict) -> list:
    """按 interface checkbox 的 level_enabled 计算目标关卡。

    没有任何勾选键（未传参数）时默认全部，便于调试；显式传入空表表示
    "一个都不打"，防止选项丢失时误刷全量（HANDOVER 坑 #22）。
    """
    levels = [i for i in range(1, cfg["levels"] + 1) if level_enabled.get(str(i))]
    if not levels and not level_enabled:
        levels = list(range(1, cfg["levels"] + 1))
    return levels


def pick_entry_button(level_box, all_results, tolerance: int = 40):
    """从同一帧 OCR 结果里挑出与关卡编号行 y 对齐的"入场"按钮 box。

    列表里每行都有"入场"，必须按 y 中心就近匹配，否则会点中相邻行
    （HANDOVER 坑 #11/#19）。返回 box 列表；找不到返回 None。
    """
    if not level_box:
        return None
    center_y = level_box[1] + level_box[3] / 2
    best = None
    for item in all_results or []:
        if getattr(item, "text", "") != "入场":
            continue
        box = getattr(item, "box", None)
        if not box:
            continue
        distance = abs(box[1] + box[3] / 2 - center_y)
        if distance <= tolerance and (best is None or distance < best[0]):
            best = (distance, box)
    return list(best[1]) if best else None
