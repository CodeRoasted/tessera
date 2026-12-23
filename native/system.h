/* Linux on x86-64, called with no C library: each call the program makes, its result as the kernel gives it (a refusal is
 * a negated error number), and the process's first instructions. */

#ifndef TESSR_SYSTEM_H
#define TESSR_SYSTEM_H

#include "text.h"

enum {
    SYS_READ = 0, SYS_WRITE = 1, SYS_STAT = 4, SYS_LSTAT = 6, SYS_POLL = 7, SYS_LSEEK = 8, SYS_MMAP = 9, SYS_SIGACTION = 13,
    SYS_IOCTL = 16, SYS_DUP2 = 33, SYS_SENDFILE = 40, SYS_SOCKET = 41, SYS_CONNECT = 42, SYS_SENDTO = 44, SYS_RECVFROM = 45,
    SYS_EXECVE = 59, SYS_FCNTL = 72, SYS_GETCWD = 79, SYS_READLINK = 89, SYS_CLOCK_GETTIME = 228, SYS_EXIT_GROUP = 231,
    SYS_OPENAT = 257, SYS_GETRANDOM = 318, SYS_MEMFD_CREATE = 319
};

enum { ENOENT = 2, EINTR = 4, E2BIG = 7, EBADF = 9, EAGAIN = 11, EACCES = 13, EPIPE = 32 };

static long call(long number, long a, long b, long c, long d, long e, long f) {
    long result;
    register long r10 __asm__("r10") = d;
    register long r8 __asm__("r8") = e;
    register long r9 __asm__("r9") = f;
    __asm__ volatile("syscall"
                     : "=a"(result)
                     : "a"(number), "D"(a), "S"(b), "d"(c), "r"(r10), "r"(r8), "r"(r9)
                     : "rcx", "r11", "memory");
    return result;
}

static long call3(long number, long a, long b, long c) { return call(number, a, b, c, 0, 0, 0); }

static _Noreturn void leave(int code) {
    for (;;) call3(SYS_EXIT_GROUP, code, 0, 0);
}

static long read_some(int file, u8 *into, usize room) { return call3(SYS_READ, file, (long)into, (long)room); }

static long write_some(int file, struct text bytes) { return call3(SYS_WRITE, file, (long)bytes.at, (long)bytes.size); }

enum { OPEN_TO_READ = 0, CLOSED_BY_EXEC = 02000000, THIS_FOLDER = -100 };

static long open_file(const char *path) {
    return call3(SYS_OPENAT, THIS_FOLDER, (long)path, OPEN_TO_READ | CLOSED_BY_EXEC);
}

struct status {
    u64 device, inode, links;
    u32 mode, user, group, padding;
    u64 rest[14];
};

enum { KIND = 0170000, FOLDER = 0040000, REGULAR = 0100000 };

static bool is_folder(const struct status *status) { return (status->mode & KIND) == FOLDER; }

static bool is_regular(const struct status *status) { return (status->mode & KIND) == REGULAR; }

static long status_of(const char *path, struct status *status) {
    return call3(SYS_STAT, (long)path, (long)status, 0);
}

static bool nothing_at(const char *path) {
    struct status status;
    return call3(SYS_LSTAT, (long)path, (long)&status, 0) == -ENOENT;
}

/* Nanoseconds since the boot, the time a machine sleeps included: the clock a process's creation is told on. */
static s64 now(void) {
    enum { SINCE_BOOT = 7 };
    s64 time[2] = {0, 0};
    call3(SYS_CLOCK_GETTIME, SINCE_BOOT, (long)time, 0);
    return time[0] * 1000000000 + time[1];
}

enum { READABLE = 1, WRITABLE = 4 };

struct polled {
    int file;
    u16 wanted, found;
};

/* Waits for `file` for at most `milliseconds`: positive once it is ready or broken, 0 when the time has passed. */
static long poll_one(int file, u16 wanted, s64 milliseconds) {
    struct polled polled = {file, wanted, 0};
    return call3(SYS_POLL, (long)&polled, 1, (long)milliseconds);
}

struct address {
    u16 family, port;
    u8 host[4], zero[8];
};

static long open_socket(void) {
    enum { INTERNET = 2, STREAM = 1, NEVER_WAITS = 04000 };
    return call3(SYS_SOCKET, INTERNET, STREAM | NEVER_WAITS | CLOSED_BY_EXEC, 0);
}

static long connect_to(int socket, u16 port) {
    struct address engine = {2, (u16)(port << 8 | port >> 8), {127, 0, 0, 1}, {0}};
    return call3(SYS_CONNECT, socket, (long)&engine, sizeof engine);
}

static long send_some(int socket, struct text bytes, bool more) {
    enum { NO_SIGNAL = 0x4000, MORE = 0x8000 };
    return call(SYS_SENDTO, socket, (long)bytes.at, (long)bytes.size, NO_SIGNAL | (more ? MORE : 0), 0, 0);
}

static long send_file(int socket, int file, s64 *offset, usize size) {
    return call(SYS_SENDFILE, socket, file, (long)offset, (long)size, 0, 0);
}

static long receive_some(int socket, u8 *into, usize room) {
    return call(SYS_RECVFROM, socket, (long)into, (long)room, 0, 0, 0);
}

/* Fresh memory of `size` bytes; NULL when the system has none. */
static u8 *memory(usize size) {
    enum { READ_AND_WRITE = 3, PRIVATE_AND_EMPTY = 0x22 };
    long at = call(SYS_MMAP, 0, (long)size, READ_AND_WRITE, PRIVATE_AND_EMPTY, -1, 0);
    return at < 0 && at > -4096 ? 0 : (u8 *)at;
}

static long memory_file(void) {
    return call3(SYS_MEMFD_CREATE, (long)"event", 1, 0);
}

static bool is_open(int file) {
    enum { GET_FLAGS = 3 };
    return call3(SYS_FCNTL, file, GET_FLAGS, 0) >= 0;
}

static bool is_terminal(int file) {
    enum { GET_TERMINAL = 0x5401 };
    u8 settings[64];
    return call3(SYS_IOCTL, file, GET_TERMINAL, (long)settings) == 0;
}

/* What a signal does, as the kernel reads it. */
struct action {
    void (*handler)(int);
    u64 flags;
    void (*restorer)(void);
    u64 blocked;
};

enum { INTERRUPT = 2, BROKEN_PIPE = 13 };

static void ignored(int signal) { (void)signal; }

#define IGNORED ((void (*)(int))1)

static long on_signal(int signal, const struct action *action, struct action *was) {
    return call(SYS_SIGACTION, signal, (long)action, (long)was, sizeof action->blocked, 0, 0);
}

#ifndef TESSR_HOSTED

void *memcpy(void *restrict into, const void *restrict bytes, usize size) {
    void *begin = into;
    __asm__ volatile("rep movsb" : "+D"(into), "+S"(bytes), "+c"(size) : : "memory");
    return begin;
}

void *memset(void *into, int byte, usize size) {
    void *begin = into;
    __asm__ volatile("rep stosb" : "+D"(into), "+c"(size) : "a"(byte) : "memory");
    return begin;
}

static _Noreturn void begin(long *stack) __asm__("begin") __attribute__((used));

__asm__(".globl _start\n_start:\n\txor %ebp, %ebp\n\tmov %rsp, %rdi\n\tand $-16, %rsp\n\tcall begin\n\thlt\n");

#endif

#endif
