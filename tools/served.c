/* What served as what, out of web text.

       zcat c4-train.00000-of-01024.json.gz | served things.tsv > pairs.tsv

   `things.tsv` holds the known things, one form per line: number, tab, the form in small letters (one or two words;
   plurals get the number of their singular). The text is JSON lines. Every pair found is one line of the output: the
   pattern, the number of the thing that served, the number of what it served as.

       1  use X as a Y              5  make a Y out of X, make a Y from X, a Y made from old X
       2  X can be used as a Y      6  use X instead of a Y
       3  turn X into Y             7  hold X like a Y
       4  X serves as a Y

   Y needs no article: "use bricks as bookends", "used as decoration". A pattern sees the last words only and needs them to
   stand side by side, without a comma or a full stop between them. The same pair counts once in a document. */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---- words and what they are */

enum {
    USE = 1, INTO = 2, MAKE = 4, SERVE = 8, AUX = 16, DET = 32, STOP = 64, HOLD = 128, FIXED = 256, OLD = 512, ADV = 1024, PAST = 2048, MIDDLE = 4096
};

static const struct { int kind; const char *words; } KINDS[] = {
    {USE, "use uses used using reuse reused reusing repurpose repurposed repurposing upcycle upcycled employ employed"},
    {INTO, "turn turns turned turning transform transforms transformed transforming convert converts converted converting make makes "
           "made making repurpose repurposed repurposing upcycle upcycled upcycling recycle recycled recycling"},
    {MAKE, "make makes made making create created creating build building built fashion fashioned fashioning craft crafted crafting "
           "improvise improvised sew sewed"},
    {SERVE, "double doubles doubled doubling serve serves served serving act acts acted acting work works worked function functions "
            "functioned"},
    {AUX, "can could may might will would should must is are was were be been being has have had get gets got to also it that which they"},
    {DET, "a an the your my his her our their its this that these those some any one two three"},
    {PAST, "used reused repurposed upcycled employed turned transformed converted made recycled"},
    {HOLD, "use uses used using hold holds held holding wield wields wielded wielding swing swings swung swinging wear wears wore worn wearing "
           "throw throws threw thrown throwing carry carries carried brandish brandished brandishing wave waved waving hurl hurled"},
    {OLD, "old recycled used empty discarded leftover broken worn unused reclaimed vintage"},
    {ADV, "also easily even well simply just often sometimes nicely perfectly quickly actually later effectively then only always usually "
          "conveniently"},
    {FIXED, "well part soon long far usual normal needed one opposed regards per such possible standard default follows proof evidence"},  /* after "as" */
    {MIDDLE, "as into out from instead like"},  /* where a pattern can have its middle */
    {STOP, "for to in on at of with by and or but when where while if so because as than then from which who that is are was were be been has "
           "have had do does did can could will would may might should must not no it i you he she we they them him me us there here what how "
           "why into onto over under about after before during until through between against without within around up down off out very too "
           "more most much many just also only even still all both each every other such same own rather instead since though although unless "
           "whether"},
};

typedef struct { char *word; int value; } Slot;
typedef struct { Slot *slots; uint32_t mask; } Table;

static uint32_t hash(const char *word) {
    uint32_t h = 2166136261u;
    for (const char *s = word; *s; s++) h = (h ^ (unsigned char)*s) * 16777619u;
    return h;
}

static Slot *with(Table t, const char *word, uint32_t h) {  /* the word's slot, or the empty one where it belongs */
    for (h &= t.mask; t.slots[h].word && strcmp(t.slots[h].word, word); h = (h + 1) & t.mask) {}
    return &t.slots[h];
}

static Slot *at(Table t, const char *word) { return with(t, word, hash(word)); }

static Table table(int bits) { return (Table){calloc((size_t)1 << bits, sizeof(Slot)), (1u << bits) - 1}; }

static Table things, kinds;

static void read_tables(const char *path) {
    things = table(18);
    kinds = table(12);
    FILE *f = fopen(path, "r");
    if (!f) { perror(path); exit(1); }
    char line[4096];
    while (fgets(line, sizeof line, f)) {
        char *form = strchr(line, '\t');
        if (!form) continue;
        *form++ = 0;
        form[strcspn(form, "\n")] = 0;
        Slot *s = at(things, form);
        if (!s->word) *s = (Slot){strdup(form), atoi(line)};
    }
    fclose(f);
    for (size_t i = 0; i < sizeof KINDS / sizeof *KINDS; i++) {
        strcpy(line, KINDS[i].words);
        for (char *w = strtok(line, " "); w; w = strtok(NULL, " ")) {
            Slot *s = at(kinds, w);
            if (!s->word) s->word = strdup(w);
            s->value |= KINDS[i].kind;
        }
    }
}

/* ---- the last words read */

#define LENGTH 32
#define KEPT 64

static struct Word {
    char text[LENGTH];
    int kind;
    int thing;  /* its number, or -1 */
    int apart;  /* what stands before it: 0 a space, 1 a comma, 2 the end of a sentence, a bracket or a figure */
} words[KEPT];

#define W(i) (&words[(i) & (KEPT - 1)])

static int is(long i, const char *text) { return !strcmp(W(i)->text, text); }

static int ends(long i) {  /* the thing whose last word is word i; two words go before one */
    if (!W(i)->apart) {
        char two[2 * LENGTH + 1];
        snprintf(two, sizeof two, "%s %s", W(i - 1)->text, W(i)->text);
        Slot *s = at(things, two);
        if (s->word) return s->value;
    }
    return W(i)->thing;
}

