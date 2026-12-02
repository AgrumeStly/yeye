# 起点直道、左侧直角弯和钝角弯

联合版候选配对为 STM32 **JointAngleVoice `0x0212001A`** 与 K230 **锐角前收车版（UART v12）**。按比赛图 1 顺时针行驶，从虚线起点驶向赛道左侧，两次均右转。直角转向 90°。钝角处约 141° 的车道内角对应约 39° 的车头转角，按图 1 估算。过钝角后继续沿斜直道循迹，直到顶部锐角前收车。STM32 固件已构建，K230 已装板并逐字节读回。STM32 下载和整车验收由主控完成。 [比赛原文](../../competition/比赛文档.pdf) [装板回执](../../testing/2026-11-25_joint_angle_voice/apex_install_receipt.json)

上一个配对 STM32 `0x02120019` 与 K230 v12 路径接收修订的文件及板上语音资源清单见[版本归档](../../testing/2026-11-25_joint_angle_voice/v12_timing_fix_release/README.md)。

## 赛车线和轮速

直道近中区复用 StraightVoice 的双边拟合及 STM32 直道控制，使用原采样行计算横偏和方向。当前双边成立时每帧轻量抽样远区。远区有折角迹象时复核弯臂，出现遮挡或近中区不再满足直道约束时使用完整网格。两侧直道与已跟踪弯的出口方向相符并通过三帧和 80 ms 的稳定门时，可以直接接回直道控制。钝角出弯后，当前双边与钝角出口吻合即确认斜直道。此后当前走廊前方两处不同投影格确认实黑时，视觉立即发 STOP，并记录 `apex_stop` 及触发图。 [近远区视觉研究](https://www.cs.drexel.edu/~dds26/publications/Salvucci-Perc04.pdf) [Coulter 路径跟踪](https://www.ri.cmu.edu/publication_view.html?pub_id=278)

首弯沿用实际通过过弯的 v9 圆弧，半径 30、外偏 5 个投影代理单位。联络直道采用偏置 2，随车头观测和平滑差速接入钝角的圆弧，钝角半径上限 58。钝角计算以车道半宽 25、线路到最近边界最小距离 21 作为几何约束。实际车体扫掠和物理间距待实车确认。 [v9 实跑参数](../../testing/2026-11-18_right_angle/voice_v9_pass_baseline/parameters.md) [赛车线算法](../../vision/src/right_angle_racing.py)

双边可靠且远区无折角提示时，直道共同轮速目标为 **105 RPM**。其他强路径的巡航上限为 100 RPM。直角弯按当前入弯距离降至约 60 RPM，钝角弯内名义约 73 RPM。高速纠偏时同步缩放两轮目标，保持差速比例与 112 RPM 单轮上限。当前多行重测到同一直道边且白走廊支持当前路线时按 62 RPM 续行。一般单侧关联按 50 RPM，短时白走廊按 40 RPM。保留 200 ms 源图监督、40 秒总上限、实物 KEY（PA0／WKUP）急停、语音 Stop、确证路径阻断和轮速异常保护。

主板丢弃已积压、源图过期、计算超时或已失去证据的弱候选，保留仍有效的上一条命令。该操作不更新已接纳路径的序号或源图时间。K230 在视觉不确定时等待下一帧，确认原推荐线上有两个不同的实黑格时立即撤销路径许可。超龄耗尽、明确撤许可及单轮无反馈仍分别冻结停车记录。

## 配对准备

1. K230 已写入 `/sdcard/main.py`，本地文件位于 `vision/build/joint_angle_voice_apex_release/main.py`。识别模型和就绪／Stop 音频取板上资源，“收到”随脚本交付并在上电时预载。重新生成可执行 `python vision/tools/prepare_right_angle_bundle.py --joint --output vision/build/joint_angle_voice_apex_release`，为每次生成使用新路径。
2. 主控在 Keil5 用 **Project → Open Project** 打开 [joint_angle_voice.uvprojx](../MDK-ARM/joint_angle_voice.uvprojx)，选择 **JointAngleVoice**，使用 **Flash → Download**。配套固件输出目录为 `control/build/firmware/joint_angle_voice/`。沿用 CMSIS-DAP／SW 与 STM32F4xx 512 KB Flash 下载算法。
3. 配对后，主控在虚线起点摆车，车头顺时针，听到“我在”、待机绿灯约每两秒亮 0.4 秒时，直接说 **Go**。视觉识别便播放“收到”，随后以新鲜路径序号发 START。绿灯常亮表示跑动，连续快闪表示故障。正常路线经过钝角后继续跑，靠近下一锐角前收车。

K230 日志在 `/data/right_angle_logs/voice_NNNN.jsonl`，记录处理分区、候选数、支持格数、发送与跳过、置信度、前帧源年龄和脚本退出异常。STM32 `g_joint_stop` 留存停车瞬间的路径序号、标志、置信度、处理耗时和各类证据年龄，配合原轮速／PWM 冻结环。实车验收观察两弯连续通过、各段用时和实测轮速、触黑边次数、最小车体余量、锐角前停车位置及 Go 应答延迟。该段用于改善表 1 基本功能的时间与触线表现，语音应答对应额外功能。 [本版检查和待验项](../../project_planning/tasks/I-04-RIGHT-ANGLE.md) [比赛原文](../../competition/比赛文档.pdf)
