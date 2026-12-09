#!/usr/bin/env python3
"""Integrationstests: die echten Programme ueber TCP gegeneinander.

Startet pi2_app_test (Testmodus, simulierte Hardware) und als Gegenstelle
pi1_app, tools/pi1_sim.py oder eine rohe TCP-Verbindung, steuert sie ueber die
Standardeingabe und prueft das Test-Log von Pi 2 (pi2_testlog.csv), die
Ausgaben und die Exit-Codes. Fuer die Gegenrichtung laeuft pi1_app gegen
mock_pi2 und es wird das CSV-Log von Pi 1 geprueft.

Abgedeckt: TC-01 bis TC-09 des Designdokuments sowie Formatfehler, stille
Verbindungen, Signale und Schluesselfehler. Echte Sensoren, Motor, Watchdog
und Bluetooth deckt dieser Test nicht ab (siehe Inbetriebnahme am Aufbau).

Aufruf:   tests/e2e/run_e2e.py --build-dir build [--only NAME] [--strict-timing]
Exit-Code: 0 = alle bestanden, 1 = Fehler, 77 = uebersprungen (cryptography fehlt)

Ohne Echtzeit-Prioritaet koennen Zeiten auf einem ausgelasteten PC schwanken.
Die Grenze von 350 ms (TC-03) fuehrt deshalb nur zu einer Warnung, ueber 400 ms
zu einem Fehler; mit --strict-timing ist 350 ms eine harte Grenze.

Erstellt mit Unterstuetzung eines Sprachmodells (Claude Code, Claude Opus 5.5),
geprueft von: <Name>
"""
import argparse
import csv
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PI1_SIM = os.path.join(REPO, "tools", "pi1_sim.py")
REACTION_LIMIT_MS = 350.0     # SAF-05: 300 ms Timeout + ein Zyklus von 50 ms
REACTION_HARD_LIMIT_MS = 400.0
IDLE_TIMEOUT_S = 5.0          # COMM_IDLE_TIMEOUT_MS in pi2_config.h
PARTIAL_TIMEOUT_S = 0.2       # COMM_PARTIAL_FRAME_TIMEOUT_MS in pi2_config.h


class TestFailure(Exception):
    pass


def check(cond, text):
    if not cond:
        raise TestFailure(text)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def write_key(path, mode=0o600):
    with open(path, "wb") as f:
        f.write(os.urandom(32))
    os.chmod(path, mode)


