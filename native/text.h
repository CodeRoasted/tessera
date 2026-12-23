/* What the program reads from outside and writes for the engine, as bytes with their length: no system call, no
 * allocation, no global. Each routine that reads refuses what it does not know, and the caller hands over to Python. */

#ifndef TESSR_TEXT_H
#define TESSR_TEXT_H

typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef unsigned long long u64;
typedef long long s64;
typedef __SIZE_TYPE__ usize;

#define COUNT(array) (sizeof(array) / sizeof(*(array)))

struct text {
    const u8 *at;
    usize size;
};

#define TEXT(literal) ((struct text){(const u8 *)(literal), sizeof(literal) - 1})

static usize length_of(const char *string) {
    usize size = 0;
    while (string[size] != '\0') size++;
    return size;
}

static struct text text_of(const char *string) {
    return (struct text){(const u8 *)string, length_of(string)};
}

static struct text from(struct text whole, usize start) {
    return (struct text){whole.at + start, whole.size - start};
}

static bool same(struct text one, struct text other) {
    if (one.size != other.size) return false;
    for (usize i = 0; i < one.size; i++)
        if (one.at[i] != other.at[i]) return false;
    return true;
}

static bool starts_with(struct text whole, struct text start) {
    return whole.size >= start.size && same((struct text){whole.at, start.size}, start);
}

static u8 lower(u8 letter) { return letter >= 'A' && letter <= 'Z' ? (u8)(letter + ('a' - 'A')) : letter; }

static bool same_name(struct text one, struct text other) {
    if (one.size != other.size) return false;
    for (usize i = 0; i < one.size; i++)
        if (lower(one.at[i]) != lower(other.at[i])) return false;
    return true;
}

/* The offset of `wanted` in `whole`, or the size of `whole` where it is not. */
static usize found_at(struct text whole, u8 wanted) {
    usize i = 0;
    while (i < whole.size && whole.at[i] != wanted) i++;
    return i;
}

/* Takes what comes before `end` from `rest`, and `end` with it. */
static bool take_until(struct text *rest, u8 end, struct text *taken) {
    usize size = found_at(*rest, end);
    if (size == rest->size) return false;
    *taken = (struct text){rest->at, size};
    *rest = from(*rest, size + 1);
    return true;
}

static bool take(struct text *rest, u8 wanted) {
    if (rest->size == 0 || rest->at[0] != wanted) return false;
    *rest = from(*rest, 1);
    return true;
}

static bool is_digit(u8 letter) { return letter >= '0' && letter <= '9'; }

enum { MOST_DIGITS = 18 };

static bool number_read(struct text digits, u64 *number) {
    if (digits.size == 0 || digits.size > MOST_DIGITS) return false;
    u64 value = 0;
    for (usize i = 0; i < digits.size; i++) {
        if (!is_digit(digits.at[i])) return false;
        value = value * 10 + (u64)(digits.at[i] - '0');
    }
    *number = value;
    return true;
}

static int hex_value(u8 letter) {
    if (is_digit(letter)) return letter - '0';
    return letter >= 'a' && letter <= 'f' ? letter - 'a' + 10 : -1;
}

/* Reads exactly `count` bytes written as lowercase hexadecimal. */
static bool hex_read(struct text written, u8 *bytes, usize count) {
    if (written.size != 2 * count) return false;
    for (usize i = 0; i < count; i++) {
        int high = hex_value(written.at[2 * i]), low = hex_value(written.at[2 * i + 1]);
        if (high < 0 || low < 0) return false;
        bytes[i] = (u8)(high * 16 + low);
    }
    return true;
}

static void hex_write(const u8 *bytes, usize count, u8 *written) {
    static const u8 digits[] = "0123456789abcdef";
    for (usize i = 0; i < count; i++) {
        written[2 * i] = digits[bytes[i] >> 4];
        written[2 * i + 1] = digits[bytes[i] & 15];
    }
}

/* A line built in a buffer of `room` bytes. What does not fit is left out, and `cut` says so. */
struct line {
    u8 *at;
    usize size, room;
    bool cut;
};

