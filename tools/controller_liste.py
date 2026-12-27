"""Baut desktopmanager/data/controllers.json: Kennung -> Name, Art und Bild von Gamepads, Joysticks, Lenkrädern und 3D-Mäusen.

Quellen: Treiber xpad im Linux-Kernel (GPL-2.0-or-later), Gerätelisten von SDL (Zlib) und die Tabelle OWN hier unten.
Aufruf: python tools/controller_liste.py
"""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "desktopmanager/data/controllers.json"
XPAD = "https://raw.githubusercontent.com/torvalds/linux/master/drivers/input/joystick/xpad.c"
SDL = "https://raw.githubusercontent.com/libsdl-org/SDL/main/src/joystick/"

# Von Hand: Namen, wie sie die Hersteller schreiben. Kennungen aus hid-ids.h des Kernels, usb_ids.h von SDL und dev.c von spacenavd.
OWN = """
054c:0268 gamepad dualshock Sony DUALSHOCK 3
054c:05c4 gamepad dualshock Sony DUALSHOCK 4
054c:09cc gamepad dualshock Sony DUALSHOCK 4 (CUH-ZCT2)
054c:0ba0 gamepad dualshock Sony DUALSHOCK 4 am USB-Funkadapter
054c:0ce6 gamepad dualsense Sony DualSense
054c:0df2 gamepad dualsense Sony DualSense Edge
054c:03d5 gamepad gamepad Sony PlayStation Move
054c:042f gamepad gamepad Sony PlayStation Move Navigation
057e:0306 gamepad gamepad Nintendo Wii-Fernbedienung
057e:0330 gamepad gamepad Nintendo Wii-Fernbedienung Plus
057e:0337 gamepad gamepad Nintendo GameCube-Adapter
057e:2006 gamepad joycon Nintendo Joy-Con (L)
057e:2007 gamepad joycon Nintendo Joy-Con (R)
057e:2008 gamepad joycon Nintendo Joy-Con-Paar
057e:2009 gamepad switchpro Nintendo Switch Pro Controller
057e:200e gamepad joycon Nintendo Joy-Con-Aufladehalterung
057e:2017 gamepad retro Nintendo SNES-Controller
057e:2019 gamepad gamepad Nintendo 64-Controller
057e:201e gamepad retro SEGA Mega Drive Control Pad
057e:2066 gamepad joycon Nintendo Joy-Con 2 (R)
057e:2067 gamepad joycon Nintendo Joy-Con 2 (L)
057e:2069 gamepad switchpro Nintendo Switch 2 Pro Controller
057e:2073 gamepad gamepad Nintendo GameCube-Controller für Switch 2
045e:028e gamepad xbox Microsoft Xbox 360 Controller
045e:028f gamepad xbox Microsoft Xbox 360 Controller
045e:0291 gamepad xbox Microsoft Xbox 360 Controller am Funk-Empfänger
045e:02a1 gamepad xbox Microsoft Xbox 360 Controller am Funk-Empfänger
045e:0719 gamepad xbox Microsoft Xbox 360 Controller am Funk-Empfänger
045e:02d1 gamepad xbox Microsoft Xbox One Controller
045e:02dd gamepad xbox Microsoft Xbox One Controller
045e:02e0 gamepad xbox Microsoft Xbox One S Controller
045e:02e3 gamepad xbox Microsoft Xbox Elite Controller
045e:02ea gamepad xbox Microsoft Xbox One S Controller
045e:02fd gamepad xbox Microsoft Xbox One S Controller
045e:0b00 gamepad xbox Microsoft Xbox Elite Controller Series 2
045e:0b05 gamepad xbox Microsoft Xbox Elite Controller Series 2
045e:0b22 gamepad xbox Microsoft Xbox Elite Controller Series 2
045e:0b0a gamepad gamepad Microsoft Xbox Adaptive Controller
045e:0b0c gamepad gamepad Microsoft Xbox Adaptive Controller
045e:0b12 gamepad xbox Microsoft Xbox Wireless Controller (Series X|S)
045e:0b13 gamepad xbox Microsoft Xbox Wireless Controller (Series X|S)
045e:0b20 gamepad xbox Microsoft Xbox One S Controller
045e:02a2 wheel wheel Microsoft Xbox 360 Wireless Racing Wheel
045e:001b joystick joystick Microsoft SideWinder Force Feedback 2
045e:0038 joystick joystick Microsoft SideWinder Precision 2
28de:1102 gamepad steam Valve Steam Controller
28de:1142 gamepad steam Valve Steam Controller am Funk-Empfänger
28de:1205 gamepad steam Valve Steam Deck
28de:1302 gamepad steam Valve Steam Controller (2026)
28de:1303 gamepad steam Valve Steam Controller (2026)
28de:1304 gamepad steam Valve Steam Controller (2026) am Funk-Empfänger
28de:1305 gamepad steam Valve Steam Controller (2026) am Funk-Empfänger
0955:7210 gamepad gamepad NVIDIA SHIELD Controller (2015)
0955:7214 gamepad gamepad NVIDIA SHIELD Controller
18d1:9400 gamepad gamepad Google Stadia Controller
1949:0419 gamepad gamepad Amazon Luna Controller
046d:c211 gamepad gamepad Logitech Cordless RumblePad
046d:c216 gamepad gamepad Logitech Dual Action
046d:c218 gamepad gamepad Logitech RumblePad 2
046d:c219 gamepad gamepad Logitech Cordless RumblePad 2
046d:c21d gamepad gamepad Logitech F310
046d:c21e gamepad gamepad Logitech F510
046d:c21f gamepad gamepad Logitech F710
046d:c215 joystick joystick Logitech Extreme 3D Pro
046d:c283 joystick joystick Logitech WingMan Force 3D
046d:c286 joystick joystick Logitech Force 3D Pro
046d:c287 joystick hotas Logitech Flight System G940
046d:c24f wheel wheel Logitech G29
046d:c260 wheel wheel Logitech G29 (PS4-Modus)
046d:c261 wheel wheel Logitech G920 (Startmodus)
046d:c262 wheel wheel Logitech G920
046d:c266 wheel wheel Logitech G923
046d:c267 wheel wheel Logitech G923 (PS4-Modus)
046d:c268 wheel wheel Logitech G PRO Racing Wheel
046d:c269 wheel wheel Logitech G PRO Racing Wheel (PS-Modus)
046d:c26d wheel wheel Logitech G923 für Xbox (Startmodus)
046d:c26e wheel wheel Logitech G923 für Xbox
046d:c272 wheel wheel Logitech G PRO Racing Wheel für Xbox
046d:c293 wheel wheel Logitech WingMan Formula Force GP
046d:c294 wheel wheel Logitech Driving Force
046d:c295 wheel wheel Logitech MOMO Force
046d:c298 wheel wheel Logitech Driving Force Pro
046d:c299 wheel wheel Logitech G25
046d:c29a wheel wheel Logitech Driving Force GT
046d:c29b wheel wheel Logitech G27
046d:ca03 wheel wheel Logitech MOMO Racing
046d:ca04 wheel wheel Logitech Formula Vibration Feedback Wheel
046d:c603 spacemouse spacemouse 3Dconnexion SpaceMouse Plus XT
046d:c605 spacemouse spacemouse 3Dconnexion CADman
046d:c606 spacemouse spacemouse 3Dconnexion SpaceMouse Classic
046d:c621 spacemouse spacemouse 3Dconnexion Spaceball 5000
046d:c623 spacemouse spacemouse 3Dconnexion SpaceTraveler
046d:c625 spacemouse spacemouse 3Dconnexion SpacePilot
046d:c626 spacemouse spacemouse 3Dconnexion SpaceNavigator
046d:c627 spacemouse spacemouse 3Dconnexion SpaceExplorer
046d:c628 spacemouse spacemouse 3Dconnexion SpaceNavigator for Notebooks
046d:c629 spacemouse spacemouse 3Dconnexion SpacePilot Pro
046d:c62b spacemouse spacemouse 3Dconnexion SpaceMouse Pro
256f:c62e spacemouse spacemouse 3Dconnexion SpaceMouse Wireless
256f:c62f spacemouse spacemouse 3Dconnexion SpaceMouse Wireless am Funk-Empfänger
256f:c631 spacemouse spacemouse 3Dconnexion SpaceMouse Pro Wireless
256f:c632 spacemouse spacemouse 3Dconnexion SpaceMouse Pro Wireless am Funk-Empfänger
256f:c633 spacemouse spacemouse 3Dconnexion SpaceMouse Enterprise
256f:c635 spacemouse spacemouse 3Dconnexion SpaceMouse Compact
256f:c636 spacemouse spacemouse 3Dconnexion SpaceMouse Module
256f:c638 spacemouse spacemouse 3Dconnexion SpaceMouse Pro Wireless BT
256f:c63a spacemouse spacemouse 3Dconnexion SpaceMouse Wireless BT
256f:c652 spacemouse spacemouse 3Dconnexion Universal-Empfänger
044f:0402 joystick joystick Thrustmaster HOTAS Warthog Joystick
044f:0404 throttle throttle Thrustmaster HOTAS Warthog Schubregler
044f:b108 joystick hotas Thrustmaster T.Flight Hotas X
044f:b10a joystick joystick Thrustmaster T.16000M
044f:b687 throttle throttle Thrustmaster TWCS Schubregler
044f:b679 pedals pedals Thrustmaster TFRP Ruderpedale
044f:b68f pedals pedals Thrustmaster T.Pendular Rudder
044f:b65e wheel wheel Thrustmaster T500 RS
044f:b664 wheel wheel Thrustmaster TX (Startmodus)
044f:b669 wheel wheel Thrustmaster TX
044f:b66d wheel wheel Thrustmaster T300 RS (PS4-Modus)
044f:b66e wheel wheel Thrustmaster T300 RS
044f:b66f wheel wheel Thrustmaster T300 RS (Advanced-Modus)
044f:b677 wheel wheel Thrustmaster T150
044f:b67f wheel wheel Thrustmaster TMX
044f:b691 wheel wheel Thrustmaster TS-XW (Startmodus)
044f:b692 wheel wheel Thrustmaster TS-XW
044f:b696 wheel wheel Thrustmaster T248
068e:0051 yoke yoke CH Products Eclipse Yoke
068e:00ff yoke yoke CH Products Flight Sim Yoke
068e:00f1 throttle throttle CH Products Pro Throttle
068e:00f2 pedals pedals CH Products Pro Pedals
068e:00f3 joystick joystick CH Products Fighterstick
068e:00f4 joystick joystick CH Products Combatstick
06a3:0255 joystick hotas Saitek X52
06a3:075c joystick hotas Saitek X52
06a3:0762 joystick hotas Saitek X52 Pro
06a3:0b6a joystick hotas Saitek X-65F
06a3:0763 pedals pedals Saitek Pro Flight Rudder Pedals
0738:2221 joystick joystick Saitek X-56 Rhino Stick
0738:a221 throttle throttle Saitek X-56 Rhino Schubregler
10f5:7084 joystick joystick Turtle Beach VelocityOne Flightstick
10f5:7085 throttle throttle Turtle Beach VelocityOne Schubregler
10f5:7077 wheel wheel Turtle Beach VelocityOne Race
231d:0126 joystick joystick VKB Gunfighter Mk.III (rechts)
231d:0127 joystick joystick VKB Gunfighter Mk.III (links)
231d:0200 joystick joystick VKB Gladiator NXT EVO
3344:4391 joystick joystick VIRPIL VPC Constellation Stick (rechts)
3344:8390 joystick joystick VIRPIL VPC Constellation Stick (links)
3344:0196 throttle throttle VIRPIL VPC VMAX Prime Schubregler
11ff:a701 handbrake handbrake PXN HB S Handbremse
11ff:3245 wheel wheel PXN V10
11ff:1212 wheel wheel PXN V12
11ff:1112 wheel wheel PXN V12 Lite
11ff:1211 wheel wheel PXN V12 Lite
36e6:400f wheel wheel PXN VD6
11ff:0511 wheel wheel PXN V900
346e:0000 wheel wheel MOZA R16/R21
346e:0010 wheel wheel MOZA R16/R21
346e:0002 wheel wheel MOZA R9
346e:0012 wheel wheel MOZA R9
346e:0004 wheel wheel MOZA R5
346e:0014 wheel wheel MOZA R5
346e:0005 wheel wheel MOZA R3
346e:0015 wheel wheel MOZA R3
346e:0006 wheel wheel MOZA R12
346e:0016 wheel wheel MOZA R12
1209:ffb0 wheel wheel OpenFFBoard
0e6f:0109 gamepad gamepad PDP Versus Fighting Pad
0483:a355 wheel wheel VRS DirectForce Pro
0eb7:0001 wheel wheel Fanatec ClubSport Wheel Base V2
0eb7:0004 wheel wheel Fanatec ClubSport Wheel Base V2.5
0eb7:0005 wheel wheel Fanatec CSL Elite Wheel Base+ (PS4)
0eb7:0006 wheel wheel Fanatec Podium Wheel Base DD1
0eb7:0007 wheel wheel Fanatec Podium Wheel Base DD2
0eb7:0020 wheel wheel Fanatec CSL DD / GT DD Pro
0eb7:0e03 wheel wheel Fanatec CSL Elite Wheel Base
2dc8:5006 gamepad retro 8BitDo M30
2dc8:0651 gamepad retro 8BitDo M30
2dc8:6000 gamepad retro 8BitDo SF30 Pro
2dc8:6100 gamepad retro 8BitDo SF30 Pro
2dc8:6001 gamepad retro 8BitDo SN30 Pro
2dc8:6101 gamepad retro 8BitDo SN30 Pro
2dc8:6003 gamepad gamepad 8BitDo Pro 2
2dc8:6006 gamepad gamepad 8BitDo Pro 2
2dc8:6009 gamepad gamepad 8BitDo Pro 3
2dc8:6011 gamepad gamepad 8BitDo Ultimate 2
2dc8:6012 gamepad gamepad 8BitDo Ultimate 2 Wireless
2dc8:301b gamepad gamepad 8BitDo Ultimate 2C Wireless
2dc8:301c gamepad gamepad 8BitDo Ultimate 2C Wireless
2dc8:301d gamepad gamepad 8BitDo Ultimate 2C Wired
2dc8:202f gamepad gamepad 8BitDo Ultimate 3-mode
2dc8:2067 gamepad gamepad 8BitDo Ultimate 3C+
1532:1000 gamepad dualshock Razer Raiju
1532:1007 gamepad dualshock Razer Raiju Tournament Edition
1532:1004 gamepad dualshock Razer Raiju Ultimate
1532:100b gamepad dualsense Razer Wolverine V2 Pro
"""

