#!/usr/bin/env python3
"""Request documented FASTBOOT mode on the lab UFI, only after READY."""
import time, usb.core, usb.util
end=time.monotonic()+35
seen=set()
while time.monotonic()<end:
    for x in usb.core.find(find_all=True,idVendor=0xe8d,idProduct=0x2000):
        if x.bus!=1 or list(x.port_numbers)!=[2,3,2] or x.address in seen:continue
        seen.add(x.address)
        print('PRELOADER_DEVICE',x.address,flush=True)
        iface=None
        try:
            for i in x.get_active_configuration():
                if {e.bEndpointAddress for e in i}>={1,0x81}:iface=i.bInterfaceNumber;break
            if iface is None:continue
            if x.is_kernel_driver_active(iface):x.detach_kernel_driver(iface)
            usb.util.claim_interface(x,iface)
            until=time.monotonic()+2
            while time.monotonic()<until:
                try:b=bytes(x.read(0x81,64,timeout=200))
                except usb.core.USBTimeoutError:continue
                print('RX',b.hex(),repr(b),flush=True)
                if b==b'READY':
                    assert x.write(1,b'FASTBOOT',timeout=300)==8
                    print('FASTBOOT_REQUEST_SENT',flush=True)
                    for _ in range(8):
                        b=bytes(x.read(0x81,64,timeout=300));print('REPLY',repr(b),flush=True)
                        if b==b'TOOBTSAF':
                            print('FASTBOOT_ACK_CONFIRMED',flush=True)
                            try:x.write(1,b'DISCONNECT',timeout=300)
                            except usb.core.USBError as e:print('DISCONNECT_AFTER_ACK',str(e),flush=True)
                            raise SystemExit(0)
                        if b!=b'READY':raise SystemExit('Unexpected reply; stop')
        except usb.core.USBError as e:print('USB_ERROR',str(e),flush=True)
        finally:
            if iface is not None:
                try:usb.util.release_interface(x,iface)
                except usb.core.USBError:pass
            usb.util.dispose_resources(x)
    time.sleep(.025)
raise SystemExit('No confirmed FASTBOOT acknowledgement')