static struct text written(const struct line *line) { return (struct text){line->at, line->size}; }

static void put(struct line *line, struct text more) {
    if (line->cut || more.size > line->room - line->size) {
        line->cut = true;
        return;
    }
    for (usize i = 0; i < more.size; i++) line->at[line->size + i] = more.at[i];
    line->size += more.size;
}

static void put_number(struct line *line, u64 number) {
    u8 digits[20];
    usize first = sizeof digits;
    do {
        digits[--first] = (u8)('0' + number % 10);
        number /= 10;
    } while (number != 0);
    put(line, (struct text){digits + first, sizeof digits - first});
}

static bool is_unreserved(u8 letter) {
    return is_digit(letter) || (lower(letter) >= 'a' && lower(letter) <= 'z') || letter == '_' || letter == '.' ||
           letter == '-' || letter == '~' || letter == '/';
}

/* A path as `X-Tessera-Git-Dir` writes one. */
static void put_quoted(struct line *line, struct text path) {
    static const u8 digits[] = "0123456789ABCDEF";
    for (usize i = 0; i < path.size; i++) {
        u8 letter = path.at[i], quoted[3] = {'%', digits[letter >> 4], digits[letter & 15]};
        put(line, is_unreserved(letter) ? (struct text){&letter, 1} : (struct text){quoted, 3});
    }
}

/* -- engine.json ---------------------------------------------------------------------------------------------- */

struct endpoint {
    u8 key[32];
    u16 port;
    u32 answer_ms;
};

static void skip_blanks(struct text *rest) {
    while (rest->size > 0 && (rest->at[0] == ' ' || rest->at[0] == '\t' || rest->at[0] == '\n' || rest->at[0] == '\r'))
        *rest = from(*rest, 1);
}

/* A JSON string of printable ASCII with no escape, the only form an engine writes. */
static bool take_string(struct text *rest, struct text *string) {
    if (!take(rest, '"') || !take_until(rest, '"', string)) return false;
    for (usize i = 0; i < string->size; i++)
        if (string->at[i] < ' ' || string->at[i] > '~' || string->at[i] == '\\') return false;
    return true;
}

static usize digits_at(struct text rest) {
    usize size = 0;
    while (size < rest.size && is_digit(rest.at[size])) size++;
    return size;
}

/* A JSON number, zero or more, with no exponent. */
static bool take_number(struct text *rest, struct text *number) {
    usize size = digits_at(*rest);
    if (size == 0 || (size > 1 && rest->at[0] == '0')) return false;
    if (size < rest->size && rest->at[size] == '.') {
        usize decimals = digits_at(from(*rest, size + 1));
        if (decimals == 0) return false;
        size += 1 + decimals;
    }
    *number = (struct text){rest->at, size};
    *rest = from(*rest, size);
    return true;
}

enum { MOST_SECONDS = 86400 };

/* Seconds, whole or with decimals, in milliseconds. */
static bool seconds_read(struct text number, u32 *milliseconds) {
    usize whole = found_at(number, '.');
    u64 value;
    if (!number_read((struct text){number.at, whole}, &value) || value > MOST_SECONDS) return false;
    value *= 1000;
    u64 unit = 100;
    for (usize i = whole + 1; i < number.size && unit > 0; i++, unit /= 10) value += unit * (u64)(number.at[i] - '0');
    *milliseconds = (u32)value;
    return value > 0;
}

enum { KEY = 1, PORT = 2, BUILT = 4, ANSWER = 8, EVERY_MEMBER = 15 };

static bool text_member(struct text name, struct text value, struct text build, struct endpoint *endpoint, u32 *member) {
    if (same(name, TEXT("key"))) {
        *member = KEY;
        return hex_read(value, endpoint->key, sizeof endpoint->key);
    }
    if (same(name, TEXT("build"))) {
        *member = BUILT;
        return same(value, build);
    }
    return !same(name, TEXT("port")) && !same(name, TEXT("answer_seconds"));
}

