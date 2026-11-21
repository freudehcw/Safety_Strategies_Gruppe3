/*
 * lcd_i2c.c - LCD 20x4 (HD44780) ueber I2C-Backpack PCF8574 (Modul HW-061),
 * Linux-Schnittstelle i2c-dev, 4-Bit-Modus (Festlegung 9).
 *
 * Belegung des PCF8574 auf dem HW-061 (ueblich bei diesen Modulen):
 *   P0 = RS, P1 = RW, P2 = E (Enable), P3 = Hintergrundbeleuchtung,
 *   P4..P7 = D4..D7 des HD44780.
 * RW bleibt immer 0 (nur schreiben). Jedes Halbbyte wird mit zwei
 * I2C-Bytes uebertragen: einmal mit E = 1, dann mit E = 0 (fallende Flanke
 * uebernimmt die Daten). Bei 100 kHz dauert ein I2C-Byte rund 90 us; das ist
 * laenger als die Befehlsdauer des HD44780 (37 us), deshalb sind zwischen
 * normalen Zeichen keine zusaetzlichen Wartezeiten noetig. Nur "Clear" und
 * die Initialisierung brauchen explizite Pausen.
 *
 * Eine Zeile (Adresse setzen + 20 Zeichen = 84 I2C-Bytes) wird mit einem
 * einzigen write() uebertragen, rund 8 ms.
 *
 * Quellen:
 *   - Hitachi HD44780U Datenblatt (ADE-207-272), Initialisierung 4-Bit
 *     (Figure 24), Befehlsliste (Table 6), DDRAM-Adressen.
 *   - NXP PCF8574 Datenblatt (quasi-bidirektionale Ausgaenge).
 *   - Linux Kernel Dokumentation Documentation/i2c/dev-interface.rst
 *     (open, ioctl I2C_SLAVE, write).
 *
 * Nur der Anzeige-Thread verwendet diese Datei; deshalb ist kein Mutex noetig.
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Opus 5.5),
 * geprueft von: <Name>
 */
#include "lcd_backend.h"

#include <errno.h>
#include <fcntl.h>
#include <linux/i2c-dev.h>
#include <stdbool.h>
#include <stddef.h>
#include <sys/ioctl.h>
#include <unistd.h>

#include "pi1_config.h"
#include "time_utils.h"

/* Bits am PCF8574 */
#define LCD_BIT_RS        0x01U
#define LCD_BIT_EN        0x04U
#define LCD_BIT_BACKLIGHT 0x08U

/* HD44780-Befehle */
#define LCD_CMD_CLEAR        0x01U
#define LCD_CMD_ENTRY_INC    0x06U /* Entry mode: Adresse +1, kein Schieben */
#define LCD_CMD_DISPLAY_OFF  0x08U
#define LCD_CMD_DISPLAY_ON   0x0CU /* Anzeige an, Cursor aus, Blinken aus */
#define LCD_CMD_FUNC_4BIT_2L 0x28U /* 4 Bit, 2 (logische) Zeilen, 5x8 */
#define LCD_CMD_SET_DDRAM    0x80U

/* Pausen in Mikrosekunden (Datenblatt plus Reserve) */
#define LCD_WAIT_POWER_US  50000U /* > 40 ms nach Versorgung */
#define LCD_WAIT_INIT1_US   5000U /* > 4,1 ms */
#define LCD_WAIT_INIT2_US    200U /* > 100 us */
#define LCD_WAIT_CLEAR_US   2000U /* Clear: 1,52 ms */

/* Puffergroesse: (1 Adressbefehl + Spalten) x 2 Halbbytes x 2 I2C-Bytes */
#define LCD_BYTES_PER_CHAR 4U
#define LCD_LINE_BUF_LEN   ((PI1_LCD_COLS + 1U) * LCD_BYTES_PER_CHAR)

static int32_t g_fd = -1;

/* DDRAM-Startadressen der vier Zeilen eines 20x4-Displays */
static const uint8_t g_row_addr[PI1_LCD_ROWS] = { 0x00U, 0x40U, 0x14U, 0x54U };

static void lcd_wait_us(uint32_t us)
{
    time_sleep_until_us(time_now_us() + (uint64_t)us);
}

/* Schreibt len Bytes an den PCF8574. 0 = OK, -1 = Fehler. */
static int32_t lcd_bus_write(const uint8_t *buf, size_t len)
{
    int32_t result = -1;
    ssize_t n;

    do {
        n = write(g_fd, buf, len);
    } while ((n < 0) && (errno == EINTR));

    if ((n >= 0) && ((size_t)n == len)) {
        result = 0;
    }
    return result;
}

/* Haengt ein Halbbyte (obere 4 Bit von nibble) mit Enable-Puls an buf an. */
static size_t lcd_put_nibble(uint8_t *buf, size_t pos, uint8_t nibble, uint8_t flags)
{
    const uint8_t data = (uint8_t)((nibble & 0xF0U) | flags | LCD_BIT_BACKLIGHT);

    buf[pos] = (uint8_t)(data | LCD_BIT_EN);
    buf[pos + 1U] = data;
    return pos + 2U;
}

