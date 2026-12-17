# SPDX-License-Identifier: MIT
# Called from a fresh build/s1-zoom/<work> directory by build.sh.
wine := wine-11.0
src := $(wine)/dlls/winemac.drv
include $(src)/Makefile.in

# Upstream's dllmain.c and .rc are for the Windows PE driver. Keep that half
# of the Wine 11.0 bundle intact and compile only the Unix-side sources.
sources := $(filter-out dllmain.c winemac.rc,$(SOURCES))
objects := $(addprefix objects/,$(addsuffix .o,$(basename $(sources))))
cc := clang -arch x86_64 -mmacosx-version-min=10.15
flags := -O2 -Igen -I$(wine)/include -I../../.. -D__WINESRC__ -DWINE_UNIX_LIB \
         -fvisibility=hidden -fno-strict-aliasing -Wno-deprecated-declarations \
         -Wno-unguarded-availability-new

# Use the exact Wine libraries in the target bundle and match its loader paths.
winemac.so: $(objects)
	$(cc) -dynamiclib -Wl,-headerpad_max_install_names -Wl,-rpath,@loader_path/ \
	    -Wl,-rpath,@loader_path/../../ -o $@ $^ \
	    "$(WINE_UNIX_DIR)/ntdll.so" "$(WINE_UNIX_DIR)/win32u.so" \
	    $(filter-out -lwin32u,$(UNIX_LIBS))
	install_name_tool -change ntdll.so @rpath/ntdll.so -change win32u.so @rpath/win32u.so $@

objects/%.o: $(src)/%.c
	$(cc) $(flags) -c $< -o $@
objects/%.o: $(src)/%.m
	$(cc) $(flags) -c $< -o $@
