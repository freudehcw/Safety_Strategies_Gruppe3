/*
 * testmode.h - Testmodus von Pi 2: Fehlereinspeisung ueber die Konsole und
 * Test-Log (Designdokument Abschnitt 2.10, TC-01 bis TC-04, SAF-06, SAF-10).
 *
 * Nur im Testprogramm pi2_app_test enthalten (Build mit SSM_TESTMODE). Das
 * normale pi2_app enthaelt diesen Code nicht.
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Fable 5.2
 * und Claude Opus 5.5), geprueft von: <Name>
 */
#ifndef TESTMODE_H
#define TESTMODE_H

#include <stdbool.h>
#include <stdint.h>

#include "shared.h"

/* Gibt den Hinweis und die Befehle aus, legt das Test-Log an und schaltet
 * die Konsole auf ungepuffertes Lesen. */
void testmode_begin(void);

/* Wartet hoechstens timeout_ms auf einen Konsolenbefehl und fuehrt ihn aus.
 * Ist die Konsole geschlossen, wird nur gewartet. */
void testmode_wait(uint32_t timeout_ms);

/* Schreibt eine Zeile ins Test-Log (Zeiten mit der monotonen Uhr von Pi 2). */
void testmode_log_row(const safety_state_t *state, const sensor_data_t *s0,
                      const sensor_data_t *s1, const comm_data_t *comm);

/* true, wenn seit dem letzten Aufruf neue Zyklusueberschreitungen der
 * Safety-Logik aufgetreten sind (die Meldung wird hier ausgegeben). */
bool testmode_overruns_changed(const safety_state_t *state);

/* Gibt die Zykluszeit-Statistik aus und schliesst das Test-Log. */
void testmode_end(void);

#endif /* TESTMODE_H */
