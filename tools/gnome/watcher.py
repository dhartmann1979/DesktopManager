"""Ein Tray, das jedes Icon annimmt, wie es die Erweiterung AppIndicator tut. Nur für die Probe."""

from gi.repository import Gio, GLib

XML = """<node><interface name="org.kde.StatusNotifierWatcher"><method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
<method name="RegisterStatusNotifierHost"><arg type="s" direction="in"/></method>
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/><property name="ProtocolVersion" type="i" access="read"/>
<property name="RegisteredStatusNotifierItems" type="as" access="read"/></interface></node>"""
items = {}
bus = Gio.bus_get_sync(Gio.BusType.SESSION)


def called(_bus, sender, _path, _interface, method, values, call):
    if method == "RegisterStatusNotifierItem":
        name = values.unpack()[0]
        items[sender] = f"{sender}{name}" if name.startswith("/") else f"{name}/StatusNotifierItem"
    call.return_value(None)


def asked(_bus, _sender, _path, _interface, name):
    return {"IsStatusNotifierHostRegistered": GLib.Variant("b", True), "ProtocolVersion": GLib.Variant("i", 0),
            "RegisteredStatusNotifierItems": GLib.Variant("as", list(items.values()))}[name]


bus.register_object("/StatusNotifierWatcher", Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], called, asked, None)
bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", None, None, Gio.DBusSignalFlags.NONE,
                     lambda *signal: items.pop(signal[5].unpack()[0], None) if not signal[5].unpack()[2] else None)
Gio.bus_own_name_on_connection(bus, "org.kde.StatusNotifierWatcher", Gio.BusNameOwnerFlags.NONE, None, None)
GLib.MainLoop().run()