/* Haengt ein ganzes Byte (zwei Halbbytes) an buf an. flags: 0 = Befehl, RS = Daten. */
static size_t lcd_put_byte(uint8_t *buf, size_t pos, uint8_t value, uint8_t flags)
{
    size_t p = lcd_put_nibble(buf, pos, value, flags);

    return lcd_put_nibble(buf, p, (uint8_t)(value << 4U), flags);
}

/* Sendet einen einzelnen Befehl. 0 = OK, -1 = Fehler. */
static int32_t lcd_command(uint8_t cmd)
{
    uint8_t buf[LCD_BYTES_PER_CHAR];
    const size_t len = lcd_put_byte(buf, 0U, cmd, 0U);

    return lcd_bus_write(buf, len);
}

/* Sendet nur ein Halbbyte (fuer die Initialisierung im 8-Bit-Modus). */
static int32_t lcd_init_nibble(uint8_t nibble)
{
    uint8_t buf[2];
    const size_t len = lcd_put_nibble(buf, 0U, nibble, 0U);

    return lcd_bus_write(buf, len);
}

/*
 * Initialisierung nach HD44780-Datenblatt, Figure 24 ("Initializing by
 * Instruction", 4-Bit): dreimal 0x3, dann 0x2, danach Funktionsbefehle.
 * Funktioniert auch, wenn das Display noch von einem frueheren Lauf im
 * 4-Bit-Modus ist.
 */
static int32_t lcd_init_sequence(void)
{
    int32_t result = 0;
    const uint8_t backlight_only = LCD_BIT_BACKLIGHT;

    lcd_wait_us(LCD_WAIT_POWER_US);
    result = lcd_bus_write(&backlight_only, 1U);

    if (result == 0) {
        result = lcd_init_nibble(0x30U);
        lcd_wait_us(LCD_WAIT_INIT1_US);
    }
    if (result == 0) {
        result = lcd_init_nibble(0x30U);
        lcd_wait_us(LCD_WAIT_INIT1_US);
    }
    if (result == 0) {
        result = lcd_init_nibble(0x30U);
        lcd_wait_us(LCD_WAIT_INIT2_US);
    }
    if (result == 0) {
        result = lcd_init_nibble(0x20U);
        lcd_wait_us(LCD_WAIT_INIT2_US);
    }
    if (result == 0) {
        result = lcd_command(LCD_CMD_FUNC_4BIT_2L);
    }
    if (result == 0) {
        result = lcd_command(LCD_CMD_DISPLAY_OFF);
    }
    if (result == 0) {
        result = lcd_command(LCD_CMD_CLEAR);
        lcd_wait_us(LCD_WAIT_CLEAR_US);
    }
    if (result == 0) {
        result = lcd_command(LCD_CMD_ENTRY_INC);
    }
    if (result == 0) {
        result = lcd_command(LCD_CMD_DISPLAY_ON);
    }
    return result;
}

int32_t lcd_i2c_init(const char_t *bus, uint8_t addr)
{
    int32_t result = -1;

    if ((bus != NULL) && (g_fd < 0)) {
        g_fd = (int32_t)open(bus, O_RDWR | O_CLOEXEC);
        if (g_fd >= 0) {
            if (ioctl(g_fd, I2C_SLAVE, (unsigned long)addr) == 0) {
                result = lcd_init_sequence();
            }
            if (result != 0) {
                (void)close(g_fd);
                g_fd = -1;
            }
        }
    }
    return result;
}

int32_t lcd_i2c_write_line(uint8_t row, const char_t *text)
{
    int32_t result = -1;

    if ((g_fd >= 0) && (row < PI1_LCD_ROWS) && (text != NULL)) {
        uint8_t buf[LCD_LINE_BUF_LEN];
        size_t pos = lcd_put_byte(buf, 0U, (uint8_t)(LCD_CMD_SET_DDRAM | g_row_addr[row]), 0U);
        bool end = false;
        uint32_t col;

        for (col = 0U; col < PI1_LCD_COLS; col++) {
            uint8_t ch = (uint8_t)' ';

            if (!end) {
                if (text[col] == '\0') {
                    end = true;
                } else {
                    ch = (uint8_t)text[col];
                    /* Nur druckbares ASCII; der Zeichensatz des HD44780 (ROM A00)
                     * weicht oberhalb davon ab. */
                    if ((ch < 0x20U) || (ch > 0x7EU)) {
                        ch = (uint8_t)'?';
                    }
                }
            }
            pos = lcd_put_byte(buf, pos, ch, LCD_BIT_RS);
        }
        result = lcd_bus_write(buf, pos);
    }
    return result;
}

void lcd_i2c_close(void)
{
    if (g_fd >= 0) {
        /* Inhalt loeschen, damit nach Programmende kein veralteter Zustand
         * (z. B. "ONLINE") stehen bleibt. Fehler hier sind unkritisch. */
        if (lcd_command(LCD_CMD_CLEAR) == 0) {
            lcd_wait_us(LCD_WAIT_CLEAR_US);
        }
        (void)close(g_fd);
        g_fd = -1;
    }
}
