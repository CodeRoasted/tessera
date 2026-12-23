/* `tessr` on Linux x86-64 (ADR-3.2.1.1): asks the clone's running engine for `tessr find`, `tessr brief` and the prompt
 * hook, and prints what it answers. Anything else, and anything in doubt, it hands to Python before it writes a byte.
 *
 * `constants.h` is written from Python's own values by `tools/native_wheel.py`. */

#include <stdbool.h>

#include "constants.h"
#include "sha256.h"
#include "system.h"
#include "text.h"

enum { PATH_ROOM = 4096, HEAD_ROOM = 8 * PATH_ROOM, INBOX_ROOM = 1 << 16, EVENT_ROOM = 1 << 16, FILE_ROOM = 4096 };
enum { INPUT = 0, OUTPUT = 1, ERRORS = 2 };
enum { TRIES = 3 };

#define MILLISECOND 1000000LL
#define MOST_EVENT (64ULL << 20)

static struct {
    long *stack;
    char **words, **variables;
    long count;
} given;

static struct {
    u8 path[PATH_ROOM];
    usize size;
    char script[PATH_ROOM];
} program;

static struct {
    u8 folder[PATH_ROOM];
    usize folder_size;
    char git_dir[PATH_ROOM];
    u64 device, inode;
} clone;

/* The hook's event: its last bytes in `buffer`, and those before them, once it outgrew it, in `file`. */
static struct {
    u8 buffer[EVENT_ROOM];
    usize size;
    u64 filed;
    int file;
    bool taken;
} event = {.file = -1};

/* -- the hand-over ------------------------------------------------------------------------------------------------ */

static void say(struct text text) {
    while (text.size > 0) {
        long done = write_some(ERRORS, text);
        if (done == -EINTR) continue;
        if (done <= 0) return;
        text = from(text, (usize)done);
    }
}

static struct text error_text(long refusal) {
    switch (-refusal) {
        case ENOENT: return TEXT("[Errno 2] No such file or directory");
        case EACCES: return TEXT("[Errno 13] Permission denied");
        case E2BIG: return TEXT("[Errno 7] Argument list too long");
        default: return TEXT("an error of the system");
    }
}

static _Noreturn void refuse_install(long refusal) {
    say(TEXT(INSTALL_START));
    say(text_of(program.script));
    say(TEXT(INSTALL_MIDDLE));
    say(error_text(refusal));
    say(TEXT(INSTALL_END));
    leave(REFUSED_EXIT);
}

static bool file_event(void) {
    struct text rest = {event.buffer, event.size};
    for (u32 refused = 0; rest.size > 0;) {
        long done = write_some(event.file, rest);
        if (done > 0) rest = from(rest, (usize)done);
        else if (++refused == TRIES) return false;
    }
    event.filed += event.size;
    event.size = 0;
    return true;
}

/* Gives Python the event from its first byte. */
static void give_event_back(void) {
    enum { FROM_START = 0 };
    if (!event.taken) return;
    file_event();
    for (u32 i = 0; i < TRIES && call3(SYS_LSEEK, event.file, 0, FROM_START) != 0; i++) {}
    for (u32 i = 0; i < TRIES && call3(SYS_DUP2, event.file, INPUT, 0) != INPUT; i++) {}
}

/* Becomes `.tessr-python <waited> <word>...`. The arguments are the program's own with two in the place of its name and
 * of their count, which the kernel laid just before them. */
static _Noreturn void hand_over(const char *waited) {
    static char *alone[3];
    char **arguments = (char **)given.stack;
    give_event_back();
    if (given.count < 1) arguments = alone;
    arguments[0] = program.script;
    arguments[1] = (char *)waited;
    refuse_install(call3(SYS_EXECVE, (long)program.script, (long)arguments, (long)given.variables));
}

static _Noreturn void hand_over_at_once(void) { hand_over("0"); }

static void require(bool holds) {
    if (!holds) hand_over_at_once();
}

/* -- what the program is and what it was given ---------------------------------------------------------------------- */

static bool path_joined(struct text folder, struct text name, char *path) {
    struct line line = {(u8 *)path, 0, PATH_ROOM, false};
    put(&line, folder);
    put(&line, name);
    put(&line, (struct text){(const u8 *)"", 1});
    return !line.cut;
}

