# bb_rfid_formats: decoders for filament spool tags read by bb_rfid.
#
# Ported from Valve Oil (github.com/thelegendtubaguy/Valve-Oil,
# installer/klipper/extras/box_rfid.py, GPLv3): AES-128, NDEF parsing, blank
# detection, and the Bambu Lab, Creality, Anycubic, Elegoo, TigerTag and
# OpenTag3D layouts. Bambu block layout: Bambu-Research-Group/RFID-Tag-Guide.
# OpenSpool: github.com/spuder/OpenSpool (NDEF application/json).
#
# Every decoder returns a dict:
#   brand, material, colors [RRGGBB...], kind (base type or None), format,
#   plus optional: name, temps, weight_g, tray_uid ...
#
# This file may be distributed under the terms of the GNU GPLv3 license.

import hashlib, hmac, json, struct

DEFAULT_KEY = b"\xff" * 6
BAMBU_SALT = bytes.fromhex("9a759cf2c4f7caff222cb9769b41bc96")
CREALITY_KEYGEN = b"q3bu^t1nqfZ(pf$1"
CREALITY_DATA_KEY = b"H@CFkRnz@KAtBJp2"
ANYCUBIC_HEADER = b"\x7b\x00\x65\x00"
ELEGOO_HEADER = b"\x36\xee\xee\xee"
TIGERTAG_IDS = (0x5BF59264, 0xBC0FCB97)
TIGERTAG_FILAMENT = 0x8E
OPENTAG3D_MIME = b"application/opentag3d"


def aes_tables():
    sbox, rsbox, value, inverse = [0] * 256, [0] * 256, 1, 1
    while True:
        value ^= ((value << 1) ^ (0x1B if value & 0x80 else 0)) & 0xFF
        inverse ^= inverse << 1
        inverse ^= inverse << 2
        inverse ^= inverse << 4
        inverse &= 0xFF
        if inverse & 0x80:
            inverse ^= 0x09
        rot = lambda x, n: ((x << n) | (x >> (8 - n))) & 0xFF
        sbox[value] = inverse ^ rot(inverse, 1) ^ rot(inverse, 2) ^ rot(inverse, 3) ^ rot(inverse, 4) ^ 0x63
        if value == 1:
            break
    sbox[0] = 0x63
    for i, x in enumerate(sbox):
        rsbox[x] = i
    return sbox, rsbox


AES_SBOX, AES_RSBOX = aes_tables()


def gmul(a, b):
    out = 0
    while b:
        if b & 1:
            out ^= a
        a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
        b >>= 1
    return out