class Env:
    """Ein Testlauf: eigenes Verzeichnis, eigener Port, eigener Schluessel."""

    def __init__(self, build_dir, root, name, names):
        self.build_dir = build_dir
        self.names = names           # Programmnamen (CMake PI1_APP_NAME / PI2_APP_NAME)
        self.dir = os.path.join(root, name)
        os.makedirs(self.dir)
        self.port = free_port()
        self.key = os.path.join(self.dir, "psk.bin")
        write_key(self.key)
        self.procs = []
        self.warnings = []

    def binary(self, name):
        return os.path.join(self.build_dir, name)

    def start(self, args, log_name):
        log = open(os.path.join(self.dir, log_name), "w")
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                             cwd=self.dir, text=True)
        self.procs.append(p)
        return p

    def cleanup(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
                p.wait()


class Proc:
    """Gemeinsame Hilfen fuer einen gestarteten Prozess."""

    def __init__(self, env, proc, log_name):
        self.env = env
        self.p = proc
        self.log_path = os.path.join(env.dir, log_name)

    def send(self, text):
        self.p.stdin.write(text)
        self.p.stdin.flush()

    def output(self):
        with open(self.log_path, errors="replace") as f:
            return f.read()

    def wait_exit(self, timeout):
        try:
            return self.p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise TestFailure(f"{os.path.basename(self.p.args[0])} hat sich nicht beendet")

    def wait_output(self, text, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if text in self.output():
                return
            time.sleep(0.02)
        raise TestFailure(f"Ausgabe '{text}' nicht erschienen")


class Pi2(Proc):
    def __init__(self, env, key=None):
        args = [env.binary(env.names["pi2"]), "--tcp", str(env.port), "--key", key or env.key]
        super().__init__(env, env.start(args, "pi2.log"), "pi2.log")
        self.testlog = os.path.join(env.dir, "pi2_testlog.csv")

    def wait_ready(self):
        # Das Test-Log entsteht erst nach dem Oeffnen des lauschenden Sockets.
        end = time.monotonic() + 3
        while time.monotonic() < end:
            if os.path.exists(self.testlog):
                return
            check(self.p.poll() is None, "pi2_app_test hat sich beim Start beendet:\n" + self.output())
            time.sleep(0.02)
        raise TestFailure("pi2_app_test nicht bereit")

    def cmd(self, line):
        self.send(line + "\n")

    def mark(self):
        """Index der naechsten Zeile im Test-Log. Damit sucht wait_state nur nach
        Zustaenden, die nach einer Einspeisung entstehen, und nicht nach den
        Fehlerzustaenden beim Start (noch keine Messung, noch kein Heartbeat)."""
        return len(self.rows())

    def rows(self):
        if not os.path.exists(self.testlog):
            return []
        with open(self.testlog, newline="") as f:
            return list(csv.DictReader(f))

    def wait_state(self, state, error=None, timeout=2.0, start=None):
        """Wartet auf eine Zeile ab Index start; liefert (Index, Zeile)."""
        if start is None:
            raise TestFailure("wait_state ohne Startindex (mark) aufgerufen")
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            rows = self.rows()
            for i in range(start, len(rows)):
                r = rows[i]
                if r["state"] == state and (error is None or r["error"] == error):
                    return i, r
            time.sleep(0.02)
        last = self.rows()[-1] if self.rows() else None
        raise TestFailure(f"Zustand {state}/{error or '*'} nicht erreicht (zuletzt: {last})")

    def stop(self):
        if self.p.poll() is None:
            self.cmd("stop")
        return self.wait_exit(5)


class Pi1Sim(Proc):
    def __init__(self, env, key=None):
        args = [sys.executable, PI1_SIM, "--tcp", str(env.port), "--key", key or env.key]
        super().__init__(env, env.start(args, "pi1_sim.log"), "pi1_sim.log")

    def cmd(self, line):
        if self.p.poll() is None:
            self.send(line + "\n")


class Pi1App(Proc):
    def __init__(self, env, port=None, log_name="pi1_app.log"):
        self.log_dir = os.path.join(env.dir, "pi1_logs_" + log_name.split(".")[0])
        os.makedirs(self.log_dir, exist_ok=True)
        args = [env.binary(env.names["pi1"]), "--tcp", "--tcp-port", str(port or env.port),
                "--key", env.key, "--lcd-console", "--log-dir", self.log_dir]
        super().__init__(env, env.start(args, log_name), log_name)

    def key(self, k):
        if self.p.poll() is None:
            self.send(k)

    def csv_events(self):
        files = [f for f in os.listdir(self.log_dir) if f.endswith(".csv")]
        if not files:
            return []
        with open(os.path.join(self.log_dir, files[0]), newline="") as f:
            return [r["event"] for r in csv.DictReader(f) if r["type"] == "EVENT"]


def raw_connect(env):
    s = socket.create_connection(("127.0.0.1", env.port))
    s.settimeout(1.0)
    check(len(s.recv(100)) > 0, "kein erster STATUS von Pi 2")
    return s


def closed_after(sock, timeout):
    """Sekunden bis Pi 2 die Verbindung schliesst, oder None."""
    sock.settimeout(timeout)
    t0 = time.monotonic()
    try:
        while sock.recv(100):
            pass
    except socket.timeout:
        return None
    except ConnectionResetError:
        pass
    return time.monotonic() - t0


def start_pair(env, level="high"):
    pi2 = Pi2(env)
    pi2.wait_ready()
    sim = Pi1Sim(env)
    sim.cmd(level)
    pi2.wait_state("BETRIEB", start=0)
    time.sleep(0.1)       # Betrieb stabil, danach beginnt die Einspeisung
    return pi2, sim


def reaction_ms(row):
    return (int(row["state_since_us"]) - int(row["last_valid_msg_us"])) / 1000.0


def check_reaction(env, ms, strict):
    check(ms <= REACTION_HARD_LIMIT_MS, f"Reaktionszeit {ms:.1f} ms")
    if ms > REACTION_LIMIT_MS:
        check(not strict, f"Reaktionszeit {ms:.1f} ms > {REACTION_LIMIT_MS:.0f} ms")
        env.warnings.append(f"Reaktionszeit {ms:.1f} ms > {REACTION_LIMIT_MS:.0f} ms (ohne Echtzeit)")
    env.warnings.append(f"Reaktionszeit {ms:.1f} ms")


# --- Testfaelle -----------------------------------------------------------------

def test_tc01_kein_echo(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    pi2.cmd("d 1 0")
    i, r = pi2.wait_state("FEHLER", "SENSOR", start=m)
    check(r["motor"] == "AUS", "Motor nicht AUS")
    pi2.cmd("d 1 1000")
    pi2.wait_state("BETRIEB", start=i + 1)       # TC-07: Wiederanlauf ohne Quittierung
    pi2.stop()


def test_tc01a_messbereich(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    pi2.cmd("force 1 5000")
    _, r = pi2.wait_state("FEHLER", "SENSOR", start=m)
    check(r["motor"] == "AUS", "Motor nicht AUS")
    pi2.stop()


def test_tc01b_sprung(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    pi2.cmd("force 1 1500")                      # beide springen, P3 bleibt erfuellt
    pi2.cmd("force 2 1500")
    i, _ = pi2.wait_state("FEHLER", "SENSOR", start=m)
    pi2.wait_state("BETRIEB", start=i + 1)       # P2 verletzt nur eine Messung
    pi2.stop()


def test_tc02_quervergleich(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    pi2.cmd("force 2 1200")
    pi2.wait_state("FEHLER", "SENSOR", start=m)
    time.sleep(0.5)
    last = pi2.rows()[-1]
    check(last["state"] == "FEHLER" and last["error"] == "SENSOR", "Fehler nicht dauerhaft")
    pi2.stop()


def test_tc03_heartbeat_aus(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    sim.cmd("pause")
    i, r = pi2.wait_state("FEHLER", "KOMMUNIKATION", timeout=1.5, start=m)
    check(r["motor"] == "AUS", "Motor nicht AUS")
    check_reaction(env, reaction_ms(r), opt.strict_timing)
    sim.cmd("resume")
    pi2.wait_state("BETRIEB", start=i + 1)       # TC-07
    pi2.stop()


def test_tc03_tc07_pi1_abbruch(env, opt):
    pi2 = Pi2(env)
    pi2.wait_ready()
    pi1 = Pi1App(env, log_name="pi1_a.log")
    pi1.key("2")
    pi2.wait_state("BETRIEB", timeout=4, start=0)
    time.sleep(0.1)
    m = pi2.mark()
    pi1.p.send_signal(signal.SIGKILL)
    pi1.wait_exit(2)
    i, r = pi2.wait_state("FEHLER", "KOMMUNIKATION", timeout=1.5, start=m)
    check_reaction(env, reaction_ms(r), opt.strict_timing)
    pi1b = Pi1App(env, log_name="pi1_b.log")       # Wiederaufbau mit neuer Session
    pi1b.key("1")
    pi2.wait_state("BETRIEB", start=i + 1, timeout=4)
    sessions = [l for l in pi2.output().splitlines() if "Session-ID" in l]
    check(len(sessions) >= 2 and sessions[0] != sessions[-1], "keine neue Session-ID")
    pi1b.key("q")
    check(pi1b.wait_exit(5) == 0, "pi1_app Exit-Code")
    check(pi2.wait_exit(5) == 0, "pi2_app_test Exit-Code")


def test_tc04_datenalter(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    pi2.cmd("block 1 300")
    _, r = pi2.wait_state("FEHLER", "DATENALTER", start=m)
    check(r["motor"] == "AUS", "Motor nicht AUS")
    pi2.stop()


def test_tc05_objekt(env, opt):
    pi2, sim = start_pair(env, "high")
    m = pi2.mark()
    pi2.cmd("d 1 400")
    pi2.cmd("d 2 400")
    i, r = pi2.wait_state("OBJEKT_STOPP", start=m)
    check(r["motor"] == "AUS", "Motor nicht AUS")
    sim.cmd("low")                                # 400 mm reichen fuer LOW (300 mm)
    _, r = pi2.wait_state("BETRIEB", start=i + 1)
    check(r["motor"] == "LOW", "falsche Stufe")
    pi2.stop()


def test_tc06_stop_ack(env, opt):
    pi2 = Pi2(env)
    pi2.wait_ready()
    pi1 = Pi1App(env)
    pi1.key("3")
    pi2.wait_state("BETRIEB", timeout=4, start=0)
    pi1.key("q")
    check(pi1.wait_exit(5) == 0, "pi1_app Exit-Code")
    check(pi2.wait_exit(5) == 0, "pi2_app_test Exit-Code")
    pi2.wait_state("SHUTDOWN", timeout=0.1, start=0)
    check("ACK empfangen" in pi1.csv_events(), "kein ACK im Log von Pi 1")


def test_tc08_spoofing(env, opt):
    pi2, sim = start_pair(env)
    time.sleep(0.3)
    before = len(pi2.rows())
    sim.cmd("corrupt")
    sim.cmd("tamper")
    time.sleep(0.5)
    check(len(pi2.rows()) == before, "Zustand hat sich geaendert")
    pi2.stop()
    check("2 Nachricht(en) verworfen" in pi2.output(), "Nachrichten nicht verworfen")


def test_tc09_replay(env, opt):
    pi2, sim = start_pair(env)
    time.sleep(0.3)
    before = len(pi2.rows())
    sim.cmd("replay")
    sim.cmd("badsession")
    time.sleep(0.5)
    check(len(pi2.rows()) == before, "Zustand hat sich geaendert")
    pi2.stop()
    check("2 Nachricht(en) verworfen" in pi2.output(), "Nachrichten nicht verworfen")


def test_ungueltige_stufe(env, opt):
    pi2, sim = start_pair(env)
    m = pi2.mark()
    sim.cmd("badlevel")
    i, _ = pi2.wait_state("FEHLER", "KOMMUNIKATION", timeout=0.3, start=m)  # vor dem 300-ms-Timeout
    pi2.wait_state("BETRIEB", start=i + 1)
    pi2.stop()


def test_formatfehler(env, opt):
    pi2 = Pi2(env)
    pi2.wait_ready()
    for name, data in (("unbekannter Typ", bytes([0x09, 0, 1]) + bytes(40)),
                       ("falsche Laenge", bytes([0x01, 0, 7]) + bytes(40))):
        s = raw_connect(env)
        s.sendall(data)
        check(closed_after(s, 1.0) is not None, f"{name}: Verbindung nicht abgebaut")
        s.close()
    pi2.stop()


def test_stille_verbindung(env, opt):
    pi2 = Pi2(env)
    pi2.wait_ready()
    s = raw_connect(env)
    t = closed_after(s, IDLE_TIMEOUT_S + 2)
    check(t is not None and IDLE_TIMEOUT_S - 0.5 <= t <= IDLE_TIMEOUT_S + 1, f"still: getrennt nach {t}")
    s.close()
    s = raw_connect(env)
    s.sendall(bytes([0x01, 0x00, 0x01]) + bytes(10))        # Frame angefangen, Rest fehlt
    t = closed_after(s, 2)
    check(t is not None and t <= PARTIAL_TIMEOUT_S + 0.3, f"halber Frame: getrennt nach {t}")
    s.close()
    pi2.stop()


def test_sigterm(env, opt):
    pi2, sim = start_pair(env)
    pi2.p.send_signal(signal.SIGTERM)
    check(pi2.wait_exit(5) == 0, "pi2_app_test Exit-Code")
    pi2.wait_state("SHUTDOWN", timeout=0.1, start=0)
    time.sleep(0.2)
    check("ACK empfangen" not in sim.output(), "ACK ohne STOP")


def test_falscher_schluessel(env, opt):
    pi2 = Pi2(env)
    pi2.wait_ready()
    other = os.path.join(env.dir, "anders.bin")
    write_key(other)
    sim = Pi1Sim(env, key=other)
    sim.cmd("high")
    time.sleep(1.5)
    check(all(r["state"] != "BETRIEB" for r in pi2.rows()), "Motor mit falschem Schluessel freigegeben")
    pi2.stop()


def test_schluessel_rechte(env, opt):
    open_key = os.path.join(env.dir, "offen.bin")
    write_key(open_key, 0o644)
    pi2 = Pi2(env, key=open_key)
    check(pi2.wait_exit(3) != 0, "Start trotz Rechten 0644")


def test_pi1_verwirft(env, opt):
    mock = Proc(env, env.start([env.binary("mock_pi2"), "--port", str(env.port), "--key", env.key],
                               "mock_pi2.log"), "mock_pi2.log")
    time.sleep(0.3)
    pi1 = Pi1App(env)
    pi1.key("2")
    time.sleep(1.5)
    for c in ("badtag", "badpayload", "replay", "badvalue"):
        mock.send(c + "\n")
        time.sleep(0.3)
    time.sleep(0.3)
    pi1.key("q")
    pi1.wait_exit(5)
    mock.send("quit\n")
    mock.wait_exit(3)
    events = pi1.csv_events()
    for expected in ("VERWORFEN Tag ungueltig", "VERWORFEN alte Sequenznummer", "VERWORFEN Wertebereich"):
        check(any(e.startswith(expected) for e in events), f"Pi 1: '{expected}' fehlt")


TESTS = [
    ("TC-01 kein Echo, Wiederanlauf", test_tc01_kein_echo),
    ("TC-01a Messbereich (P1)", test_tc01a_messbereich),
    ("TC-01b Sprung (P2)", test_tc01b_sprung),
    ("TC-02 Quervergleich (P3)", test_tc02_quervergleich),
    ("TC-03 Heartbeat aus, TC-07", test_tc03_heartbeat_aus),
    ("TC-03/TC-07 Pi 1 abgebrochen und neu", test_tc03_tc07_pi1_abbruch),
    ("TC-04 Datenalter (P4)", test_tc04_datenalter),
    ("TC-05 Objekt im Sicherheitsabstand", test_tc05_objekt),
    ("TC-06 STOP und ACK", test_tc06_stop_ack),
    ("TC-08 Spoofing", test_tc08_spoofing),
    ("TC-09 Replay", test_tc09_replay),
    ("Ungueltige Stufe", test_ungueltige_stufe),
    ("Formatfehler", test_formatfehler),
    ("Stille Verbindung", test_stille_verbindung),
    ("SIGTERM an Pi 2", test_sigterm),
    ("Falscher Schluessel", test_falscher_schluessel),
    ("Schluessel mit Rechten 0644", test_schluessel_rechte),
    ("Pi 1 verwirft manipulierte STATUS", test_pi1_verwirft),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--build-dir", required=True)
    parser.add_argument("--only", help="nur Tests, deren Name diesen Text enthaelt")
    parser.add_argument("--strict-timing", action="store_true")
    parser.add_argument("--pi1", default="pi1_app", help="Name des Pi-1-Programms")
    parser.add_argument("--pi2", default="pi2_app_test", help="Name des Pi-2-Testprogramms")
    opt = parser.parse_args()
    build_dir = os.path.abspath(opt.build_dir)
    names = {"pi1": opt.pi1, "pi2": opt.pi2}

    try:
        import cryptography  # noqa: F401  (wird von tools/pi1_sim.py gebraucht)
    except ImportError:
        print("uebersprungen: Python-Paket 'cryptography' fehlt")
        return 77
    for b in (opt.pi2, opt.pi1, "mock_pi2"):
        if not os.access(os.path.join(build_dir, b), os.X_OK):
            print(f"Fehler: {b} nicht in {build_dir}")
            return 1

    failed = 0
    with tempfile.TemporaryDirectory(prefix="ssm_e2e_") as root:
        for n, (name, func) in enumerate(TESTS):
            if opt.only and opt.only.lower() not in name.lower():
                continue
            env = Env(build_dir, root, f"t{n:02d}", names)
            t0 = time.monotonic()
            try:
                func(env, opt)
                note = "; ".join(env.warnings)
                print(f"OK      {name} ({time.monotonic() - t0:.1f} s){'  ' + note if note else ''}",
                      flush=True)
            except TestFailure as exc:
                failed += 1
                print(f"FEHLER  {name}: {exc}", flush=True)
            finally:
                env.cleanup()
    print("alle bestanden" if failed == 0 else f"{failed} Test(s) fehlgeschlagen")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