/* Finds this program, and the script beside it. */
static void find_program(void) {
    long size = -1;
    for (u32 i = 0; i < TRIES && size <= 0; i++)
        size = call3(SYS_READLINK, (long)"/proc/self/exe", (long)program.path, sizeof program.path);
    program.size = size > 0 ? (usize)size : 0;
    usize folder = program.size;
    while (folder > 0 && program.path[folder - 1] != '/') folder--;
    if (!path_joined((struct text){program.path, folder}, TEXT(SCRIPT_NAME), program.script)) refuse_install(-ENOENT);
}

enum command { ANOTHER, FIND, BRIEF, HOOK };

static bool word_is(long at, struct text word) { return at < given.count && same(text_of(given.words[at]), word); }

static enum command command_given(void) {
    if (word_is(1, TEXT("find"))) return FIND;
    if (word_is(1, TEXT("brief"))) return BRIEF;
    bool hook = given.count == 5 && word_is(1, TEXT("system")) && word_is(2, TEXT("hint")) && word_is(3, TEXT("--hook")) &&
                word_is(4, TEXT("claude-code"));
    return hook ? HOOK : ANOTHER;
}

/* Hands over when a variable says so; the bits of the environment and the streams otherwise. */
static u32 terminals_given(void) {
    u32 bits = 0;
    for (char **variable = given.variables; *variable != 0; variable++) {
        struct text written_so = text_of(*variable);
        require(!withholds(written_so));
        if (colourless(written_so)) bits |= NO_COLOUR;
    }
    for (int stream = INPUT; stream <= ERRORS; stream++) require(is_open(stream));
    if (is_terminal(OUTPUT)) bits |= OUT_IS_TERMINAL;
    if (is_terminal(ERRORS)) bits |= ERR_IS_TERMINAL;
    return bits;
}

/* The user this process acts as, from what the kernel laid after the environment. */
static u64 acting_user(void) {
    enum { ACTING_USER = 12 };
    char **end = given.variables;
    while (*end != 0) end++;
    for (const u64 *told = (const u64 *)(end + 1); told[0] != 0; told += 2)
        if (told[0] == ACTING_USER) return told[1];
    return ~0ULL;
}

/* -- the clone ------------------------------------------------------------------------------------------------------ */

/* Reads the file at `path`, shorter than `room`, into `into`. */
static struct text file_read(const char *path, u8 *into, usize room) {
    long file = open_file(path);
    require(file >= 0);
    usize size = 0;
    for (;;) {
        long done = read_some((int)file, into + size, room - size);
        if (done == -EINTR) continue;
        require(done >= 0);
        if (done == 0) return (struct text){into, size};
        size += (usize)done;
        require(size < room);
    }
}

static struct text folder_found(void) { return (struct text){clone.folder, clone.folder_size}; }

/* Reads the git directory that the `.git` file at `path` names, from the folder it stands in. */
static void follow_git_file(const char *path) {
    static u8 file[PATH_ROOM];
    struct text named;
    require(git_file_read(file_read(path, file, sizeof file), &named));
    if (named.at[0] == '/') {
        require(path_joined(named, TEXT(""), clone.git_dir));
        return;
    }
    static char folder[PATH_ROOM];
    require(path_joined(folder_found(), TEXT("/"), folder));
    require(path_joined(text_of(folder), named, clone.git_dir));
}

/* Finds the clone of the current folder as git does: in the nearest folder that holds `.git`. Hands over where git reads
 * more than that name: another file system or another user's folder on the way, and a folder that may itself be a
 * repository. */
