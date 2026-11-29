"""pipeline / interface 静态一致性检查（无需模拟器）。

覆盖 maa-tools 之外、本项目特有的约束：
- 节点 next/on_error 引用的节点必须存在，且同一列表不重复（maa-tools duplicate-next 的前置）
- template 引用的图片文件必须存在
- interface 的任务入口、选项 override 目标节点必须存在
- 单任务入口不能顺着收尾节点跑回整条日常
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
PIPELINE_DIR = ROOT / "assets" / "resource" / "pipeline"
IMAGE_DIR = ROOT / "assets" / "resource" / "image"
INTERFACE = ROOT / "assets" / "interface.json"


def loads_jsonc(text: str):
    """去注释/尾逗号后解析 JSONC（字符串内的 // 不误删）。"""
    out = []
    index = 0
    length = len(text)
    in_string = False
    escaped = False
    while index < length:
        char = text[index]
        if in_string:
            out.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
            continue
        if char == '"':
            in_string = True
            out.append(char)
            index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "/":
            while index < length and text[index] != "\n":
                index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            index += 2
            while index + 1 < length and not (
                text[index] == "*" and text[index + 1] == "/"
            ):
                index += 1
            index += 2
            continue
        out.append(char)
        index += 1
    cleaned = re.sub(r",\s*([}\]])", r"\1", "".join(out))
    return json.loads(cleaned)


def load_pipelines():
    return {
        path.name: loads_jsonc(path.read_text(encoding="utf-8"))
        for path in PIPELINE_DIR.rglob("*.json")
    }


def load_interface():
    return loads_jsonc(INTERFACE.read_text(encoding="utf-8"))


def all_nodes(pipelines):
    nodes = {}
    for name, data in pipelines.items():
        for node_name, node in data.items():
            nodes[node_name] = node
    return nodes


def plain(reference: str) -> str:
    return reference.replace("[JumpBack]", "").replace("[Anchor]", "").strip()


class PipelineIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pipelines = load_pipelines()
        cls.nodes = all_nodes(cls.pipelines)
        cls.interface = load_interface()

    def test_next_references_exist(self):
        missing = []
        for file_name, data in self.pipelines.items():
            for node_name, node in data.items():
                for key in ("next", "on_error", "on_failure"):
                    for reference in node.get(key) or []:
                        if plain(reference) not in self.nodes:
                            missing.append((file_name, node_name, key, reference))
        self.assertEqual(missing, [])

    def test_next_lists_have_no_duplicates(self):
        duplicates = []
        for data in self.pipelines.values():
            for node_name, node in data.items():
                refs = [plain(ref) for ref in node.get("next") or []]
                if len(refs) != len(set(refs)):
                    duplicates.append(node_name)
        self.assertEqual(duplicates, [])

    def test_templates_exist(self):
        missing = []
        for node_name, node in self.nodes.items():
            template = node.get("template")
            if isinstance(template, str) and not (IMAGE_DIR / template).exists():
                missing.append((node_name, template))
        self.assertEqual(missing, [])

    def test_interface_entries_and_override_targets_exist(self):
        missing = []
        for task in self.interface["task"]:
            if task["entry"] not in self.nodes:
                missing.append(("entry", task["name"], task["entry"]))
            for option_name in task.get("option", []):
                if option_name not in self.interface["option"]:
                    missing.append(("option", task["name"], option_name))
            for node_name in task.get("pipeline_override", {}):
                if node_name not in self.nodes:
                    missing.append(("task override", task["name"], node_name))
        for option_name, option in self.interface["option"].items():
            for case in option.get("cases", []):
                for node_name in case.get("pipeline_override", {}):
                    if node_name not in self.nodes:
                        missing.append(("case override", option_name, node_name))
        self.assertEqual(missing, [])


class DailyFlowGuardTest(unittest.TestCase):
    """针对 2026-11-12 失败现场补的回归断言。"""

    @classmethod
    def setUpClass(cls):
        cls.pipelines = load_pipelines()
        cls.nodes = all_nodes(cls.pipelines)

    def test_store_click_is_verified_before_purchase(self):
        store_entry = self.nodes["主界面_进入商店"]
        self.assertEqual(
            plain_list(store_entry["next"]), ["商店_页判定", "商店_进入重试"]
        )
        page_check = self.nodes["商店_页判定"]
        # "购买" 是主界面"购买青辉石"的子串，不能作为商店页特征
        self.assertNotIn("购买", page_check["expected"])
        self.assertEqual(plain_list(page_check["next"]), ["商店_每日购买"])

    def test_store_dialog_does_not_restart_daily_chain(self):
        daily_purchase = self.nodes["商店_每日购买"]
        self.assertNotIn("通用_确认", plain_list(daily_purchase["next"]))
        self.assertIn("商店_确认弹窗", plain_list(daily_purchase["next"]))

    def test_single_stage_tasks_end_after_returning_to_lobby(self):
        tasks = {task["name"]: task for task in load_interface()["task"]}
        self.assertEqual(
            plain_list(
                tasks["咖啡厅"]["pipeline_override"]["咖啡厅_返回主界面"]["next"]
            ),
            ["每日_完成"],
        )
        self.assertEqual(
            plain_list(tasks["商店"]["pipeline_override"]["商店_返回主界面"]["next"]),
            ["每日_完成"],
        )

    def test_single_stage_tasks_cannot_restart_daily_via_popups(self):
        tasks = {task["name"]: task for task in load_interface()["task"]}
        for name in ("咖啡厅", "商店", "调试·打开邮箱"):
            overrides = tasks[name]["pipeline_override"]
            for popup in ("通用_确认", "通用_关闭", "通用_跳过动画"):
                self.assertEqual(plain_list(overrides[popup]["next"]), ["每日_完成"])

    def test_wake_node_does_not_trigger_daily_chain(self):
        # 悬赏/学院流程也会调用 通用_唤醒屏幕，它不能挂着 每日_段1
        self.assertEqual(plain_list(self.nodes["通用_唤醒屏幕"]["next"]), [])
        self.assertEqual(plain_list(self.nodes["每日_唤醒"]["next"]), ["每日_段1"])

    def test_mail_inventory_dialog_does_not_restart_daily(self):
        mail_claim = self.nodes["邮件_一键领取"]
        self.assertIn("邮件_库存确认", plain_list(mail_claim["next"]))
        self.assertNotIn("通用_确认", plain_list(mail_claim["next"]))
        self.assertEqual(
            plain_list(self.nodes["邮件_库存确认"]["next"]),
            ["邮件_返回主界面", "邮件_返回主界面_重试"],
        )

    def test_standalone_stage_entry_has_terminal_fallback(self):
        self.assertIn("每日_完成", plain_list(self.nodes["咖啡厅_主流程"]["next"]))
        self.assertIn("每日_完成", plain_list(self.nodes["商店_主流程"]["next"]))


