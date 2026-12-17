#ifndef BAMBUSCAN_WINEUSB_PDO_LOCK_H
#define BAMBUSCAN_WINEUSB_PDO_LOCK_H

/* Wine 11's KeReleaseMutex does not release the underlying Win32 mutex
 * when a waiter is present. Either the hub request thread or the thread
 * draining USB completions can then wait forever. Use ntdll's SRW lock
 * instead. All device-list critical sections are non-recursive.
 *
 * MinGW's DDK omits RTL_SRWLOCK. It is one zero-initialized pointer.
 * This driver is specific to Wine and already imports ntdll. */
struct bs_srwlock { PVOID ptr; };
NTSYSAPI VOID NTAPI RtlAcquireSRWLockExclusive(struct bs_srwlock *);
NTSYSAPI VOID NTAPI RtlReleaseSRWLockExclusive(struct bs_srwlock *);

static struct bs_srwlock pdo_lock;
static void lock(void) { RtlAcquireSRWLockExclusive(&pdo_lock); }
static void unlock(void) { RtlReleaseSRWLockExclusive(&pdo_lock); }

#endif