def aes128_ecb(key, data, decrypt=False):
    """AES-128 in ECB mode (FIPS-197), for Creality tags; the printer's Python
    has no AES library."""
    words = [list(key[i:i + 4]) for i in range(0, 16, 4)]
    rcon = 1
    for i in range(4, 44):
        word = list(words[i - 1])
        if i % 4 == 0:
            word = [AES_SBOX[b] for b in word[1:] + word[:1]]
            word[0] ^= rcon
            rcon = gmul(rcon, 2)
        words.append([a ^ b for a, b in zip(words[i - 4], word)])
    round_keys = [sum(words[4 * r:4 * r + 4], []) for r in range(11)]
    out = bytearray()
    for start in range(0, len(data), 16):
        state = list(data[start:start + 16])
        add = lambda r: [a ^ b for a, b in zip(state, round_keys[r])]
        if not decrypt:
            state = add(0)
            for r in range(1, 11):
                state = [AES_SBOX[b] for b in state]
                state = [state[i % 4 + 4 * ((i // 4 + i % 4) % 4)] for i in range(16)]
                if r < 10:
                    state = sum(([gmul(c[0], 2) ^ gmul(c[1], 3) ^ c[2] ^ c[3],
                                  c[0] ^ gmul(c[1], 2) ^ gmul(c[2], 3) ^ c[3],
                                  c[0] ^ c[1] ^ gmul(c[2], 2) ^ gmul(c[3], 3),
                                  gmul(c[0], 3) ^ c[1] ^ c[2] ^ gmul(c[3], 2)]
                                 for c in (state[j:j + 4] for j in range(0, 16, 4))), [])
                state = add(r)
        else:
            state = add(10)
            for r in range(9, -1, -1):
                state = [state[i % 4 + 4 * ((i // 4 - i % 4) % 4)] for i in range(16)]
                state = [AES_RSBOX[b] for b in state]
                state = add(r)
                if r:
                    state = sum(([gmul(c[0], 14) ^ gmul(c[1], 11) ^ gmul(c[2], 13) ^ gmul(c[3], 9),
                                  gmul(c[0], 9) ^ gmul(c[1], 14) ^ gmul(c[2], 11) ^ gmul(c[3], 13),
                                  gmul(c[0], 13) ^ gmul(c[1], 9) ^ gmul(c[2], 14) ^ gmul(c[3], 11),
                                  gmul(c[0], 11) ^ gmul(c[1], 13) ^ gmul(c[2], 9) ^ gmul(c[3], 14)]
                                 for c in (state[j:j + 4] for j in range(0, 16, 4))), [])
        out += bytes(state)
    return bytes(out)



def ndef_records(memory):
    """(TNF, type, payload) of each record in the first NDEF message of
    MEMORY (pages 4..)."""
    i = 0
    while i + 1 < len(memory):
        kind = memory[i]
        if kind == 0x00:
            i += 1
            continue
        if kind == 0xFE:
            return []
        length, i = memory[i + 1], i + 2
        if length == 0xFF:
            length, i = int.from_bytes(memory[i:i + 2], "big"), i + 2
        if kind != 0x03:
            i += length
            continue
        message, records, j = memory[i:i + length], [], 0
        while j + 3 <= len(message):
            header, type_length = message[j], message[j + 1]
            if header & 0x10:
                payload_length, j = message[j + 2], j + 3
            else:
                payload_length, j = int.from_bytes(message[j + 2:j + 6], "big"), j + 6
            id_length = 0
            if header & 0x08:
                id_length, j = message[j], j + 1
            record_type = message[j:j + type_length]
            j += type_length + id_length
            records.append((header & 0x07, bytes(record_type), bytes(message[j:j + payload_length])))
            j += payload_length
            if header & 0x40:
                break
        return records
    return []



def type2_blank(memory):
    """True when MEMORY (pages 4..) is zeros or holds only empty NDEF TLVs
    (lock and memory control, an empty message, the terminator), as new tags do."""
    i = 0
    while i < len(memory):
        kind = memory[i]
        if kind == 0x00:
            i += 1
            continue
        if kind == 0xFE:
            return not memory[i + 1:].strip(b"\0")
        if kind not in (0x01, 0x02, 0x03) or i + 1 >= len(memory) or memory[i + 1] == 0xFF:
            return False
        if kind == 0x03 and memory[i + 1]:
            return False  # an NDEF message with content
        i += 2 + memory[i + 1]
    return True




def _hex3(b):
    return "%02X%02X%02X" % tuple(bytearray(b[:3]))


def ascii_field(data):
    return bytes(data).split(b"\0", 1)[0].decode("ascii", "replace").strip()


# --- Bambu Lab (MIFARE Classic, keys from the UID) ---------------------------
def bambu_keys(uid4):
    prk = hmac.new(BAMBU_SALT, bytes(bytearray(uid4)), hashlib.sha256).digest()
    out, blk = b"", b""
    for counter in (1, 2, 3):
        blk = hmac.new(prk, blk + b"RFID-A\0" + bytes([counter]),
                       hashlib.sha256).digest()
        out += blk
    return [out[6 * s:6 * s + 6] for s in range(16)]


def decode_bambu(blocks, catalog):
    """blocks: {n: 16 bytes} for 1,2,4,5,6,9,16 (9 and 16 optional)."""
    b1, b2, b4, b5, b6 = (bytes(blocks[n]) for n in (1, 2, 4, 5, 6))
    filament_type = ascii_field(b2)
    if not filament_type:
        return None
    material_id = ascii_field(b1[8:16])
    name = catalog.get("bambu_ids", {}).get(material_id)
    detailed = ascii_field(b4)
    material = name[len("Bambu "):] if name else (detailed or filament_type)
    colors = [_hex3(b5[0:3])]
    b16 = bytes(blocks.get(16, b"\0" * 16))
    if b16[0:2] == b"\x02\x00" and struct.unpack("<H", b16[2:4])[0] >= 2:
        a, b, g, r = bytearray(b16[4:8])
        colors.append("%02X%02X%02X" % (r, g, b))
    res = {"brand": "Bambu Lab", "material": material, "colors": colors,
           "kind": filament_type, "format": "bambu",
           "material_id": material_id, "variant_id": ascii_field(b1[0:8]),
           "weight_g": struct.unpack("<H", b5[4:6])[0],
           "diameter_mm": round(struct.unpack("<f", b5[8:12])[0], 2),
           "drying_temp_c": struct.unpack("<H", b6[0:2])[0],
           "drying_time_h": struct.unpack("<H", b6[2:4])[0],
           "bed_temp_c": struct.unpack("<H", b6[6:8])[0],
           "hotend_max_c": struct.unpack("<H", b6[8:10])[0],
           "hotend_min_c": struct.unpack("<H", b6[10:12])[0]}
    if 9 in blocks:
        res["tray_uid"] = bytes(blocks[9]).hex().upper()
    return res


# --- Creality (MIFARE Classic, AES keys from the UID) ------------------------
def creality_key(uid4):
    return aes128_ecb(CREALITY_KEYGEN, (bytes(bytearray(uid4)) * 4)[:16])[:6]


def decode_creality(area, catalog):
    try:
        text = aes128_ecb(CREALITY_DATA_KEY, bytes(area[:48]),
                          decrypt=True).decode("ascii")
    except UnicodeDecodeError:
        return None
    code, color = text[12:17], text[18:24]
    if not code.isdigit() or not all(c in "0123456789abcdefABCDEF" for c in color):
        return None
    known = catalog.get("creality_materials", {}).get(code)
    brand, material, kind = ("Creality", code, None) if known is None else known
    return {"brand": brand, "material": material, "colors": [color.upper()],
            "kind": kind, "format": "creality"}


# --- NFC Type 2 (NTAG) formats: memory = pages 4.. --------------------------
def decode_anycubic(memory, catalog):
    if memory[0:4] != ANYCUBIC_HEADER:
        return None
    a, b, g, r = bytearray(memory[64:68])
    return {"brand": "Anycubic", "material": ascii_field(memory[44:64]),
            "colors": ["%02X%02X%02X" % (r, g, b)], "kind": None,
            "format": "anycubic"}


def decode_elegoo(memory, catalog):
    o = (16 - 4) * 4
    if memory[o:o + 4] != ELEGOO_HEADER:
        return None
    material = catalog.get("elegoo_materials", {}).get(memory[o + 8:o + 12].hex())
    subtype = catalog.get("elegoo_subtypes", {}).get(memory[o + 12:o + 14].hex())
    if material is None:
        return None
    return {"brand": "Elegoo", "material": subtype or material,
            "colors": [_hex3(memory[o + 16:o + 19])], "kind": material,
            "format": "elegoo"}


def decode_tigertag(memory, catalog):
    if len(memory) < 44 or int.from_bytes(memory[0:4], "big") not in TIGERTAG_IDS:
        return None
    if memory[12] != TIGERTAG_FILAMENT:
        return None
    mat = catalog.get("tigertag_materials", {}).get(
        str(int.from_bytes(memory[8:10], "big")))
    brand = catalog.get("tigertag_brands", {}).get(
        str(int.from_bytes(memory[14:16], "big")))
    if mat is None or brand is None:
        return None
    label, kind = mat
    aspect = catalog.get("tigertag_aspects", {}).get(str(memory[10]))
    colors = [_hex3(memory[16:19])]
    colors += [_hex3(memory[o:o + 3]) for o in (36, 40) if memory[o:o + 3].strip(b"\0")]
    return {"brand": brand, "material": "%s %s" % (label, aspect) if aspect else label,
            "colors": colors, "kind": kind, "format": "tigertag"}


def decode_opentag3d(memory, catalog):
    payload = next((p for tnf, t, p in ndef_records(memory)
                    if tnf == 2 and t == OPENTAG3D_MIME), None)
    if payload is None or len(payload) < 0x40:
        return None
    payload = payload.ljust(0x4C, b"\0")
    text = lambda s, n: payload[s:s + n].split(b"\0", 1)[0].decode("utf-8", "replace").strip()
    material, modifier, brand = text(0x02, 5), text(0x07, 5), text(0x0C, 16)
    if not material or not brand:
        return None
    colors = [_hex3(payload[0x3C:0x3F])]
    colors += [_hex3(payload[o:o + 3]) for o in (0x40, 0x44, 0x48) if payload[o + 3]]
    return {"brand": brand, "material": "%s %s" % (material, modifier) if modifier else material,
            "colors": colors, "kind": material, "format": "opentag3d"}


def decode_openspool(memory, catalog):
    for tnf, t, p in ndef_records(memory):
        if tnf == 2 and t == b"application/json":
            try:
                d = json.loads(p.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                continue
            if str(d.get("protocol", "")).lower() != "openspool":
                continue
            color = str(d.get("color_hex", "")).lstrip("#").upper()[:6]
            res = {"brand": d.get("brand") or "Generic",
                   "material": d.get("type") or "", "kind": d.get("type"),
                   "colors": [color] if len(color) == 6 else [],
                   "format": "openspool"}
            for k in ("min_temp", "max_temp"):
                try:
                    res["hotend_%s_c" % k[:3]] = int(d[k])
                except (KeyError, ValueError, TypeError):
                    pass
            return res if res["material"] else None
    return None


TYPE2_DECODERS = (decode_anycubic, decode_elegoo, decode_tigertag,
                  decode_opentag3d, decode_openspool)


def decode_type2(memory, catalog):
    for dec in TYPE2_DECODERS:
        try:
            res = dec(memory, catalog)
        except (IndexError, ValueError, TypeError, struct.error):
            res = None
        if res:
            return res
    return None
