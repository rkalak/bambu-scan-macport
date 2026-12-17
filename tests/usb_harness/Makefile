CC_PE := x86_64-w64-mingw32-gcc
DDK_INC := $(shell $(CC_PE) -print-sysroot)/x86_64-w64-mingw32/include/ddk

# Same libusb release (1.0.30, nano 12037) that scan_device.dll / sss_io.dll link statically.
LIBUSB_VER    := 1.0.30
LIBUSB_SHA256 := 2ae28adb0bb9558c86135c4e1c11b320b0805461e207a64a6e520a114094bf07
LIBUSB_TGZ    := build/libusb-$(LIBUSB_VER).tar.gz
LIBUSB_DIR    := build/libusb-$(LIBUSB_VER)/libusb

LIBUSB_SRC := core.c descriptor.c hotplug.c io.c strerror.c sync.c \
	os/events_windows.c os/threads_windows.c os/windows_common.c os/windows_usbdk.c os/windows_winusb.c

.PHONY: all clean

all: build/usb_probe.exe

build/hub_poll_test.exe: hub_poll_test.c
	mkdir -p build
	$(CC_PE) -O2 -std=gnu11 -Wall -Wextra -Werror $< -o $@

build/pdo_lock_test.exe: pdo_lock_test.c ../../wine-dlls/wineusb/pdo_lock.h
	mkdir -p build
	$(CC_PE) -O2 -std=gnu11 -Wall -Wextra -Werror -I$(DDK_INC) $< -lntoskrnl -lntdll -o $@

$(LIBUSB_DIR)/core.c:
	mkdir -p build
	curl -sSfL -o $(LIBUSB_TGZ) https://github.com/libusb/libusb/archive/refs/tags/v$(LIBUSB_VER).tar.gz
	echo "$(LIBUSB_SHA256)  $(LIBUSB_TGZ)" | shasum -a 256 -c -
	tar xzf $(LIBUSB_TGZ) -C build

build/usb_probe.exe: usb_probe.c config.h $(LIBUSB_DIR)/core.c
	$(CC_PE) -O2 -Wall -I. -I$(LIBUSB_DIR) -I$(LIBUSB_DIR)/os -include config.h \
		usb_probe.c $(addprefix $(LIBUSB_DIR)/,$(LIBUSB_SRC)) -o $@

clean:
	rm -rf build
