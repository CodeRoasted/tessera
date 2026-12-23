/* The constants a checker compiles the routines with, in the place of the generated ones. */
#include <stdbool.h>

#define PROOF_HEADER "X-Tessera-Proof"
#define NATIVE_VARIABLE "TESSR_NATIVE"
#define NATIVE_PART "command"
#define HARMLESS_VARIABLES {(const u8 *)"GIT_EDITOR", 10}, {(const u8 *)"PYTHONHASHSEED", 14}
#define OTHERS_VARIABLES {(const u8 *)"GIT_", 4}, {(const u8 *)"PYTHON", 6}

#include "../sha256.h"
#include "../text.h"