static void find_clone(void) {
    struct status here, folder, git;
    long size = call3(SYS_GETCWD, (long)clone.folder, sizeof clone.folder, 0);
    require(size > 2 && clone.folder[0] == '/');
    clone.folder_size = (usize)size - 1;
    require(status_of(".", &here) == 0);
    for (;;) {
        char head[PATH_ROOM];
        require(path_joined(folder_found(), TEXT("/.git"), clone.git_dir));
        long found = status_of(clone.git_dir, &git);
        if (found == 0) break;
        require(found == -ENOENT && nothing_at(clone.git_dir));
        require(path_joined(folder_found(), TEXT("/HEAD"), head) && nothing_at(head));
        while (clone.folder_size > 0 && clone.folder[clone.folder_size - 1] != '/') clone.folder_size--;
        require(clone.folder_size > 1);
        clone.folder_size--;
    }
    char path[PATH_ROOM];
    u64 user = acting_user();
    require(path_joined(folder_found(), TEXT(""), path) && status_of(path, &folder) == 0);
    require(folder.device == here.device && folder.user == user && git.user == user);
    if (is_regular(&git)) {
        static char file[PATH_ROOM];
        require(path_joined(text_of(clone.git_dir), TEXT(""), file));
        follow_git_file(file);
        require(status_of(clone.git_dir, &git) == 0 && git.user == user);
    }
    require(is_folder(&git));
    clone.device = git.device;
    clone.inode = git.inode;
}

/* -- the engine ------------------------------------------------------------------------------------------------------- */

/* How long an operation on the connection may wait: until the instant `end`, or for `each` milliseconds. */
struct patience {
    s64 end;
    s64 each;
};

static s64 milliseconds_left(struct patience patience) {
    if (patience.end == 0) return patience.each;
    s64 left = patience.end - now();
    return left > 0 ? (left + MILLISECOND - 1) / MILLISECOND : 0;
}

enum outcome { DONE, BROKEN, TIMED_OUT };

static enum outcome wait_for(int file, u16 wanted, struct patience patience) {
    for (;;) {
        long ready = poll_one(file, wanted, milliseconds_left(patience));
        if (ready > 0) return DONE;
        if (ready == 0) return TIMED_OUT;
        if (ready != -EINTR) return BROKEN;
    }
}

struct connection {
    int socket;
    struct patience patience;
    u8 proof[PROOF];
    /* What was received and not read yet, at `read` in `inbox`. */
    usize read, received;
};

static u8 inbox[INBOX_ROOM];

static enum outcome send_all(struct connection *connection, struct text bytes, bool more) {
    while (bytes.size > 0) {
        long done = send_some(connection->socket, bytes, more);
        if (done > 0) {
            bytes = from(bytes, (usize)done);
            continue;
        }
        if (done == -EINTR) continue;
        if (done != -EAGAIN) return BROKEN;
        enum outcome ready = wait_for(connection->socket, WRITABLE, connection->patience);
        if (ready != DONE) return ready;
    }
    return DONE;
}

static enum outcome receive(struct connection *connection, u8 *into, usize room, usize *received) {
    for (;;) {
        enum outcome ready = wait_for(connection->socket, READABLE, connection->patience);
        if (ready != DONE) return ready;
        long done = receive_some(connection->socket, into, room);
        if (done == -EINTR || done == -EAGAIN) continue;
        if (done <= 0) return BROKEN;
        *received = (usize)done;
        return DONE;
    }
}

/* Reads the next head whole, and what it says. */
static enum outcome receive_head(struct connection *connection, struct answer *answer) {
    usize looked = 0;
    for (;;) {
        struct text held = {inbox + connection->read, connection->received - connection->read};
        usize end = head_end(held, looked);
        if (end > 0) {
            connection->read += end;
            return answer_read((struct text){held.at, end}, connection->proof, answer) ? DONE : BROKEN;
        }
        looked = held.size > 3 ? held.size - 3 : 0;
        if (connection->received == sizeof inbox) return BROKEN;
        usize more;
        enum outcome received = receive(connection, inbox + connection->received, sizeof inbox - connection->received, &more);
        if (received != DONE) return received;
        connection->received += more;
    }
}

/* The question: the words after `tessr`, or the hook's event, after the clone's folder and what the streams are. */
struct question {
    enum command command;
    struct text path;
    u8 start[PATH_ROOM + 8];
    usize start_size;
    struct text words;
    u64 size;
};

/* The words after `tessr`, each with its NUL, where they lie: the kernel lays them one after another. */
static struct text words_given(void) {
    const char *first = given.words[1], *next = first;
    for (long i = 1; i < given.count; i++) {
        require(given.words[i] == next);
        next += length_of(next) + 1;
    }
    return (struct text){(const u8 *)first, (usize)(next - first)};
}

