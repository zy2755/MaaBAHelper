"""悬赏/学院控制流测试：关卡筛选、失败熔断、入场按钮点击。"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "agent"))

from bounty_flow import clear_stages, enter_level  # noqa: E402


def ok():
    return SimpleNamespace(nodes=[object()], status=SimpleNamespace(succeeded=True))


def fail():
    return SimpleNamespace(nodes=[], status=SimpleNamespace(succeeded=False))


class FakeContext:
    def __init__(self, results=None):
        self.calls = []
        self.run_action_calls = []
        self.task_overrides = []
        self.results = results or {}

    def run_task(self, name, pipeline_override=None, **kwargs):
        self.calls.append(name)
        if pipeline_override:
            self.task_overrides.append((name, pipeline_override))
        value = self.results.get(name)
        return value() if callable(value) else (value if value is not None else ok())

    def run_action(self, name, box=None, **kwargs):
        self.run_action_calls.append((name, box))
        return SimpleNamespace(success=True)


def quiet_log(*args, **kwargs):
    pass


def _search_result(box, buttons):
    recognition = SimpleNamespace(
        box=box,
        all_results=[
            SimpleNamespace(text=text, box=btn_box) for text, btn_box in buttons
        ],
    )
    return SimpleNamespace(
        nodes=[SimpleNamespace(recognition=recognition)],
        status=SimpleNamespace(succeeded=True),
    )


class EnterLevelTest(unittest.TestCase):
    def test_clicks_the_button_aligned_with_level_row(self):
        ctx = FakeContext(
            {
                "悬赏_找关卡_第3关": lambda: _search_result(
                    [700, 200, 60, 20],
                    [("入场", [1100, 390, 80, 30]), ("入场", [1100, 195, 80, 30])],
                )
            }
        )
        result = enter_level(
            ctx,
            {"kind": "bounty", "level": 3},
            "悬赏_关卡_第3关",
            log=quiet_log,
            sleep=lambda _: None,
        )
        self.assertTrue(result)
        self.assertEqual(ctx.run_action_calls, [("悬赏_点入场", [1100, 195, 80, 30])])

    def test_falls_back_to_roi_override_when_no_button_found(self):
        ctx = FakeContext(
            {"悬赏_找关卡_第3关": lambda: _search_result([700, 200, 60, 20], [])}
        )
        result = enter_level(
            ctx,
            {"kind": "bounty", "level": 3},
            "悬赏_关卡_第3关",
            log=quiet_log,
            sleep=lambda _: None,
        )
        self.assertTrue(result)
        self.assertEqual(ctx.run_action_calls, [])
        self.assertEqual(ctx.task_overrides[0][0], "悬赏_点入场")
        roi = ctx.task_overrides[0][1]["悬赏_点入场"]["roi"]
        self.assertEqual(roi[1], 175)  # box y=200 上扩 25

    def test_reports_not_found_after_four_screens(self):
        ctx = FakeContext({"悬赏_找关卡_第10关": fail})
        result = enter_level(
            ctx,
            {"kind": "bounty", "level": 10},
            "悬赏_关卡_第10关",
            log=quiet_log,
            sleep=lambda _: None,
        )
        self.assertFalse(result)
        self.assertEqual(ctx.calls.count("悬赏_列表下滑"), 4)


class ClearStagesTest(unittest.TestCase):
    def test_kind_falls_back_to_node_name(self):
        ctx = FakeContext()
        clear_stages(ctx, {}, "学院_总控", log=quiet_log)
        self.assertIn("学院_进业务区", ctx.calls)

    def test_only_selected_levels_are_run(self):
        ctx = FakeContext()
        clear_stages(
            ctx,
            {"kind": "bounty", "level_enabled": {"3": True}},
            "悬赏_总控",
            log=quiet_log,
        )
        level_calls = [call for call in ctx.calls if call.startswith("悬赏_关卡_第")]
        self.assertEqual(level_calls, ["悬赏_关卡_第3关"])

    def test_stops_after_three_consecutive_failures(self):
        results = {f"悬赏_关卡_第{i}关": fail for i in range(1, 11)}
        ctx = FakeContext(results)
        clear_stages(
            ctx, {"kind": "bounty", "level_enabled": {}}, "悬赏_总控", log=quiet_log
        )
        level_calls = [call for call in ctx.calls if call.startswith("悬赏_关卡_第")]
        self.assertEqual(len(level_calls), 3)
        self.assertIn("悬赏_收尾_返回", ctx.calls)

    def test_returns_false_when_level_list_never_entered(self):
        ctx = FakeContext(
            {
                "通用_列表页判定": fail,
                "悬赏_进业务区": fail,
                **{f"悬赏_模式_{mode}": fail for mode in ("高架公路", "沙漠铁路", "讲堂")},
            }
        )
        result = clear_stages(ctx, {"kind": "bounty", "level_enabled": {"1": True}}, "悬赏_总控", log=quiet_log)
        self.assertFalse(result)
        self.assertNotIn("悬赏_关卡_第1关", ctx.calls)

    def test_returns_false_when_levels_all_skipped(self):
        results = {f"悬赏_关卡_第{i}关": fail for i in range(1, 11)}
        ctx = FakeContext(results)
        result = clear_stages(ctx, {"kind": "bounty", "level_enabled": {"1": True}}, "悬赏_总控", log=quiet_log)
        self.assertFalse(result)

    def test_returns_to_lobby_and_stops_when_lobby_detected(self):
        ctx = FakeContext()
        clear_stages(
            ctx,
            {"kind": "bounty", "level_enabled": {"1": True}},
            "悬赏_总控",
            log=quiet_log,
        )
        self.assertEqual(ctx.calls.count("悬赏_收尾_返回"), 1)
        self.assertEqual(ctx.calls.count("主界面_判定") >= 1, True)


if __name__ == "__main__":
    unittest.main()