class ClickTargetTest(unittest.TestCase):
    """底栏标签点不动：入口必须点图标本体，弹窗 ROI 不能切掉标题首字。"""

    @classmethod
    def setUpClass(cls):
        cls.nodes = all_nodes(load_pipelines())

    def test_bottom_bar_entries_click_icons_not_labels(self):
        for node_name in ("主界面_进入商店", "商店_进入重试", "日程_入口_主界面"):
            with self.subTest(node=node_name):
                target = self.nodes[node_name].get("target")
                self.assertIsInstance(target, list)
                self.assertLess(target[1] + target[3] / 2, 672)  # 图标区在文字行上方

    def test_popup_roi_covers_full_title(self):
        roi = self.nodes["通用_弹窗返回键"]["roi"]
        self.assertLessEqual(roi[0], 120)  # “沙勒新闻”标题起始 x≈120


class RegistryCoverageTest(unittest.TestCase):
    """pipeline 里用到的自定义识别/动作必须在 agent 或 tools 里有注册。"""

    @classmethod
    def setUpClass(cls):
        cls.pipelines = load_pipelines()
        cls.nodes = all_nodes(cls.pipelines)

    def _registered(self, kind):
        sources = "\n".join(
            path.read_text(encoding="utf-8", errors="ignore")
            for path in list((ROOT / "agent").glob("*.py"))
            + list((ROOT / "tools").glob("*.py"))
        )
        pattern = (
            r'custom_action\(\s*"([^"]+)"'
            if kind == "action"
            else r'custom_recognition\(\s*"([^"]+)"'
        )
        return set(re.findall(pattern, sources))

    def test_custom_action_names_are_registered(self):
        used = {
            node.get("custom_action")
            for node in self.nodes.values()
            if node.get("action") == "Custom" and node.get("custom_action")
        }
        self.assertTrue(
            used.issubset(self._registered("action")), used - self._registered("action")
        )

    def test_custom_recognition_names_are_registered(self):
        used = {
            node.get("custom_recognition")
            for node in self.nodes.values()
            if node.get("recognition") == "Custom" and node.get("custom_recognition")
        }
        self.assertTrue(
            used.issubset(self._registered("recognition")),
            used - self._registered("recognition"),
        )

    def test_node_names_unique_across_files(self):
        seen = {}
        for file_name, data in self.pipelines.items():
            for node_name in data:
                seen.setdefault(node_name, []).append(file_name)
        duplicates = {name: files for name, files in seen.items() if len(files) > 1}
        self.assertEqual(duplicates, {})

    def test_stage_returns_continue_to_next_segment_instead_of_restarting(self):
        self.assertIn("每日_段2", plain_list(self.nodes["邮件_返回主界面"]["next"]))
        self.assertIn("每日_段4", plain_list(self.nodes["咖啡厅_返回主界面"]["next"]))
        self.assertIn("每日_段6", plain_list(self.nodes["商店_返回主界面"]["next"]))

    def test_mail_entry_clicks_icon_body_with_short_gate(self):
        mail = self.nodes["邮件_领取"]
        self.assertEqual(mail["recognition"], "ColorMatch")
        self.assertLessEqual(mail.get("timeout", 20000), 2000)  # 门控不能独占 20s
        target = mail["target"]
        self.assertLess(target[1] + target[3] / 2, 672)  # 图标区
        self.assertIn("邮件_返回主界面_重试", plain_list(mail["next"]))

    def test_daily_chain_can_reach_terminal_node(self):
        start = "每日_主流程"
        target = "每日_完成"
        pending = [start]
        visited = set()
        while pending:
            current = pending.pop()
            if current == target:
                return
            if current in visited or current not in self.nodes:
                continue
            visited.add(current)
            pending.extend(plain(ref) for ref in self.nodes[current].get("next") or [])
        self.fail(f"{start} 无法到达 {target}")


def plain_list(references):
    return [plain(ref) for ref in references or []]


if __name__ == "__main__":
    unittest.main()