static void write_question(struct question *question, enum command command, u32 terminals) {
    question->command = command;
    question->path = command == FIND ? TEXT("/v1/find") : command == BRIEF ? TEXT("/v1/brief") : TEXT("/v1/hint");
    struct line start = {question->start, 0, sizeof question->start, false};
    put_number(&start, terminals);
    put(&start, (struct text){(const u8 *)"", 1});
    put(&start, folder_found());
    put(&start, (struct text){(const u8 *)"", 1});
    require(!start.cut);
    question->start_size = start.size;
    question->words = command == HOOK ? (struct text){event.buffer, event.size} : words_given();
    question->size = start.size + event.filed + question->words.size;
}

static void put_proof(struct line *line, struct text first, const u8 *nonce, struct text id, struct text git_dir) {
    put(line, first);
    put(line, (struct text){nonce, 2 * NONCE});
    put(line, TEXT("\n"));
    put(line, id);
    put(line, TEXT("\n"));
    put(line, git_dir);
}

/* Writes the request's head, and the proof the engine must answer with. */
static struct text write_request(const struct question *question, const struct endpoint *endpoint, struct text id, u8 *proof) {
    static u8 git_dir_room[3 * PATH_ROOM], message_room[HEAD_ROOM], head_room[HEAD_ROOM];
    struct line git_dir = {git_dir_room, 0, sizeof git_dir_room, false};
    struct line message = {message_room, 0, sizeof message_room, false};
    struct line head = {head_room, 0, sizeof head_room, false};
    u8 drawn[NONCE], nonce[2 * NONCE], credential[PROOF];

    require(call3(SYS_GETRANDOM, (long)drawn, sizeof drawn, 0) == sizeof drawn);
    hex_write(drawn, sizeof drawn, nonce);
    put_quoted(&git_dir, text_of(clone.git_dir));
    put_proof(&message, TEXT("tessera engine\n"), nonce, id, written(&git_dir));
    proof_write(endpoint->key, written(&message), proof);
    message.size = 0;
    put_proof(&message, TEXT("tessera client\n"), nonce, id, written(&git_dir));
    put(&message, TEXT("\nPOST\n"));
    put(&message, question->path);
    proof_write(endpoint->key, written(&message), credential);

    put(&head, TEXT("POST "));
    put(&head, question->path);
    put(&head, TEXT(" HTTP/1.1\r\nHost: 127.0.0.1:"));
    put_number(&head, endpoint->port);
    put(&head, TEXT("\r\nAuthorization: " PROOF_SCHEME " "));
    put(&head, (struct text){credential, sizeof credential});
    put(&head, TEXT("\r\n" NONCE_HEADER ": "));
    put(&head, (struct text){nonce, sizeof nonce});
    put(&head, TEXT("\r\n" GIT_DIR_HEADER ": "));
    put(&head, written(&git_dir));
    put(&head, TEXT("\r\n" PROGRAM_HEADER ": "));
    put_quoted(&head, (struct text){program.path, program.size});
    put(&head, TEXT("\r\n" API_HEADER "\r\n" BUILD_HEADER ": " BUILD "\r\n"));
    if (question->command == HOOK) put(&head, TEXT(DOOR_HEADER ": " HINT_DOOR "\r\n"));
    put(&head, TEXT("Content-Type: application/octet-stream\r\nExpect: 100-continue\r\nContent-Length: "));
    put_number(&head, question->size);
    put(&head, TEXT("\r\n\r\n"));
    require(!git_dir.cut && !message.cut && !head.cut);
    return written(&head);
}

static enum outcome send_question(struct connection *connection, const struct question *question) {
    bool rest = question->size > question->start_size;
    enum outcome sent = send_all(connection, (struct text){question->start, question->start_size}, rest);
    s64 offset = 0;
    while (sent == DONE && (u64)offset < event.filed) {
        long done = send_file(connection->socket, event.file, &offset, (usize)(event.filed - (u64)offset));
        if (done > 0 || done == -EINTR) continue;
        sent = done == -EAGAIN ? wait_for(connection->socket, WRITABLE, connection->patience) : BROKEN;
    }
    return sent == DONE ? send_all(connection, question->words, false) : sent;
}

