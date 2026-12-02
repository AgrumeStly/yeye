# main.py 临时兼容入口（2026-11-27，视觉侧提交审阅）
# 用途：在不改主控归档、不改 STM32/协议的前提下，解决两件 K230 v12 实车问题：
#  1) 语音 Go 响应慢/无反应：v12 播完“我在”后屏蔽麦克风约 1 秒多，并要求先听到
#     背景音才接受 Go；本入口把尾音屏蔽缩短到 100ms 并取消背景门槛，贴近 v9。
#  2) 进弯脚本异常：捕获 RightAngleRoute.update 的非 IDE 异常，traceback 写入
#     /data/right_angle_logs/trace.txt，并沿用上一帧有效结果继续跑，避免脚本退出
#     导致车停在弯里。
# 原 v12 入口应保留为 /sdcard/main_v12_original.py；恢复时改名回 /sdcard/main.py。
# 注意：第 2 条是保护性兜底，不是根因修复；异常发生在进弯第一帧时可能沿用直行，
# 仍有压黑边风险。根因需 trace.txt 中的真实行号后改 vision/src 并重新生成 bundle。
import sys, time

TRACE = '/data/right_angle_logs/trace.txt'
try:
    f = open(TRACE, 'w')
    f.write('BOOT %d\n' % time.ticks_ms())
    f.close()
except Exception:
    pass

ns = {'__name__': 'dbg'}
exec(open('/sdcard/main_v12_original.py').read(), ns)

last = {'r': None}
OrigUpdate = ns['RightAngleRoute'].update


def traced(self, pixels, now):
    try:
        r = OrigUpdate(self, pixels, now)
        if isinstance(r, dict) and r.get('valid'):
            last['r'] = r
        return r
    except BaseException as e:
        # 真正的脚本异常写入 trace；电脑连接造成的 IDE interrupt 不写。
        if 'IDE interrupt' not in repr(e):
            try:
                f = open(TRACE, 'a')
                f.write('UPDATE now=%s\n' % now)
                sys.print_exception(e, f)
                f.close()
            except Exception:
                pass
        # 不让异常打死脚本：沿用上一帧有效路径；没有就用保守结果。
        if last['r'] is not None:
            return last['r']
        return {'valid': False, 'source': 'update_error', 'steering': 0, 'bend': 0,
                'confidence': 0, 'support': [0, 0], 'reason': 'update_error',
                'stage': 'unknown', 'geometry_calibrated': False}


ns['RightAngleRoute'].update = traced

OrigAfter = ns['VoiceKeywords'].after_reply


def fast_after_reply(self, started, frames, tail_ms):
    # 原实现按“播报块数 + 600ms 尾音”屏蔽麦克风；v12 比 v9 慢就慢在这里。
    OrigAfter(self, started, frames, 100)
    self.go_ready = True


ns['VoiceKeywords'].after_reply = fast_after_reply

try:
    ns['main'](joint=True, go_pcm=ns['GO_RECEIVED_PCM'])
except BaseException as e:
    if 'IDE interrupt' not in repr(e):
        try:
            f = open(TRACE, 'a')
            f.write('TOPLEVEL\n')
            sys.print_exception(e, f)
            f.close()
        except Exception:
            pass
    raise
