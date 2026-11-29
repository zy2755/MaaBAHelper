"""runner 公共逻辑（binding 直连调试用）。

run_daily_only.py / run_full_flow.py 原来各自复制了一份 ensure_game_running
（约 60 行，而且 raise 之后还留着一整段不可达的旧实现）。这里收敛为一份：
- 设备参数统一读 agent/device_config.py（支持环境变量覆盖）
- 拉起游戏后用 adb 裸截屏 + OCR "等级" 验证真的到了主界面
- 每个任务前强制重启游戏进程，规避 v3.0.2.78 输入通道冻结（HANDOVER 坑 #36）
"""

import dataclasses
import io
import subprocess
import time

import numpy as np
from PIL import Image

import device_config


def _adb(args, timeout=25):
    return subprocess.run(
        [
            device_config.adb_path(),
            "-s",
            device_config.adb_address(),
            *args,
        ],
        capture_output=True,
        timeout=timeout,
    )


def is_game_foreground() -> bool:
    output = _adb(["shell", "dumpsys", "window"], timeout=20).stdout
    return device_config.game_package().encode() in output


def _launch_game() -> None:
    subprocess.run(
        [
            device_config.adb_path(),
            "-s",
            device_config.adb_address(),
            "shell",
            "monkey",
            "-p",
            device_config.game_package(),
            "-c",
            "android.intent.category.LAUNCHER",
            "1",
        ],
        capture_output=True,
        timeout=30,
    )


@dataclasses.dataclass
class _LobbyOCR:
    recognition: str = "OCR"
    expected: list = dataclasses.field(default_factory=lambda: ["等级"])
    roi: list = dataclasses.field(default_factory=lambda: [0, 0, 150, 80])


def _at_lobby(tasker) -> bool:
    # 用 adb 裸截屏（MaaFW 的 MuMu IPC 截屏在游戏未加载完时会失败），
    # OCR 用 tasker.post_recognition 吃外部图像
    capture = _adb(["exec-out", "screencap", "-p"])
    try:
        image = np.ascontiguousarray(
            np.array(Image.open(io.BytesIO(capture.stdout)).convert("RGB"))
        )
    except Exception as error:  # noqa: BLE001 - 截屏失败只影响本次探测
        print(f"[runner] adb 截屏失败: {error}", flush=True)
        return False
    detail = tasker.post_recognition("OCR", _LobbyOCR(), image).wait().get()
    if not detail.nodes:
        return False
    recognition = detail.nodes[-1].recognition
    return bool(recognition and recognition.hit)


def ensure_game_running(tasker, *, restart: bool = True, attempts: int = 8) -> None:
    """确保游戏在前台并已到主界面；restart=True 时先重启进程换取新鲜输入通道。"""
    if restart:
        if is_game_foreground():
            print("[runner] 重启游戏进程（规避输入冻结）...", flush=True)
            _adb(
                ["shell", "am", "force-stop", device_config.game_package()], timeout=20
            )
            time.sleep(3)
        print("[runner] 拉起游戏中...", flush=True)
        _launch_game()
        time.sleep(30)

    for index in range(attempts):
        if _at_lobby(tasker):
            if index:
                print(f"[runner] 已到主界面（第 {index + 1} 次尝试）", flush=True)
            return
        print(f"[runner] 未到主界面，点标题屏重试 {index + 1}/{attempts}", flush=True)
        _adb(["shell", "input", "tap", "640", "360"], timeout=20)
        time.sleep(15)

    raise RuntimeError(
        f"{attempts} 次尝试后仍未进入游戏主界面，请人工检查模拟器/游戏状态"
    )
