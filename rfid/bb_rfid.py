# bb_rfid: QIDI Box FM17550 RFID readers on a BunnyBox / Happy Hare Q2,
# with Spoolman (>= 0.27 tag API) and Happy Hare gate assignment.
#
# The readers are driven over Klipper's generic SPI commands (spi_transfer),
# which the stock QIDI Box firmware KLP_MCU_MKS_V2_1.1.3 provides; QIDI's own
# config_fm17550 / fm17550_init_cb power the reader up. Nothing is ever
# written to a tag.
#
# Reader register sequences follow Valve Oil's box_rfid.py
# (github.com/thelegendtubaguy/Valve-Oil, GPLv3).
# This file may be distributed under the terms of the GNU GPLv3 license.
#
# Config (one section per reader):
#   [bb_rfid 1]
#   cs_pin: mmu:PC6
#   gates: 0,1
#   spoolman_url: http://<IP_DO_SPOOLMAN>:7912
#   catalog: ~/printer_data/config/bb_rfid_catalog.json
#
# G-code:
#   BB_RFID_INFO   READER=n               reader registers
#   BB_RFID_SCAN   READER=n [TRIES=]      UID only
#   BB_RFID_READ   READER=n [TRIES=]      read + decode, saves a JSON report
#   BB_RFID_ASSIGN READER=n GATE=g [CREATE=0|1] [TRIES=]
#        read the tag, find its spool in Spoolman (tag link, or Bambu tray UID
#        in lot_nr), optionally create vendor/filament/spool from a vendor tag,
#        link the tag, then MMU_GATE_MAP GATE=g SPOOLID=id
#   BB_RFID_LINK   READER=n GATE=g [TRIES=]
#        link the tag to the spool currently mapped to GATE in Happy Hare
#   BB_RFID_AUTO   READER=n GATE=g [TURN=none|feed|hand] [SECONDS=60]
#        read a new tag and assign it to GATE; queued automatically when a
#        pre-gate sensor sees new filament while idle, after the read done
#        during Happy Hare's preload. TURN=none (default) relies only on that
#        read; feed/hand turn the spool again if it found no tag
#        (options: auto, auto_create, turn, turn_length, turn_step,
#         turn_speed, auto_seconds)
#
# This file may be distributed under the terms of the GNU GPLv3 license.

import logging, binascii, json, os, time, threading
try:
    import urllib.request as urlreq, urllib.error as urlerr, urllib.parse as urlparse
except ImportError:  # pragma: no cover
    urlreq = urlerr = urlparse = None
from . import bus
from . import bb_rfid_formats as F

# Registers (MFRC522 layout, as used on the FM17550 by Valve Oil)
CommandReg, ComIrqReg, ErrorReg, Status2Reg = 0x01, 0x04, 0x06, 0x08
FIFODataReg, FIFOLevelReg, ControlReg, BitFramingReg = 0x09, 0x0A, 0x0C, 0x0D
CollReg, ModeReg, TxModeReg, RxModeReg = 0x0E, 0x11, 0x12, 0x13
TxControlReg, TxASKReg, RFCfgReg, VersionReg = 0x14, 0x15, 0x26, 0x37
TModeReg, TPrescalerReg, TReloadRegH, TReloadRegL = 0x2A, 0x2B, 0x2C, 0x2D
CMD_IDLE, CMD_MFAUTHENT, CMD_TRANSCEIVE, CMD_SOFTRESET = 0x00, 0x0E, 0x0C, 0x0F
PICC_WUPA, PICC_HLTA = 0x52, 0x50
SEL_CL = (0x93, 0x95, 0x97)
NTAG_PAGES = {0x0F: (45, "NTAG213"), 0x11: (135, "NTAG215"),
              0x13: (231, "NTAG216")}
TAG_TYPES = {0x00: "NFC Type 2 (NTAG/Ultralight)", 0x08: "MIFARE Classic 1K",
             0x18: "MIFARE Classic 4K", 0x09: "MIFARE Mini",
             0x88: "MIFARE Classic 1K (Infineon)"}
CLASSIC_SAKS = (0x08, 0x18, 0x88, 0x09)
# Typical densities (g/cm3) used only when creating a new Spoolman filament
DENSITY = {"PLA": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21,
           "PA": 1.14, "PC": 1.20, "PVA": 1.23, "HIPS": 1.04, "PET": 1.38}


class RfidError(Exception):
    pass


def crc_a(data):
    crc = 0x6363
    for b in data:
        b ^= crc & 0xFF
        b = (b ^ (b << 4)) & 0xFF
        crc = ((crc >> 8) ^ (b << 8) ^ (b << 3) ^ (b >> 4)) & 0xFFFF
    return [crc & 0xFF, crc >> 8]


