"""Ordnet jedem gefundenen Knoten den passenden Worker zu und nennt Geräte, die nur angezeigt werden."""

from __future__ import annotations

from . import (
    apex,
    asus,
    beyer,
    brands,
    corsair,
    headsets,
    hidpp,
    hxsj,
    kludge,
    lcd,
    nari,
    rapoo,
    ratbag,
    razer,
    razer_ble,
    redragon,
    redragon_radio,
    rescue,
    roccat,
    saiggi,
    sharkoon,
    sinowealth,
)
from .hid import VID_LOGITECH, VID_RAPOO, VID_RAZER, HidNode
from .panel import PanelWorker
from .workers import READ_ONLY, LogitechWorker, RapooWorker, RazerWorker, Worker, kind_of, slug

STUCK = "Dieses Gerät wartet auf eine Firmware und lässt sich so nicht benutzen. Unter „Einstellungen“ bei „Updates“ kannst du es retten."
WAITING = "Diese Tastatur wartet auf eine Firmware. Zieh das Kabel ab und steck es wieder an. Hilft das nicht, findest du sie unter „Einstellungen“ bei „Updates“."
VID_STEELSERIES, = brands.BRANDS["steelseries"].vids  # der Katalog dahinter wird nur geladen, wenn so ein Gerät da ist


def create_worker(manager, node: HidNode, nodes: list[HidNode]) -> Worker | None:
    """Der passende Worker für einen Knoten oder None, wenn der Knoten nichts zu bieten hat."""
    if headsets.served(node, nodes):
        return headsets.worker_for(manager, node, nodes)
    if node.vid == VID_RAPOO:
        return _rapoo_worker(manager, node, nodes)
    if razer_ble.served(node):
        return razer_ble.BlueWorker(manager, node)
    if nari.served(node):
        return nari.worker_for(manager, node)
    if node.vid == VID_RAZER:
        model = razer.catalog().get(node.pid)
        if model is None or not model.configurable or node.interface != model.index:
            return None
        return RazerWorker(manager, node, model)
    if node.vid == VID_STEELSERIES and node.pid in apex.MODELS:
        return apex.ApexWorker(manager, node) if apex.usable(node) else None
    if node.vid == asus.VID:
        return _asus_worker(manager, node)
    if node.vid == VID_STEELSERIES:
        return _steelseries_worker(manager, node)
    if node.vid == redragon.VID and node.pid in redragon.MODELS:
        if not node.has(page=redragon.PAGE, feature=redragon.REPORT):
            return None
        name = redragon.MODELS[node.pid].name
        return PanelWorker(manager, node, lambda port, memory: redragon.RedragonMouse(port, memory, node.pid),
                           device_id="redragon-" + slug(name), vendor="redragon", kind="mouse", name=f"Redragon {name}", link="cable")
    if (node.vid, node.pid) in redragon_radio.KINDS:
        return redragon_radio.worker_for(manager, node, nodes)
    if (node.vid, node.pid) in sharkoon.MODELS:
        return sharkoon.worker_for(manager, node)
    if (node.vid, node.pid) == (hxsj.VID, hxsj.PID):
        return hxsj.worker_for(manager, node)
    if (node.vid, node.pid) == (kludge.VID, kludge.PID):
        return kludge.worker_for(manager, node)
    if node.vid == kludge.VID and node.pid in kludge.RADIO_PIDS:
        return kludge.radio_for(manager, node)
    if (node.vid, node.pid) in ratbag.MODELS:
        return _ratbag_worker(manager, node, nodes)
    if model := roccat.model_of(node.vid, node.pid):
        return _roccat_worker(manager, node, nodes, model)
    if node.vid == corsair.VID:
        return corsair.worker_for(manager, node)
    if node.vid in brands.BRANDS["beyerdynamic"].vids and node.pid in beyer.SENDERS:
        return beyer.SenderWorker(manager, node)
    if node.vid in brands.BRANDS["beyerdynamic"].vids and node.pid in beyer.ADAPTERS:
        return beyer.BeyerWorker(manager, node) if node.has(input=0x55) else None
    if node.pid in brands.TM025_PIDS and node.vid in brands.BRANDS["saiggi"].vids:
        return _saiggi_worker(manager, node, nodes)
    if node.vid == VID_LOGITECH and node.pid in lcd.MODELS:
        return lcd.LcdWorker(manager, node) if lcd.usable(node) else None
    if node.vid != VID_LOGITECH or node.behind_receiver or not (node.has(output=hidpp.LONG) and node.has(input=hidpp.LONG)):
        return None
    children = [n for n in nodes if n.behind_receiver and n.phys.startswith(node.phys + ":")] if node.phys else []
    return LogitechWorker(manager, node, children)


