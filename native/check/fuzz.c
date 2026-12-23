/* The routines on the bytes libFuzzer draws, under the address and undefined behaviour sanitizers. The bytes lie at the
 * end of an allocation of their own size, so a read past them is caught. */

#include <stdint.h>
#include <stdlib.h>

#define HOLDS(property) ((property) ? (void)0 : abort())

#include "routines.h"
#include "vectors.h"

static void (*const checks[])(struct text) = {
    check_number, check_hex, check_quoted, check_member, check_endpoint, check_clone_id, check_git_file,
    check_head, check_answer, check_headers, check_printed, check_created, check_variable, check_proof};

int LLVMFuzzerInitialize(int *count, char ***words);
int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);

/* The proof of each message of `vectors.h`, which Python computed. */
int LLVMFuzzerInitialize(int *count, char ***words) {
    u8 bytes[COUNT(vectors) - 1], proof[PROOF];
    for (usize i = 0; i < sizeof bytes; i++) bytes[i] = (u8)i;
    for (usize size = 0; size < COUNT(vectors); size++) {
        proof_write(bytes, (struct text){bytes, size}, proof);
        HOLDS(same((struct text){proof, PROOF}, text_of(vectors[size])));
    }
    return (void)count, (void)words, 0;
}

int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
    if (size == 0) return 0;
    u8 *own = malloc(size - 1);
    if (own == 0) return 0;
    for (size_t i = 1; i < size; i++) own[i - 1] = data[i];
    checks[data[0] % COUNT(checks)]((struct text){own, size - 1});
    free(own);
    return 0;
}