class BBRfid:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.name = config.get_name().split()[-1]
        self.spi = bus.MCU_SPI_from_config(config, 0, default_speed=1000000)
        self.timeout = config.getfloat('timeout', 0.15, above=0.)
        self.gates = [int(g) for g in config.getlist('gates', ())]
        self.spoolman = config.get('spoolman_url', '').rstrip('/')
        self.catalog_path = os.path.expanduser(config.get(
            'catalog', '~/printer_data/config/bb_rfid_catalog.json'))
        self.catalog = None
        self.mcu = self.spi.get_mcu()
        self.fm_oid = self.mcu.create_oid()
        self.mcu.add_config_cmd("config_fm17550 oid=%d spi_oid=%d"
                                % (self.fm_oid, self.spi.get_oid()))
        self.fm_init_cmd = None
        self.mcu.register_config_callback(self._build_config)
        self.log_dir = os.path.dirname(
            self.printer.get_start_args().get('log_file', '/tmp/x'))
        self.last = {}
        self.auto = config.getboolean('auto', True)
        self.auto_seconds = config.getfloat('auto_seconds', 60., minval=5.)
        self.auto_create = config.getboolean('auto_create', True)
        # What BB_RFID_AUTO does when no tag was read during the preload:
        #   none: nothing; the preload turn is the only read (default)
        #   feed: advance the gate's filament up to turn_length mm, queued in
        #         turn_step chunks so the gear runs continuously while the
        #         reader is polled, then retract the same distance (QIDI's own
        #         READ_RFID feeds the slot)
        #   hand: the operator turns the spool for auto_seconds
        self.turn = config.getchoice(
            'turn', {'none': 'none', 'feed': 'feed', 'hand': 'hand'}, 'none')
        self.turn_length = config.getfloat('turn_length', 600., minval=50., maxval=700.)
        self.turn_step = config.getfloat('turn_step', 100., minval=10., maxval=200.)
        self.turn_speed = config.getfloat('turn_speed', 40., minval=10., maxval=120.)
        self.prev_sensor = {}
        self.busy = False
        self.pending = set()        # gates with a queued BB_RFID_AUTO
        self.stale = {}             # gate -> spool id mapped when its filament was removed
        self.early = {}             # gate -> result of the read during Happy Hare's preload
        self.users = 0              # reader operations running (antenna on)
        self.cooldown = {}          # gate -> time before which inserts are ignored
        self.printer.register_event_handler("klippy:ready", self._ready)
        gcode = self.printer.lookup_object('gcode')
        self.gcode = gcode
        for cmd, fn, desc in (
                ("BB_RFID_INFO", self.cmd_INFO, "RFID reader registers"),
                ("BB_RFID_SCAN", self.cmd_SCAN, "Look for an RFID tag (UID)"),
                ("BB_RFID_READ", self.cmd_READ, "Read and decode a tag"),
                ("BB_RFID_ASSIGN", self.cmd_ASSIGN,
                 "Read a tag and map its Spoolman spool to a gate"),
                ("BB_RFID_LINK", self.cmd_LINK,
                 "Link a tag to the spool mapped to a gate"),
                ("BB_RFID_AUTO", self.cmd_AUTO,
                 "Turn a newly inserted spool past the reader and assign it")):
            gcode.register_mux_command(cmd, "READER", self.name,
                                       self._with_field_off(fn), desc=desc)

    def _with_field_off(self, fn):
        def wrapped(gcmd):
            self.users += 1
            try:
                return fn(gcmd)
            finally:
                self._release()
        return wrapped

    def _release(self):
        """End of one reader operation: when no other operation of this
        reader is still running, switch its antenna drivers off (the field
        stays on otherwise until the next Klipper restart)."""
        self.users = max(0, self.users - 1)
        if self.users == 0:
            try:
                self.antenna_off()
            except Exception:
                logging.exception("bb_rfid %s: cannot switch the antenna off",
                                  self.name)

    def _build_config(self):
        self.fm_init_cmd = self.mcu.lookup_query_command(
            "fm17550_init_cb oid=%c", "fm17550_init_return oid=%c",
            oid=self.fm_oid, cq=self.spi.get_command_queue())

    def get_status(self, eventtime):
        return {'last': self.last, 'busy': self.busy}

    # --- automatic trigger: pre-gate sensor insert -------------------------
    def _ready(self):
        if self.auto and self.gates:
            self.reactor.register_timer(self._watch, self.reactor.monotonic() + 5.)

    def _sensor(self, gate, eventtime):
        obj = self.printer.lookup_object(
            'filament_switch_sensor mmu_pre_gate_%d' % gate, None)
        if obj is None:
            return None
        return bool(obj.get_status(eventtime).get('filament_detected'))

    def _printing(self, eventtime):
        ps = self.printer.lookup_object('print_stats', None)
        return ps is not None and ps.get_status(eventtime).get('state') in (
            'printing', 'paused')

    def _watch(self, eventtime):
        for gate in self.gates:
            now = self._sensor(gate, eventtime)
            before = self.prev_sensor.get(gate)
            self.prev_sensor[gate] = now
            if before is True and now is False:
                # the spool left this gate: its mapping no longer proves which
                # spool is next to the reader (see _neighbor_spools)
                self.stale[gate] = self._gate_spool(gate)
            if before is False and now is True and not self.busy \
                    and gate not in self.pending \
                    and eventtime >= self.cooldown.get(gate, 0.) \
                    and not self._printing(eventtime):
                logging.info("bb_rfid %s: filament inserted in gate %d", self.name, gate)
                self.pending.add(gate)
                self.busy = True
                self.reactor.register_callback(
                    lambda e, g=gate: self._early_scan(g))
        return eventtime + 0.5

    def _early_scan(self, gate):
        """Read the reader while Happy Hare preloads the new filament: the
        preload already turns the spool. BB_RFID_AUTO then only turns the
        spool itself when no tag was seen here and turn is feed or hand."""
        found, start, settled = None, self.reactor.monotonic(), None
        self.users += 1
        try:
            neighbors, ignored = self._neighbor_spools(gate), set()
            self.init_reader()
            while True:
                now = self.reactor.monotonic()
                if self._sensor(gate, now) is False or now - start > 60.:
                    break
                found = self._poll_new(None, neighbors, ignored)
                if found is not None:
                    break
                mmu = self.printer.lookup_object('mmu', None)
                st = mmu.get_status(now) if mmu else {}
                gs = st.get('gate_status') or []
                done = (gate < len(gs) and gs[gate] in (1, 2)
                        and st.get('action') in (None, 'Idle'))
                if done and now - start > 2.:
                    settled = settled or now
                    if now - settled > 1.:      # preload finished
                        break
                else:
                    settled = None
                self._pause(0.1)
        except Exception:
            logging.exception("bb_rfid %s: read during preload failed", self.name)
        finally:
            self._release()
            self.busy = False
            self.early[gate] = found
            logging.info("bb_rfid %s: gate %d read during preload: %s (%.1fs)",
                         self.name, gate, "tag" if found else "no tag",
                         self.reactor.monotonic() - start)
        try:
            self.gcode.run_script("BB_RFID_AUTO READER=%s GATE=%d" % (self.name, gate))
        except Exception:
            logging.exception("bb_rfid %s: BB_RFID_AUTO failed", self.name)
            self.pending.discard(gate)

    def _cat(self):
        if self.catalog is None:
            try:
                with open(self.catalog_path) as f:
                    self.catalog = json.load(f)
            except (OSError, ValueError):
                logging.exception("bb_rfid: cannot load %s", self.catalog_path)
                self.catalog = {}
        return self.catalog

    # --- low level SPI ---------------------------------------------------
    def _w(self, reg, val):
        self.spi.spi_transfer([(reg << 1) & 0x7E, val & 0xFF])

    def _r(self, reg):
        resp = self.spi.spi_transfer([((reg << 1) & 0x7E) | 0x80, 0x00])
        return bytearray(resp['response'])[1]

    def _set(self, reg, bits):
        self._w(reg, self._r(reg) | bits)

    def _clr(self, reg, bits):
        self._w(reg, self._r(reg) & ~bits)

    def _write_fifo(self, data):
        self.spi.spi_transfer([(FIFODataReg << 1) & 0x7E] + list(data))

    def _read_fifo(self, n):
        if n <= 0:
            return []
        addr = ((FIFODataReg << 1) & 0x7E) | 0x80
        resp = self.spi.spi_transfer([addr] * n + [0x00])
        return list(bytearray(resp['response'])[1:])

    def _pause(self, secs):
        self.reactor.pause(self.reactor.monotonic() + secs)

    # --- reader ------------------------------------------------------------
    def init_reader(self):
        self.fm_init_cmd.send([self.fm_oid])
        self._pause(0.05)
        self._w(CommandReg, CMD_SOFTRESET)
        self._pause(0.05)
        self._w(TModeReg, 0x80)
        self._w(TPrescalerReg, 0xA9)
        self._w(TReloadRegH, 0x03)
        self._w(TReloadRegL, 0xE8)
        self._w(TxASKReg, 0x40)
        self._w(ModeReg, 0x3D)
        if (self._r(TxControlReg) & 0x03) != 0x03:
            self._set(TxControlReg, 0x03)
        tx, ask = self._r(TxControlReg), self._r(TxASKReg)
        if tx != 0x83 and ask != 0x40:
            raise RfidError("reader not responding (TxControl=%02x TxASK=%02x)"
                            % (tx, ask))

    def antenna_off(self):
        self._clr(TxControlReg, 0x03)

    def transceive(self, data, last_bits=0):
        self._w(CommandReg, CMD_IDLE)
        self._w(ComIrqReg, 0x7F)
        self._w(FIFOLevelReg, 0x80)
        self._write_fifo(data)
        self._w(BitFramingReg, last_bits & 0x07)
        self._w(CommandReg, CMD_TRANSCEIVE)
        self._set(BitFramingReg, 0x80)
        end = self.reactor.monotonic() + self.timeout
        while 1:
            irq = self._r(ComIrqReg)
            if irq & 0x30:
                break
            if irq & 0x01 or self.reactor.monotonic() > end:
                self._clr(BitFramingReg, 0x80)
                return None, 0
        self._clr(BitFramingReg, 0x80)
        err = self._r(ErrorReg)
        if err & 0x17:
            raise RfidError("reader error %02x" % (err,))
        n = self._r(FIFOLevelReg)
        lbits = self._r(ControlReg) & 0x07
        rx = self._read_fifo(n)
        nbits = (n - 1) * 8 + lbits if lbits else n * 8
        if err & 0x08:
            raise RfidError("collision: more than one tag in the field")
        return rx, nbits

    def select(self):
        self._clr(Status2Reg, 0x08)
        self._w(TxModeReg, 0x00)
        self._w(RxModeReg, 0x00)
        self._w(CollReg, 0x80)
        atqa, nbits = self.transceive([PICC_WUPA], last_bits=7)
        if atqa is None or nbits != 16:
            return None
        uid, sak, uid4 = [], None, None
        for level in range(3):
            sel = SEL_CL[level]
            rx, nbits = self.transceive([sel, 0x20])
            if rx is None or len(rx) != 5:
                raise RfidError("anticollision failed at level %d" % (level + 1,))
            if rx[0] ^ rx[1] ^ rx[2] ^ rx[3] != rx[4]:
                raise RfidError("UID check byte mismatch")
            frame = [sel, 0x70] + rx
            resp, nbits = self.transceive(frame + crc_a(frame))
            if resp is None or len(resp) < 1:
                raise RfidError("select failed at level %d" % (level + 1,))
            sak, uid4 = resp[0], rx[0:4]
            uid += rx[1:4] if rx[0] == 0x88 else rx[0:4]
            if not (sak & 0x04):
                break
        return {'atqa': atqa, 'uid': uid, 'sak': sak, 'uid4': uid4}

    def crc_on(self):
        self._w(TxModeReg, 0x80)
        self._w(RxModeReg, 0x80)

    def reselect(self):
        for _ in range(3):
            tag = self.select()
            if tag is not None:
                self.crc_on()
                return tag
        raise RfidError("tag left the field")

    def halt(self):
        frame = [PICC_HLTA, 0x00]
        self._w(TxModeReg, 0x00)
        self._w(RxModeReg, 0x00)
        try:
            self.transceive(frame + crc_a(frame))
        except RfidError:
            pass

    def mf_auth(self, block, key, uid4, key_type=0x60):
        self._w(CommandReg, CMD_IDLE)
        self._w(ComIrqReg, 0x7F)
        self._w(FIFOLevelReg, 0x80)
        self._write_fifo([key_type, block] + list(bytearray(key)) + list(uid4))
        self._w(CommandReg, CMD_MFAUTHENT)
        end = self.reactor.monotonic() + self.timeout
        while 1:
            irq = self._r(ComIrqReg)
            if irq & 0x10:
                break
            if irq & 0x01 or self.reactor.monotonic() > end:
                self._w(CommandReg, CMD_IDLE)
                return False
        return bool(self._r(Status2Reg) & 0x08)

    def read16(self, addr):
        rx, nbits = self.transceive([0x30, addr])
        if rx is None or len(rx) < 16:
            raise RfidError("read of %d failed" % (addr,))
        return rx[:16]

    def login(self, block, keys, uid4):
        """Log in to BLOCK's sector with the first (name, key, type) that works;
        a refused login leaves the tag idle, so reselect before the next."""
        for i, (name, key, ktype) in enumerate(keys):
            if i:
                self.reselect()
            if self.mf_auth(block, key, uid4, ktype):
                return name
        self.reselect()
        return None

    # --- tag readers ---------------------------------------------------------
    def read_ntag(self, tag):
        rx, nbits = self.transceive([0x60])
        if rx is None or len(rx) < 8:
            raise RfidError("GET_VERSION failed")
        pages, model = NTAG_PAGES.get(rx[6], (16, "unknown Type 2"))
        mem = []
        for page in range(0, pages, 4):
            mem += self.read16(page)
        mem = bytes(bytearray(mem[:pages * 4]))
        user = mem[16:(pages - 5) * 4] if pages > 16 else mem[16:]
        res = {"kind": "ntag", "model": model, "pages": pages,
               "memory": binascii.hexlify(mem).decode().upper()}
        dec = F.decode_type2(user, self._cat())
        if dec:
            res["decoded"] = dec
        elif F.type2_blank(user):
            res["blank"] = True
        return res

    def read_classic(self, tag):
        uid4 = tag['uid4']
        bk = F.bambu_keys(uid4)
        res = {"kind": "classic"}
        # Bambu Lab: sectors 0,1,2,4 with UID-derived key A
        blocks, sector, ok = {}, None, True
        for blk in (1, 2, 4, 5, 6, 9, 16):     # 9 (tray UID), 16 optional
            if blk // 4 != sector:
                sector = blk // 4
                if self.login(blk, [("bambu", bk[sector], 0x60),
                                    ("bambu", bk[sector], 0x60)], uid4) is None:
                    if blk in (9, 16):
                        sector = None
                        continue
                    ok = False
                    break
            elif sector is None:
                continue
            blocks[blk] = self.read16(blk)
        if ok:
            dec = F.decode_bambu(blocks, self._cat())
            if dec:
                res["decoded"] = dec
                return res
        # Creality: sector 1 with the AES key from the UID, key A or B
        ck = F.creality_key(uid4)
        if self.login(4, [("creality", ck, 0x60), ("creality", ck, 0x61)], uid4):
            area = b"".join(bytes(bytearray(self.read16(b))) for b in (4, 5, 6))
            dec = F.decode_creality(area, self._cat())
            if dec:
                res["decoded"] = dec
                return res
        # Blank / unknown: factory key
        if self.login(4, [("default", F.DEFAULT_KEY, 0x60)], uid4):
            area = b"".join(bytes(bytearray(self.read16(b))) for b in (4, 5, 6))
            res["default_key"] = True
            res["blank"] = not area.strip(b"\0")
            res["sector1"] = binascii.hexlify(area).decode().upper()
        else:
            res["locked"] = True
        return res

    def read_tag(self, gcmd, tries):
        self.init_reader()
        tag, last_err = None, None
        for i in range(tries):
            try:
                tag = self.select()
            except RfidError as e:
                last_err = e
            if tag is not None:
                break
            self._pause(0.1)
        if tag is None:
            raise RfidError("no tag after %d tries%s" % (
                tries, " (last error: %s)" % last_err if last_err else ""))
        uid = "".join("%02X" % b for b in tag['uid'])
        t0 = self.reactor.monotonic()
        self.crc_on()
        if tag['sak'] == 0x00:
            res = self.read_ntag(tag)
        elif tag['sak'] in CLASSIC_SAKS:
            res = self.read_classic(tag)
        else:
            res = {"kind": "unsupported"}
        self.halt()
        res.update(uid=uid, sak="%02X" % tag['sak'], reader=self.name,
                   seconds=round(self.reactor.monotonic() - t0, 2))
        res["format"] = (res.get("decoded") or {}).get(
            "format", "ntag" if res["kind"] == "ntag" else "mifare")
        self.last = {k: v for k, v in res.items()
                     if k not in ("memory", "sector1")}
        try:
            path = os.path.join(self.log_dir, "bb_rfid_%s_%d.json"
                                % (uid, int(time.time())))
            with open(path, "w") as f:
                json.dump(res, f, indent=1)
        except OSError:
            pass
        return res

    @staticmethod
    def summary(res):
        d = res.get("decoded")
        if d:
            s = "%s %s #%s" % (d.get("brand"), d.get("material"),
                               "/#".join(d.get("colors") or ["?"]))
        elif res.get("blank"):
            s = "blank tag"
        elif res.get("locked"):
            s = "locked / unknown MIFARE tag"
        else:
            s = "no known filament data"
        return "UID=%s %s [%s]: %s" % (res['uid'], res.get('model', res['kind']),
                                       res['format'], s)

    # --- Spoolman HTTP (worker thread, reactor completion) -------------------
    def _http(self, method, path, body=None):
        if not self.spoolman:
            raise RfidError("spoolman_url not set in [bb_rfid %s]" % self.name)
        url = self.spoolman + path
        completion = self.reactor.completion()

        def worker():
            try:
                data = json.dumps(body).encode() if body is not None else None
                req = urlreq.Request(url, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
                with urlreq.urlopen(req, timeout=5) as r:
                    raw = r.read()
                    res = (r.status, json.loads(raw) if raw else None)
            except urlerr.HTTPError as e:
                res = (e.code, e.read().decode("utf-8", "replace")[:300])
            except Exception as e:
                res = (0, str(e))
            self.reactor.async_complete(completion, res)
        threading.Thread(target=worker, daemon=True).start()
        return completion.wait(self.reactor.monotonic() + 10., (0, "timeout"))

    def _q(self, **kw):
        return urlparse.urlencode(kw)

    def spoolman_scan(self, res):
        st, r = self._http("POST", "/api/v1/tag/scan", {
            "uid": res['uid'], "reader_id": "q2-box-reader-%s" % self.name,
            "name": "Q2 Box reader %s" % self.name, "format": res['format']})
        if st != 200:
            raise RfidError("Spoolman tag scan failed (%s): %s" % (st, r))
        return r.get("matched_spool_id"), r.get("matched_filament_id")

    def link_tag(self, spool_id, res):
        st, r = self._http("POST", "/api/v1/spool/%d/tag" % spool_id,
                           {"uid": res['uid'], "format": res['format']})
        if st not in (200, 201):
            raise RfidError("link tag to spool %d failed (%s): %s"
                            % (spool_id, st, r))

    def find_or_create_spool(self, d):
        """From a decoded vendor tag: vendor, filament, spool (new)."""
        st, vendors = self._http("GET", "/api/v1/vendor?" + self._q(name=d['brand']))
        if st != 200:
            raise RfidError("vendor lookup failed (%s): %s" % (st, vendors))
        vendor = next((v for v in vendors
                       if v.get('name', '').lower() == d['brand'].lower()), None)
        if vendor is None:
            st, vendor = self._http("POST", "/api/v1/vendor", {"name": d['brand']})
            if st not in (200, 201):
                raise RfidError("vendor create failed (%s): %s" % (st, vendor))
        color = (d.get('colors') or [None])[0]
        kind = (d.get('kind') or d['material'] or '').split()[0].upper()
        q = {"vendor.id": vendor['id'], "name": d['material']}
        if color:
            q["color_hex"] = color
        st, fils = self._http("GET", "/api/v1/filament?" + self._q(**q))
        if st != 200:
            raise RfidError("filament lookup failed (%s): %s" % (st, fils))
        fil = next((f for f in fils
                    if (f.get('color_hex') or '').upper() == (color or '').upper()
                    and f.get('name') == d['material']), None)
        if fil is None:
            body = {"name": d['material'], "vendor_id": vendor['id'],
                    "material": kind or None,
                    "density": DENSITY.get(kind, 1.24),
                    "diameter": d.get('diameter_mm') or 1.75}
            if color:
                body["color_hex"] = color
            if len(d.get('colors') or []) > 1:
                body.pop("color_hex", None)
                body["multi_color_hexes"] = ",".join(d['colors'])
                body["multi_color_direction"] = "coaxial"
            if d.get('weight_g'):
                body["weight"] = d['weight_g']
            if d.get('hotend_min_c') and d.get('hotend_max_c'):
                body["settings_extruder_temp"] = int(
                    (d['hotend_min_c'] + d['hotend_max_c']) / 2)
            if d.get('bed_temp_c'):
                body["settings_bed_temp"] = d['bed_temp_c']
            st, fil = self._http("POST", "/api/v1/filament", body)
            if st not in (200, 201):
                raise RfidError("filament create failed (%s): %s" % (st, fil))
        body = {"filament_id": fil['id']}
        if d.get('tray_uid'):
            body["lot_nr"] = d['tray_uid']
        st, spool = self._http("POST", "/api/v1/spool", body)
        if st not in (200, 201):
            raise RfidError("spool create failed (%s): %s" % (st, spool))
        return spool['id'], fil

    # --- G-code ----------------------------------------------------------------
    def _gate(self, gcmd):
        gate = gcmd.get_int('GATE')
        if self.gates and gate not in self.gates:
            raise gcmd.error("bb_rfid %s serves gates %s, not %d"
                             % (self.name, self.gates, gate))
        return gate

    def cmd_INFO(self, gcmd):
        try:
            self.init_reader()
        except RfidError as e:
            raise gcmd.error("bb_rfid %s: %s" % (self.name, e))
        regs = [(n, self._r(r)) for n, r in (
            ("Version", VersionReg), ("TxControl", TxControlReg),
            ("TxASK", TxASKReg), ("Mode", ModeReg), ("RFCfg", RFCfgReg))]
        gcmd.respond_info("bb_rfid %s: %s gates=%s spoolman=%s" % (
            self.name, " ".join("%s=%02x" % kv for kv in regs),
            self.gates or "-", self.spoolman or "-"))

    def cmd_SCAN(self, gcmd):
        tries = gcmd.get_int('TRIES', 20, minval=1, maxval=600)
        try:
            self.init_reader()
            tag = None
            for i in range(tries):
                try:
                    tag = self.select()
                except RfidError:
                    tag = None
                if tag is not None:
                    break
                self._pause(0.1)
        except RfidError as e:
            raise gcmd.error("bb_rfid %s: %s" % (self.name, e))
        if tag is None:
            gcmd.respond_info("bb_rfid %s: no tag after %d tries" % (self.name, tries))
            return
        self.halt()
        gcmd.respond_info("bb_rfid %s: tag UID=%s ATQA=%02X%02X SAK=%02X (%s)" % (
            self.name, "".join("%02X" % b for b in tag['uid']), tag['atqa'][0],
            tag['atqa'][1], tag['sak'], TAG_TYPES.get(tag['sak'], "unknown")))

    def cmd_READ(self, gcmd):
        tries = gcmd.get_int('TRIES', 20, minval=1, maxval=600)
        try:
            res = self.read_tag(gcmd, tries)
        except RfidError as e:
            gcmd.respond_info("bb_rfid %s: %s" % (self.name, e))
            return
        lines = ["bb_rfid %s: %s (%.2fs)" % (self.name, self.summary(res),
                                              res['seconds'])]
        d = res.get("decoded") or {}
        for k in sorted(d):
            if k not in ("brand", "material", "colors", "format"):
                lines.append("  %s: %s" % (k, d[k]))
        gcmd.respond_info("\n".join(lines))

    def resolve(self, res, create):
        """Spoolman spool id for a read tag: (spool_id, how) or (None, why)."""
        spool_id, fil_id = self.spoolman_scan(res)
        d = res.get("decoded")
        if spool_id is not None:
            return spool_id, "tag already linked"
        if d and d.get('tray_uid'):
            st, sp = self._http("GET", "/api/v1/spool?" + self._q(lot_nr=d['tray_uid']))
            if st == 200 and sp:
                self.link_tag(sp[0]['id'], res)
                return sp[0]['id'], "Bambu tray UID (lot_nr)"
        if not d:
            return None, ("tag %s is not linked to a spool and has no filament "
                          "data; link it with BB_RFID_LINK READER=%s GATE=<gate>"
                          % (res['uid'], self.name))
        if not create:
            return None, ("no Spoolman spool for tag %s; run BB_RFID_ASSIGN with "
                          "CREATE=1 to create '%s %s'" % (res['uid'], d['brand'],
                                                          d['material']))
        spool_id, fil = self.find_or_create_spool(d)
        self.link_tag(spool_id, res)
        return spool_id, "new spool created (filament %d)" % fil['id']

    def map_gate(self, gate, spool_id):
        self.gcode.run_script_from_command(
            "MMU_GATE_MAP GATE=%d SPOOLID=%d QUIET=1" % (gate, spool_id))
        self.stale.pop(gate, None)

    def _gate_spool(self, gate):
        mmu = self.printer.lookup_object('mmu', None)
        if mmu is None:
            return None
        ids = mmu.get_status(self.reactor.monotonic()).get('gate_spool_id') or []
        return ids[gate] if gate < len(ids) else None

    def cmd_ASSIGN(self, gcmd):
        gate = self._gate(gcmd)
        create = gcmd.get_int('CREATE', 0, minval=0, maxval=1)
        tries = gcmd.get_int('TRIES', 20, minval=1, maxval=600)
        try:
            res = self.read_tag(gcmd, tries)
            gcmd.respond_info("bb_rfid %s: %s" % (self.name, self.summary(res)))
            spool_id, how = self.resolve(res, create)
        except RfidError as e:
            raise gcmd.error("bb_rfid %s: %s" % (self.name, e))
        if spool_id is None:
            gcmd.respond_info("bb_rfid %s: %s" % (self.name, how))
            return
        self.map_gate(gate, spool_id)
        gcmd.respond_info("bb_rfid %s: gate %d <- spool %d (%s)"
                          % (self.name, gate, spool_id, how))

    def _neighbor_spools(self, gate):
        """Spools that the other gate(s) of this reader really hold. Their tags
        are in the reader's field too and must not be taken for this gate's.
        A neighbour is skipped when its gate is empty or when its filament was
        removed since that spool was mapped (e.g. spools swapped between the
        two gates of a reader)."""
        mmu = self.printer.lookup_object('mmu', None)
        if mmu is None:
            return set()
        st = mmu.get_status(self.reactor.monotonic())
        ids = st.get('gate_spool_id') or []
        gs = st.get('gate_status') or []
        out = set()
        for g in self.gates:
            if g == gate or g >= len(ids) or not ids[g] or ids[g] <= 0:
                continue
            if g < len(gs) and gs[g] not in (1, 2):
                continue
            if g in self.stale and self.stale[g] == ids[g]:
                continue
            out.add(ids[g])
        return out

    def _poll_new(self, gcmd, neighbors, ignored):
        """One reader poll: a read tag that is not the neighbour gate's spool
        (returns (res, spool_id, how)), or None."""
        try:
            tag = self.select()
        except RfidError:
            return None
        if tag is None:
            return None
        uid = "".join("%02X" % b for b in tag['uid'])
        self.halt()
        if uid in ignored:
            return None
        res = self.read_tag(gcmd, 3)
        spool_id, how = self.resolve(res, self.auto_create)
        if spool_id is not None and spool_id in neighbors:
            ignored.add(res['uid'])          # the other gate's spool
            return None
        return res, spool_id, how

    def _scan_feed(self, gcmd, gate, neighbors, ignored):
        mmu = self.printer.lookup_object('mmu', None)
        st = mmu.get_status(self.reactor.monotonic()) if mmu else {}
        if st.get('filament') not in (None, 'Unloaded') or st.get('action') not in (None, 'Idle'):
            raise RfidError("MMU busy or filament loaded (%s/%s); not feeding"
                            % (st.get('filament'), st.get('action')))
        run = self.gcode.run_script_from_command
        run("MMU_SELECT GATE=%d" % gate)
        # MMU_TEST_MOVE always waits for its move (Happy Hare restores the gear
        # sync state at the end), so the feed is queued through Happy Hare's
        # own move function without waiting and the reader is polled while
        # the gear runs. Without that function: MMU_TEST_MOVE in short steps.
        direct = getattr(mmu, 'trace_filament_move', None) if mmu else None
        speed = self.turn_speed
        chunk = self.turn_step if direct else 15.
        moved, found, report = 0., None, 150.
        queued_until = self.reactor.monotonic()
        try:
            found = self._poll_new(gcmd, neighbors, ignored)
            while found is None and (moved < self.turn_length
                                     or self.reactor.monotonic() < queued_until):
                now = self.reactor.monotonic()
                if self._sensor(gate, now) is False:
                    gcmd.respond_info("bb_rfid %s: gate %d filament removed, scan "
                                      "stopped" % (self.name, gate))
                    break
                if moved < self.turn_length and now >= queued_until - 0.3:
                    step = min(chunk, self.turn_length - moved)
                    if direct:
                        sel = getattr(mmu, 'selector', None)
                        if sel is not None:
                            sel.filament_drive()
                        direct("bb_rfid scan", step, speed=speed, motor="gear",
                               wait=False)
                    else:
                        run("MMU_TEST_MOVE MOVE=%.1f SPEED=%.1f" % (step, speed))
                    moved += step
                    after = self.reactor.monotonic()
                    if after - now > 0.7 * step / speed:
                        # the move blocked: keep steps short so no tag is skipped
                        chunk = 15.
                    queued_until = max(queued_until, after) + step / speed
                found = self._poll_new(gcmd, neighbors, ignored)
                if found is None and moved >= report:
                    gcmd.respond_info("bb_rfid %s: gate %d - %dmm fed, no tag yet"
                                      % (self.name, gate, moved))
                    report += 150.
        finally:
            if moved:
                # queued after the feed; returns when both are done and puts
                # Happy Hare's gear sync state back
                run("MMU_TEST_MOVE MOVE=-%.1f SPEED=%.1f" % (moved, speed))
        if found is None and moved:
            # the retract turns the spool back once more: read while it settles
            found = self._poll_new(gcmd, neighbors, ignored)
        return found, moved

    def _scan_hand(self, gcmd, secs, neighbors, ignored):
        end = self.reactor.monotonic() + secs
        while self.reactor.monotonic() < end:
            found = self._poll_new(gcmd, neighbors, ignored)
            if found:
                return found
            self._pause(0.15)
        return None

    def cmd_AUTO(self, gcmd):
        gate = self._gate(gcmd)
        mode = gcmd.get('TURN', self.turn).lower()
        if mode not in ('none', 'feed', 'hand'):
            raise gcmd.error("bb_rfid: TURN must be none, feed or hand")
        secs = gcmd.get_float('SECONDS', self.auto_seconds, minval=5., maxval=300.)
        try:
            self._auto(gcmd, gate, mode, secs)
        finally:
            self.pending.discard(gate)
            self.cooldown[gate] = self.reactor.monotonic() + 15.

    def _auto(self, gcmd, gate, mode, secs):
        if self._printing(self.reactor.monotonic()):
            gcmd.respond_info("bb_rfid: printing, automatic tag read skipped")
            return
        had_early = gate in self.early
        early = self.early.pop(gate, None)
        if early is not None:
            # the tag passed the reader while Happy Hare preloaded the gate
            self._apply(gcmd, gate, early, "during preload")
            return
        if mode == 'none' and had_early:
            gcmd.respond_info("bb_rfid %s: no tag read for gate %d during the preload; "
                              "gate mapping unchanged (to turn the spool and read again: "
                              "BB_RFID_AUTO READER=%s GATE=%d TURN=feed)"
                              % (self.name, gate, self.name, gate))
            return
        if mode == 'feed':
            # Only after Happy Hare preloaded the gate successfully: the feed
            # pulls the parked filament (and so turns the spool)
            mmu = self.printer.lookup_object('mmu', None)
            st = mmu.get_status(self.reactor.monotonic()) if mmu else {}
            gs = (st.get('gate_status') or [])
            if gate >= len(gs) or gs[gate] not in (1, 2):
                gcmd.respond_info("bb_rfid %s: gate %d preload not completed "
                                  "(gate status %s); RFID read skipped. Fix the load "
                                  "(MMU_PRELOAD GATE=%d) and run BB_RFID_AUTO READER=%s "
                                  "GATE=%d" % (self.name, gate,
                                               gs[gate] if gate < len(gs) else '?',
                                               gate, self.name, gate))
                return
        self.busy = True
        try:
            neighbors, ignored = self._neighbor_spools(gate), set()
            self.init_reader()
            if mode == 'feed':
                gcmd.respond_info("bb_rfid %s: gate %d - %sfeeding up to %dmm to turn the "
                                  "spool past the reader"
                                  % (self.name, gate, "no tag during preload; "
                                     if had_early else "", self.turn_length))
                found, moved = self._scan_feed(gcmd, gate, neighbors, ignored)
                what = "after %dmm of feed" % moved
            elif mode == 'hand':
                gcmd.respond_info("bb_rfid %s: gate %d - turn the spool slowly by hand "
                                  "for up to %ds" % (self.name, gate, secs))
                found = self._scan_hand(gcmd, secs, neighbors, ignored)
                what = "in %ds" % secs
            else:
                # TURN=none run by hand (no preload read): read what is in front
                # of the reader now, without moving anything
                found = self._scan_hand(gcmd, 3., neighbors, ignored)
                what = "without turning the spool"
            if found is None:
                gcmd.respond_info("bb_rfid %s: no new tag for gate %d %s; gate mapping "
                                  "unchanged" % (self.name, gate, what))
                return
            self._apply(gcmd, gate, found, what)
        except RfidError as e:
            gcmd.respond_info("bb_rfid %s: automatic read failed: %s" % (self.name, e))
        finally:
            self.busy = False

    def _apply(self, gcmd, gate, found, when):
        res, spool_id, how = found
        gcmd.respond_info("bb_rfid %s: %s" % (self.name, self.summary(res)))
        if spool_id is None:
            gcmd.respond_info("bb_rfid %s: gate %d unchanged - %s" % (self.name, gate, how))
            return
        self.map_gate(gate, spool_id)
        gcmd.respond_info("bb_rfid %s: gate %d <- spool %d (%s, %s)"
                          % (self.name, gate, spool_id, how, when))

    def cmd_LINK(self, gcmd):
        gate = self._gate(gcmd)
        tries = gcmd.get_int('TRIES', 20, minval=1, maxval=600)
        mmu = self.printer.lookup_object('mmu', None)
        if mmu is None:
            raise gcmd.error("bb_rfid: Happy Hare (mmu) not loaded")
        st = mmu.get_status(self.reactor.monotonic())
        spool_id = (st.get('gate_spool_id') or [-1] * 99)[gate]
        if spool_id is None or spool_id <= 0:
            raise gcmd.error("bb_rfid: gate %d has no Spoolman spool mapped" % gate)
        try:
            res = self.read_tag(gcmd, tries)
            self.link_tag(spool_id, res)
            self.spoolman_scan(res)
        except RfidError as e:
            raise gcmd.error("bb_rfid %s: %s" % (self.name, e))
        gcmd.respond_info("bb_rfid %s: tag %s linked to spool %d (gate %d)"
                          % (self.name, res['uid'], spool_id, gate))


def load_config_prefix(config):
    return BBRfid(config)
