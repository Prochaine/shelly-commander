# Shelly Commander

🇨🇿 [Česká verze](README.cs.md)

Overview and control of Shelly devices on your home network in a text UI modelled on **Norton Commander**.
Written in Python, runs on Windows (and on Linux/macOS with a standard `curses`).
The interface is available in English and Czech – press `L` to switch.

![Shelly Commander screenshot (sample devices)](docs/screenshot.png)

## Features

- **Network scan** – scans a subnet and finds Shelly Gen1 and Gen2/Gen3/Gen4 devices, or add a device by IP.
- **Device list** – online/offline state, number of channels switched on, current power, model, address, available firmware update.
- **Device detail** – model, ID, MAC, firmware and profile, uptime, temperature, WiFi signal, mains voltage and frequency.
- **Channels** – relays, lights (including brightness), covers/rollers, inputs, temperature and humidity sensors.
- **Energy measurement** – voltage, current, power factor, apparent and active power, consumed and returned energy (kWh);
  3-phase meters (e.g. Pro3EM) are broken down per phase.
- **Control** – turn a channel or a whole device on / off / toggle, change light brightness.
- **Firmware updates** – check and start updates for one device or for all of them at once.
- **Rename** devices and channels directly on the device.
- **Custom commands** – any RPC method or HTTP path (`:`) with the response shown.
- State refreshes automatically every 5 s. English / Czech UI.

## Running

Python 3.8+ is required. On Windows just double-click `run.bat` (it installs `windows-curses` on first run),
or do it manually:

```
pip install windows-curses      # Windows only
python shelly_commander.py
python shelly_commander.py --lang cs
```

No other dependencies are needed. On the first run with no saved devices a network scan is offered.
The device list is stored in `devices.json` next to the program.

## Keys

| Key | Action |
|---|---|
| ↑ ↓ PgUp PgDn Home End | move in the list |
| Tab / Enter | switch between devices and channels |
| F5 / Space | toggle the selected channel (in the device list: all channels) |
| O / F | turn on / off |
| + / − | light brightness ±10 % |
| F1 | help |
| F2 | scan the network for devices |
| F3 | show state as JSON |
| F4 | rename device / channel |
| F6 | refresh state |
| F7 / F8 | add device by IP / remove from the list |
| F9 | check for / start a firmware update |
| U | update all devices that have a firmware update available |
| L | switch language |
| : | command for the selected device (RPC method or `/path`) |
| F10 / Q | quit |

## Notes and limitations

- Password-protected devices are not supported yet (they report "password required (401)").
- Shelly does not accept accented characters in names (it silently discards them). The app therefore stores
  an ASCII version of the name on the device and remembers the original text locally (`devices.json`) for display.
- Gen1 devices cannot clear a name; for an empty name the app stores a single space.
- The scan uses the unauthenticated `/shelly` endpoint; other devices on the network are ignored.
- Gen1 support is only partially tested (RGBW2); Gen2+ was tested on Pro3EM, Pro4PM, Mini PM/EM, Plug S, 1PM and others.

## License

[MIT](LICENSE)
