/*
 * lcd_console.c - Konsolen-Backend der Anzeige fuer Tests am PC (Festlegung 9).
 *
 * Im Terminal wird der LCD-Inhalt als eine Zeile "| Zeile1 | Zeile2 | ..."
 * an Ort und Stelle ueberschrieben (\r und "Zeile loeschen"). Ist stdout
 * kein Terminal (z. B. Umleitung in eine Datei), wird nur bei einer Aenderung
 * eine neue Zeile ausgegeben.
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Opus 5.5),
 * geprueft von: <Name>
 */
#include "lcd_backend.h"

#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#include "pi1_config.h"

/* "LCD| " + 4 Zeilen + 3 Trenner " | " + Endezeichen */
#define CONSOLE_OUT_LEN (5U + (PI1_LCD_ROWS * PI1_LCD_COLS) + 9U + 1U)

static bool g_is_tty = false;
static bool g_changed = false;
static char_t g_lines[PI1_LCD_ROWS][PI1_LCD_COLS + 1U];

void lcd_console_init(void)
{
    g_is_tty = (isatty(STDOUT_FILENO) == 1);
    (void)memset(g_lines, 0, sizeof(g_lines));
    g_changed = true;
}

int32_t lcd_console_write_line(uint8_t row, const char_t *text)
{
    int32_t result = -1;

    if ((row < PI1_LCD_ROWS) && (text != NULL)) {
        if (strncmp(g_lines[row], text, PI1_LCD_COLS) != 0) {
            (void)snprintf(g_lines[row], sizeof(g_lines[row]), "%s", text);
            g_changed = true;
        }
        result = 0;
    }
    return result;
}

/* Kopiert eine Zeile ohne Leerzeichen am Ende (kuerzere Konsolenzeile). */
static void trimmed(const char_t *in, char_t *out, size_t cap)
{
    size_t len = 0U;

    /* Begrenzte Kopie (kein snprintf: GCC meldet sonst bei -O2 eine
     * moegliche Kuerzung, weil es die Laenge von in nicht kennt). */
    while ((len + 1U < cap) && (in[len] != '\0')) {
        out[len] = in[len];
        len++;
    }
    out[len] = '\0';
    while ((len > 0U) && (out[len - 1U] == ' ')) {
        len--;
        out[len] = '\0';
    }
}

void lcd_console_refresh(void)
{
    /* Im Terminal immer neu zeichnen (eine Ereignismeldung kann die Zeile
     * ueberschrieben haben), sonst nur bei Aenderung. */
    if (g_is_tty || g_changed) {
        char_t t[PI1_LCD_ROWS][PI1_LCD_COLS + 1U];
        uint8_t row;

        for (row = 0U; row < PI1_LCD_ROWS; row++) {
            trimmed(g_lines[row], t[row], sizeof(t[row]));
        }
        char_t out[CONSOLE_OUT_LEN];
        int32_t width = (int32_t)sizeof(out) - 1;

        (void)snprintf(out, sizeof(out), "LCD| %s | %s | %s | %s", t[0], t[1], t[2], t[3]);
        if (g_is_tty) {
            /* Die Zeile darf nicht umbrechen: \r springt nur an den Anfang
             * der letzten Bildschirmzeile, ein Umbruch wuerde bei jedem
             * Zyklus eine neue Zeile erzeugen. Deshalb auf Terminalbreite - 1
             * kuerzen. */
            struct winsize ws;

            if ((ioctl(STDOUT_FILENO, TIOCGWINSZ, &ws) == 0) && (ws.ws_col > 1U) &&
                ((int32_t)ws.ws_col - 1 < width)) {
                width = (int32_t)ws.ws_col - 1;
            }
            out[width] = '\0';
            (void)printf("\r\033[K%s", out);
        } else {
            (void)printf("%s\n", out);
        }
        (void)fflush(stdout);
        g_changed = false;
    }
}

void lcd_console_close(void)
{
    if (g_is_tty) {
        (void)printf("\n");
        (void)fflush(stdout);
    }
}
