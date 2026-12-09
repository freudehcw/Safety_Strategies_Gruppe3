/*
 * app_signals.c - Gemeinsame Einrichtung der Signal-Handler (siehe app_signals.h).
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Opus 5.5),
 * geprueft von: <Name>
 */
#include "app_signals.h"

#include <signal.h>
#include <stddef.h>
#include <string.h>

int32_t app_install_signal_handlers(app_signal_handler_t on_terminate,
                                    app_signal_handler_t on_fatal)
{
    static const int32_t fatal_signals[] = { SIGSEGV, SIGBUS, SIGFPE, SIGILL, SIGABRT };
    struct sigaction sa;
    int32_t result = -1;

    if ((on_terminate != NULL) && (on_fatal != NULL)) {
        size_t i;

        result = 0;
        (void)memset(&sa, 0, sizeof(sa));
        if (sigemptyset(&sa.sa_mask) != 0) {
            result = -1;
        }
        sa.sa_handler = on_terminate;
        if ((sigaction(SIGINT, &sa, NULL) != 0) || (sigaction(SIGTERM, &sa, NULL) != 0)) {
            result = -1;
        }
        sa.sa_handler = on_fatal;
        for (i = 0U; i < (sizeof(fatal_signals) / sizeof(fatal_signals[0])); i++) {
            if (sigaction(fatal_signals[i], &sa, NULL) != 0) {
                result = -1;
            }
        }
    }
    return result;
}
