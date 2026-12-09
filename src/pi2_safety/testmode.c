/*
 * testmode.c - Testmodus von Pi 2 (siehe testmode.h). Wird ausschliesslich
 * vom Hauptprogramm-Thread aufgerufen, nie aus dem Safety-Logik-Thread.
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Fable 5.2
 * und Claude Opus 5.5), geprueft von: <Name>
 */
#include "testmode.h"

#include <inttypes.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#include "hal.h"
#include "names.h"
#include "pi2_config.h"
#include "protocol.h"
#include "safety_logic.h"
#include "sensors.h"
#include "time_utils.h"
#include "types.h"

#define CONSOLE_VALUE_MAX 100000
#define CONSOLE_LINE_LEN  64U

static FILE *g_testlog = NULL;
static bool g_stdin_open = false;
static uint32_t g_logged_overruns = 0U;

static void print_console_help(void)
{
    (void)printf("Testkonsole:\n"
                 "  d <1|2> <mm>      simulierten Abstand setzen (nur Simulation, 0 = kein Echo)\n"
                 "  force <1|2> <mm>  Rohmesswert des Sensors ersetzen (TC-01a/b, TC-02)\n"
                 "  unforce <1|2>     Vorgabe aufheben\n"
                 "  block <1|2> <ms>  Sensor-Thread einmalig blockieren (TC-04)\n"
                 "  run <1|2|3> <s>   Stufe LOW/MEDIUM/HIGH fuer s Sekunden ohne Pi 1 freigeben,\n"
                 "                    danach Motor AUS (Nachlaufmessung, SAF-10)\n"
                 "  stop              lokaler Stop/Shutdown\n");
    (void)fflush(stdout);
}

static void handle_console_line(const char_t *line)
{
    char_t cmd[16];
    uint32_t sensor = 0U;
    int32_t value = 0;
    int32_t fields = sscanf(line, "%15s %" SCNu32 " %" SCNd32, cmd, &sensor, &value);

    if (fields >= 1) {
        bool sensor_ok = (fields >= 2) && (sensor >= 1U) && (sensor <= SENSOR_COUNT);
        bool value_ok = (fields >= 3) && (value >= 0) && (value <= CONSOLE_VALUE_MAX);

        if (strcmp(cmd, "stop") == 0) {
            shared_request_stop();
        } else if ((strcmp(cmd, "d") == 0) && sensor_ok && value_ok) {
            if (hal_test_set_distance_mm(sensor - 1U, (uint32_t)value) != 0) {
                (void)printf("'d' wird nur von der Simulation unterstuetzt\n");
            }
        } else if ((strcmp(cmd, "force") == 0) && sensor_ok && value_ok) {
            sensors_test_force(sensor - 1U, value);
        } else if ((strcmp(cmd, "unforce") == 0) && sensor_ok) {
            sensors_test_force(sensor - 1U, -1);
        } else if ((strcmp(cmd, "block") == 0) && sensor_ok && value_ok) {
            sensors_test_block(sensor - 1U, (uint32_t)value);
        } else if ((strcmp(cmd, "run") == 0) && (fields >= 3) && (sensor >= LEVEL_LOW) &&
                   (sensor <= LEVEL_HIGH) && (value > 0) && (value <= TEST_RUN_MAX_SECONDS)) {
            /* zweites Feld ist hier die Stufe, drittes die Dauer in Sekunden */
            safety_test_run((uint8_t)sensor, (uint32_t)value * 1000U);
        } else {
            print_console_help();
        }
    }
}

void testmode_begin(void)
{
    (void)printf("TESTMODUS: Fehlereinspeisung aktiv, nicht fuer den normalen Betrieb\n");
    print_console_help();

    /* Ohne Datei laeuft der Test mit Konsolenausgabe weiter. */
    g_testlog = fopen(TESTLOG_FILE, "w");
    if (g_testlog == NULL) {
        (void)fprintf(stderr, "Warnung: Test-Log %s konnte nicht angelegt werden\n", TESTLOG_FILE);
    } else {
        (void)fprintf(g_testlog, "state_since_us,state,error,motor,d1_mm,d2_mm,"
                                 "last_valid_msg_us,overruns,max_late_us\n");
    }

    /* Ungepuffert, damit poll() auf stdin keine bereits gelesenen Zeilen uebersieht. */
    if (setvbuf(stdin, NULL, _IONBF, 0) == 0) {
        g_stdin_open = true;
    } else {
        (void)fprintf(stderr, "Warnung: Testkonsole nicht verfuegbar\n");
    }
}

void testmode_wait(uint32_t timeout_ms)
{
    if (g_stdin_open) {
        struct pollfd pfd = { STDIN_FILENO, POLLIN, 0 };

        if (poll(&pfd, 1U, (int32_t)timeout_ms) > 0) {
            char_t line[CONSOLE_LINE_LEN];

            if (fgets(line, (int32_t)sizeof(line), stdin) != NULL) {
                handle_console_line(line);
            } else {
                g_stdin_open = false; /* Eingabe beendet (z. B. Pipe geschlossen) */
            }
        }
    } else {
        time_sleep_until_us(time_now_us() + ((uint64_t)timeout_ms * TIME_US_PER_MS));
    }
}

void testmode_log_row(const safety_state_t *state, const sensor_data_t *s0,
                      const sensor_data_t *s1, const comm_data_t *comm)
{
    if ((g_testlog != NULL) && (state != NULL) && (s0 != NULL) && (s1 != NULL) && (comm != NULL)) {
        (void)fprintf(g_testlog,
                      "%" PRIu64 ",%s,%s,%s,%" PRIu16 ",%" PRIu16 ",%" PRIu64 ",%" PRIu32 ",%" PRIu64 "\n",
                      state->state_since_us, name_state(state->state), name_error(state->error),
                      name_level(state->motor_level),
                      s0->valid ? s0->distance_mm : (uint16_t)DIST_INVALID_MM,
                      s1->valid ? s1->distance_mm : (uint16_t)DIST_INVALID_MM,
                      comm->last_valid_us, state->overruns, state->max_late_us);
        (void)fflush(g_testlog);
    }
}

bool testmode_overruns_changed(const safety_state_t *state)
{
    bool changed = false;

    /* SAF-06: Zyklusueberschreitungen der Safety-Logik melden */
    if ((state != NULL) && (state->overruns != g_logged_overruns)) {
        g_logged_overruns = state->overruns;
        (void)printf("Safety-Logik: %" PRIu32 " Zyklusueberschreitung(en), groesste Verspaetung "
                     "%" PRIu64 " us\n", state->overruns, state->max_late_us);
        changed = true;
    }
    return changed;
}

void testmode_end(void)
{
    safety_state_t final_state;

    shared_state_read(&final_state);
    (void)printf("Safety-Logik: %" PRIu32 " Zyklen, %" PRIu32 " Ueberschreitung(en), "
                 "groesste Verspaetung %" PRIu64 " us\n",
                 final_state.generation, final_state.overruns, final_state.max_late_us);
    if ((g_testlog != NULL) && (fclose(g_testlog) != 0)) {
        (void)fprintf(stderr, "Warnung: Test-Log nicht vollstaendig geschrieben\n");
    }
    g_testlog = NULL;
}