ARCADE = r"arcade|fight ?stick|fighting stick|\bstick\b|leverless|brawlstick|\bTE\b|\bTE2|soulcal"
FORMS = {"PS3": "dualshock", "PS4": "dualshock", "PS5": "dualsense", "XBox360": "xbox", "XBoxOne": "xbox", "SwitchPro": "switchpro",
         "SwitchInputOnly": "switchpro", "SwitchJoyConLeft": "joycon", "SwitchJoyConRight": "joycon", "Steam": "steam"}


def fetch(address: str) -> str:
    with urllib.request.urlopen(address, timeout=30) as reply:
        return reply.read().decode()


def tidy(name: str) -> str:
    name = re.sub(r"\((unverified|legacy|active mode)\)|-? ?\*.*?\*|, Inc\.|\bInc\.|Hori Co\.", "", name, flags=re.IGNORECASE)
    for wrong, right in (("X-Box", "Xbox"), ("ThrustMaster", "Thrustmaster"), ("Mad Cats", "Mad Catz"), ("MadCatz", "Mad Catz"), ("HORI ", "Hori "), ("fox Xbox", "for Xbox")):
        name = name.replace(wrong, right)
    name = re.sub(r" in (PC|PS\d|Switch) Mode$", r" (\1-Modus)", name)
    return " ".join(name.split()).strip(" -")


