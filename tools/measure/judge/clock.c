/* One command timed from just before its spawn to its exit: clock <out> <err> <command> [argument...]
   Its standard input is the null device, its two streams are written to the files named. Prints the nanoseconds, the
   exit code, the pid, and the user and system microseconds of the command and the children it waited for. */
#define _GNU_SOURCE
#include <fcntl.h>
#include <spawn.h>
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>

extern char **environ;

int main(int count, char **words) {
    if (count < 4) return 2;
    posix_spawn_file_actions_t streams;
    posix_spawn_file_actions_init(&streams);
    posix_spawn_file_actions_addopen(&streams, 0, "/dev/null", O_RDONLY, 0);
    posix_spawn_file_actions_addopen(&streams, 1, words[1], O_WRONLY | O_CREAT | O_TRUNC, 0600);
    posix_spawn_file_actions_addopen(&streams, 2, words[2], O_WRONLY | O_CREAT | O_TRUNC, 0600);
    struct timespec begun, ended;
    struct rusage used;
    pid_t pid;
    int status;
    clock_gettime(CLOCK_MONOTONIC, &begun);
    int failed = posix_spawn(&pid, words[3], &streams, NULL, words + 3, environ);
    if (failed) { fprintf(stderr, "clock: %s: %s\n", words[3], strerror(failed)); return 2; }
    if (wait4(pid, &status, 0, &used) != pid) return 2;
    clock_gettime(CLOCK_MONOTONIC, &ended);
    printf("%lld %d %d %ld %ld\n", (ended.tv_sec - begun.tv_sec) * 1000000000LL + ended.tv_nsec - begun.tv_nsec,
           WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status), (int)pid,
           used.ru_utime.tv_sec * 1000000L + used.ru_utime.tv_usec, used.ru_stime.tv_sec * 1000000L + used.ru_stime.tv_usec);
    return 0;
}
