"""日程清券控制流测试：重试、单区域跳过、券尽提前收尾。"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).parents[1] / "agent"))

from card_config import CARD_ORDER, MAX_AREAS  # noqa: E402
from schedule_flow import clear_all_areas  # noqa: E402


def ok():
    return SimpleNamespace(nodes=[object()], status=SimpleNamespace(succeeded=True))


def fail():
    return SimpleNamespace(nodes=[], status=SimpleNamespace(succeeded=False))


class FakeContext:
    def __init__(self, results=None):
        self.calls = []
        self.results = results or {}

    def run_task(self, name, **kwargs):
        self.calls.append(name)
        value = self.results.get(name)
        return value() if callable(value) else (value if value is not None else ok())


def quiet_log(*args, **kwargs):
    pass


class ScheduleFlowTest(unittest.TestCase):
    def test_rewinds_to_leftmost_area_before_scanning(self):
        ctx = FakeContext({"日程_打开全部日程": fail})
        clear_all_areas(ctx, log=quiet_log, max_areas=1)
        self.assertEqual(ctx.calls[1:13], ["日程_切上一区域"] * 12)

    def test_open_panel_retries_then_gives_up_area(self):
        ctx = FakeContext({"日程_打开全部日程": fail})
        result = clear_all_areas(ctx, log=quiet_log, max_areas=3)
        self.assertFalse(result)
        self.assertEqual(ctx.calls.count("日程_打开全部日程"), 9)  # 3 区域 × 3 次
        self.assertEqual(ctx.calls.count("日程_收尾_home"), 1)

    def test_open_panel_retry_recovers(self):
        attempts = {"n": 0}

        def flaky():
            attempts["n"] += 1
            return ok() if attempts["n"] >= 3 else fail()

        ctx = FakeContext({"日程_打开全部日程": flaky, "日程_卡_六和阁": fail})
        clear_all_areas(ctx, log=quiet_log, max_areas=1)
        self.assertGreaterEqual(attempts["n"], 3)
        # 打开失败期间会唤醒并清理残留面板
        self.assertGreaterEqual(ctx.calls.count("日程_唤醒屏幕"), 2)

    def test_zero_execution_areas_end_early(self):
        ctx = FakeContext({f"日程_卡_{name}": fail for name in CARD_ORDER})
        result = clear_all_areas(ctx, log=quiet_log, max_areas=MAX_AREAS)
        self.assertTrue(result)
        self.assertEqual(ctx.calls.count("日程_切下一区域"), 2)  # 第 3 个空区域后不再切
        self.assertEqual(ctx.calls.count("日程_收尾_home"), 1)

    def test_card_failure_closes_residual_panel(self):
        ctx = FakeContext({"日程_卡_六和阁": fail, "日程_卡_白虎公园": fail})
        clear_all_areas(ctx, log=quiet_log, max_areas=1)
        self.assertIn("日程_收尾_关信息面板", ctx.calls)


if __name__ == "__main__":
    unittest.main()
