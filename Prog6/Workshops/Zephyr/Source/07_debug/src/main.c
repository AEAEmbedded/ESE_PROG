/*
 * 07_debug - Looking inside a running system.
 *
 * The same fever monitor as 04_sensor_queue, but the monitor thread now
 * averages the last four readings before it decides. The patient passes
 * 38 C, the readings printed are right, and the alarm never fires.
 *
 * printk tells you THAT the average is wrong. It does not tell you why.
 * For that you stop the program where it goes wrong and look at the
 * variables yourself:
 *
 *   west debug                      (QEMU, no hardware needed)
 *   west debug -r pyocd             (XIAO over SWD, Debug Mate attached)
 *
 *   (gdb) break average_mdeg
 *   (gdb) continue
 *   (gdb) info threads              <- Zephyr threads, by name
 *   (gdb) next                      <- step through the loop
 *   (gdb) print sum
 *   (gdb) print i
 *   (gdb) print window
 *
 * The bug is in this file and it is one character wide. Find it with the
 * debugger, not by staring at the code.
 */

#include <zephyr/kernel.h>

#define FEVER_THRESHOLD_MDEG  38000  /* 38.000 degrees C, in millidegrees */
#define WINDOW_SIZE           4      /* readings to average over */

struct sensor_reading {
    int64_t timestamp_ms;
    int32_t temperature_mdeg;
};

K_MSGQ_DEFINE(sensor_queue, sizeof(struct sensor_reading), 8, 4);

/* The last WINDOW_SIZE readings, oldest first. */
static int32_t window[WINDOW_SIZE];
static uint8_t window_count;

static void window_add(int32_t temperature_mdeg)
{
    for (int i = 0; i < WINDOW_SIZE - 1; i++) {
        window[i] = window[i + 1];
    }

    window[WINDOW_SIZE - 1] = temperature_mdeg;

    if (window_count < WINDOW_SIZE) {
        window_count++;
    }
}

static int32_t average_mdeg(void)
{
    int32_t sum = 0;

    for (int i = 0; i < WINDOW_SIZE - 1; i++) {
        sum += window[i];
    }

    return sum / WINDOW_SIZE;
}

static void sensor_thread(void *a, void *b, void *c)
{
    int32_t temperature_mdeg = 36500;  /* start at 36.5 C */

    while (1) {
        struct sensor_reading reading = {
            .timestamp_ms = k_uptime_get(),
            .temperature_mdeg = temperature_mdeg,
        };

        k_msgq_put(&sensor_queue, &reading, K_FOREVER);

        temperature_mdeg += 100;  /* fever rises 0.1 C per reading */
        k_msleep(500);
    }
}

static void monitor_thread(void *a, void *b, void *c)
{
    struct sensor_reading reading;

    while (1) {
        k_msgq_get(&sensor_queue, &reading, K_FOREVER);

        window_add(reading.temperature_mdeg);

        if (window_count < WINDOW_SIZE) {
            continue;  /* not enough readings yet */
        }

        int32_t average = average_mdeg();

        printk("[monitor] t=%6lld ms  temp=%d.%03d C  avg=%d.%03d C%s\n",
               reading.timestamp_ms,
               reading.temperature_mdeg / 1000,
               reading.temperature_mdeg % 1000,
               average / 1000,
               average % 1000,
               (average > FEVER_THRESHOLD_MDEG)
                   ? "  *** FEVER ALARM ***" : "");
    }
}

K_THREAD_DEFINE(sensor_id, 1024, sensor_thread, NULL, NULL, NULL, 5, 0, 0);
K_THREAD_DEFINE(monitor_id, 1024, monitor_thread, NULL, NULL, NULL, 6, 0, 0);