static bool number_member(struct text name, struct text value, struct endpoint *endpoint, u32 *member) {
    if (same(name, TEXT("port"))) {
        u64 port;
        if (!number_read(value, &port) || port == 0 || port > 65535) return false;
        endpoint->port = (u16)port;
        *member = PORT;
        return true;
    }
    if (same(name, TEXT("answer_seconds"))) {
        *member = ANSWER;
        return seconds_read(value, &endpoint->answer_ms);
    }
    return !same(name, TEXT("key")) && !same(name, TEXT("build"));
}

/* Reads the `engine.json` of an engine of `build`: one flat JSON object, each member the program uses written once. */
static bool endpoint_read(struct text file, struct text build, struct endpoint *endpoint) {
    u32 read = 0;
    struct text rest = file, name, value;
    skip_blanks(&rest);
    if (!take(&rest, '{')) return false;
    do {
        u32 member = 0;
        skip_blanks(&rest);
        if (!take_string(&rest, &name)) return false;
        skip_blanks(&rest);
        if (!take(&rest, ':')) return false;
        skip_blanks(&rest);
        if (rest.size > 0 && rest.at[0] == '"'
                ? !take_string(&rest, &value) || !text_member(name, value, build, endpoint, &member)
                : !take_number(&rest, &value) || !number_member(name, value, endpoint, &member))
            return false;
        if ((read & member) != 0) return false;
        read |= member;
        skip_blanks(&rest);
    } while (take(&rest, ','));
    if (!take(&rest, '}')) return false;
    skip_blanks(&rest);
    return rest.size == 0 && read == EVERY_MEMBER;
}

/* -- the clone ------------------------------------------------------------------------------------------------- */

enum { CLONE_ID = 32 };

static bool take_decimal(struct text *rest, u8 end, u64 wanted) {
    struct text digits;
    if (!take_until(rest, end, &digits) || digits.size == 0 || digits.size > 20) return false;
    u8 decimal[20];
    struct line line = {decimal, 0, sizeof decimal, false};
    put_number(&line, wanted);
    return same(digits, written(&line));
}

/* Reads `clone-id`, and whether it was drawn for the directory of this device and inode. */
static bool clone_id_read(struct text file, u64 device, u64 inode, struct text *id) {
    u8 bytes[CLONE_ID / 2];
    struct text rest = file;
    return take_until(&rest, '\n', id) && hex_read(*id, bytes, sizeof bytes) && take_decimal(&rest, ' ', device) &&
           take_decimal(&rest, '\n', inode) && rest.size == 0;
}

/* Reads the git directory a `.git` file names. */
static bool git_file_read(struct text file, struct text *directory) {
    if (!starts_with(file, TEXT("gitdir: "))) return false;
    struct text path = from(file, sizeof "gitdir: " - 1);
    while (path.size > 0 && (path.at[path.size - 1] == '\n' || path.at[path.size - 1] == '\r')) path.size--;
    *directory = path;
    return path.size > 0 && found_at(path, '\0') == path.size && found_at(path, '\n') == path.size;
}

/* -- what the engine answers ------------------------------------------------------------------------------------ */

enum { PROOF = 64 };

struct answer {
    u32 status;
    bool proved, sized;
    u64 length;
};

static bool is_proof(struct text value, const u8 *proof) {
    if (value.size != PROOF) return false;
    u32 differs = 0;
    for (usize i = 0; i < PROOF; i++) differs |= (u32)(value.at[i] ^ proof[i]);
    return differs == 0;
}

/* The offset past the empty line that ends a head in `received`, or 0 where it has none yet. */
static usize head_end(struct text received, usize start) {
    for (usize i = start; i + 4 <= received.size; i++)
        if (received.at[i] == '\r' && received.at[i + 1] == '\n' && received.at[i + 2] == '\r' && received.at[i + 3] == '\n')
            return i + 4;
    return 0;
}

static bool take_line(struct text *rest, struct text *line) {
    if (!take_until(rest, '\n', line) || line->size == 0 || line->at[line->size - 1] != '\r') return false;
    line->size--;
    return true;
}

