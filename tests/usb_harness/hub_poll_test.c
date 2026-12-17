/* Read-only integration test for an already running MacPort USB session.
 * Query only the virtual hub's cached node information. Never open the
 * scanner, change configuration, issue transfers or reset a pipe. */
#include <windows.h>
#include <usbioctl.h>
#include <stdio.h>

#define WORKERS 2
#define ROUNDS 1000
static const WCHAR hub_path[] =
    L"\\\\?\\USB#ROOT_HUB30#BAMBUSCAN#{F18A0E88-C30C-11D0-8815-00A0C906BED8}";
static volatile LONG completed;

static BOOL query(HANDLE hub, ULONG port, BOOL *present)
{
    USB_NODE_CONNECTION_INFORMATION_EX info = {0};
    DWORD bytes;
    info.ConnectionIndex = port;
    if (!DeviceIoControl(hub, IOCTL_USB_GET_NODE_CONNECTION_INFORMATION_EX,
                         &info, sizeof(info), &info, sizeof(info), &bytes, NULL) ||
        bytes < sizeof(info)) return FALSE;
    *present = info.ConnectionStatus == DeviceConnected &&
               ((info.DeviceDescriptor.idVendor == 0x39ed && info.DeviceDescriptor.idProduct == 4) ||
                (info.DeviceDescriptor.idVendor == 0x807c && info.DeviceDescriptor.idProduct == 0x706d));
    return TRUE;
}

static DWORD WINAPI poll_hub(void *unused)
{
    HANDLE hub;
    ULONG port;
    BOOL present = FALSE;
    DWORD result = 1;
    int i;
    (void)unused;
    hub = CreateFileW(hub_path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                      NULL, OPEN_EXISTING, 0, NULL);
    if (hub == INVALID_HANDLE_VALUE) {
        fprintf(stderr, "Hub open failed (%lu)\n", GetLastError());
        return 1;
    }
    for (port = 1; port <= 8; ++port) {
        if (!query(hub, port, &present)) goto done;
        if (present) break;
    }
    if (!present) goto done;
    for (i = 0; i < ROUNDS; ++i) {
        if (!query(hub, port, &present) || !present) goto done;
        InterlockedIncrement(&completed);
        Sleep(10);
    }
    result = 0;
done:
    CloseHandle(hub);
    return result;
}

int main(void)
{
    HANDLE threads[WORKERS];
    DWORD status;
    int i, failed = 0;
    for (i = 0; i < WORKERS; ++i) {
        threads[i] = CreateThread(NULL, 0, poll_hub, NULL, 0, NULL);
        if (!threads[i]) return 2;
    }
    status = WaitForMultipleObjects(WORKERS, threads, TRUE, 30000);
    failed = status != WAIT_OBJECT_0;
    for (i = 0; i < WORKERS; ++i) {
        DWORD code;
        if (!GetExitCodeThread(threads[i], &code) || code != 0) failed = 1;
        CloseHandle(threads[i]);
    }
    failed |= completed != WORKERS * ROUNDS;
    printf("%s: %ld/%d cached S1 hub queries (wait %#lx)\n",
           failed ? "FAIL" : "PASS", completed, WORKERS * ROUNDS, status);
    return failed;
}
