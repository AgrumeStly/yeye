/** @file speed_pi.h
 * @brief 轮速PI纯数学：RPM输入、千分比PWM输出，与STM32硬件无关。
 */
#ifndef YEYE_SPEED_PI_H
#define YEYE_SPEED_PI_H
#include <stdint.h>
/* SpeedSprint允许独立搜索更高速度；联合直道提高目标RPM，PWM仍为50%。
 * 目标上限是软件边界；600RPM反馈保护仍保留。
 */
#ifdef SPEED_SPRINT_TARGET
#define SPEED_PI_MAX_DUTY 1000u
#define SPEED_PI_MAX_TARGET_RPM 450.0f
#elif defined(JOINT_ANGLE_VOICE_TARGET)
#include "corner_guide.h"
#define SPEED_PI_MAX_DUTY 500u
#define SPEED_PI_MAX_TARGET_RPM JOINT_STRAIGHT_WHEEL_LIMIT_RPM
#else
#define SPEED_PI_MAX_DUTY 500u
#define SPEED_PI_MAX_TARGET_RPM 120.0f
#endif
typedef struct { float integral; } speed_pi_t;
typedef struct {
    float kp; /* permille/RPM */
    float ki; /* permille/(RPM*s) */
    float feedforward; /* permille，前进运动时固定前馈。 */
} speed_pi_config_t;
/** @brief 清积分，停机／故障／新启动都调用；pi非空，无返回值。 */
void speed_pi_reset(speed_pi_t *pi);
/** @brief 检查有限值及调试边界：kp0..10、ki0..20、前馈0..500，返回1有效。 */
int speed_pi_config_valid(const speed_pi_config_t *config);
/** @brief 更新PI；target/measured单位RPM，dt_ms为实际周期1..100ms。
 * 输出限制0..SPEED_PI_MAX_DUTY，不生成倒车；积分限制为同样幅度并条件抗饱和。
 * 参数／数值无效返回0并清积分；成功返回1，*duty为四舍五入的千分比。
 */
int speed_pi_update(speed_pi_t *pi, const speed_pi_config_t *config,
                    float target, float measured, uint32_t dt_ms, uint16_t *duty);
#endif