def branded(key: str, name: str) -> str:
    """Manche Einträge der Listen nennen nur das Modell"""
    brand = {"0f0d": "Hori", "0738": "Mad Catz", "1bad": "Mad Catz"}.get(key[:4], "")
    return f"{brand} {name}" if brand and name and not re.search("Hori|Mad ?Catz|Saitek|Harmonix|Razer|Ion", name) else name


def main() -> None:
    found: dict[str, list[str]] = {}
    for vid, pid, kind in re.findall(r"MAKE_CONTROLLER_ID\( 0x(\w{4}), 0x(\w{4}) \), k_eControllerType_(\w+?)(?:Controller)?,", fetch(SDL + "controller_list.h")):
        found[f"{vid}:{pid}".lower()] = ["", "gamepad", FORMS.get(kind, "gamepad")]
    for vid, pid, name in re.findall(r'\{ 0x(\w{4}), 0x(\w{4}), "([^"]+)"', fetch(XPAD)):
        if vid in ("ffff", "0000") or re.search("wooting|keyzen", name, re.IGNORECASE):  # Tastaturen mit Gamepad-Modus
            continue
        kind = "wheel" if re.search("wheel", name, re.IGNORECASE) else "arcade" if re.search(ARCADE, name, re.IGNORECASE) and "Onza" not in name else "gamepad"
        kind = "joystick" if "Aviator" in name else kind
        form = {"arcade": "arcade", "wheel": "wheel", "joystick": "joystick"}.get(kind) or found.get(f"{vid}:{pid}".lower(), ["", "", "xbox"])[2]
        found[f"{vid}:{pid}".lower()] = [tidy(name), kind, "gamepad" if kind == "gamepad" and re.search("8BitDo|Logitech|guitar|drum|dance|azeron", name, re.IGNORECASE) else form]
    lists = fetch(SDL + "SDL_joystick.c")
    for word, kind in (("arcadestick", "arcade"), ("flightstick", "joystick"), ("throttle", "throttle"), ("wheel", "wheel")):
        block = re.search(rf"initial_{word}_devices\[\] = \{{(.*?)\n\}};", lists, re.DOTALL)[1]
        for vid, pid, name in re.findall(r"MAKE_VIDPID\(0x(\w{4}), 0x(\w{4})\), *// *(.+)", block):
            key = f"{vid}:{pid}".lower()
            found[key] = [found.get(key, [""])[0] or tidy(re.sub(r" \((also|including|CSR|Turbo).*", "", name)), kind, kind]
    for key, value in found.items():
        value[0] = branded(key, value[0])
    for line in OWN.strip().splitlines():
        key, kind, form, name = line.split(" ", 3)
        found[key] = [name, kind, form]
    block = re.search(r"initial_blacklist_devices\[\] = \{(.*?)\n\};", lists, re.DOTALL)[1] + re.search(r"initial_rog_gamepad_mice\[\] = \{(.*?)\n\};", lists, re.DOTALL)[1]
    ignored = sorted({f"{vid}:{pid}".lower() for vid, pid in re.findall(r"MAKE_VIDPID\(0x(\w{4}), 0x(\w{4})\)", block)})
    for key in ignored:
        found.pop(key, None)
    lines = ",\n".join(f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)}" for key, value in sorted(found.items()))
    TARGET.write_text(f'{{\n "ignored": {json.dumps(ignored)},\n "models": {{\n{lines}\n }}\n}}\n')
    print(len(found), "Modelle,", len(ignored), "ausgeschlossen")


if __name__ == "__main__":
    main()
