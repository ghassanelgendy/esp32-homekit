<div align="center">

<img src="assets/hero.jpg" alt="Render of the controller in its wooden enclosure, with four power sockets on the front" width="100%" />

# ESP32 HomeKit & Homelab Controller

### Run your lights, fan, AC and LED strip from your phone, with no cloud and no Wi-Fi dropouts.

One ESP32, one USB cable, and a small Linux server that talks to **Apple Home**, **Home Assistant** or a plain web link.

<img alt="ESP32" src="https://img.shields.io/badge/ESP32-USB%20serial-0e7490?style=for-the-badge&logo=espressif&logoColor=white"/>
<img alt="Apple HomeKit" src="https://img.shields.io/badge/Apple%20Home-ready-111111?style=for-the-badge&logo=apple&logoColor=white"/>
<img alt="Home Assistant" src="https://img.shields.io/badge/Home%20Assistant-ready-18bcf2?style=for-the-badge&logo=homeassistant&logoColor=white"/>
<img alt="Local only" src="https://img.shields.io/badge/Cloud-none-1a7f37?style=for-the-badge"/>

**[Quick start](#-quick-start)** &nbsp;·&nbsp; **[Wiring](#-wiring)** &nbsp;·&nbsp; **[Build the box](#-build-the-box)** &nbsp;·&nbsp; **[Fix a problem](#-something-not-working)** &nbsp;·&nbsp; **[API](#-reference)**

</div>

---

## ✨ What it does

| | |
| :--- | :--- |
| 💡 **Switches 4 things** | Main light, fairy light, fan and backlight, each on its own relay |
| ❄️ **Controls a normal AC** | Copies the remote over infrared: power, temperature, mode, fan, swing, eco and timer |
| 🌈 **Controls an LED strip** | Color, brightness, effects and a sleep timer |
| 🔁 **Alternates AC and fan** | Swaps between them on a schedule you set |
| ⚡ **Survives power cuts** | Remembers every relay, and stops the LED strip turning itself on when power returns |
| 👏 **Listens for claps** | An optional double-clap switch that ignores coins, taps and doors |
| 🖥️ **Powers your computers** | Turn a PC or laptop on, off or restart it from the same place |

## 🧠 How it works

```mermaid
flowchart LR
    A["📱 Apple Home<br/>Home Assistant<br/>or a web link"] -->|Wi-Fi or LAN| B["🐧 Linux server<br/>ac_proxy.py"]
    B ==>|USB cable| C["🔲 ESP32"]
    C -->|relays| D["💡 Lights and fan"]
    C -->|infrared| E["❄️ AC and LED strip"]
```

1. You tap a button on your phone.
2. The server gets the request and sends a short text command down the USB cable.
3. The ESP32 flips a relay or sends an infrared signal.

**Why a cable?** Earlier versions used Wi-Fi and kept dropping off the network. USB fixed that: commands take about 5 ms, there is nothing to reconnect, and the ESP32 is never exposed on your network.

<details>
<summary><strong>See the detailed, animated architecture</strong></summary>
<br/>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/system-architecture-dark.svg" />
  <img alt="Animated system architecture diagram" src="assets/system-architecture-light.svg" width="100%" />
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/control-flow-dark.svg" />
  <img alt="Animated control flow: relay toggle, failover, AC calibration and boot guard" src="assets/control-flow-light.svg" width="100%" />
</picture>

Download [`system-architecture.html`](docs/system-architecture.html) or [`control-flow.html`](docs/control-flow.html) and open it in a browser for the step-by-step version.

</details>

## 🚀 Quick start

**You need:** a Linux computer with Python 3, an ESP32 on a USB cable, and [`arduino-cli`](https://arduino.github.io/arduino-cli/) with the ESP32 boards and the `IRremoteESP8266` library.

**1. Put the firmware on the ESP32**

```bash
git clone https://github.com/ghassanelgendy/esp32-homekit.git
cd esp32-homekit
./flash_esp32_usb.sh
```

The script stops and restarts a user service called `ac-proxy`, and expects `arduino-cli` at the path set in `CLI=` near the top. Change that line to match your computer.

**2. Start the server**

```bash
pip install pyserial        # or: sudo apt install python3-serial
python3 -u ac_proxy.py
```

**3. Try it**

```bash
curl localhost:8880/lamp/main/on       # light on
curl localhost:8880/lamp/main/off      # light off
curl localhost:8880/lamps/status       # what is on right now
```

Heard a click? It works. 🎉

**4. Add it to Apple Home** *(optional)*

```bash
cp config.example.json homebridge_config/config.json
cp package.example.json homebridge_config/package.json
cp docker-compose.example.yml docker-compose.yml
docker compose up -d homebridge mosquitto
```

In `homebridge_config/config.json`, set your own `username` and `pin`, and replace `YOUR_ESP32_IP` with your server's address and port `8880`. Then scan the Homebridge code in the Home app.

## 🔌 Wiring

<p align="center">
  <img src="wiring_diagram.jpg" alt="Complete low-voltage wiring: ESP32, level converter, relay board, 5V supply and infrared modules" width="100%" />
</p>

| What | ESP32 pin |
| :--- | :--- |
| Relay 1, main light | `GPIO 25` |
| Relay 2, fairy light | `GPIO 26` |
| Relay 3, fan | `GPIO 33` |
| Relay 4, backlight | `GPIO 32` |
| AC infrared | `GPIO 27` |
| LED strip infrared | `GPIO 23` |
| Status light, on the board | `GPIO 2` |

The relays turn **on** when their pin goes **LOW**.

> [!IMPORTANT]
> **Give the relays their own 5V supply.** Each one draws about 70 to 90 mA, and USB often cannot run two at once. Remove the yellow `JD-VCC` jumper, feed `JD-VCC` from a separate 5V 2A or larger supply, and join only the grounds.

> [!CAUTION]
> The relay outputs carry **220V**. Unplug everything before touching them, and have an electrician do or check that side.

📎 **[See all 9 wiring charts](hardware/row-box/README.md#wiring)**, including 220V, one relay close up, and the link cable.

## 📦 Build the box

A modular wooden enclosure, cut on a CNC machine. Everything sits on plates that lift straight out, and a second power box bolts on when you want 8 relays.

| Inside, wired | Every part numbered |
| :---: | :---: |
| <img src="hardware/row-box/images/inside-wired.jpg" alt="Inside of the box from above, with wiring" /> | <img src="hardware/row-box/images/power-exploded.jpg" alt="Power box pulled apart with numbered parts" /> |

**[Open the full build guide](hardware/row-box/README.md)** for the shopping list, assembly steps, CNC files (DXF and SVG) and 3D models.

*Status: designed and checked in 3D, not built yet. Test your real parts on the [A4 test page](hardware/row-box/cutting/a4-test-page.pdf) before cutting.*

## 🩺 Something not working?

| What you see | Likely cause | Fix |
| :--- | :--- | :--- |
| A relay's red light turns on, but no click | Not enough power for the coil | Add the separate 5V supply |
| One relay works, two together do not | Same as above | Same as above |
| The app says "on", but nothing happened | The proxy shows the state you asked for, even if the command failed | Look at the `ac_proxy.py` output for a timeout or error |
| Nothing responds | The ESP32 was not found on USB | Run `ls /dev/ttyUSB* /dev/ttyACM*` and check the cable |
| "Permission denied" on the port | Your user cannot use serial ports | `sudo usermod -aG dialout $USER`, then log in again |
| AC shows the wrong temperature | Infrared is one-way, so it can drift | [Re-sync the AC](#re-sync-the-ac-temperature) |

### Re-sync the AC temperature

With the AC on, this goes to the top, then the bottom, then your temperature. The AC stops at its own limits, so both sides agree again.

```bash
for t in 34 16 24; do curl "localhost:8880/targetTemperature?value=$t"; sleep 10; done
```

Change `24` to the temperature you want.

## 🗂️ What is in this repo

| Part | What it is for | Files |
| :--- | :--- | :--- |
| **Firmware** | Runs on the ESP32 | [`firmware_usb/`](firmware_usb/firmware_usb.ino) |
| **Proxy** | Turns web requests into USB commands | [`ac_proxy.py`](ac_proxy.py) |
| **AC calibration** | Older script for the Wi-Fi version. Use the [re-sync steps](#re-sync-the-ac-temperature) instead | [`ac_hard_calibrate.py`](ac_hard_calibrate.py) |
| **Room PC bridge** | Lets the ESP32 plug into another computer instead | [`room_pc/`](room_pc) |
| **Computer power** | Turns PCs and laptops on and off | [`homelab_power_server.py`](homelab_power_server.py), [`linux_laptop_agent.py`](linux_laptop_agent.py), [`windows_agent_setup.py`](windows_agent_setup.py) |
| **iPhone 4S player** | An old iPhone reused as a music player | [`ipod_control_server.py`](ipod_control_server.py), [`iphone-player/`](iphone-player/index.html) |
| **Clap switch** | Double-clap detector | [`ac_clap_detector.c`](ac_clap_detector.c) |
| **Enclosure** | Guide, wiring charts, CNC files, 3D models | [`hardware/row-box/`](hardware/row-box) |
| **Old Wi-Fi sketches** | Kept for reference, not used | `homekit_full.ino`, `Oct.ino`, `newIp.ino`, `esp32_firmware/` |

## 📚 Reference

<details>
<summary><strong>Web API</strong>, port 8880</summary>

| Address | What it does |
| :--- | :--- |
| `/lamp/<name>/<on\|off>` | Switch `main`, `fairy`, `fan` or `backlight` |
| `/lamp/<name>/status` | `1` or `0` for one relay |
| `/lamps/status` | All four relays, as JSON |
| `/status` | AC state, as JSON |
| `/targetTemperature?value=<deg>` | Set the AC temperature |
| `/targetHeatingCoolingState?value=<n>` | AC mode: `0` off, `1` heat, `2` cool, `3` auto |
| `/calibrate?target=<deg>` | Save the temperature and send it to the AC again |
| `/ac_fan_swap/<on\|off\|status>` | Alternate between AC and fan |
| `/ac_fan_swap/duration?value=<pct>` | How long each swap lasts |
| `/led/<on\|off\|status\|mode\|speed>` | LED strip |
| `/led/<hue\|saturation\|brightness>?value=<n>` | LED strip color |

</details>

<details>
<summary><strong>USB commands</strong>, 115200 baud, one per line</summary>

| Command | Result |
| :--- | :--- |
| `PING` | `PONG` |
| `STATUS`, `LAMPS`, `LED` | Current state, as JSON |
| `SET lamp <name\|1-4> <1\|0\|on\|off>` | Switch a relay and remember it |
| `SET ac_temp <deg>` | Set the AC temperature and remember it |
| `SET ac_state <0-3> [1]` | Set the AC mode. A final `1` forces the power press |
| `SET led_power <1\|0>` | LED strip on or off |

</details>

<details>
<summary><strong>Running the ESP32 from another computer</strong></summary>
<br/>

If the server finds no ESP32 on its own USB ports, it forwards commands over the network to [`room_pc/esp_room_bridge.py`](room_pc/esp_room_bridge.py) on port `8882`. Install the bridge on that computer with [`install_room_bridge.sh`](room_pc/install_room_bridge.sh), and start the proxy with `ROOM_BRIDGE_URL` set to its address.

</details>

<details>
<summary><strong>How the clap switch tells claps from noise</strong></summary>
<br/>

It records at 16 kHz and looks for two loud, very short spikes close together. Speech is too long, and a single bang is not enough.

<p align="center"><img src="clap_waveform.jpg" alt="Waveform of a detected double clap" width="80%" /></p>

</details>

## 🔒 Private by design

- **No cloud:** everything runs on your own network.
- **No open router ports:** use Tailscale or a Cloudflare Tunnel to reach it from outside.
- **No Wi-Fi on the ESP32:** it only talks through the USB cable.

> [!NOTE]
> The proxy has no password, so anyone on your network can use it. Never expose port `8880` to the internet.
