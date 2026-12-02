/** @file straight_guide.c
 * @brief 让直道小误差不触发明显左右摆动，同时保持必要的缓慢纠偏。
 * 固定初值为开发候选，必须用真实横向偏移／摆动／用时验证，不能声称最优。
 */
#include "straight_guide.h"
#ifdef JOINT_ANGLE_VOICE_TARGET
#include "corner_guide.h"
#define STRAIGHT_CRUISE_LIMIT CORNER_CRUISE_MAX_RPM
#define STRAIGHT_WHEEL_LIMIT JOINT_STRAIGHT_WHEEL_LIMIT_RPM
#define STRAIGHT_BRAKE_RATE 240.0f
#define STEER_ENTER 0.025f
#define STEER_EXIT 0.012f
#else
#define STRAIGHT_CRUISE_LIMIT 100.0f
#define STRAIGHT_WHEEL_LIMIT 112.0f
#define STRAIGHT_BRAKE_RATE 100.0f
#define STEER_ENTER 0.08f
#define STEER_EXIT 0.04f
#endif
static float absolute(float x) { return x < 0.0f ? -x : x; }
static float limit(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }
void straight_guide_reset(straight_guide_t *g) {
    g->command_rpm = g->filtered_error = g->correction = 0.0f;
    g->correcting = 0u;
}
int straight_guide_update(straight_guide_t *g, float cruise, int16_t error,
                          uint32_t dt_ms, float *left, float *right) {
    float dt, desired, step, speed;
    *left = *right = 0.0f;
    if (!(cruise >= 40.0f && cruise <= STRAIGHT_CRUISE_LIMIT) || error < -1000 || error > 1000 ||
        dt_ms == 0u || dt_ms > 60u || !(g->command_rpm >= 0.0f && g->command_rpm <= STRAIGHT_CRUISE_LIMIT) ||
        !(g->filtered_error >= -1.0f && g->filtered_error <= 1.0f) ||
        !(g->correction >= -0.12f && g->correction <= 0.12f)) {
        straight_guide_reset(g); return 0;
    }
    dt = (float)dt_ms / 1000.0f;
    if (g->command_rpm == 0.0f) g->command_rpm = 40.0f;
    else g->command_rpm += limit(cruise - g->command_rpm, -STRAIGHT_BRAKE_RATE * dt, 100.0f * dt);
    /* 一阶低通的系数随真实dt变化；死区只用于纠偏，不遮蔽应用的失线停车。 */
    g->filtered_error += ((float)error / 1000.0f - g->filtered_error) * (float)dt_ms / (80.0f + (float)dt_ms);
    if (absolute(g->filtered_error) >= STEER_ENTER) g->correcting = 1u;
    else if (absolute(g->filtered_error) <= STEER_EXIT) g->correcting = 0u;
    desired = g->correcting != 0u ?
        (g->filtered_error > 0.0f ? 1.0f : -1.0f) * 0.35f * (absolute(g->filtered_error) - STEER_EXIT) : 0.0f;
    desired = limit(desired, -0.12f, 0.12f);
    step = 0.6f * dt;
    g->correction += limit(desired - g->correction, -step, step);
    g->correction = limit(g->correction, -0.12f, 0.12f);
    speed = g->command_rpm;
#ifdef JOINT_ANGLE_VOICE_TARGET
    /* 联合直道同步缩放共同轮速，保留差速比例。弯道仍由弯道模块限制单轮112RPM。 */
    speed = limit(speed, 0.0f, STRAIGHT_WHEEL_LIMIT / (1.0f + absolute(g->correction)));
#endif
    *left = speed * (1.0f + g->correction);
    *right = speed * (1.0f - g->correction);
    return 1;
}

int straight_balance_update(float lt, float rt, float lm, float rm,
                            uint16_t *left, uint16_t *right, float *adjustment) {
    float difference, correction, lp, rp;
    *adjustment = 0.0f;
    if (!(lt >= 0.0f && lt <= STRAIGHT_WHEEL_LIMIT + 0.01f &&
          rt >= 0.0f && rt <= STRAIGHT_WHEEL_LIMIT + 0.01f) ||
        !(lm >= 0.0f && lm <= 600.0f && rm >= 0.0f && rm <= 600.0f) ||
        *left > 500u || *right > 500u) {
        *left = *right = 0u; return 0;
    }
    if (lt == 0.0f || rt == 0.0f) {
        /* 直道应用不请求单轮停转；纯函数保留零目标立即撤输出的边界。 */
        if (lt == 0.0f) *left = 0u;
        if (rt == 0.0f) *right = 0u;
        return 1;
    }
    difference = (lm - rm) - (lt - rt);
    correction = limit(4.0f * difference, -100.0f, 100.0f);
    lp = limit((float)*left - correction, 0.0f, 500.0f);
    rp = limit((float)*right + correction, 0.0f, 500.0f);
    *left = (uint16_t)(lp + 0.5f); *right = (uint16_t)(rp + 0.5f);
    *adjustment = correction;
    return 1;
}
