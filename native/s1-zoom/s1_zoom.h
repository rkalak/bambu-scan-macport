// SPDX-License-Identifier: MIT
#ifndef S1_ZOOM_H
#define S1_ZOOM_H

#include <math.h>
#include <stdbool.h>

/* Pure, per-window state. The app treats each nonzero WM_MOUSEWHEEL as
 * a whole zoom command, even if it only represents one trackpad pixel. */
struct s1_scroll {
    double last_motion, last_step, points;
    int direction, steps;
    bool active;
};

static inline bool s1_viewport(double width, double height, double x, double y)
{
    // Bambu Scan 01.00.00.50. Coordinates in AppKit points, from top left.
    return width >= 780 && height >= 480 && x >= 290 && x < width &&
           y >= 78 && y < height - 24 &&
           !(y < 132 && fabs(x - width * .5) < 152);
}

/* Supply only precise scrolls over the viewport. Return -1, 0, or +1.
 * Timings use an event's monotonic timestamp, independent of render latency.
 * One stroke is limited to ~2x (four 1.2x steps). Never queue a late step. */
static inline int s1_zoom_step(struct s1_scroll *s, double now, double x, double y,
                               bool began, bool ended, bool momentum)
{
    if (momentum || ended || !isfinite(now) || !isfinite(x) || !isfinite(y)) {
        *s = (struct s1_scroll){0};
        return 0;
    }
    if (began || !s->active || now < s->last_motion || now - s->last_motion > .24) {
        *s = (struct s1_scroll){.active = true, .last_step = now - 1.0};
    }
    s->last_motion = now;
    if (y == 0 || fabs(x) > fabs(y)) return 0;

    int direction = (y > 0) ? 1 : -1;
    if (direction != s->direction) {
        // A reversal must work even after hitting the per-stroke limit.
        s->points = 0;
        s->steps = 0;
        s->direction = direction;
    }
    if (s->steps >= 4) return 0;
    // Acceleration spikes cannot cause multiple clicks. One large delta
    // still works for hardware that only sends one update per stroke.
    s->points = fmin(s->points + fabs(y), 32.0);
    if (s->points < 32.0 || now - s->last_step < .065) return 0;
    s->points = 0;
    s->last_step = now;
    s->steps++;
    return direction;
}
#endif