static int phrase(long i, long last) {  /* the thing named by the noun phrase that starts at word i */
    if (W(i)->kind & DET) i++;
    if (W(i)->apart == 2) return -1;
    long j = i, end = -1;
    for (; j <= last && j < i + 6; j++) {
        if ((j > i && W(j)->apart) || (W(j)->kind & (STOP | DET | AUX))) break;
        end = j;
    }
    if (end < 0 || j > last || j >= i + 6) return -1;
    return end > i ? ends(end) : W(end)->thing;
}

static int before(long i) { return W(i)->kind & (STOP | AUX | DET) ? -1 : ends(i); }  /* the thing right before a verb */

/* ---- patterns */

static long told[4096];  /* pairs already seen in this document */
static int ntold;

static void tell(int pattern, int served, int as) {
    if (served < 0 || as < 0 || served == as) return;
    long pair = ((long)served << 20 | as) + 1;
    for (int i = 0; i < ntold; i++) if (told[i] == pair) return;
    if (ntold < 4096) told[ntold++] = pair;
    printf("%d\t%d\t%d\n", pattern, served, as);
}

static int verb(long i, int kind) {  /* is there one in the six words up to i? -1 when something stands between */
    for (long j = i; j > i - 6; j--) {
        if (W(j + 1)->apart) return -1;
        if (W(j)->kind & kind) return 1;
    }
    return 0;
}

static void as_or_into(long i, long last, int as) {
    if (W(i + 1)->apart) return;
    if (as && !is(i + 1, "a") && !is(i + 1, "an") && W(i + 1)->kind & (STOP | DET | AUX | FIXED)) return;
    int thing = phrase(i + 1, last);
    if (thing < 0) return;
    long k = i - 1;
    while (k > i - 3 && (W(k)->kind & ADV) && !W(k)->apart) k--;
    if (W(k + 1)->apart) return;
    int kind = W(k)->kind;
    if (kind & (as ? USE | SERVE : INTO)) {  /* the verb stands right before: "can be used as", "serves as", "made into" */
        if ((!(kind & (PAST | SERVE)) && !(kind & INTO)) || W(k)->apart) return;
        long j = k - 1;
        while (j > k - 6 && (W(j)->kind & (AUX | ADV)) && !W(j)->apart) j--;
        if (W(j + 1)->apart || (j == k - 1 && !(kind & SERVE))) return;
        tell(!as ? 3 : kind & SERVE ? 4 : 2, before(j), thing);
        return;
    }
    for (long j = k - 1; j > k - 8; j--) {
        if (W(j + 1)->apart) return;
        if (W(j)->kind & (as ? USE : INTO)) { tell(as ? 1 : 3, before(k), thing); return; }
    }
}

static void look(long i, long last) {  /* the patterns with their middle at word i */
    if (W(i)->apart || W(i + 1)->apart) return;
    if (is(i, "as") || is(i, "into")) {
        as_or_into(i, last, is(i, "as"));
    } else if (is(i, "out") && is(i + 1, "of")) {
        if (verb(i - 2, MAKE) > 0) tell(5, phrase(i + 2, last), before(i - 1));
    } else if (is(i, "from")) {
        int made = verb(i - 2, MAKE);
        if (made > 0) tell(5, phrase(i + 1, last), before(i - 1));
        else if (!made && (W(i + 1)->kind & OLD) && (is(i - 1, "made") || is(i - 1, "crafted"))) tell(5, phrase(i + 1, last), before(i - 2));
    } else if (is(i, "instead") && is(i + 1, "of")) {
        if (verb(i - 2, USE) > 0) tell(6, before(i - 1), phrase(i + 2, last));
    } else if (is(i, "like") && (is(i + 1, "a") || is(i + 1, "an"))) {
        if (verb(i - 2, HOLD) > 0) tell(7, before(i - 1), phrase(i + 1, last));
    }
}

/* ---- reading */

static long nwords;
static char word[LENGTH];
static int length, apart = 2;

static void take(void) {  /* a word has ended */
    if (!length) return;
    word[length] = 0;
    struct Word *w = W(nwords);
    memcpy(w->text, word, length + 1);
    uint32_t h = hash(word);
    w->kind = with(kinds, word, h)->value;
    Slot *s = with(things, word, h);
    w->thing = s->word ? s->value : -1;
    w->apart = apart;
    nwords++;
    length = apart = 0;
    if (nwords > 10 && W(nwords - 10)->kind & MIDDLE) look(nwords - 10, nwords - 1);  /* nine words after the middle are known */
}

int main(int argc, char **argv) {
    if (argc != 2) { fprintf(stderr, "usage: served things.tsv < text\n"); return 2; }
    read_tables(argv[1]);
    static char block[1 << 16];
    size_t got;
    int skip = 0;  /* 1 after a backslash, then the figures of \uXXXX left to skip, negative */
    while ((got = fread(block, 1, sizeof block, stdin)) > 0) {
        for (size_t p = 0; p < got; p++) {
            unsigned char c = block[p];
            int stop = 0;
            if (skip == 1) {
                skip = 0;
                stop = c == 'n' || c == 'r' || c == 't';
                if (c == 'u') { skip = -4; continue; }
            } else if (skip < 0) {
                if (++skip) continue;
            } else if (c == '\\') {
                skip = 1;
                continue;
            } else {
                if (c >= 'A' && c <= 'Z') c += 32;
                if (c >= 'a' && c <= 'z') { if (length < LENGTH - 1) word[length++] = c; continue; }
                if (c == '\'' || c >= 128) continue;
                stop = strchr(".!?;:()\n{}0123456789", c) != NULL;
            }
            take();
            if (stop) { apart = 2; if (c == '\n') ntold = 0; }
            else if (c == ',' && !apart) apart = 1;
        }
    }
    return 0;
}
