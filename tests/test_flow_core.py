"""共享流程基元的单元测试（无需模拟器）。"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "agent"))

from flow_core import pick_entry_button, resolve_kind, select_levels, task_succeeded  # noqa: E402
from stage_config import KINDS  # noqa: E402


def _result(succeeded=True, nodes=None):
    nodes = [object()] if nodes is None else nodes
    return SimpleNamespace(nodes=nodes, status=SimpleNamespace(succeeded=succeeded))


class TaskSucceededTest(unittest.TestCase):
    def test_none_and_empty_nodes_are_failures(self):
        self.assertFalse(task_succeeded(None))
        self.assertFalse(task_succeeded(_result(nodes=[])))

    def test_status_must_be_succeeded(self):
        self.assertFalse(task_succeeded(_result(succeeded=False)))
        self.assertTrue(task_succeeded(_result()))


class SelectLevelsTest(unittest.TestCase):
    def test_no_checkbox_keys_means_all_levels(self):
        self.assertEqual(select_levels(KINDS["bounty"], {}), list(range(1, 11)))

    def test_explicit_empty_selection_means_none(self):
        self.assertEqual(select_levels(KINDS["academy"], {"3": False}), [])

    def test_only_enabled_levels_are_returned(self):
        picked = select_levels(KINDS["academy"], {"1": True, "3": True, "4": False})
        self.assertEqual(picked, [1, 3])


class ResolveKindTest(unittest.TestCase):
    def test_explicit_kind_wins(self):
        self.assertEqual(resolve_kind({"kind": "academy"}, "悬赏_总控"), "academy")

    def test_node_name_fallback(self):
        self.assertEqual(resolve_kind({}, "学院_总控"), "academy")
        self.assertEqual(resolve_kind({}, "悬赏_总控"), "bounty")

    def test_unknown_kind_falls_back_to_node_name(self):
        self.assertEqual(resolve_kind({"kind": "bad"}, "学院_关卡_第1关"), "academy")


class PickEntryButtonTest(unittest.TestCase):
    def test_picks_button_aligned_with_level_row(self):
        level_box = [700, 200, 60, 20]  # 中心 y = 210
        results = [
            SimpleNamespace(text="入场", box=[1100, 390, 80, 30]),  # 相邻行，太远
            SimpleNamespace(text="入场", box=[1100, 195, 80, 30]),  # 中心 210，命中
            SimpleNamespace(text="01", box=[700, 200, 60, 20]),
        ]
        self.assertEqual(pick_entry_button(level_box, results), [1100, 195, 80, 30])

    def test_returns_none_without_aligned_button(self):
        results = [SimpleNamespace(text="入场", box=[1100, 600, 80, 30])]
        self.assertIsNone(pick_entry_button([700, 100, 60, 20], results))

    def test_returns_none_on_empty_input(self):
        self.assertIsNone(pick_entry_button(None, []))
        self.assertIsNone(pick_entry_button([0, 0, 1, 1], None))


if __name__ == "__main__":
    unittest.main()
