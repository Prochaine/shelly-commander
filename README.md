# Shelly Commander

Přehled a ovládání Shelly zařízení v domácí síti v textovém rozhraní ve stylu **Norton Commanderu**.
Python, spustitelné pod Windows (funguje i na Linuxu/macOS s běžným `curses`).

*Overview and control of Shelly devices on your home network in a Norton Commander–style text UI.
The interface is available in Czech and English (press `L` to switch).*

## Co umí

- **Hledání v síti** – projde podsíť a najde Shelly Gen1 i Gen2/Gen3/Gen4, nebo přidáte zařízení podle IP.
- **Seznam zařízení** – stav online/offline, počet zapnutých kanálů, aktuální příkon, model, adresa, dostupná aktualizace FW.
- **Detail zařízení** – model, ID, MAC, FW a profil, uptime, teplota, WiFi, napětí a frekvence sítě.
- **Kanály** – relé, světla (včetně jasu), rolety, vstupy, teplota a vlhkost.
- **Měření energie** – napětí, proud, cos φ, zdánlivý a činný výkon, spotřeba a dodávka v kWh,
  u 3fázových měřičů (Pro3EM) i rozpis po fázích.
- **Ovládání** – zapnout / vypnout / přepnout kanál nebo celé zařízení, změna jasu.
- **Aktualizace firmwaru** – kontrola a spuštění jednotlivě i hromadně.
- **Přejmenování** zařízení a kanálů přímo v zařízení.
- **Vlastní příkazy** – libovolná RPC metoda nebo HTTP cesta (`:`) s výpisem odpovědi.
- Stav se obnovuje automaticky každých 5 s. Čeština / angličtina.

## Spuštění

Je potřeba Python 3.8+. Na Windows stačí dvakrát kliknout na `run.bat` (při prvním spuštění
nainstaluje balíček `windows-curses`), nebo ručně:

```
pip install windows-curses      # jen Windows
python shelly_commander.py
python shelly_commander.py --lang en
```

Žádné další závislosti nejsou potřeba. Při prvním spuštění bez uložených zařízení se nabídne hledání v síti.
Seznam zařízení se ukládá do `devices.json` vedle programu.

## Ovládání

| Klávesa | Akce |
|---|---|
| ↑ ↓ PgUp PgDn Home End | pohyb v seznamu |
| Tab / Enter | přepnutí mezi zařízeními a kanály |
| F5 / mezerník | přepnout vybraný kanál (v seznamu zařízení všechny) |
| O / F | zapnout / vypnout |
| + / − | jas světla ±10 % |
| F1 | nápověda |
| F2 | hledat zařízení v síti |
| F3 | zobrazit JSON stavu |
| F4 | přejmenovat zařízení / kanál |
| F6 | obnovit stav |
| F7 / F8 | přidat zařízení podle IP / odebrat ze seznamu |
| F9 | zkontrolovat / spustit aktualizaci FW |
| U | aktualizovat všechna zařízení s dostupným FW |
| L | přepnout jazyk |
| : | příkaz pro zařízení (RPC metoda nebo `/cesta`) |
| F10 / Q | konec |

## Poznámky a omezení

- Zařízení chráněná heslem zatím nejsou podporována (hlásí „vyžaduje heslo (401)“).
- Shelly v názvech nepřijímá diakritiku (tiše ji zahodí). Aplikace proto do zařízení uloží název
  bez diakritiky a původní text si pamatuje lokálně (`devices.json`) a zobrazuje ho.
- Gen1 zařízení neumí název vymazat; aplikace při prázdném názvu uloží mezeru.
- Hledání v síti používá nepřihlášený endpoint `/shelly`; cizí zařízení se ignorují.
- Gen1 byl testován jen částečně (RGBW2), Gen2+ na Pro3EM, Pro4PM, Mini PM/EM, Plug S, 1PM a dalších.

## Licence

[MIT](LICENSE)
