# 起点直道、左侧直角弯和钝角弯

联合版候选配对为 STM32 **JointAngleVoice `0x0212001C`** 与 K230 **路径就绪先应答版（UART v12）**。按比赛图 1 顺时针行驶，从虚线起点驶向赛道左侧，两次均右转。首弯 90°，钝角处车头转角约 39°。过钝角后继续沿斜直道循迹，直到顶部锐角前收车。STM32 已经只读核实为 `0x0212001C`，K230 新入口已装板并逐字节读回。整车验收由主控完成。 [比赛原文](../../competition/比赛文档.pdf) [装板回执](../../testing/2026-11-25_joint_angle_voice/path_ready_install_receipt.json)

前一版 K230 先听 Go 再应答，配套同为 STM32 `0x0212001C`。板上语音资源清单沿用已有归档。 [上版装板回执](../../testing/2026-11-25_joint_angle_voice/confirmed_go_install_receipt.json) [资源清单](../../testing/2026-11-25_joint_angle_voice/v12_timing_fix_release/README.md)

## 赛车线和轮速

直道近中区复用 StraightVoice 的双边拟合及 STM32 直道控制，使用原采样行计算横偏和方向。当前双边成立时每帧轻量抽样远区。远区有折角迹象时复核弯臂，出现遮挡或近中区不再满足直道约束时使用完整网格。两侧直道与已跟踪弯的出口方向相符并通过三帧和 80 ms 的稳定门时，可以直接接回直道控制。钝角出弯后，当前双边与钝角出口吻合即确认斜直道。此后当前走廊前方两处不同投影格确认实黑时，视觉立即发 STOP，并记录 `apex_stop` 及触发图。 [近远区视觉研究](https://www.cs.drexel.edu/~dds26/publications/Salvucci-Perc04.pdf) [Coulter 路径跟踪](https://www.ri.cmu.edu/publication_view.html?pub_id=278)

首弯前，隔行扫描有足够双边候选但远端覆盖不足时，K230 补扫中间各行。该分支至少需要 12 行真实双边，且当前观测须覆盖 30 和 44 两个投影参照、跨度至少 25，并继续通过原有两段、残差与稳定判定。当前起点原图由 8 个隔行双边锚点增至 17 个，覆盖 21.5–48.7 个投影单位。 [起点相机原图](../../testing/2026-11-25_joint_angle_voice/actual_start_two_edges.pgm)

首弯前沿车道中线，远区疑似折角时继续同一套直道纠偏并降至 80 RPM。当前只剩单边时，首弯前的归一化纠偏限制在 ±120。当前左外 L 与已测入口几何相接并通过三帧／80 ms 后，才进入居中圆弧。推荐线出画时，只有重新测到与已确认弯道相接的前横边且其内侧仍有可见白区才能继续。右内边出画期间沿用现有源图及边线期限。

模型按车长和车宽均 19.5 cm、车道净宽 50 cm、额外 2 cm 工程余量检验四角扫掠，选出半径 30 的中心圆弧。现有纵向投影来自同安装历史量距图，横向仍为代理尺度。轴位尚无实测，本次用车长中点估算控制参考，扫掠按驱动轴位于整车长度范围内计算保守包络。实测车头地面参考到驱动轮轴中心的距离后，生成脚本时可加 `--front-to-axle-cm`。实际过弯半径和物理余量以实车验证。联络直道和钝角继续沿用原偏置与配速。 [量距参照](../../testing/2026-11-08_vision_restart/distance_calibration_review.md) [赛车线算法](../../vision/src/right_angle_racing.py)

双边可靠且远区无折角提示时，直道共同轮速目标为 **105 RPM**。其他强路径的巡航上限为 100 RPM。直角弯按当前入弯距离降至约 60 RPM，钝角弯内名义约 73 RPM。高速纠偏时同步缩放两轮目标，保持差速比例与 112 RPM 单轮上限。当前多行重测到同一直道边且白走廊支持当前路线时按 62 RPM 续行。一般单侧关联按 50 RPM，短时白走廊按 40 RPM。保留 200 ms 源图监督、40 秒总上限、实物 KEY（PA0／WKUP）急停、语音 Stop、确证路径阻断和轮速异常保护。

主板丢弃已积压、源图过期、计算超时或已失去证据的弱候选，保留仍有效的上一条命令。该操作不更新已接纳路径的序号或源图时间。K230 在视觉不确定时等待下一帧，确认原推荐线上有两个不同的实黑格时立即撤销路径许可。超龄耗尽、明确撤许可及单轮无反馈仍分别冻结停车记录。

## 配对准备

1. K230 已写入 `/sdcard/main.py`，本地文件位于 `vision/build/joint_angle_voice_path_ready/main.py`。识别模型、“我在”和 Stop 音频取板上资源。重新生成可执行 `python vision/tools/prepare_right_angle_bundle.py --joint --output vision/build/joint_angle_voice_path_ready`，为每次生成使用新路径。
2. 当前 STM32 已与本版匹配。需要给其他主板下载时，在 Keil5 的 **Project → Open Project** 打开 [joint_angle_voice.uvprojx](../MDK-ARM/joint_angle_voice.uvprojx)，选择 **JointAngleVoice** 后用 **Flash → Download**。固件目录为 `control/build/firmware/joint_angle_voice/`。
3. 主控重启 K230，在虚线起点摆车，车头朝顺时针方向。K230 识别到稳定有效路径后先播 **“我在”**，主控随后喊 **Go**。用 Go 后的下一帧新鲜路径发 START，双边清晰且远区无折角提示时首个轮速周期请求 105 RPM。收到 Go 后如果下一帧无效，本次 Go 作废。持续失去路径后会恢复等待，稳定重获再播一次“我在”。短闪表示当前路径未就绪，常亮表示跑动，连续快闪表示故障。

K230 日志在 `/data/right_angle_logs/voice_NNNN.jsonl`，记录处理分区、候选数、支持格数、发送与跳过、置信度、前帧源年龄和脚本退出异常。STM32 `g_joint_stop` 留存停车瞬间的路径序号、标志、置信度、处理耗时和各类证据年龄，配合原轮速／PWM 冻结环。实车验收观察两弯连续通过、各段用时和实测轮速、触黑边次数、最小车体余量、锐角前停车位置及 Go 应答延迟。该段用于改善表 1 基本功能的时间与触线表现，语音应答对应额外功能。 [本版检查和待验项](../../project_planning/tasks/I-04-RIGHT-ANGLE.md) [比赛原文](../../competition/比赛文档.pdf)