def _rapoo_worker(manager, node: HidNode, nodes: list[HidNode]) -> Worker | None:
    model = rapoo.find_model(node.pid)
    if model and model.configurable:
        usable = node.has(output=0xBA) or node.has(feature=0x08, page=0xFF00)
        return RapooWorker(manager, node, model) if usable else None
    # Bei allen anderen nur zuhören: Report BB und 07 enthalten den Akkustand
    if not (node.has(input=0xBB) or node.has(input=0x07, page=0xFF00)):
        return None
    family = [n for n in nodes if n.vid == node.vid and n.pid == node.pid and n.place == node.place]
    kind = "mouse" if model else next((k for k in map(kind_of, family) if k != "other"), "other")
    name = model.name if model else unknown_name(node)
    return RapooWorker(manager, node, model or rapoo.unknown_model(node.pid, name), kind)


def unknown_name(node: HidNode) -> str:
    vendor = brands.of(node.vid, node.pid, node.name)
    return brands.strip(vendor, node.name) or f"Gerät {node.pid:04x}"


def _steelseries_worker(manager, node: HidNode) -> Worker | None:
    from . import steelseries

    profile = steelseries.profile(node.pid)
    if profile is None or node.interface != profile["endpoint"]:
        return None
    name = steelseries.name(node.pid)
    return PanelWorker(
        manager, node, lambda port, memory: steelseries.SteelSeriesMouse(port, memory, node.pid),
        device_id="steelseries-" + slug(name), vendor="steelseries", kind="mouse", name=f"SteelSeries {name}",
        link="radio" if steelseries.wireless(node.pid) else "cable",
    )


def _roccat_worker(manager, node: HidNode, nodes: list[HidNode], model) -> Worker | None:
    family = [n for n in nodes if (n.vid, n.pid, n.place) == (node.vid, node.pid, node.place)]
    if node is not roccat.control_node(model, family):
        return None
    board = isinstance(model, roccat.Board)
    light = roccat.light_node(model, family) if board else None
    if board and light is None:
        return None
    vendor = "roccat" if node.vid == roccat.ROCCAT else "turtlebeach"
    return PanelWorker(
        manager, node, lambda port, memory: roccat.build(port, memory, model, light.open() if light else None),
        device_id=f"{vendor}-{slug(model.name)}", vendor=vendor, kind="keyboard" if board else "mouse",
        name=f"{brands.title(vendor)} {model.name}", link="radio" if not board and model.wireless else "cable",
    )


def _ratbag_worker(manager, node: HidNode, nodes: list[HidNode]) -> Worker | None:
    family = [n for n in nodes if (n.vid, n.pid, n.place) == (node.vid, node.pid, node.place)]
    if node.path != min(n.path for n in family):
        return None
    vendor = brands.of(node.vid, node.pid, node.name)
    name = f"{brands.title(vendor)} {ratbag.MODELS[node.vid, node.pid] or unknown_name(node)}".strip()
    return PanelWorker(manager, node, lambda port, memory: ratbag.RatbagMouse(port, memory, node.vid, node.pid),
                       device_id=f"{vendor}-{node.pid:04x}" if vendor != "other" else f"{node.vid:04x}-{node.pid:04x}",
                       vendor=vendor, kind=next((k for k in map(kind_of, family) if k != "other"), "mouse"), name=name, link="cable")


