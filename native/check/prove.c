/* One routine on START and then every string of at most ROOM bytes, for CBMC (`tools/native_check.py --prove`). */

#define HOLDS(property) __CPROVER_assert(property, #property)

/* The proof reads the fourth field: the loop is one for every field, and twenty need more memory than a machine has. */
#define START_FIELD 2

#include "routines.h"

void *malloc(__SIZE_TYPE__ size);
usize nondet_size(void);
void prove(void);

void prove(void) {
    static const char start[] = START;
    usize size = nondet_size();
    __CPROVER_assume(size <= ROOM);
    u8 *bytes = malloc(sizeof start - 1 + size);
    __CPROVER_assume(bytes != 0);
    for (usize i = 0; i < sizeof start - 1; i++) bytes[i] = (u8)start[i];
    ROUTINE((struct text){bytes, sizeof start - 1 + size});
}
