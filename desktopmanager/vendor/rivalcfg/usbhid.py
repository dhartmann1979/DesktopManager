"""Ersatz für rivalcfg.usbhid ohne die Bibliothek hidapi"""

HID_REPORT_TYPE_OUTPUT = 0x02
HID_REPORT_TYPE_FEATURE = 0x03


def is_device_plugged(vendor_id, product_id):
    return False
