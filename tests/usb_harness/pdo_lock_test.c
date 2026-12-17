/* Run in an isolated Wine prefix. No scanner, driver installation or USB I/O.
 * The default mode tests the driver's actual lock. --legacy replays the
 * KMUTEX implementation and should fail by timeout on affected Wine builds. */
#include <ddk/ntddk.h>
#include <stdio.h>
#include <string.h>
#include "../../wine-dlls/wineusb/pdo_lock.h"

NTSYSAPI NTSTATUS NTAPI NtWaitForMultipleObjects(ULONG, HANDLE *, WAIT_TYPE, BOOLEAN, LARGE_INTEGER *);

enum { WORKERS = 4, ROUNDS = 2000 };
static KMUTEX old_lock;
static int legacy;
static KEVENT ready;
static volatile LONG arrivals, inside, overlaps, completed;

static void acquire(void)
{
    if (legacy) KeWaitForSingleObject(&old_lock, Executive, KernelMode, FALSE, NULL);
    else lock();
}

static void release(void)
{
    if (legacy) KeReleaseMutex(&old_lock, FALSE);
    else unlock();
}

static void NTAPI worker(void *arg)
{
    int i;
    (void)arg;
    if (InterlockedIncrement(&arrivals) == WORKERS)
        KeSetEvent(&ready, IO_NO_INCREMENT, FALSE);
    for (i = 0; i < ROUNDS; ++i) {
        acquire();
        if (InterlockedIncrement(&inside) != 1) InterlockedIncrement(&overlaps);
        YieldProcessor();
        InterlockedIncrement(&completed);
        InterlockedDecrement(&inside);
        release();
    }
}

int main(int argc, char **argv)
{
    HANDLE threads[WORKERS];
    LARGE_INTEGER timeout, settle;
    NTSTATUS status;
    int i;

    legacy = argc == 2 && !strcmp(argv[1], "--legacy");
    if (argc != 1 && !legacy) {
        fprintf(stderr, "Usage: pdo_lock_test.exe [--legacy]\n");
        return 2;
    }
    if (legacy) KeInitializeMutex(&old_lock, 0);
    KeInitializeEvent(&ready, NotificationEvent, FALSE);

    /* Hold the initial owner alive while waiters queue. With Wine's old
     * mutex, letting the owner thread exit would mask the missing wakeup. */
    acquire();
    InterlockedIncrement(&inside);
    for (i = 0; i < WORKERS; ++i) {
        status = PsCreateSystemThread(&threads[i], THREAD_ALL_ACCESS, NULL, NULL, NULL, worker, NULL);
        if (status != STATUS_SUCCESS) {
            fprintf(stderr, "FAIL: worker creation returned %#lx\n", (ULONG)status);
            return 2;
        }
    }
    timeout.QuadPart = -5000LL * 10000;
    status = KeWaitForSingleObject(&ready, Executive, KernelMode, FALSE, &timeout);
    if (status != STATUS_SUCCESS) {
        fprintf(stderr, "FAIL: workers did not start (%#lx)\n", (ULONG)status);
        return 2;
    }
    settle.QuadPart = -50LL * 10000;
    KeDelayExecutionThread(KernelMode, FALSE, &settle);
    InterlockedDecrement(&inside);
    release();

    timeout.QuadPart = -5000LL * 10000;
    status = NtWaitForMultipleObjects(WORKERS, threads, WaitAll, FALSE, &timeout);
    for (i = 0; i < WORKERS; ++i) ZwClose(threads[i]);
    if (status != STATUS_SUCCESS || overlaps || inside || completed != WORKERS * ROUNDS) {
        fprintf(stderr, "FAIL: %s %s (%#lx), %ld/%d entries, %ld overlaps\n",
                legacy ? "KMUTEX" : "PDO lock", status == STATUS_TIMEOUT ? "timeout" : "handoff",
                (ULONG)status, completed, WORKERS * ROUNDS, overlaps);
        return 1;
    }
    printf("PASS: %s, %ld entries, no overlaps\n", legacy ? "KMUTEX" : "PDO lock", completed);
    return 0;
}
