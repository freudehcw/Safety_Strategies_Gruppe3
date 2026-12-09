/*
 * bt_server.h - Kommunikations-Thread von Pi 2 (Server).
 *
 * Transport: RFCOMM ueber BlueZ (Normalbetrieb) oder TCP auf localhost
 * (Entwicklung ohne Bluetooth, z. B. mit tools/pi1_sim.py).
 *
 * Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Fable 5.2
 * und Claude Opus 5.5), geprueft von: <Name>
 */
#ifndef BT_SERVER_H
#define BT_SERVER_H

#include <stdbool.h>
#include <stdint.h>

#include "transport.h"
#include "types.h"

typedef struct {
    bool use_tcp;      /* true: TCP auf 127.0.0.1 statt RFCOMM */
    uint16_t tcp_port;
    /* RFCOMM: nur diese Gegenstelle annehmen ("AA:BB:CC:DD:EE:FF"); leer = jede
     * gekoppelte Gegenstelle. */
    char_t peer_addr[TRANSPORT_BTADDR_LEN];
} bt_server_cfg_t;

/* Oeffnet den lauschenden Socket. 0 = OK, -1 = Fehler. */
int32_t bt_server_init(const bt_server_cfg_t *cfg);
void bt_server_close(void);

void *bt_server_thread(void *arg);

/* true, sobald im Zustand SHUTDOWN die Bestaetigung abgeschlossen ist: ACK
 * nach "Motor AUS" gesendet, keine Verbindung vorhanden oder Motor AUS
 * innerhalb von SHUTDOWN_MOTOR_WAIT_MS nicht bestaetigt (dann kein ACK). */
bool bt_server_shutdown_acked(void);

#endif /* BT_SERVER_H */