static bool status_read(struct text line, u32 *status) {
    struct text start = TEXT("HTTP/1.1 ");
    u64 code;
    if (!starts_with(line, start) || line.size < start.size + 3) return false;
    if (line.size > start.size + 3 && line.at[start.size + 3] != ' ') return false;
    if (!number_read((struct text){line.at + start.size, 3}, &code)) return false;
    *status = (u32)code;
    return true;
}

static bool header_read(struct text line, const u8 *proof, struct answer *answer) {
    struct text name, value = line;
    if (!take_until(&value, ':', &name)) return false;
    while (take(&value, ' ')) {}
    if (same_name(name, TEXT(PROOF_HEADER))) {
        if (answer->proved) return false;
        answer->proved = true;
        return is_proof(value, proof);
    }
    if (same_name(name, TEXT("Content-Length"))) {
        if (answer->sized) return false;
        answer->sized = true;
        return number_read(value, &answer->length);
    }
    return !same_name(name, TEXT("Transfer-Encoding"));
}

/* Reads one head, its empty line included: a status, `proof` stated once, and at most one length. */
static bool answer_read(struct text head, const u8 *proof, struct answer *answer) {
    struct text rest = head, line;
    *answer = (struct answer){0, false, false, 0};
    if (!take_line(&rest, &line) || !status_read(line, &answer->status)) return false;
    while (take_line(&rest, &line)) {
        if (line.size == 0) return rest.size == 0 && answer->proved;
        if (!header_read(line, proof, answer)) return false;
    }
    return false;
}

struct printed {
    u32 code;
    struct text out, err;
};

/* Reads what the command prints: its exit code and the length of standard output on one line, then the two streams. */
static bool printed_read(struct text body, struct printed *printed) {
    struct text rest = body, code, length;
    u64 exits, size;
    if (!take_until(&rest, ' ', &code) || !number_read(code, &exits) || exits > 255) return false;
    if (!take_until(&rest, '\n', &length) || !number_read(length, &size) || size > rest.size) return false;
    *printed = (struct printed){(u32)exits, {rest.at, (usize)size}, from(rest, (usize)size)};
    return true;
}

/* -- the process ------------------------------------------------------------------------------------------------- */

#ifndef START_FIELD
#define START_FIELD 19
#endif

/* Reads the clock ticks between the boot and the process's creation, field 22 of `/proc/self/stat`; the fields after the
 * process's name, which may hold anything, begin at the third. */
static bool created_read(struct text file, u64 *ticks) {
    usize name_end = file.size;
    while (name_end > 0 && file.at[name_end - 1] != ')') name_end--;
    struct text rest = from(file, name_end), field;
    if (name_end == 0 || !take(&rest, ' ')) return false;
    for (u32 i = 0; i <= START_FIELD; i++)
        if (!take_until(&rest, ' ', &field)) return false;
    return number_read(field, ticks);
}

/* Whether `list`, names joined by commas, holds `name`. */
static bool lists(struct text list, struct text name) {
    struct text one;
    while (take_until(&list, ',', &one))
        if (same(one, name)) return true;
    return same(list, name);
}

/* Whether the variable `written`, `<name>=<value>`, leaves every command to Python. */
static bool withholds(struct text variable) {
    static const struct text harmless[] = {HARMLESS_VARIABLES};
    static const struct text others[] = {OTHERS_VARIABLES};
    usize size = found_at(variable, '=');
    struct text name = {variable.at, size};
    if (same(name, TEXT(NATIVE_VARIABLE))) return size < variable.size && !lists(from(variable, size + 1), TEXT(NATIVE_PART));
    bool read_by_others = false;
    for (usize i = 0; i < COUNT(others); i++) read_by_others = read_by_others || starts_with(name, others[i]);
    for (usize i = 0; i < COUNT(harmless); i++)
        if (same(name, harmless[i])) return false;
    return read_by_others;
}

/* Whether the variable asks for no colour. */
static bool colourless(struct text variable) {
    return same(variable, TEXT("TERM=dumb")) ||
           (starts_with(variable, TEXT("NO_COLOR=")) && variable.size > sizeof "NO_COLOR=" - 1);
}

#endif
