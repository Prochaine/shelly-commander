#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shelly Commander - přehled a ovládání Shelly zařízení v Norton Commander stylu.

Podporuje Shelly Gen1 (HTTP /status) i Gen2/Gen3/Gen4 (RPC).
Závislosti: pouze standardní knihovna (+ windows-curses na Windows).
"""
import curses
import ipaddress
import json
import os
import socket
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CFG_FILE = os.path.join(APP_DIR, "devices.json")
REFRESH_SEC = 5
CLI_LANG = None
ENTER_KEYS = (chr(10), chr(13))
ESC_KEY = chr(27)
BACKSPACE_KEYS = (chr(8), chr(127), curses.KEY_BACKSPACE)
CTRL_A, CTRL_E, CTRL_U = chr(1), chr(5), chr(21)

GEN2_COMP = {"switch": "Switch", "light": "Light", "rgb": "RGB", "rgbw": "RGBW",
             "cct": "CCT", "rgbcct": "RGBCCT", "cover": "Cover", "input": "Input",
             "em": "EM", "em1": "EM1", "pm1": "PM1"}
CONTROLLABLE = ("switch", "light", "rgb", "rgbw", "cct", "rgbcct", "cover")
DIMMABLE = ("light", "rgb", "rgbw", "cct", "rgbcct")

# ----------------------------------------------------------------------------
# Jazyky / Languages
# ----------------------------------------------------------------------------
TYPE_KEYS = ["switch", "light", "rgb", "rgbw", "cct", "rgbcct", "cover", "input", "em", "emph",
             "em1", "pm1", "temperature", "humidity", "devicepower"]

HELP_CS = """\
 SHELLY COMMANDER – nápověda

 Pohyb
   ↑ ↓ PgUp PgDn Home End   pohyb v seznamu
   Tab / Enter              přepnout mezi zařízeními a kanály
   Esc                      zpět ze kanálů na zařízení

 Ovládání
   F5 / Mezerník            přepnout vybraný kanál (v seznamu zařízení: všechny)
   Enter (v kanálech)       přepnout kanál
   + / -                    jas světla ±10 %
   O / F                    zapnout / vypnout (kanál nebo celé zařízení)

 Funkce
   F1   tato nápověda               F6   obnovit stav
   F2   hledat zařízení v síti      F7   přidat zařízení podle IP
   F3   zobrazit JSON stavu         F8   odebrat ze seznamu
   F4   přejmenovat zařízení/kanál  F9   zkontrolovat / spustit aktualizaci FW
   F10  konec (také Q)
   U    aktualizovat všechna zařízení s dostupným FW
   L    přepnout jazyk (čeština / angličtina)
   :    příkaz pro zařízení – RPC metoda (např. Switch.Toggle {"id":0})
        nebo cesta (např. /status)

 Stav se obnovuje automaticky každých {SEC} s.
 Seznam zařízení je uložen v devices.json vedle programu.
"""

HELP_EN = """\
 SHELLY COMMANDER – help

 Navigation
   Up Down PgUp PgDn Home End   move in the list
   Tab / Enter                  switch between devices and channels
   Esc                          back from channels to devices

 Control
   F5 / Space                   toggle selected channel (in device list: all channels)
   Enter (in channels)          toggle channel
   + / -                        light brightness ±10 %
   O / F                        turn on / off (channel or whole device)

 Functions
   F1   this help                   F6   refresh state
   F2   scan the network            F7   add device by IP
   F3   show state JSON             F8   remove from list
   F4   rename device/channel       F9   check for / start FW update
   F10  quit (also Q)
   U    update all devices with available FW
   L    switch language (Czech / English)
   :    command for the device – RPC method (e.g. Switch.Toggle {"id":0})
        or a path (e.g. /status)

 State refreshes automatically every {SEC} s.
 The device list is stored in devices.json next to the program.
