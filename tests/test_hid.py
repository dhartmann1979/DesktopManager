from desktopmanager.core.hid import HidNode, enumerate_nodes, parse_descriptor

# Von einer echten VT0 Pro 4K (24ae:1225) am Empfänger und einem Lightspeed-Empfänger (046d:c547)
RAPOO = bytes.fromhex(
    "05010906a1018502050719e029e71500250175019508810295017508810395057501050819012905910295017503910395067508150026ff00"
    "050719002aff008100c0050c0901a101850419002a80031500268003950175108100c005010980a10185031981298315002501750195038102"
    "95058101c00600ff090ea10185ba7508951f150026ff000901810009019100c00600ff0902a10185bb75089506150026ff0009028100090291"
    "00c00600ff0902a10185bc75089509150026ff000902810009029100c0060bff0a0401a101150026ff007508953c852a096082020109619202"
    "010962b20201852b0965b20201170000008027ffffff7f75209504852c196629698102852d198a298d8102198e29919102c0")
RECEIVER = bytes.fromhex(
    "0600ff0901a101851095067508150026ff000901810009019100c00600ff0902a101851195137508150026ff000902810009029100c0")


def node(descriptor, **fields):
    return HidNode("/dev/hidraw0", 3, 0x24AE, 0x1225, "x", collections=tuple(parse_descriptor(descriptor)), **fields)


def test_echte_descriptoren():
    mouse = node(RAPOO)
    assert mouse.has(page=0xFF00, output=0xBA, input=0xBA)
    assert mouse.has(input=0xBB) and mouse.has(page=0xFF0B, feature=0x2B)
    assert not mouse.has(feature=0x08)
    receiver = node(RECEIVER)
    assert receiver.has(input=0x11, output=0x11) and not receiver.has(output=0xBA)


def test_unterknoten_des_empfaengers():
    assert not node(RECEIVER, sysfs="/sys/devices/x/0003:046D:C547.0004").behind_receiver
    assert node(RECEIVER, sysfs="/sys/devices/x/0003:046D:C547.0004/0003:046D:407C.000C").behind_receiver


def test_sysfs_wird_gelesen(tmp_path):
    for name, hid in (("hidraw3", "0003:000024AE:00001225"), ("hidraw4", "0003:00001234:00000001")):
        folder = tmp_path / name / "device"
        folder.mkdir(parents=True)
        (folder / "uevent").write_text(f"HID_ID={hid}\nHID_NAME=Rapoo Gaming Device\nHID_PHYS=usb-1/input1\n")
        (folder / "report_descriptor").write_bytes(RAPOO)
    found = enumerate_nodes(root=tmp_path)
    assert [(n.path, n.pid, n.phys) for n in found] == [("/dev/hidraw3", 0x1225, "usb-1/input1")]


def test_pci_adressen_sind_kein_empfaenger():
    """Pfade einer echten G915, am Kabel und am Empfänger"""
    usb = "/sys/devices/pci0000:00/0000:00:08.3/0000:c7:00.4/usb7/7-1/7-1.1/7-1.1.4/7-1.1.4:1.2"
    cable = HidNode("/dev/hidraw11", 3, 0x046D, 0xC33E, "G915", sysfs=f"{usb}/0003:046D:C33E.0014")
    receiver = HidNode("/dev/hidraw4", 3, 0x046D, 0xC547, "Logitech USB Receiver", sysfs=f"{usb}/0003:046D:C547.0005")
    child = HidNode("/dev/hidraw5", 3, 0x046D, 0x407C, "G915", sysfs=f"{usb}/0003:046D:C547.0005/0003:046D:407C.0006")
    assert [n.behind_receiver for n in (cable, receiver, child)] == [False, False, True]


def test_stand_aus_der_usb_beschreibung(tmp_path):
    from desktopmanager.core.hid import _revision

    folder = tmp_path / "usb1/1-2/1-2:1.1/0003:046D:C33E.0001"
    folder.mkdir(parents=True)
    assert _revision(folder) == ""
    for stored, shown in (("0904\n", "9.04"), ("0100\n", "1.00"), ("0012\n", "0.12"), ("kaputt", "")):
        (tmp_path / "usb1/1-2/bcdDevice").write_text(stored)
        assert _revision(folder) == shown
