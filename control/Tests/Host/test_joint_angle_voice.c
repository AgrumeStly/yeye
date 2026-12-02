/* 联合目标使用真实v12解析与轮速控制。电机与口令为替身，检查不代表实车表现。 */
#define main legacy_lap_test_main
#include "test_lap_motion.c"
#undef main

static void command(uint8_t sequence_number, uint8_t kind) {
    uint8_t frame[20] = {0xa5, 0x5a, 12, 2, 12, sequence_number};
    if (kind == 1u) frame[8] = (uint8_t)(sequence - 1u);
    frame[16] = kind;
    put16(frame + 18, protocol_crc16(frame, 18));
    submit(frame, now);
}

static void go(uint8_t quality) {
    init(0, 0);
    g_lap_config.straight_rpm = 130.0f;
    g_lap_config.run_ms = 40000u;
    path_quality = quality;
    ticks(600, 0);
    CHECK(g_lap.state == LAP_WAIT && g_lap.left_pwm == 0u && g_lap.right_pwm == 0u);
    command(0, 1);
    CHECK(g_lap.state == LAP_RUNNING);
}

static float average_target(void) {
    return (g_lap.left_target + g_lap.right_target) / 2.0f;
}

int main(void) {
    uint8_t late[20];
    parser_cases();
    init(0, 0);
    valid_path = 0;
    ticks(600, 0);
    command(0, 1);
    CHECK(g_lap.state == LAP_WAIT && g_lap.starts_rejected == 1u);
    CHECK(g_lap.left_pwm == 0u && g_lap.right_pwm == 0u);
    go(80);
    ticks(20, 0);
    CHECK(g_lap.left_target == 105.0f && g_lap.right_target == 105.0f);
    steer = 60;
    ticks(400, 0);
    CHECK(g_lap.left_target > g_lap.right_target);
    go(82);
    ticks(20, 0);
    CHECK(g_lap.left_target == 130.0f && g_lap.right_target == 130.0f);
    path_quality = 81;
    path();
    ticks(220, 0);
    CHECK(g_lap.state == LAP_RUNNING && average_target() == 80.0f);
    CHECK(g_lap.left_target == g_lap.right_target);
    path_quality = 80;
    ticks(400, 0);
    CHECK(average_target() == 105.0f);
    path_quality = 82;
    steer = 1000;
    ticks(850, 0);
    CHECK(g_lap.left_target <= 146.01f && g_lap.left_target > 140.0f && g_lap.right_target > 110.0f);
    CHECK(fabs((double)(g_lap.right_target / g_lap.left_target) - 0.88 / 1.12) < 0.001);
    path_quality = 75;
    steer = 0;
    ticks(400, 0);
    CHECK(g_lap.state == LAP_RUNNING && average_target() == 100.0f);

    steer = 550;
    bend = 1000;
    ticks(500, 0);
    CHECK(g_lap.state == LAP_RUNNING && average_target() == 60.0f);
    CHECK(g_lap.left_target > g_lap.right_target && g_lap.right_target > 0.0f);
    bend = 0;
    steer = 0;
    path_quality = 80;
    path();
    ticks(20, 0);
    CHECK(average_target() >= 60.0f && average_target() <= 62.01f);
    ticks(850, 0);
    CHECK(g_lap.state == LAP_RUNNING && average_target() == 105.0f);
    bend = 680;
    path_quality = 75;
    ticks(500, 0);
    CHECK(average_target() > 72.0f && average_target() < 74.0f);
    bend = 0;
    path_quality = 80;
    ticks(800, 0);
    CHECK(g_lap.state == LAP_RUNNING && average_target() == 105.0f);
    command(1, 2);
    CHECK(g_lap.state == LAP_STOPPED && g_lap_last.reason == LAP_VOICE_STOP);
    CHECK(g_lap.left_pwm == 0u && g_lap.right_pwm == 0u);

    go(80);
    feed = 0;
    ticks(180, 0);
    packet(late);
    put16(late + 10, 200);
    put16(late + 18, protocol_crc16(late, 18));
    submit(late, now);
    CHECK(g_lap.state == LAP_RUNNING);
    ticks(25, 0);
    CHECK(g_lap.state == LAP_FAULT && g_lap.reason == LAP_LINK);
    go(80);
    mode = 2;
    ticks(600, 0);
    CHECK(g_lap.state == LAP_FAULT && g_lap.reason == LAP_NO_FEEDBACK);
    printf("JointAngleVoice: %u assertions PASS; software model only\n", checks);
    return 0;
}