"""

STRINGS = {
    "cs": {
        "name": "Čeština",
        "type.switch": "Relé", "type.light": "Světlo", "type.rgb": "RGB", "type.rgbw": "RGBW",
        "type.cct": "CCT", "type.rgbcct": "RGBCCT", "type.cover": "Roleta", "type.input": "Vstup",
        "type.em": "Měřič 3f", "type.emph": "Fáze", "type.em1": "Měřič", "type.pm1": "Měřič",
        "type.temperature": "Teplota", "type.humidity": "Vlhkost", "type.devicepower": "Baterie",
        "err.auth": "vyžaduje heslo (401)", "err.invalid": "neplatná odpověď",
        "err.notshelly": "není Shelly / nedostupné",
        "err.norename": "tento kanál nelze přejmenovat",
        "st.open": "otevřeno", "st.closed": "zavřeno", "st.opening": "otevírá",
        "st.closing": "zavírá", "st.stopped": "stop", "st.active": "aktivní",
        "st.inactive": "neaktivní", "st.on": "zap", "st.off": "vyp",
        "online": "online", "offline": "offline",
        "top": " Shelly Commander │ zařízení: {on}/{total} online │ příkon: {w} W │ aktualizace FW: {n}",
        "panel.devices": "Zařízení", "panel.detail": "Detail",
        "col.dname": "Název", "col.dstate": "Stav", "col.addr": "Adresa",
        "col.type": "Typ", "col.name": "Název", "col.state": "Stav", "col.ret": "Dod.kWh",
        "list.on": "{a}/{b} zap",
        "nodev": "Žádná zařízení – stiskněte F2 (hledat) nebo F7 (přidat).",
        "hint": "> ':' = příkaz pro vybrané zařízení (RPC metoda nebo /cesta)",
        "small": "Zvětšete okno (min. 70x16)",
        "fkeys": "Pomoc|Hledat|JSON|Jméno|Přepni|Obnov|Přidat|Odebr|FW|Konec",
        "d.model": "Model", "d.id": "ID", "d.mac": "MAC", "d.addr": "Adresa", "d.fw": "FW",
        "d.status": "Stav", "d.wifi": "WiFi", "d.grid": "Síť",
        "d.profile": "  profil: {p}", "d.up": "běží {t}", "d.offline": "OFFLINE – {e}",
        "dlg.ok": "Enter = potvrdit, Esc = zrušit", "dlg.confirm": "Potvrzení",
        "dlg.yesno": "[A] Ano   [N] Ne",
        "view.foot": " ↑↓ PgUp PgDn Home End = listování, Esc/Q/Enter = zavřít ",
        "cfg.savefail": "Nelze uložit: {e}",
        "scan.title": "Hledání zařízení", "scan.label": "Podsíť k prohledání (CIDR):",
        "scan.bad": "Neplatná podsíť: {net}", "scan.big": "Příliš velká podsíť (max. 1024 adres)",
        "scan.prog": "Hledám… {done}/{total}, nalezeno nových: {found}",
        "scan.done": "Hledání dokončeno – nových zařízení: {n}",
        "add.title": "Přidat zařízení", "add.label": "IP adresa zařízení:",
        "add.bad": "Neplatná IP adresa", "add.exists": "Zařízení už v seznamu je",
        "del.ask": "Odebrat {name} ({ip}) ze seznamu?",
        "ren.title": "Přejmenovat", "ren.dev": "Nový název zařízení:", "ren.ch": "Nový název kanálu:",
        "ren.done": "Přejmenováno",
        "ren.ascii": "Shelly nepodporuje diakritiku – v zařízení je uloženo „{ascii}“, zde se zobrazuje „{text}“",
        "cmd.title": "Příkaz – {name}", "cmd.label": "RPC metoda [JSON params] nebo /cesta:",
        "cmd.resp": "Odpověď – {cmd}", "err": "Chyba: {e}",
        "toggle.no": "Tento kanál nelze přepnout", "noctrl": "Zařízení nemá ovladatelné kanály",
        "fw.checking": "Kontroluji aktualizaci {name}…",
        "fw.uptodate": "{name}: firmware {fw} je aktuální",
        "fw.avail": "{name}: dostupná verze {ver} (nyní {fw})",
        "fw.ask": "Aktualizovat {name} z {fw} na {ver}?",
        "fw.none": "Žádné dostupné aktualizace", "fw.allask": "Aktualizovat {n} zařízení?",
        "fw.started": "Aktualizace spuštěna (zařízení: {n}) – zařízení se restartují",
        "first": "Zatím žádná zařízení – spouštím hledání…", "refreshing": "Obnovuji…",
        "help.title": "Nápověda", "json.title": "JSON – {name}", "lang.set": "Jazyk: Čeština",
        "help": HELP_CS,
    },
    "en": {
        "name": "English",
        "type.switch": "Relay", "type.light": "Light", "type.rgb": "RGB", "type.rgbw": "RGBW",
        "type.cct": "CCT", "type.rgbcct": "RGBCCT", "type.cover": "Cover", "type.input": "Input",
        "type.em": "3-ph meter", "type.emph": "Phase", "type.em1": "Meter", "type.pm1": "Meter",
        "type.temperature": "Temp.", "type.humidity": "Humidity", "type.devicepower": "Battery",
        "err.auth": "password required (401)", "err.invalid": "invalid response",
        "err.notshelly": "not a Shelly / unreachable",
        "err.norename": "this channel cannot be renamed",
        "st.open": "open", "st.closed": "closed", "st.opening": "opening",
        "st.closing": "closing", "st.stopped": "stopped", "st.active": "active",
        "st.inactive": "inactive", "st.on": "on", "st.off": "off",
        "online": "online", "offline": "offline",
        "top": " Shelly Commander │ devices: {on}/{total} online │ power: {w} W │ FW updates: {n}",
        "panel.devices": "Devices", "panel.detail": "Detail",
        "col.dname": "Name", "col.dstate": "State", "col.addr": "Address",
        "col.type": "Type", "col.name": "Name", "col.state": "State", "col.ret": "Ret.kWh",
        "list.on": "{a}/{b} on",
        "nodev": "No devices – press F2 (scan) or F7 (add).",
        "hint": "> ':' = command for the selected device (RPC method or /path)",
        "small": "Enlarge the window (min. 70x16)",
        "fkeys": "Help|Scan|JSON|Name|Toggle|Refresh|Add|Remove|FW|Quit",
        "d.model": "Model", "d.id": "ID", "d.mac": "MAC", "d.addr": "Address", "d.fw": "FW",
        "d.status": "Status", "d.wifi": "WiFi", "d.grid": "Grid",
        "d.profile": "  profile: {p}", "d.up": "up {t}", "d.offline": "OFFLINE – {e}",
        "dlg.ok": "Enter = OK, Esc = cancel", "dlg.confirm": "Confirm",
        "dlg.yesno": "[Y] Yes   [N] No",
        "view.foot": " Up/Down PgUp PgDn Home End = scroll, Esc/Q/Enter = close ",
        "cfg.savefail": "Cannot save: {e}",
        "scan.title": "Scan for devices", "scan.label": "Subnet to scan (CIDR):",
        "scan.bad": "Invalid subnet: {net}", "scan.big": "Subnet too large (max. 1024 addresses)",
        "scan.prog": "Scanning… {done}/{total}, new devices found: {found}",
        "scan.done": "Scan finished – new devices: {n}",
        "add.title": "Add device", "add.label": "Device IP address:",
        "add.bad": "Invalid IP address", "add.exists": "Device is already in the list",
        "del.ask": "Remove {name} ({ip}) from the list?",
        "ren.title": "Rename", "ren.dev": "New device name:", "ren.ch": "New channel name:",
        "ren.done": "Renamed",
        "ren.ascii": "Shelly does not support accents – stored in the device as \"{ascii}\", shown here as \"{text}\"",
        "cmd.title": "Command – {name}", "cmd.label": "RPC method [JSON params] or /path:",
        "cmd.resp": "Response – {cmd}", "err": "Error: {e}",
        "toggle.no": "This channel cannot be toggled", "noctrl": "Device has no controllable channels",
        "fw.checking": "Checking {name} for updates…",
        "fw.uptodate": "{name}: firmware {fw} is up to date",
        "fw.avail": "{name}: version {ver} available (now {fw})",
        "fw.ask": "Update {name} from {fw} to {ver}?",
        "fw.none": "No updates available", "fw.allask": "Update {n} devices?",
        "fw.started": "Update started (devices: {n}) – they will restart",
        "first": "No devices yet – starting scan…", "refreshing": "Refreshing…",
        "help.title": "Help", "json.title": "JSON – {name}", "lang.set": "Language: English",
        "help": HELP_EN,
    },
}


def detect_lang():
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "cs" if (lid & 0x3FF) == 0x05 else "en"
    except Exception:  # noqa
        return "cs" if os.environ.get("LANG", "").startswith("cs") else "en"


LANG = detect_lang()


def tr(key, **kw):
    s = STRINGS.get(LANG, STRINGS["en"]).get(key) or STRINGS["en"].get(key) or key
    return s.format(**kw) if kw else s


def col_label(n):
    return {"Typ": tr("col.type"), "Název": tr("col.name"), "Stav": tr("col.state"),
            "Dod.kWh": tr("col.ret")}.get(n, n)



# ----------------------------------------------------------------------------
# Komunikace se zařízeními
# ----------------------------------------------------------------------------
class ShellyError(Exception):
    pass


def http(ip, path, params=None, body=None, timeout=3.0):
    url = "http://%s%s" % (ip, path)
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            raise ShellyError(tr("err.auth"))
        raise ShellyError("HTTP %d" % e.code)
    except (urllib.error.URLError, OSError) as e:
        raise ShellyError(str(getattr(e, "reason", e)))
    except ValueError:
        raise ShellyError(tr("err.invalid"))


def rpc(ip, method, params=None, timeout=4.0):
    body = {"id": 1, "method": method}
    if params:
        body["params"] = params
    r = http(ip, "/rpc", body=body, timeout=timeout)
    if "error" in r:
        raise ShellyError("%s: %s" % (method, r["error"].get("message", r["error"])))
    return r.get("result", {})


def probe(ip, timeout=1.0):
    """Vrátí info dict, pokud je na IP Shelly, jinak None."""
    try:
        r = http(ip, "/shelly", timeout=timeout)
    except ShellyError:
        return None  # /shelly je u Shelly vždy bez hesla, 401 = cizí zařízení
    if not isinstance(r, dict):
        return None
    if r.get("gen", 0) >= 2 and ("app" in r or "model" in r):
        return r
    if str(r.get("type", "")).upper().startswith("SH") and "mac" in r:
        r.setdefault("gen", 1)
        return r
    return None


class Device:
    def __init__(self, ip, alias=""):
        self.ip = ip
        self.alias = alias
        self.gen = 0
        self.name = ""
        self.model = ""
        self.sku = ""
        self.devid = ""
        self.mac = ""
        self.fw = ""
        self.profile = ""
        self.online = False
        self.err = ""
        self.uptime = None
        self.temp = None
        self.rssi = None
        self.channels = []
        self.update = None
        self.raw = {}
        self.cfg = None
        self.seen = False
        # Shelly v názvech nepřijímá diakritiku (tiše ji zahodí) – do zařízení posíláme verzi
        # bez diakritiky a původní text držíme lokálně: klíč -> {"text": ..., "ascii": ...}
        self.names = {}

    def shown_name(self, key, raw):
        e = self.names.get(key)
        return e["text"] if e and raw == e["ascii"] else raw

    @property
    def title(self):
        return self.alias or self.shown_name("dev", self.name) or self.devid or self.ip

    @property
    def power(self):
        vals = [c["power"] for c in self.channels if c.get("power") is not None and c["type"] != "emph"]
        return sum(vals) if vals else None

    @property
    def ctrl(self):
        return [c for c in self.channels if c["type"] in CONTROLLABLE]

    @property
    def ip_key(self):
        try:
            return tuple(int(p) for p in self.ip.split("."))
        except ValueError:
            return (999, 0, 0, 0)

    # -- čtení stavu -------------------------------------------------------
    def refresh(self, force_cfg=False):
        try:
            if not self.gen:
                info = probe(self.ip, timeout=3)
                if not info:
                    raise ShellyError(tr("err.notshelly"))
                self.gen = int(info.get("gen", 1))
            if self.gen >= 2:
                self._refresh2(force_cfg)
            else:
                self._refresh1()
            for c in self.channels:
                c["name"] = self.shown_name("%s:%s" % (c["type"], c["id"]), c["name"])
            self.online = True
            self.err = ""
            self.seen = True
        except ShellyError as e:
            self.online = False
            self.err = str(e)

    def _refresh2(self, force_cfg):
        st = rpc(self.ip, "Shelly.GetStatus")
        if self.cfg is None or force_cfg or not self.devid:
            info = rpc(self.ip, "Shelly.GetDeviceInfo")
            self.cfg = rpc(self.ip, "Shelly.GetConfig")
            self.devid = info.get("id", "")
            self.mac = info.get("mac", "")
            self.sku = info.get("model", "")
            self.model = "%s G%d" % (info.get("app", self.sku), self.gen)
            self.fw = info.get("ver", "")
            self.profile = info.get("profile", "")
            self.name = info.get("name") or (self.cfg.get("sys", {}).get("device", {}).get("name")) or ""
            self.raw["info"] = info
            self.raw["config"] = self.cfg
        self.raw["status"] = st
        sysd = st.get("sys", {})
        self.uptime = sysd.get("uptime")
        self.rssi = st.get("wifi", {}).get("rssi")
        up = sysd.get("available_updates", {}) or {}
        self.update = (up.get("stable") or {}).get("version")
        energy = {}
        for key, val in st.items():
            if key.startswith(("emdata:", "em1data:")):
                energy[key.replace("data", "")] = val
        chans = []
        temp = None
        for key, val in st.items():
            typ, _, idx = key.partition(":")
            if not idx or not idx.isdigit() or typ.endswith("data") or typ not in TYPE_KEYS:
                continue
            idx = int(idx)
            c = {"type": typ, "id": idx, "name": (self.cfg.get(key) or {}).get("name") or "",
                 "on": None, "bri": None, "power": None, "kwh": None, "info": "",
                 "v": val.get("voltage"), "a": val.get("current"), "pf": val.get("pf"),
                 "hz": val.get("freq"), "va": None, "ret": None}
            ra = (val.get("ret_aenergy") or {}).get("total")
            c["ret"] = ra / 1000.0 if ra is not None else None
            if typ in ("switch", "light", "rgb", "rgbw", "cct", "rgbcct"):
                c["on"] = val.get("output")
                c["bri"] = val.get("brightness")
                c["power"] = val.get("apower")
                c["kwh"] = (val.get("aenergy") or {}).get("total")
                if c["kwh"] is not None:
                    c["kwh"] /= 1000.0
                t = (val.get("temperature") or {}).get("tC")
                temp = t if t is not None else temp
            elif typ == "cover":
                c["state"] = val.get("state")
                c["pos"] = val.get("current_pos")
                c["power"] = val.get("apower")
                c["kwh"] = (val.get("aenergy") or {}).get("total")
                if c["kwh"] is not None:
                    c["kwh"] /= 1000.0
            elif typ == "input":
                c["on"] = val.get("state")
                if "percent" in val:
                    c["info"] = "%s %%" % val["percent"]
            elif typ == "em":
                en = energy.get(key) or {}
                c["power"] = val.get("total_act_power")
                c["a"] = val.get("total_current")
                c["va"] = val.get("total_aprt_power")
                c["kwh"] = kwh(en.get("total_act"))
                c["ret"] = kwh(en.get("total_act_ret"))
                freqs = [val.get(p + "_freq") for p in "abc" if val.get(p + "_freq")]
                c["hz"] = freqs[0] if freqs else None
                for n, p in enumerate("abc"):
                    if val.get(p + "_voltage") is None:
                        continue
                    chans.append({"type": "emph", "id": idx * 3 + n, "name": "L%d" % (n + 1),
                                  "on": None, "bri": None, "info": "",
                                  "power": val.get(p + "_act_power"),
                                  "v": val.get(p + "_voltage"), "a": val.get(p + "_current"),
                                  "pf": val.get(p + "_pf"), "hz": val.get(p + "_freq"),
                                  "va": val.get(p + "_aprt_power"),
                                  "kwh": kwh(en.get(p + "_total_act_energy")),
                                  "ret": kwh(en.get(p + "_total_act_ret_energy"))})
            elif typ == "em1":
                en = energy.get(key) or {}
                c["power"] = val.get("act_power")
                c["va"] = val.get("aprt_power")
                c["kwh"] = kwh(en.get("total_act_energy"))
                c["ret"] = kwh(en.get("total_act_ret_energy"))
            elif typ == "pm1":
                c["power"] = val.get("apower")
                c["kwh"] = (val.get("aenergy") or {}).get("total")
                if c["kwh"] is not None:
                    c["kwh"] /= 1000.0
            elif typ == "temperature":
                c["info"] = "%s °C" % val.get("tC")
            elif typ == "humidity":
                c["info"] = "%s %%" % val.get("rh")
            elif typ == "devicepower":
                c["info"] = "%s %%" % (val.get("battery") or {}).get("percent")
            chans.append(c)
        order = TYPE_KEYS
        chans.sort(key=lambda c: (order.index(c["type"]), c["id"]))
        self.channels = chans
        self.temp = temp

    def _refresh1(self):
        st = http(self.ip, "/status")
        se = http(self.ip, "/settings")
        self.raw = {"status": st, "settings": se}
        dev = se.get("device", {})
        self.mac = dev.get("mac", self.mac)
        self.sku = dev.get("type", "")
        self.model = "%s G1" % self.sku
        self.devid = (dev.get("hostname") or self.mac)
        self.name = (se.get("name") or "").strip()
        self.fw = se.get("fw", "")
        self.uptime = st.get("uptime")
        self.rssi = (st.get("wifi_sta") or {}).get("rssi")
        t = st.get("temperature")
        self.temp = t if isinstance(t, (int, float)) else (st.get("tmp") or {}).get("tC")
        u = st.get("update") or {}
        self.update = u.get("new_version") if u.get("has_update") else None
        meters = st.get("meters") or []
        emeters = st.get("emeters") or []
        chans = []

        def meter(i):
            if i < len(meters):
                m = meters[i]
                tot = m.get("total")
                return m.get("power"), (tot / 60000.0 if tot is not None else None)
            if i < len(emeters):
                m = emeters[i]
                tot = m.get("total")
                return m.get("power"), (tot / 1000.0 if tot is not None else None)
            return None, None

        for i, r in enumerate(st.get("relays") or []):
            p, k = meter(i)
            nm = (((se.get("relays") or [{}] * (i + 1))[i] or {}).get("name") or "").strip()
            chans.append({"type": "switch", "id": i, "name": nm, "on": r.get("ison"),
                          "bri": None, "power": p, "kwh": k, "info": ""})
        for i, r in enumerate(st.get("lights") or []):
            nm = (((se.get("lights") or [{}] * (i + 1))[i] or {}).get("name") or "").strip()
            chans.append({"type": "light", "id": i, "name": nm, "on": r.get("ison"),
                          "bri": r.get("brightness"), "power": None, "kwh": None, "info": ""})
        for i, r in enumerate(st.get("rollers") or []):
            chans.append({"type": "cover", "id": i, "name": "", "state": r.get("state"),
                          "pos": r.get("current_pos"), "on": None, "bri": None,
                          "power": r.get("power"), "kwh": None, "info": ""})
        if not st.get("relays") and not st.get("rollers"):
            for i in range(len(meters) + len(emeters)):
                p, k = meter(i)
                chans.append({"type": "em1", "id": i, "name": "", "on": None, "bri": None,
                              "power": p, "kwh": k, "info": ""})
        for i, r in enumerate(st.get("inputs") or []):
            chans.append({"type": "input", "id": i, "name": "", "on": bool(r.get("input")),
                          "bri": None, "power": None, "kwh": None, "info": ""})
        self.channels = chans

    # -- ovládání ----------------------------------------------------------
    def set_channel(self, ch, on):
        typ, i = ch["type"], ch["id"]
        if self.gen >= 2:
            if typ == "cover":
                rpc(self.ip, "Cover.Open" if on else "Cover.Close", {"id": i})
            else:
                rpc(self.ip, GEN2_COMP[typ] + ".Set", {"id": i, "on": bool(on)})
        else:
            if typ == "cover":
                http(self.ip, "/roller/%d" % i, {"go": "open" if on else "close"})
            else:
                kind = "relay" if typ == "switch" else "light"
                http(self.ip, "/%s/%d" % (kind, i), {"turn": "on" if on else "off"})

    def toggle_channel(self, ch):
        typ, i = ch["type"], ch["id"]
        if typ == "cover":
            if ch.get("state") in ("opening", "closing"):
                if self.gen >= 2:
                    rpc(self.ip, "Cover.Stop", {"id": i})
                else:
                    http(self.ip, "/roller/%d" % i, {"go": "stop"})
            else:
                self.set_channel(ch, ch.get("state") != "open")
        elif self.gen >= 2:
            rpc(self.ip, GEN2_COMP[typ] + ".Toggle", {"id": i})
        else:
            kind = "relay" if typ == "switch" else "light"
            http(self.ip, "/%s/%d" % (kind, i), {"turn": "toggle"})

    def set_brightness(self, ch, bri):
        bri = max(1, min(100, bri))
        if self.gen >= 2:
            rpc(self.ip, GEN2_COMP[ch["type"]] + ".Set", {"id": ch["id"], "on": True, "brightness": bri})
        else:
            http(self.ip, "/light/%d" % ch["id"], {"turn": "on", "brightness": bri})

    def rename(self, ch, name):
        """Přejmenuje zařízení/kanál. Vrací název skutečně uložený v zařízení (bez diakritiky).
        Prázdný název: Gen2 dostane null (smaže se), Gen1 ignoruje prázdný řetězec, proto mezeru."""
        text = name
        name = to_ascii(text).strip()
        key = "dev" if ch is None else "%s:%s" % (ch["type"], ch["id"])
        if name != text.strip():
            self.names[key] = {"text": text.strip(), "ascii": name}
        else:
            self.names.pop(key, None)
        value2 = name or None
        value1 = name or " "
        if ch is None:
            if self.gen >= 2:
                rpc(self.ip, "Sys.SetConfig", {"config": {"device": {"name": value2}}})
            else:
                http(self.ip, "/settings", {"name": value1})
        elif self.gen >= 2:
            if ch["type"] not in GEN2_COMP:
                raise ShellyError(tr("err.norename"))
            rpc(self.ip, GEN2_COMP[ch["type"]] + ".SetConfig", {"id": ch["id"], "config": {"name": value2}})
        else:
            kind = {"switch": "relay", "light": "light", "cover": "roller"}.get(ch["type"])
            if not kind:
                raise ShellyError(tr("err.norename"))
            http(self.ip, "/settings/%s/%d" % (kind, ch["id"]), {"name": value1})
        return name

    def check_update(self):
        if self.gen >= 2:
            rpc(self.ip, "Shelly.CheckForUpdate")
            time.sleep(2)
        else:
            http(self.ip, "/ota/check")
            time.sleep(2)
        self.refresh()
        return self.update

    def do_update(self):
        if self.gen >= 2:
            rpc(self.ip, "Shelly.Update", {"stage": "stable"})
        else:
            http(self.ip, "/ota", {"update": "true"})

    def call(self, text):
        text = text.strip()
        if text.startswith("/"):
            path, _, q = text.partition("?")
            params = dict(urllib.parse.parse_qsl(q)) if q else None
            return http(self.ip, path, params)
        method, _, p = text.partition(" ")
        params = json.loads(p) if p.strip() else None
        return rpc(self.ip, method, params)


# ----------------------------------------------------------------------------
# Pomocné formátování
# ----------------------------------------------------------------------------
def grid_info(d):
    v = next((c["v"] for c in d.channels if c.get("v")), None)
    hz = next((c["hz"] for c in d.channels if c.get("hz")), None)
    return "  ".join(x for x in ("%.1f V" % v if v else "", "%.1f Hz" % hz if hz else "") if x)


def to_ascii(text):
    """'Oběhové čerpadlo' -> 'Obehove cerpadlo' (Shelly diakritiku v názvech nepřijímá)."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).encode("ascii", "ignore").decode()