/* The bytes of an answer of `length`, whole. */
static enum outcome receive_body(struct connection *connection, u64 length, struct text *body) {
    usize held = connection->received - connection->read, size = (usize)length;
    u8 *into = inbox + connection->read;
    if (size > sizeof inbox - connection->read) {
        into = memory(size);
        if (into == 0) return BROKEN;
        for (usize i = 0; i < held; i++) into[i] = inbox[connection->read + i];
    }
    while (held < size) {
        usize more;
        enum outcome received = receive(connection, into + held, size - held, &more);
        if (received != DONE) return received;
        held += more;
    }
    *body = (struct text){into, size};
    return DONE;
}

enum { GO_AHEAD = 100, ANSWERED = 200 };

/* Asks for the go-ahead, which proves the key before a word of the question is sent. */
static enum outcome await_go_ahead(struct connection *connection, struct text head) {
    struct answer answer;
    enum outcome done = send_all(connection, head, false);
    do {
        if (done == DONE) done = receive_head(connection, &answer);
        if (done != DONE) return done;
    } while (answer.status > GO_AHEAD && answer.status < ANSWERED);
    return answer.status == GO_AHEAD ? DONE : BROKEN;
}

static enum outcome await_answer(struct connection *connection, const struct question *question, struct printed *printed) {
    struct answer answer;
    struct text body;
    enum outcome done = send_question(connection, question);
    do {
        if (done == DONE) done = receive_head(connection, &answer);
        if (done != DONE) return done;
    } while (answer.status < ANSWERED);
    if (answer.status != ANSWERED || !answer.sized) return BROKEN;
    done = receive_body(connection, answer.length, &body);
    if (done != DONE) return done;
    return printed_read(body, printed) ? DONE : BROKEN;
}

/* -- what is printed ---------------------------------------------------------------------------------------------------- */

/* Writes one stream of the answer. The first byte of the answer that cannot be written hands over; a reader that leaves
 * ends the stream; a disk that fills in the middle ends the command. */
static bool print(int stream, struct text text, bool *begun) {
    while (text.size > 0) {
        long done = write_some(stream, text);
        if (done > 0) {
            *begun = true;
            text = from(text, (usize)done);
        } else if (done == -EAGAIN) {
            poll_one(stream, WRITABLE, -1);
        } else if (done == -EPIPE) {
            return true;
        } else if (done != -EINTR) {
            require(*begun);
            return false;
        }
    }
    return true;
}

static _Noreturn void print_and_leave(const struct printed *printed) {
    const struct action ignore = {IGNORED, 0, 0, 0};
    bool begun = false;
    on_signal(BROKEN_PIPE, &ignore, 0);
    if (!print(OUTPUT, printed->out, &begun)) {
        say(TEXT("tessr: error: standard output could not be written whole\n"));
        leave(1);
    }
    leave(print(ERRORS, printed->err, &begun) ? (int)printed->code : 1);
}

/* -- the three reads ------------------------------------------------------------------------------------------------------ */

static struct endpoint endpoint;

static struct text clone_file(const char *name, u8 *into) {
    static char path[PATH_ROOM];
    require(path_joined(text_of(clone.git_dir), text_of(name), path));
    return file_read(path, into, FILE_ROOM);
}

/* Connects to the engine that `engine.json` names, of this program's build. */
static int connect_engine(struct patience patience) {
    static u8 file[FILE_ROOM];
    require(endpoint_read(clone_file("/tessera/engine.json", file), TEXT(BUILD), &endpoint));
    long socket = open_socket();
    require(socket >= 0);
    long connected = connect_to((int)socket, endpoint.port);
    if (connected != 0) {
        enum { UNDER_WAY = 115 };
        require(connected == -UNDER_WAY || connected == -EINTR);
        require(wait_for((int)socket, WRITABLE, patience) == DONE);
    }
    return (int)socket;
}

static enum outcome ask(struct connection *connection, const struct question *question, struct patience answering,
                        struct printed *printed) {
    static u8 file[FILE_ROOM];
    struct text id;
    require(clone_id_read(clone_file("/tessera/clone-id", file), clone.device, clone.inode, &id));
    enum outcome ready = await_go_ahead(connection, write_request(question, &endpoint, id, connection->proof));
    if (ready != DONE) {
        if (answering.end == 0) hand_over_at_once();
        return ready;
    }
    connection->patience = answering;
    return await_answer(connection, question, printed);
}

