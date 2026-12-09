/*
 * app_signals.h - Gemeinsame Einrichtung der Signal-Handler fuer Pi 1 und Pi 2.
 *
 * SIGINT und SIGTERM fuehren in beiden Programmen zum kontrollierten Beenden
 * (Festlegung 4 bzw. 12 der Auftraege), Programmfehler (SIGSEGV, SIGBUS,
 * SIGFPE, SIGILL, SIGABRT) zu einer programmspezifischen Notreaktion. Die
 * Handler selbst bleiben im jeweiligen Programm, weil sie dort Verschiedenes
 * tun (Pi 2: Motor AUS, Pi 1: Terminal wiederherstellen).
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Opus 5.5),
 * geprueft von: <Name>
 */
#ifndef APP_SIGNALS_H
#define APP_SIGNALS_H

#include <stdint.h>

/* Signatur eines Signal-Handlers; durch <signal.h> vorgegeben (Dir 4.6). */
typedef void (*app_signal_handler_t)(int signum);

/*
 * Installiert on_terminate fuer SIGINT und SIGTERM und on_fatal fuer die
 * Programmfehler-Signale. Es werden alle Signale versucht, auch wenn eines
 * scheitert. 0 = OK, -1 = mindestens ein Handler nicht installiert.
 */
int32_t app_install_signal_handlers(app_signal_handler_t on_terminate,
                                    app_signal_handler_t on_fatal);

#endif /* APP_SIGNALS_H */