def kwh(wh):
    return None if wh is None else wh / 1000.0


def fmt_p(v):
    """Výkon vždy s jedním desetinným místem, aby se sloupec zarovnal podle tečky."""
    return "" if v is None else "{:,.1f}".format(v).replace(",", " ")


def fmt_w(v):
    if v is None:
        return ""
    if abs(v) >= 100:
        return "{:,.0f}".format(v).replace(",", " ")
    return "%.1f" % v


def fmt_kwh(v):
    return "" if v is None else "%.2f" % v


def fmt_uptime(s):
    if s is None:
        return "?"
    d, s = divmod(int(s), 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    return ("%dd " % d if d else "") + ("%dh " % h if d or h else "") + "%dm" % m


def chan_state(c):
    typ = c["type"]
    if typ == "cover":
        st = c.get("state")
        s = tr("st." + st) if st in ("open", "closed", "opening", "closing", "stopped") else (st or "?")
        return s + (" %s %%" % c["pos"] if c.get("pos") is not None else "")
    if typ == "input":
        return tr("st.active" if c["on"] else "st.inactive") + (" " + c["info"] if c["info"] else "")
    if typ in ("temperature", "humidity", "devicepower"):
        return c["info"]
    if typ in ("em", "emph", "em1", "pm1"):
        return ""
    s = tr("st.on" if c["on"] else "st.off")
    if c.get("bri") is not None:
        s += " %s %%" % c["bri"]
    return s


def local_subnet():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return str(ipaddress.ip_network(ip + "/24", strict=False))
    except OSError:
        return "192.168.1.0/24"


# ----------------------------------------------------------------------------
# Aplikace (curses)
# ----------------------------------------------------------------------------
C_BASE, C_HEAD, C_SEL, C_BAR, C_KEY, C_LBL, C_ON, C_BAD, C_DLG, C_DLGSEL, C_DIM = range(1, 12)

class App:
    def __init__(self, scr):
        self.scr = scr
        self.devs = []
        self.lock = threading.RLock()
        self.sel = 0
        self.top = 0
        self.chsel = 0
        self.chtop = 0
        self.focus = 0  # 0 zařízení, 1 kanály
        self.msg = ""
        self.msg_until = 0
        self.running = True
        self.scan_info = ""
        self.pool = ThreadPoolExecutor(16)
        self.init_colors()
        self.load()

    # -- konfigurace ---------------------------------------------------------
    def load(self):
        global LANG
        try:
            with open(CFG_FILE, encoding="utf-8") as f:
                data = json.load(f)
                if data.get("settings", {}).get("lang") in STRINGS:
                    LANG = data["settings"]["lang"]
                for d in data.get("devices", []):
                    dev = Device(d["ip"], d.get("alias", ""))
                    dev.names = d.get("names", {})
                    self.devs.append(dev)
        except (OSError, ValueError, KeyError):
            pass
        if CLI_LANG in STRINGS:
            LANG = CLI_LANG
        self.sort()

    def save(self):
        try:
            with open(CFG_FILE, "w", encoding="utf-8") as f:
                json.dump({"settings": {"lang": LANG},
                           "devices": [{"ip": d.ip, "alias": d.alias, "names": d.names} for d in self.devs]}, f,
                          indent=2, ensure_ascii=False)
        except OSError as e:
            self.say(tr("cfg.savefail", e=e))

    def sort(self):
        with self.lock:
            cur = self.cur()
            self.devs.sort(key=lambda d: d.ip_key)
            if cur in self.devs:
                self.sel = self.devs.index(cur)

    def cur(self):
        with self.lock:
            return self.devs[self.sel] if 0 <= self.sel < len(self.devs) else None

    def cur_ch(self):
        d = self.cur()
        if d and 0 <= self.chsel < len(d.channels):
            return d.channels[self.chsel]
        return None

    def say(self, text, secs=6):
        self.msg = text
        self.msg_until = time.time() + secs

    # -- barvy -----------------------------------------------------------------
    def init_colors(self):
        curses.curs_set(0)
        curses.start_color()
        try:
            curses.use_default_colors()
        except curses.error:
            pass
        B = curses.COLOR_BLUE
        pairs = {
            C_BASE: (curses.COLOR_CYAN, B), C_HEAD: (curses.COLOR_YELLOW, B),
            C_SEL: (curses.COLOR_WHITE, curses.COLOR_GREEN), C_BAR: (curses.COLOR_WHITE, curses.COLOR_GREEN),
            C_KEY: (curses.COLOR_WHITE, curses.COLOR_BLACK), C_LBL: (curses.COLOR_BLACK, curses.COLOR_CYAN),
            C_ON: (curses.COLOR_GREEN, B), C_BAD: (curses.COLOR_RED, B),
            C_DLG: (curses.COLOR_BLACK, curses.COLOR_WHITE), C_DLGSEL: (curses.COLOR_WHITE, curses.COLOR_BLACK),
            C_DIM: (curses.COLOR_WHITE, B),
        }
        for k, (fg, bg) in pairs.items():
            curses.init_pair(k, fg, bg)
        self.scr.bkgd(" ", curses.color_pair(C_BASE))

    def col(self, n, bold=False):
        return curses.color_pair(n) | (curses.A_BOLD if bold else 0)

    # -- kreslení ----------------------------------------------------------------
    def put(self, y, x, s, attr=None):
        h, w = self.scr.getmaxyx()
        if attr is None:
            attr = self.col(C_BASE, True)
        if y < 0 or y >= h or x >= w:
            return
        if x < 0:
            s, x = s[-x:], 0
        s = s[:max(0, w - x - (1 if y == h - 1 else 0))]
        try:
            self.scr.addstr(y, x, s, attr)
        except curses.error:
            pass

    def box(self, y, x, h, w, title, active=True):
        a = self.col(C_BASE, True)
        self.put(y, x, "╔" + "═" * (w - 2) + "╗", a)
        for i in range(1, h - 1):
            self.put(y + i, x, "║", a)
            self.put(y + i, x + w - 1, "║", a)
        self.put(y + h - 1, x, "╚" + "═" * (w - 2) + "╝", a)
        if title:
            t = " %s " % title[:w - 6]
            self.put(y, x + (w - len(t)) // 2, t, self.col(C_BAR) if active else self.col(C_DLG))

    def draw(self):
        scr = self.scr
        scr.erase()
        H, W = scr.getmaxyx()
        if H < 16 or W < 70:
            self.put(0, 0, tr("small"))
            scr.refresh()
            return
        with self.lock:
            devs = list(self.devs)
        online = sum(1 for d in devs if d.online)
        total = sum(d.power or 0 for d in devs if d.online)
        nupd = sum(1 for d in devs if d.update)
        # horní lišta
        scr.addstr(0, 0, " " * (W - 1), self.col(C_BAR, True))
        top = tr("top", on=online, total=len(devs), w=fmt_w(total) or "0", n=nupd)
        self.put(0, 0, top, self.col(C_BAR, True))
        self.put(0, W - 10, time.strftime("%H:%M:%S"), self.col(C_BAR, True))

        det_h = max(10, (H - 3) * 2 // 5)
        list_h = H - 3 - det_h
        # seznam zařízení
        self.box(1, 1, list_h, W - 2, tr("panel.devices"), self.focus == 0)
        cw = [26, 14, 9, 20]
        hdr = "%-*s%-*s%*s  %-*s%s" % (cw[0], tr("col.dname"), cw[1], tr("col.dstate"), cw[2], "W", cw[3], "Model", tr("col.addr"))
        self.put(2, 3, hdr, self.col(C_HEAD, True))
        rows = list_h - 4
        if self.sel < self.top:
            self.top = self.sel
        if self.sel >= self.top + rows:
            self.top = self.sel - rows + 1
        for r in range(rows):
            i = self.top + r
            if i >= len(devs):
                break
            d = devs[i]
            if not d.online:
                state = tr("offline")
            else:
                c = d.ctrl
                state = tr("online") if not c else tr("list.on", a=sum(1 for x in c if x.get("on") or x.get("state") == "open"), b=len(c))
            if d.update:
                state += " ↑"
            line = "%-*s%-*s%*s  %-*s%s" % (cw[0], d.title[:cw[0] - 1], cw[1], state, cw[2],
                                           fmt_p(d.power) if d.online else "", cw[3], d.model[:cw[3] - 1], d.ip)
            if i == self.sel:
                attr = self.col(C_SEL, True) if self.focus == 0 else self.col(C_SEL)
                self.put(3 + r, 2, (" " + line).ljust(W - 4)[:W - 4], attr)
            else:
                attr = self.col(C_BASE, True) if d.online else self.col(C_BAD, True)
                self.put(3 + r, 3, line, attr)
        # posuvník
        if len(devs) > rows:
            pos = 3 + int((rows - 1) * self.sel / max(1, len(devs) - 1))
            self.put(pos, W - 2, "█", self.col(C_ON, True))

        # detail
        d = devs[self.sel] if 0 <= self.sel < len(devs) else None
        y0 = 1 + list_h
        self.box(y0, 1, det_h, W - 2, d.title if d else tr("panel.detail"), self.focus == 1)
        if d:
            self.draw_detail(d, y0, det_h, W)
        else:
            self.put(y0 + 2, 4, tr("nodev"))

        # příkazová řádka
        if time.time() < self.msg_until:
            self.put(H - 2, 0, "> " + self.msg, self.col(C_HEAD, True))
        elif self.scan_info:
            self.put(H - 2, 0, "> " + self.scan_info, self.col(C_HEAD, True))
        else:
            self.put(H - 2, 0, tr("hint"), self.col(C_DIM))
        # F-klávesy
        labels = tr("fkeys").split("|")
        cell = max(7, (W - 1) // 10)
        for i, lab in enumerate(labels):
            x = i * cell
            n = str(i + 1)
            self.put(H - 1, x, n, self.col(C_KEY, True))
            self.put(H - 1, x + len(n), lab.ljust(cell - len(n))[:cell - len(n)], self.col(C_LBL))
        scr.refresh()

    def draw_detail(self, d, y0, h, W):
        lw = 44
        info = [(tr("d.model"), "%s  (%s)" % (d.model, d.sku) if d.sku else d.model),
                (tr("d.id"), d.devid), (tr("d.mac"), d.mac), (tr("d.addr"), "http://%s" % d.ip),
                (tr("d.fw"), d.fw + (tr("d.profile", p=d.profile) if d.profile else "") +
                 ("  ↑ %s" % d.update if d.update else "")),
                (tr("d.status"), (tr("d.up", t=fmt_uptime(d.uptime)) +
                                  (" · %.1f °C" % d.temp if d.temp is not None else ""))
                 if d.online else tr("d.offline", e=d.err)),
                (tr("d.wifi"), "%s dBm" % d.rssi if d.rssi is not None else ""),
                (tr("d.grid"), grid_info(d))]
        for i, (k, v) in enumerate(info):
            if 2 + i >= h - 1:
                break
            self.put(y0 + 1 + i, 3, "%-8s" % (k + ":"), self.col(C_BASE))
            bad = k == tr("d.status") and not d.online
            self.put(y0 + 1 + i, 12, str(v)[:lw - 10], self.col(C_BAD if bad else C_DIM, True))
        for i in range(1, h - 1):
            self.put(y0 + i, lw, "│", self.col(C_BASE, True))
        # kanály
        x = lw + 2
        avail = W - x - 3
        chans = d.channels

        def f(v, fmt):
            return "" if v is None else fmt % v

        def row_vals(c):
            return {"Typ": tr("type." + c["type"]), "#": str(c["id"]),
                    "Název": c["name"], "Stav": chan_state(c),
                    "V": f(c.get("v"), "%.1f"),
                    "A": "" if c.get("a") is None else ("%.3f" if c["a"] < 1 else "%.2f") % c["a"],
                    "PF": f(c.get("pf"), "%.2f"), "VA": fmt_p(c.get("va")),
                    "W": fmt_p(c.get("power")), "kWh": fmt_kwh(c.get("kwh")),
                    "Dod.kWh": fmt_kwh(c.get("ret")) if c.get("ret") else ""}
        allv = [row_vals(c) for c in chans]
        names = ["Typ", "#", "Název", "Stav", "V", "A", "PF", "VA", "W", "kWh", "Dod.kWh"]
        right = ("V", "A", "PF", "VA", "W", "kWh", "Dod.kWh")
        cap = {"Název": 18, "Stav": 20}
        cols = {}
        for n in names:
            w = max([len(col_label(n))] + [len(v[n]) for v in allv]) + 1
            if n in ("Typ", "#", "W") or any(v[n] for v in allv):
                cols[n] = min(w, cap.get(n, 99))
        for drop in ("PF", "VA", "Dod.kWh", "Název", "A", "V", "Stav", "kWh"):
            if sum(cols.values()) <= avail:
                break
            cols.pop(drop, None)
        hdr = "".join(("%*s" % (w, col_label(n))) if n in right else ("%-*s" % (w, col_label(n))) for n, w in cols.items())
        self.put(y0 + 1, x, hdr, self.col(C_HEAD, True))
        rows = h - 4
        if self.chsel >= len(chans):
            self.chsel = max(0, len(chans) - 1)
        if self.chsel < self.chtop:
            self.chtop = self.chsel
        if self.chsel >= self.chtop + rows:
            self.chtop = self.chsel - rows + 1
        for r in range(rows):
            i = self.chtop + r
            if i >= len(chans):
                break
            c, vals = chans[i], allv[i]
            line = "".join(("%*s" % (w, vals[n][:w - 1] + " ")) if n in right
                           else ("%-*s" % (w, vals[n][:w - 1])) for n, w in cols.items())
            if self.focus == 1 and i == self.chsel:
                self.put(y0 + 2 + r, x - 1, (" " + line).ljust(avail + 2), self.col(C_SEL, True))
            else:
                on = c.get("on") or c.get("state") == "open"
                attr = self.col(C_ON, True) if (on and c["type"] in CONTROLLABLE) else self.col(C_DIM, True)
                self.put(y0 + 2 + r, x, line, attr)

    # -- modální okna ----------------------------------------------------------
    def read_key(self):
        """Vrací str (znak) nebo int (speciální klávesa)."""
        try:
            return self.scr.get_wch()
        except curses.error:
            return None

    def dialog_box(self, title, w, h):
        H, W = self.scr.getmaxyx()
        w = min(w, W - 4)
        y, x = (H - h) // 2, (W - w) // 2
        for i in range(h):
            self.put(y + i, x, " " * w, self.col(C_DLG))
        self.put(y, x, "┌" + "─" * (w - 2) + "┐", self.col(C_DLG))
        for i in range(1, h - 1):
            self.put(y + i, x, "│", self.col(C_DLG))
            self.put(y + i, x + w - 1, "│", self.col(C_DLG))
        self.put(y + h - 1, x, "└" + "─" * (w - 2) + "┘", self.col(C_DLG))
        t = " %s " % title
        self.put(y, x + (w - len(t)) // 2, t, self.col(C_DLG, True))
        return y, x, w

    def prompt(self, title, label, default=""):
        buf = default
        pos = len(buf)
        self.scr.timeout(-1)
        try:
            while True:
                self.draw()
                y, x, w = self.dialog_box(title, 66, 6)
                fw = w - 4
                self.put(y + 1, x + 2, label[:fw], self.col(C_DLG))
                start = max(0, pos - fw + 1)
                self.put(y + 3, x + 2, buf[start:start + fw].ljust(fw), self.col(C_DLGSEL, True))
                cur = buf[pos] if pos < len(buf) else " "
                self.put(y + 3, x + 2 + pos - start, cur, self.col(C_DLGSEL, True) | curses.A_REVERSE)
                self.put(y + 4, x + 2, tr("dlg.ok")[:fw], self.col(C_DLG))
                self.scr.refresh()
                k = self.read_key()
                if k in ENTER_KEYS:
                    return buf
                if k == ESC_KEY:
                    return None
                if k == curses.KEY_LEFT:
                    pos = max(0, pos - 1)
                elif k == curses.KEY_RIGHT:
                    pos = min(len(buf), pos + 1)
                elif k in (curses.KEY_HOME, CTRL_A):
                    pos = 0
                elif k in (curses.KEY_END, CTRL_E):
                    pos = len(buf)
                elif k in BACKSPACE_KEYS:
                    if pos:
                        buf = buf[:pos - 1] + buf[pos:]
                        pos -= 1
                elif k == curses.KEY_DC:
                    buf = buf[:pos] + buf[pos + 1:]
                elif k == CTRL_U:  # smaže celý řádek
                    buf, pos = "", 0
                elif isinstance(k, str) and k.isprintable():
                    buf = buf[:pos] + k + buf[pos:]
                    pos += 1
        finally:
            self.scr.timeout(500)

    def confirm(self, text):
        self.scr.timeout(-1)
        try:
            while True:
                self.draw()
                y, x, w = self.dialog_box(tr("dlg.confirm"), max(40, len(text) + 6), 6)
                self.put(y + 2, x + 3, text, self.col(C_DLG))
                self.put(y + 4, x + 3, tr("dlg.yesno"), self.col(C_DLG, True))
                self.scr.refresh()
                k = self.read_key()
                if isinstance(k, str):
                    if k.lower() in ("a", "y", "\n", "\r"):
                        return True
                    if k.lower() == "n" or k == "\x1b":
                        return False
        finally:
            self.scr.timeout(500)

    def viewer(self, title, text):
        lines = text.splitlines() or [""]
        off = 0
        self.scr.timeout(-1)
        try:
            while True:
                H, W = self.scr.getmaxyx()
                self.scr.erase()
                self.box(0, 0, H - 1, W, title)
                rows = H - 3
                for r in range(rows):
                    if off + r < len(lines):
                        self.put(1 + r, 2, lines[off + r][:W - 4], self.col(C_BASE, True))
                self.put(H - 1, 0, tr("view.foot").ljust(W - 1), self.col(C_LBL))
                self.scr.refresh()
                k = self.read_key()
                if k in ("\x1b", "q", "Q", "\n", "\r") or k == curses.KEY_F0 + 10:
                    return
                if k == curses.KEY_UP:
                    off = max(0, off - 1)
                elif k == curses.KEY_DOWN:
                    off = min(max(0, len(lines) - rows), off + 1)
                elif k == curses.KEY_PPAGE:
                    off = max(0, off - rows)
                elif k == curses.KEY_NPAGE:
                    off = min(max(0, len(lines) - rows), off + rows)
                elif k == curses.KEY_HOME:
                    off = 0
                elif k == curses.KEY_END:
                    off = max(0, len(lines) - rows)
        finally:
            self.scr.timeout(500)

    # -- vlákna na pozadí --------------------------------------------------------
    def bg(self, fn, *args):
        def run():
            try:
                fn(*args)
            except ShellyError as e:
                self.say(tr("err", e=e))
            except Exception as e:  # noqa
                self.say(tr("err", e=repr(e)))
        threading.Thread(target=run, daemon=True).start()

    def refresher(self):
        while self.running:
            with self.lock:
                devs = list(self.devs)
            list(self.pool.map(lambda d: d.refresh(), devs))
            for _ in range(REFRESH_SEC * 10):
                if not self.running:
                    return
                time.sleep(0.1)

    def refresh_one(self, d, force=False):
        d.refresh(force_cfg=force)

    # -- akce --------------------------------------------------------------------
    def add_ip(self, ip, alias=""):
        with self.lock:
            if any(d.ip == ip for d in self.devs):
                return None
            d = Device(ip, alias)
            self.devs.append(d)
        return d

    def action_scan(self):
        net = self.prompt(tr("scan.title"), tr("scan.label"), local_subnet())
        if not net:
            return
        try:
            hosts = [str(h) for h in ipaddress.ip_network(net.strip(), strict=False).hosts()]
        except ValueError:
            self.say(tr("scan.bad", net=net))
            return
        if len(hosts) > 1024:
            self.say(tr("scan.big"))
            return
        self.bg(self.scan, hosts)

    def scan(self, hosts):
        found = 0
        done = [0]
        known = {d.ip for d in self.devs}

        def one(ip):
            info = probe(ip, 1.2)
            done[0] += 1
            self.scan_info = tr("scan.prog", done=done[0], total=len(hosts), found=found)
            return ip, info

        with ThreadPoolExecutor(96) as ex:
            for ip, info in ex.map(one, hosts):
                if info and ip not in known:
                    d = self.add_ip(ip)
                    if d:
                        found += 1
                        d.refresh()
        self.scan_info = ""
        self.sort()
        self.save()
        self.say(tr("scan.done", n=found), 10)

    def action_add(self):
        ip = self.prompt(tr("add.title"), tr("add.label"), "192.168.")
        if not ip:
            return
        ip = ip.strip()
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            self.say(tr("add.bad"))
            return
        d = self.add_ip(ip)
        if not d:
            self.say(tr("add.exists"))
            return
        self.sort()
        self.save()
        self.bg(self.refresh_one, d, True)

    def action_remove(self):
        d = self.cur()
        if d and self.confirm(tr("del.ask", name=d.title, ip=d.ip)):
            with self.lock:
                self.devs.remove(d)
                self.sel = max(0, min(self.sel, len(self.devs) - 1))
            self.save()

    def action_rename(self):
        d = self.cur()
        if not d:
            return
        ch = self.cur_ch() if self.focus == 1 else None
        cur = ch["name"] if ch else (d.shown_name("dev", d.name) or d.devid)  # nepojmenované zařízení: předvyplnit zobrazené ID
        name = self.prompt(tr("ren.title"), tr("ren.ch" if ch else "ren.dev"), cur)
        if name is None:
            return

        def go():
            stored = d.rename(ch, name)
            self.save()
            d.refresh(force_cfg=True)
            self.say(tr("ren.ascii", ascii=stored, text=name) if stored != name else tr("ren.done"), 10)
        self.bg(go)

    def action_json(self):
        d = self.cur()
        if d:
            self.viewer(tr("json.title", name=d.title), json.dumps(d.raw, indent=2, ensure_ascii=False))

    def action_cmd(self):
        d = self.cur()
        if not d:
            return
        txt = self.prompt(tr("cmd.title", name=d.title), tr("cmd.label"), "")
        if not txt:
            return
        self.scr.timeout(500)
        try:
            res = d.call(txt)
        except (ShellyError, ValueError) as e:
            self.say(tr("err", e=e))
            return
        self.viewer(tr("cmd.resp", cmd=txt), json.dumps(res, indent=2, ensure_ascii=False))
        self.bg(self.refresh_one, d)

    def action_toggle(self):
        d = self.cur()
        if not d:
            return
        if self.focus == 1:
            ch = self.cur_ch()
            if ch and ch["type"] in CONTROLLABLE:
                def go():
                    d.toggle_channel(ch)
                    d.refresh()
                self.bg(go)
            else:
                self.say(tr("toggle.no"))
        else:
            self.set_all(d, None)

    def set_all(self, d, on):
        ctrl = d.ctrl
        if not ctrl:
            self.say(tr("noctrl"))
            return
        if on is None:
            on = not any(c.get("on") or c.get("state") == "open" for c in ctrl)

        def go():
            for c in ctrl:
                d.set_channel(c, on)
            d.refresh()
        self.bg(go)

    def action_on_off(self, on):
        d = self.cur()
        if not d:
            return
        ch = self.cur_ch() if self.focus == 1 else None
        if ch and ch["type"] in CONTROLLABLE:
            def go():
                d.set_channel(ch, on)
                d.refresh()
            self.bg(go)
        else:
            self.set_all(d, on)

    def action_dim(self, delta):
        d, ch = self.cur(), self.cur_ch()
        if not d or self.focus != 1 or not ch or ch["type"] not in DIMMABLE:
            return

        def go():
            d.set_brightness(ch, (ch.get("bri") or 0) + delta)
            d.refresh()
        self.bg(go)

    def action_fw(self):
        d = self.cur()
        if not d:
            return

        def go():
            self.say(tr("fw.checking", name=d.title), 10)
            ver = d.check_update()
            if not ver:
                self.say(tr("fw.uptodate", name=d.title, fw=d.fw))
                return
            self.say(tr("fw.avail", name=d.title, ver=ver, fw=d.fw), 10)
            self.pending_fw = (d, ver)
        self.pending_fw = None
        self.bg(go)

    def action_fw_apply(self):
        pf = getattr(self, "pending_fw", None)
        if pf:
            d, ver = pf
            self.pending_fw = None
            if self.confirm(tr("fw.ask", name=d.title, fw=d.fw, ver=ver)):
                self.bg(self._do_update, [d])

    def action_update_all(self):
        todo = [d for d in self.devs if d.online and d.update]
        if not todo:
            self.say(tr("fw.none"))
            return
        if self.confirm(tr("fw.allask", n=len(todo))):
            self.bg(self._do_update, todo)

    def _do_update(self, devs):
        for d in devs:
            d.do_update()
        self.say(tr("fw.started", n=len(devs)), 10)

    def toggle_lang(self):
        global LANG
        langs = list(STRINGS)
        LANG = langs[(langs.index(LANG) + 1) % len(langs)]
        self.save()
        self.say(tr("lang.set"), 3)

    # -- hlavní smyčka ------------------------------------------------------------
    def move(self, delta, absolute=False):
        if self.focus == 0:
            n = len(self.devs)
            self.sel = (delta if absolute else self.sel + delta)
            self.sel = max(0, min(n - 1, self.sel)) if n else 0
            self.chsel = self.chtop = 0
        else:
            d = self.cur()
            n = len(d.channels) if d else 0
            self.chsel = (delta if absolute else self.chsel + delta)
            self.chsel = max(0, min(n - 1, self.chsel)) if n else 0

    def run(self):
        self.scr.keypad(True)
        self.scr.timeout(500)
        threading.Thread(target=self.refresher, daemon=True).start()
        if not self.devs:
            self.say(tr("first"))
            self.draw()
            self.action_scan()
        while True:
            self.draw()
            k = self.read_key()
            if k is None:
                continue
            fk = lambda n: k == curses.KEY_F0 + n  # noqa
            if fk(10) or k in ("q", "Q"):
                break
            if k == curses.KEY_UP:
                self.move(-1)
            elif k == curses.KEY_DOWN:
                self.move(1)
            elif k == curses.KEY_PPAGE:
                self.move(-8)
            elif k == curses.KEY_NPAGE:
                self.move(8)
            elif k == curses.KEY_HOME:
                self.move(0, True)
            elif k == curses.KEY_END:
                self.move(10 ** 6, True)
            elif k == "\t":
                d = self.cur()
                self.focus = 1 if (self.focus == 0 and d and d.channels) else 0
            elif k in ("\n", "\r", curses.KEY_ENTER):
                d = self.cur()
                if self.focus == 0:
                    if d and d.channels:
                        self.focus = 1
                else:
                    self.action_toggle()
            elif k == "\x1b":
                self.focus = 0
            elif k == " " or fk(5):
                self.action_toggle()
            elif k in ("o", "O"):
                self.action_on_off(True)
            elif k in ("f", "F"):
                self.action_on_off(False)
            elif k == "+":
                self.action_dim(10)
            elif k == "-":
                self.action_dim(-10)
            elif fk(1) or k in ("?",):
                self.viewer(tr("help.title"), tr("help").replace("{SEC}", str(REFRESH_SEC)))
            elif fk(2):
                self.action_scan()
            elif fk(3):
                self.action_json()
            elif fk(4):
                self.action_rename()
            elif fk(6) or k in ("r", "R"):
                for d in list(self.devs):
                    self.bg(self.refresh_one, d, True)
                self.say(tr("refreshing"), 2)
            elif fk(7):
                self.action_add()
            elif fk(8):
                self.action_remove()
            elif fk(9):
                if getattr(self, "pending_fw", None):
                    self.action_fw_apply()
                else:
                    self.action_fw()
            elif k in ("u", "U"):
                self.action_update_all()
            elif k in ("l", "L"):
                self.toggle_lang()
            elif k == ":":
                self.action_cmd()
            elif k == curses.KEY_RESIZE:
                curses.update_lines_cols() if hasattr(curses, "update_lines_cols") else None
        self.running = False
        self.save()


def main(scr):
    App(scr).run()


if __name__ == "__main__":
    if os.name == "nt":
        os.system("")  # povolí ANSI/UTF-8 v konzoli
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:  # noqa
            pass
    os.environ.setdefault("ESCDELAY", "25")
    if "--lang" in sys.argv[1:]:
        i = sys.argv.index("--lang")
        CLI_LANG = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        pass
