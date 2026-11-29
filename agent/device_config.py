"""模拟器/ADB 连接参数（纯逻辑，不导入 maa）。

原来 adb 路径、端口、MuMu 目录在 5 个脚本里各写一份，换机器要逐处改
（README 已知问题 #8）。这里统一默认值并支持环境变量覆盖，默认值与原硬编码
完全一致，老环境行为不变：

    MAA_ADB_PATH     adb.exe 路径
    MAA_ADB_ADDRESS  控制器地址，如 127.0.0.1:16384
    MAA_MUMU_PATH    MuMu 安装目录（MaaFW MuMu IPC 截屏用）
    MAA_MUMU_INDEX   MuMu 多开实例号，默认 0
    MAA_GAME_PACKAGE 游戏包名（runner 拉起重启用）
"""

import os

DEFAULT_ADB_PATH = r"D:\Program Files\Netease\MuMu\nx_main\adb.exe"
DEFAULT_ADB_ADDRESS = "127.0.0.1:16384"
DEFAULT_MUMU_PATH = r"D:\Program Files\Netease\MuMu"
DEFAULT_MUMU_INDEX = 0
DEFAULT_GAME_PACKAGE = "com.RoamingStar.BlueArchive"


def _env(name: str, default: str) -> str:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    return value.strip()


def adb_path() -> str:
    return _env("MAA_ADB_PATH", DEFAULT_ADB_PATH)


def adb_address() -> str:
    return _env("MAA_ADB_ADDRESS", DEFAULT_ADB_ADDRESS)


def mumu_path() -> str:
    return _env("MAA_MUMU_PATH", DEFAULT_MUMU_PATH)


def mumu_index() -> int:
    raw = _env("MAA_MUMU_INDEX", str(DEFAULT_MUMU_INDEX))
    try:
        return int(raw)
    except ValueError:
        return DEFAULT_MUMU_INDEX


def game_package() -> str:
    return _env("MAA_GAME_PACKAGE", DEFAULT_GAME_PACKAGE)


def controller_config() -> dict:
    """AdbController 的 config 参数（MuMu IPC 截屏配置）。"""
    return {
        "extras": {
            "mumu": {
                "enable": True,
                "index": mumu_index(),
                "path": mumu_path(),
            }
        }
    }
