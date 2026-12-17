// SPDX-License-Identifier: MIT
#include <assert.h>
#include <stdio.h>
#include "../native/s1-zoom/s1_zoom.h"

static int move(struct s1_scroll *s, double time, double dy)
{
    return s1_zoom_step(s, time, 0, dy, false, false, false);
}

static void test_threshold_and_direction(void)
{
    struct s1_scroll s = {0};
    for (int i = 0; i < 31; ++i)
        assert(move(&s, i * .005, 1) == 0);
    assert(s1_zoom_step(&s, .16, 50, -40, false, false, false) == 0);
    assert(move(&s, .17, 1) == 1);
    assert(move(&s, .25, 31) == 0);
    assert(move(&s, .26, -1) == 0);  // Reversal discards the previous 31 points.
    assert(move(&s, .27, -31) == -1);
}

static void test_rate_and_stroke_limits(void)
{
    struct s1_scroll s = {0};
    assert(move(&s, 0, 10000) == 1);
    assert(move(&s, .064, 10000) == 0);
    assert(move(&s, .066, 0) == 0);  // A pause must not trigger a delayed step.
    assert(move(&s, .07, 1) == 1);
    assert(move(&s, .14, 1) == 0);   // No backlog from the spike.
    assert(move(&s, .15, 31) == 1);
    assert(move(&s, .22, 32) == 1);
    for (int i = 0; i < 12; ++i)
        assert(move(&s, .30 + i * .1, 1000) == 0);
    assert(move(&s, 1.5, -32) == -1);
    assert(s1_zoom_step(&s, 1.51, 0, -32, true, false, false) == -1);
}

static void test_resets(void)
{
    struct s1_scroll s = {0};
    assert(move(&s, 1, 31) == 0);
    assert(move(&s, 1.25, 1) == 0);  // Idle gap starts a fresh stroke.
    assert(move(&s, 1.48, 31) == 1);
    assert(move(&s, 1.49, 31) == 0);
    assert(move(&s, .5, 1) == 0);   // Timestamp moved backwards.
    assert(move(&s, .51, 31) == 1);

    // Both NSEventPhaseCancelled and NSEventPhaseEnded map to ended.
    for (int momentum = 0; momentum <= 1; ++momentum) {
        assert(move(&s, 2 + momentum, 31) == 0);
        assert(s1_zoom_step(&s, 2.1 + momentum, 0, 500, false, !momentum, momentum) == 0);
        assert(!s.active);
        assert(move(&s, 2.2 + momentum, 1) == 0);
    }
    assert(move(&s, NAN, 32) == 0 && !s.active);
    assert(move(&s, 4, INFINITY) == 0 && !s.active);
    assert(s1_zoom_step(&s, 5, NAN, 32, false, false, false) == 0 && !s.active);
}

static void test_viewport(void)
{
    assert(!s1_viewport(779, 480, 400, 240));
    assert(!s1_viewport(780, 479, 400, 240));
    assert(s1_viewport(780, 480, 400, 240));
    assert(!s1_viewport(1200, 800, 289, 400));
    assert(!s1_viewport(1200, 800, 350, 77));
    assert(s1_viewport(1200, 800, 290, 78));
    assert(!s1_viewport(1200, 800, 600, 131));
    assert(s1_viewport(1200, 800, 600, 132));
    assert(s1_viewport(1200, 800, 1199, 775));
    assert(!s1_viewport(1200, 800, 1200, 775));
    assert(!s1_viewport(1200, 800, 1199, 776));
}

int main(void)
{
    test_threshold_and_direction();
    test_rate_and_stroke_limits();
    test_resets();
    test_viewport();
    puts("PASS: S1 zoom gestures and viewport");
    return 0;
}
