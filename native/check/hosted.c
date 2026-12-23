/* The whole program with a C library's start in the place of its own, which the sanitizers need:
 *
 *     cc -std=gnu2x -g -fsanitize=address,undefined -fno-sanitize-recover=all -I<folder of constants.h> native/check/hosted.c
 */

#define TESSR_HOSTED

#include "../tessr.c"

int main(int count, char **words) {
    (void)count;
    run((long *)words - 1);
}
