/* The client's exchanges with its engine, seen from the C library: loaded by LD_PRELOAD into the command measured, it
   logs the time of each connect, send and receive on a socket the process connected, whatever language the client is
   written in. The log is a shared mapping of `$JUDGE_PROBE.<pid>`, so a process that ends by _exit leaves it whole, and
   one that a shell becomes by exec goes on with the shell's.
   A client that is statically linked, or that calls the kernel itself, leaves no log: its engine's time is unread. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <time.h>
#include <unistd.h>

#define EVENTS 65536
struct event { long long begun, ended; long result; int kind, fd; };
struct log { long count; struct event events[EVENTS]; };
static struct log *book;
static unsigned char ours[65536];

static long long now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000000000LL + t.tv_nsec; }

__attribute__((constructor)) static void opened(void) {
    const char *base = getenv("JUDGE_PROBE");
    char path[4096];
    if (!base) return;
    snprintf(path, sizeof path, "%s.%d", base, (int)getpid());
    int fd = open(path, O_RDWR | O_CREAT | O_CLOEXEC, 0600);
    if (fd < 0) return;
    if (ftruncate(fd, sizeof(struct log)) == 0) {
        book = mmap(NULL, sizeof(struct log), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        if (book == MAP_FAILED) book = NULL;
    }
    close(fd);
}

static void note(int kind, int fd, long long begun, long result) {
    if (!book) return;
    long at = __sync_fetch_and_add(&book->count, 1);
    if (at < EVENTS) book->events[at] = (struct event){begun, now(), result, kind, fd};
}

static int held(int fd) { return fd >= 0 && fd < (int)sizeof ours && ours[fd]; }

#define REAL(name) static __typeof__(name) *real; if (!real) real = dlsym(RTLD_NEXT, #name)

int connect(int fd, const struct sockaddr *address, socklen_t size) {
    REAL(connect);
    long long begun = now();
    int result = real(fd, address, size);
    if (address && (address->sa_family == AF_INET || address->sa_family == AF_INET6 || address->sa_family == AF_UNIX)) {
        if (fd >= 0 && fd < (int)sizeof ours) ours[fd] = 1;
        note('C', fd, begun, result);
    }
    return result;
}

int close(int fd) { REAL(close); if (fd >= 0 && fd < (int)sizeof ours) ours[fd] = 0; return real(fd); }

#define PASSED(kind, type, name, parameters, arguments)              \
    type name parameters {                                           \
        REAL(name);                                                  \
        if (!held(fd)) return real arguments;                        \
        long long begun = now();                                     \
        type result = real arguments;                                \
        note(kind, fd, begun, (long)result);                         \
        return result;                                               \
    }

PASSED('S', ssize_t, send, (int fd, const void *data, size_t size, int flags), (fd, data, size, flags))
PASSED('S', ssize_t, sendto, (int fd, const void *data, size_t size, int flags, const struct sockaddr *to, socklen_t length), (fd, data, size, flags, to, length))
PASSED('S', ssize_t, sendmsg, (int fd, const struct msghdr *message, int flags), (fd, message, flags))
PASSED('S', ssize_t, write, (int fd, const void *data, size_t size), (fd, data, size))
PASSED('S', ssize_t, writev, (int fd, const struct iovec *parts, int count), (fd, parts, count))
PASSED('R', ssize_t, recv, (int fd, void *data, size_t size, int flags), (fd, data, size, flags))
PASSED('R', ssize_t, recvfrom, (int fd, void *data, size_t size, int flags, struct sockaddr *from, socklen_t *length), (fd, data, size, flags, from, length))
PASSED('R', ssize_t, recvmsg, (int fd, struct msghdr *message, int flags), (fd, message, flags))
PASSED('R', ssize_t, read, (int fd, void *data, size_t size), (fd, data, size))
PASSED('R', ssize_t, readv, (int fd, const struct iovec *parts, int count), (fd, parts, count))
