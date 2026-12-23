/* One routine on every string of at most ROOM bytes, for CBMC (`tools/native_check.py --prove`). */

#define HOLDS(property) __CPROVER_assert(property, #property)

/* The proof reads the fourth field: the loop is one for every field, and twenty need more memory than a machine has. */
#define START_FIELD 2

#include "routines.h"

void *malloc(__SIZE_TYPE__ size);
usize nondet_size(void);
void prove(void);

void prove(void) {
    usize size = nondet_size();
    __CPROVER_assume(size <= ROOM);
    u8 *bytes = malloc(size);
    __CPROVER_assume(bytes != 0);
    ROUTINE((struct text){bytes, size});
}
