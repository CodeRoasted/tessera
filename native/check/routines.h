/* What holds of each routine that reads bytes from outside, whatever the bytes. One property for each: the fuzzer runs
 * it on the bytes it draws (`fuzz.c`), CBMC on every string of bytes up to a size (`prove.c`). */

#include "values.h"

static bool inside(struct text part, struct text whole) {
    return part.at >= whole.at && part.at <= whole.at + whole.size && part.size <= (usize)(whole.at + whole.size - part.at);
}

static void check_number(struct text any) {
    u64 number;
    if (!number_read(any, &number)) return;
    HOLDS(any.size > 0 && any.size <= MOST_DIGITS);
    HOLDS(number < 1000000000000000000ULL);
    HOLDS(is_digit(any.at[0]) && number % 10 == (u64)(any.at[any.size - 1] - '0'));
}

static void check_hex(struct text any) {
    u8 bytes[4], again[8];
    if (!hex_read(any, bytes, sizeof bytes)) return;
    hex_write(bytes, sizeof bytes, again);
    HOLDS(same(any, (struct text){again, sizeof again}));
}

static void check_quoted(struct text any) {
    u8 room[8];
    struct line line = {room, 0, sizeof room, false};
    put_quoted(&line, any);
    HOLDS(line.size <= sizeof room);
    HOLDS(line.cut || (line.size >= any.size && line.size <= 3 * any.size));
    for (usize i = 0; i < line.size; i++) HOLDS(is_unreserved(room[i]) || room[i] == '%');
}

static void check_member(struct text any) {
    struct endpoint endpoint;
    struct text rest = any, value;
    u32 milliseconds;
    if (take_string(&rest, &value)) HOLDS(inside(value, any) && inside(rest, any) && found_at(value, '\\') == value.size);
    rest = any;
    if (!take_number(&rest, &value)) return;
    HOLDS(value.size > 0 && value.size + rest.size == any.size);
    if (seconds_read(value, &milliseconds)) HOLDS(milliseconds > 0 && milliseconds <= MOST_SECONDS * 1000u + 999);
    u32 member = 0;
    endpoint.port = 0;
    if (number_member(TEXT("port"), value, &endpoint, &member)) HOLDS(member == PORT && endpoint.port > 0);
}

static void check_endpoint(struct text any) {
    struct endpoint endpoint;
    if (!endpoint_read(any, TEXT("b"), &endpoint)) return;
    HOLDS(endpoint.port > 0 && endpoint.answer_ms > 0);
    u8 key = 0;
    for (usize i = 0; i < sizeof endpoint.key; i++) key |= endpoint.key[i];
    HOLDS(key != 0 || any.size > 2 * sizeof endpoint.key);
}

static void check_clone_id(struct text any) {
    struct text id;
    if (!clone_id_read(any, 7, 42, &id)) return;
    HOLDS(id.size == CLONE_ID && any.size == CLONE_ID + sizeof "\n7 42\n" - 1);
    HOLDS(same(from(any, CLONE_ID), TEXT("\n7 42\n")));
}

static void check_git_file(struct text any) {
    struct text directory;
    if (!git_file_read(any, &directory)) return;
    HOLDS(directory.size > 0 && inside(directory, any) && directory.at == any.at + 8);
}

static void check_head(struct text any) {
    usize end = head_end(any, 0);
    HOLDS(end <= any.size);
    if (end > 0) HOLDS(any.at[end - 1] == '\n' && any.at[end - 4] == '\r');
}

static void check_answer(struct text any) {
    static const char proof[] = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    struct answer answer;
    if (!answer_read(any, (const u8 *)proof, &answer)) return;
    HOLDS(answer.proved && answer.status < 1000 && any.size > PROOF && head_end(any, any.size - 4) == any.size);
    HOLDS(answer.sized || answer.length == 0);
}

static void check_headers(struct text any) {
    static const u8 proof[PROOF] = {0};
    struct answer answer = {0, false, false, 0};
    struct text line, rest = any;
    if (take_line(&rest, &line)) HOLDS(line.size + 2 + rest.size == any.size);
    if (status_read(any, &answer.status)) HOLDS(answer.status < 1000);
    if (header_read(any, proof, &answer) && answer.sized) HOLDS(answer.length < 1000000000000000000ULL);
}

static void check_printed(struct text any) {
    struct printed printed;
    if (!printed_read(any, &printed)) return;
    HOLDS(printed.code <= 255 && inside(printed.out, any) && inside(printed.err, any));
    HOLDS(printed.out.at + printed.out.size == printed.err.at && printed.err.at + printed.err.size == any.at + any.size);
}

static void check_created(struct text any) {
    u64 ticks;
    if (created_read(any, &ticks)) HOLDS(any.size > START_FIELD && ticks < 1000000000000000000ULL);
}

static void check_variable(struct text any) {
    if (withholds(any)) HOLDS(any.size >= 4 && (any.at[0] == 'G' || any.at[0] == 'P' || any.at[0] == 'T'));
    if (colourless(any)) HOLDS(any.size > 8 && (any.at[0] == 'T' || any.at[0] == 'N'));
}

static void check_proof(struct text any) {
    static const u8 key[DIGEST] = {1};
    u8 proof[PROOF], bytes[DIGEST];
    proof_write(key, any, proof);
    HOLDS(hex_read((struct text){proof, PROOF}, bytes, sizeof bytes));
}