def _asus_worker(manager, node: HidNode) -> Worker | None:
    if node.pid == asus.OMNI:
        if node.interface != 2:
            return None
        model, name, device_id, link = None, "ASUS Omni-Empfänger", "asus-omni", "radio"
    else:
        model = asus.find(node.pid, node.name)
        if model is None or node.interface != model.interface:
            return None
        name, device_id = f"ASUS {model.title}", "asus-" + slug(model.title)
        link = "radio" if model.wireless and "(Wired)" not in model.name else "cable"
    return PanelWorker(manager, node, lambda port, memory: asus.AsusMouse(port, memory, model),
                       device_id=device_id, vendor="asus", kind="mouse", name=name, link=link)
def _steelseries_name(pid: int) -> str:
    from . import steelseries

    return steelseries.name(pid) if steelseries.profile(pid) else ""


def _saiggi_worker(manager, node: HidNode, nodes: list[HidNode]) -> Worker | None:
    if not node.has(page=saiggi.PAGE, feature=0x06):
        return None
    other = next((n for n in nodes if (n.vid, n.pid, n.place) == (node.vid, node.pid, node.place)
                  and n is not node and n.has(page=saiggi.PAGE, input=0x04)), None)
    split = other is not None and not node.has(page=saiggi.PAGE, input=0x04)
    return PanelWorker(
        manager, node, lambda port, memory: saiggi.Tm025(port, memory, other.open() if split else None),
        device_id="saiggi-tm-025", vendor="saiggi", kind="mouse", name="Saiggi TM-025", link="radio",
    )


def passive_states(nodes: list[HidNode], served: set[tuple[int, int]]) -> list[dict]:
    """Geräte ohne eigenen Worker: erkannt und angezeigt, aber nicht angesprochen."""
    groups: dict[tuple[int, int], list[HidNode]] = {}
    for node in nodes:
        if (node.vid, node.pid) not in served and not node.behind_receiver:
            groups.setdefault((node.vid, node.pid), []).append(node)
    found = []
    for (vid, pid), members in groups.items():
        node = members[0]
        if rescue.stuck(node):
            found.append({
                "id": f"razer-{pid:04x}", "vendor": "razer", "kind": "other", "name": "Razer-Gerät im Bootloader", "access": True, "online": True,
                "configurable": False, "battery": None, "firmware": "", "error": STUCK, "caps": {}, "settings": {},
                "usb": f"{vid:04x}:{pid:04x}", "link": "cable",
            })
            continue
        if sinowealth.stuck(node):
            found.append({
                "id": f"{vid:04x}-{pid:04x}", "vendor": "other", "kind": "keyboard", "name": "Tastatur im Bootloader", "access": True, "online": True,
                "configurable": False, "battery": None, "firmware": "", "error": WAITING, "caps": {}, "settings": {},
                "usb": f"{vid:04x}:{pid:04x}", "link": "cable",
            })
            continue
        if vid == VID_LOGITECH and "receiver" in node.name.lower():
            continue
        known = rapoo.find_model(pid) if vid == VID_RAPOO else razer.catalog().get(pid) if vid == VID_RAZER else None
        vendor = brands.of(vid, pid, node.name)
        kind = next((k for k in map(kind_of, members) if k != "other"), "other")
        if known:
            kind = known.kind if vid == VID_RAZER else "mouse"
        elif vendor == "beyerdynamic":
            kind = "headset"
        elif kind == "other" and vid not in (VID_RAPOO, VID_LOGITECH, VID_RAZER):
            continue  # Lüftersteuerungen, Netzteile und Mainboards derselben Hersteller
        name = known.name if known else _steelseries_name(pid) if vid == VID_STEELSERIES else beyer.CABLES.get(pid, "") if vendor == "beyerdynamic" else ""
        name = name or unknown_name(node)
        adapter = vendor == "beyerdynamic" and beyer.adapter(node.name)
        found.append({
            "id": f"{vendor}-{pid:04x}" if vendor != "other" else f"{vid:04x}-{pid:04x}", "vendor": vendor, "kind": kind,
            "name": f"{brands.title(vendor)} {name}".strip(), "access": True, "online": True,
            "configurable": False, "battery": None, "firmware": "", "error": beyer.DONGLE if adapter else beyer.PLAIN if vendor == "beyerdynamic" else READ_ONLY, "caps": {}, "settings": {},
            "usb": f"{vid:04x}:{pid:04x}", "link": "bluetooth" if node.bluetooth else "radio" if adapter else "cable",
        })
    return found
