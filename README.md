<!-- markdownlint-disable MD033 MD041 -->

# MaaBAHelper

蔚蓝档案（Blue Archive）国服每日自动化助手，基于 [MaaFramework](https://github.com/MaaXYZ/MaaFramework) PI V2。

> **MaaFramework** 是基于图像识别的自动化黑盒测试框架，用 JSON 流水线描述任务，低代码且高扩展。
> 本项目仅供学习研究，请合理使用，账号风险自负。

控制流放在 **agent 自定义动作**（Python），pipeline 只放原子识别/点击节点——日程、悬赏这类"循环+计数+条件"逻辑用纯 JSON 表达不了，这是项目反复失败后定下的架构。界面使用 M9A 同款 **MXU**（Tauri）。

## 功能与验证状态

下表为**真实验证**情况（以日志、券计数、信用点到账为准，不报"应该没问题"）：

| 功能 | 状态 | 验证情况 |
| ---- | ---- | ---- |
| 环境自检（OCR"等级"） | ✅ | 多次验证 |
| 咖啡厅领收益+返回 | ✅ | 真机验证，红点 ColorMatch 防循环 |
| 邮箱一键领取 | ✅ | 真机验证 |
| 商店筛选+购买 | ✅ | 品类 checkbox 联动，未勾品类不购买；2026-11-29 补商店页落地确认与弹窗专用确认节点 |
| 日程跨区域清券 | ✅ | 券 4→0/7，青辉石零消耗（购买弹窗自动取消） |
| 悬赏通缉：导航/选模式/找关/入场/快速战斗/结算 | ✅ | binding + MXU 双路径全链验证，券计数与信用点到账吻合 |
| 学院交流会（入场/快战/结算） | ✅ | 崔尼蒂第 3 关全链 ×2；歌赫娜/千禧年同构未单独实测 |
| 刷取次数（刷一次/全刷=点"最大值"后快战） | 🆕 | 零消耗验证到确认弹窗（"挑战券x4"与余量吻合）；多倍结算画面未实测 |
| 屏保唤醒 / 青辉石防误购 / 剧情警告取消 | ✅ | 均实测触发过 |

## 当前进度（2026-11-29 接手）

- 修复 **商店段拖垮整条日常**：2026-11-12 02:42 日志里点击"商店"后仍停主界面，`商店_每日购买` 空转 20s 直接 `Tasker.Task.Failed`，后面的日程/业务区全部没跑。现在点击后先做商店页落地确认（`商店_页判定`），失败重试一次；商店内"新添加商品/道具过期"弹窗改用专用 `商店_确认弹窗`，不再借道 `通用_确认` 把日常链从头重跑。
- 修复 **单任务串跑整条日常**：选"咖啡厅/商店/调试·打开邮箱"时，收尾节点原本 next 到 `每日_主流程`，会接着跑完整日常。现在通过 interface 的 `pipeline_override` 让这三个单任务回主界面即结束，并把 `通用_确认/关闭/跳过动画` 的 next 也改为 `每日_完成`，避免中途弹窗再次串起日常。
- 完成 **日程页偶发 abort 的重试优化**（交接文档遗留项）：打开"全部日程"面板改为最多 3 次尝试（唤醒→打开→清理残留），单个区域失败只跳过该区域，连续 3 个区域打不开才整体放弃。
- **合并重复实现**：日程/悬赏控制流原来在 agent、run_schedule/run_bounty、maa_gui 各有一份（且已经行为漂移），现收敛到 `agent/schedule_flow.py`、`agent/bounty_flow.py`、`agent/flow_core.py`，三处入口只留薄包装。
- **设备参数可配置**：adb 路径/地址、MuMu 目录、包名统一到 `agent/device_config.py`，支持环境变量覆盖，默认值与原硬编码一致。
- **新增校验**：`tests/`（44 项单元/静态检查）与 `python tools/check_all.py`；CI 增加单元测试步骤。

## 不足与已知问题

诚实清单，接手前请先看这里和 [HANDOVER.md](HANDOVER.md)（含三十余条踩坑记录）：

1. **真实战斗未实现**——所有关卡走"快速战斗"（仅三星关可直接拿奖励），不满足条件的关卡无法打。
2. **学院交流会只实测了崔尼蒂**；歌赫娜/千禧年结构与悬赏同构，预计可用但未验证。
3. **全刷（最大值）的多倍结算画面未实测**（零消耗验证停在确认弹窗后取消），首次真实使用请留意结算是否正常关闭。
4. **邮件"自选奖励"跳过仍是占位**（`邮件_跳过自选` 默认 disabled）：需要现场截图确认"选择奖励"页的真实按钮位置，仓库里没有该现场图，未凭猜测启用。
5. **总力战周常、活动关扫荡、战术对抗赛、特别委托未实现**：pipeline 里是 `enabled: false` 的占位节点，interface 中的"战术对抗赛"任务目前跑不通。
6. **MXU 界面会缓存 interface.json 的选项映射**——改配置后必须重启 MXU，否则勾选不生效（表现为目标关卡为空、任务空跑）。
7. BA 按钮字距大，OCR 偶发拆字（确认弹窗文案曾被拆成两段导致匹配失败）；已用短词/expected 列表兜底，无法根除。
8. 环境默认值仍按 1280x720 + MuMu 配置；换机器请用环境变量覆盖（见"模拟器配置"），不要改源码。
9. 学院"全刷+多关"组合未测（券尽后下一关会 SKIP/FAIL 并收尾，不会误操作但会空跑导航）。
10. **2026-11-29 真机暴露、尚未收敛的点**：日常在"邮件→咖啡厅"之后，`主界面_进入商店` / `日程_入口_主界面` 偶发连续不命中（疑似转场未结束就截图），任务会靠 `每日_完成` 收尾并报 OK，实际商店/日程没跑；悬赏挑战券耗尽时会弹"购买挑战券"，当前直接判失败而不是点取消；日常阶段被跳过时没有告警。

## 快速开始

```bash
# 依赖：Python 3.10+、pip install MaaFw、Node（仅校验工具需要）
# 1. 配置 OCR 模型（首次）：
#    下载 ppocr 到 assets/resource/model/ocr（该目录不入库，CI 亦可自动配置）
# 2. 校验资源：
python tools/check_all.py        # 单元测试 + 静态一致性 + JSON Schema
npx @nekosu/maa-tools check
# 3. 界面：MXU 分发目录双击 mxu.exe（读同目录 interface.json），
#    或用自研 Web 控制台：python tools/maa_gui.py （127.0.0.1:8787）
```

## 模拟器配置

默认值对应原来的硬编码环境，不改也能跑；换机器用环境变量覆盖：

| 变量 | 含义 | 默认值 |
| ---- | ---- | ---- |
| `MAA_ADB_PATH` | adb.exe 路径 | `D:\Program Files\Netease\MuMu\nx_main\adb.exe` |
| `MAA_ADB_ADDRESS` | 控制器地址 | `127.0.0.1:16384` |
| `MAA_MUMU_PATH` | MuMu 安装目录 | `D:\Program Files\Netease\MuMu` |
| `MAA_MUMU_INDEX` | MuMu 多开实例号 | `0` |
| `MAA_GAME_PACKAGE` | 游戏包名（runner 拉起重启用） | `com.RoamingStar.BlueArchive` |

## 开发

```bash
# binding 直连调试（悬赏/学院，关卡支持数字/逗号列表/all）
python tools/run_bounty.py bounty 高架公路 10
python tools/run_bounty.py academy 崔尼蒂 3

# 日志：debug/maafw.log + on_error/ 现场截图（grep 记得加 -a）
# 改动 agent/pipeline/interface 后：同步 MXU + 校验
python tools/build_mxu.py [--zip]

# 单元测试（不需要模拟器）
python -m unittest discover -s tests -v
```

目录结构：`agent/`（agent 子进程代码 + 共享控制流）、`assets/resource/pipeline/`（原子节点）、`tools/`（调试/校验/打包）、`tests/`（无需设备的回归测试）、`HANDOVER.md`（完整交接文档）。

## 致谢

- [MaaFramework](https://github.com/MaaXYZ/MaaFramework) 与 MaaXYZ 练习模板
- [MXU](https://github.com/MaaXYZ/MXU) 界面

## 免责声明

本项目仅供学习与交流，登录态自动化存在账号风险，使用产生的后果自负。