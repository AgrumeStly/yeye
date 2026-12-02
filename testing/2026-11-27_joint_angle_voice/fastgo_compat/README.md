# v12 快速 Go + 进弯异常兜底兼容入口（审阅分支提交）

日期：2026-11-27
范围：仅 K230 侧入口的临时兼容补丁；**未改 STM32、协议字段、保护参数，也未改主控归档**。

## 现象与证据

- 车端：STM32 JointAngleVoice `0x02120019`（线协议 12），K230 v12 入口（`main.py`，SHA-256 `c4283811…3186`）。
- 从起点跑：到第一个直角弯脚本抛
  `NotImplementedError('only slices with step=1 (aka None) are supported',)`
  后退出；F407 200 ms 监督停车。证据：`/data/right_angle_logs/voice_0010.jsonl` 元数据（`script_exit`、`go_sent_ms=10800`、退出约 14642 ms）。
- 车已停在弯口后再喊 Go：视觉只剩贴边 L、无直道配对，脚本正常 `stop_sent`（`voice_0011.jsonl`），**不是崩溃**。
- v9 的 Go 响应快于 v12：v12 在播完“我在”后屏蔽麦克风约 1 秒多，并要求先收到一块背景音才接受 Go；听完立刻喊 Go 会被丢弃。

## 本兼容入口做了什么

文件 `main.py`（约 1.6 KB）：

1. `exec` 原 `/sdcard/main_v12_original.py`，不改原 v12 源码；
2. monkey-patch `RightAngleRoute.update`：
   - 非 `IDE interrupt` 的异常写入 `/data/right_angle_logs/trace.txt`（含 traceback 行号），
   - **不退出脚本**，沿用上一帧有效结果继续（没有则返回保守无效结果）；
3. monkey-patch `VoiceKeywords.after_reply`：尾音屏蔽 `600 ms → 100 ms`，并取消“必须先听到背景”的门槛，贴近 v9 的 Go 响应。

## 部署与恢复

1. 原 v12 入口改名：`/sdcard/main.py` → `/sdcard/main_v12_original.py`；
2. 本文件写入 `/sdcard/main.py`（开机自启）；
3. 恢复：把 `main_v12_original.py` 改名回 `main.py`。

## 边界（必须保留）

- 第 2 条是**保护性兜底，不是根因修复**。异常发生在进弯第一帧时可能沿用上一帧直行，存在压黑边风险。
- 尾音屏蔽缩短后，扬声器尾音被误判为 Go 的概率未统计；实车需观察误触发。
- 根因需要下一次运行后的 `/data/right_angle_logs/trace.txt` 真实行号；随后应改 `vision/src` 对应函数、重新生成 bundle，而不是长期依赖此 wrapper。

## 请主控确认

1. 是否接受该临时兼容入口进入版本包/审阅分支；
2. 根因修复（`NotImplementedError`）是否由视觉侧继续（需要一次带 trace 的实车运行或主控侧复现）；
3. 是否保留缩短后的 Go 门槛，还是恢复原防回采设计并改用绿灯待机提示。