static _Noreturn void serve_question(enum command command, u32 terminals) {
    static struct question question;
    static struct connection connection;
    struct printed printed;
    find_clone();
    connection.patience = (struct patience){0, GO_AHEAD_MS};
    connection.socket = connect_engine(connection.patience);
    write_question(&question, command, terminals);
    enum outcome asked = ask(&connection, &question, (struct patience){0, endpoint.answer_ms}, &printed);
    if (asked == DONE) print_and_leave(&printed);
    if (asked == BROKEN) hand_over_at_once();
    static u8 seconds[21];
    struct line waited = {seconds, 0, sizeof seconds - 1, false};
    put_number(&waited, (endpoint.answer_ms + 999) / 1000);
    hand_over((const char *)seconds);
}

static void interrupted(int signal) {
    (void)signal;
    leave(0);
}

/* Ctrl-C ends the hook as Python's does: exit 0, with nothing printed. An `exec` undoes it. */
static void end_quietly_on_interrupt(void) {
    enum { WITH_RESTORER = 0x04000000 };
    const struct action quiet = {interrupted, WITH_RESTORER, 0, 0};
    struct action was = {0, 0, 0, 0};
    if (on_signal(INTERRUPT, 0, &was) == 0 && was.handler != IGNORED) on_signal(INTERRUPT, &quiet, 0);
}

/* The instant this process was created, on the clock of `now`. */
static s64 created(void) {
    static u8 file[FILE_ROOM];
    u64 ticks;
    require(created_read(file_read("/proc/self/stat", file, sizeof file), &ticks));
    return (s64)ticks * (10 * MILLISECOND);
}

/* Reads the event until it ends; the time it has first is up at `late`, and all of it at `end`. */
static bool event_ended(s64 late, s64 end) {
    enum outcome waited = DONE;
    bool in_time = true;
    event.taken = true;
    for (u32 refused = 0;;) {
        waited = wait_for(INPUT, READABLE, (struct patience){in_time ? late : end, 0});
        if (waited == TIMED_OUT && in_time) {
            in_time = false;
            continue;
        }
        if (waited == TIMED_OUT || event.filed > MOST_EVENT) {
            while (now() < end) poll_one(-1, 0, milliseconds_left((struct patience){end, 0}));
            print_and_leave(&(struct printed){0, TEXT(LATE_LINE), {0, 0}});
        }
        if (event.size == sizeof event.buffer) require(file_event());
        long done = read_some(INPUT, event.buffer + event.size, sizeof event.buffer - event.size);
        if (done == 0) return in_time;
        if (done > 0) event.size += (usize)done;
        else if (done != -EINTR && done != -EAGAIN && ++refused == TRIES) hand_over_at_once();
    }
}

static _Noreturn void serve_hook(void) {
    static struct question question;
    static struct connection connection;
    struct printed printed;
    struct status declared;
    static char registries[PATH_ROOM];
    end_quietly_on_interrupt();
    s64 begun = created(), late = begun + LATE_EVENT_MS * MILLISECOND, end = begun + HOOK_MS * MILLISECOND;
    find_clone();
    require(path_joined(folder_found(), TEXT("/" REGISTRIES_FILE), registries));
    require(status_of(registries, &declared) == 0 && is_regular(&declared));
    connection.patience = (struct patience){late, 0};
    connection.socket = connect_engine(connection.patience);
    event.file = (int)memory_file();
    require(event.file >= 0);
    bool in_time = event_ended(late, end);
    connection.patience.end = in_time ? late : end;
    write_question(&question, HOOK, 0);
    enum outcome asked = ask(&connection, &question, connection.patience, &printed);
    if (asked == DONE) print_and_leave(&printed);
    hand_over(!in_time ? EVENT_LATE : asked == TIMED_OUT ? LATE_EVENT_SECONDS : "0");
}

static _Noreturn void run(long *stack) {
    given.stack = stack;
    given.count = stack[0];
    given.words = (char **)(stack + 1);
    given.variables = given.words + given.count + 1;
    find_program();
    enum command command = command_given();
    if (command == ANOTHER) hand_over_at_once();
    u32 terminals = terminals_given();
    if (command == HOOK) serve_hook();
    serve_question(command, terminals);
}

#ifndef TESSR_HOSTED
static _Noreturn void begin(long *stack) { run(stack); }
#endif
