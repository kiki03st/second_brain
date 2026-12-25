/* What is likened to what, out of web text.

       zcat c4-train.00000-of-01024.json.gz | likened words.tsv > counts.tsv

   `words.tsv` holds the words to look for, one form per line: a letter, tab, its number, tab, the form in small letters. T
   is for what something can be likened to, which may have two words, N for a noun, M for its plural, V for a plural that is
   also what something does ("drives"). The text is JSON lines. The output has one line per pair: way, noun, thing, number of
   documents that say it. These are the ways:

       1  the moon looked like a coin, the moon is round like a coin
       2  a coin-like moon

   Who likes what is no likeness: "does the child like cake", "the children like cake". */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---- words and what they are */

enum { DET = 1, STOP = 2, VERB = 4, TWO = 8, THE = 16, HELPS = 32, SKIP = 64, JOINS = 128, WHO = 256, DOES = 512 };

static const struct { int kind; const char *words; } KINDS[] = {
    {DET, "a an the your my his her our their its this that these those some any every each another no"},
    {THE, "the your my his her our their its this that these those"},
    {VERB, "is are was were be been being looks looked look seems seemed seem becomes became become feels felt feel gets got grew smells smelled "
           "tastes tasted sounds sounded stayed remained "
           "am can could may might will would should must has have had do does did goes went makes made get turned stood lay hes shes theyre im youre when where"},
    {VERB | WHO, "that which who whom whose"},
    {STOP, "for to in on at of with by and or but if while because as than then from into onto over under after before during until through "
           "between against without within around up down off out it i you he she we they him me us them there here what why "
           "not so very too also just only how since though although unless whether"},
    {HELPS, "can could may might will would should must do does did dont doesnt didnt cant couldnt wont wouldnt id youd theyd to lets i you he she we they who if"},
    {SKIP, "not so very too also just only all almost exactly really quite rather more much now then still even always often sometimes suddenly"},
    {JOINS, "with and or but"},
};

#define LENGTH 32

typedef struct { char *word; int kind, thing, one, many; } Slot;
typedef struct { Slot *slots; uint32_t mask; } Table;

static Slot *at(Table t, const char *word) {  /* the word's slot, or the empty one where it belongs */
    uint32_t h = 2166136261u;
    for (const char *s = word; *s; s++) h = (h ^ (unsigned char)*s) * 16777619u;
    for (h &= t.mask; t.slots[h].word && strcmp(t.slots[h].word, word); h = (h + 1) & t.mask) {}
    return &t.slots[h];
}

static Slot *put(Table t, const char *word) {
    Slot *s = at(t, word);
    if (!s->word) s->word = strdup(word);
    return s;
}

static Table table(int bits) { return (Table){calloc((size_t)1 << bits, sizeof(Slot)), (1u << bits) - 1}; }

static Table all, twos;

static void read_tables(const char *path) {
    all = table(18);
    twos = table(16);
    FILE *f = fopen(path, "r");
    if (!f) { perror(path); exit(1); }
    char line[4096];
    while (fgets(line, sizeof line, f)) {
        line[strcspn(line, "\n")] = 0;
        char *number = strchr(line, '\t'), *form = number ? strchr(number + 1, '\t') : NULL;
        if (!form) continue;
        *form++ = 0;
        char *gap = strchr(form, ' ');
        Slot *s = put(gap ? twos : all, form);
        if (*line == 'V') s->kind |= DOES;
        else {
            int *where = *line == 'T' ? &s->thing : *line == 'N' ? &s->one : &s->many;
            if (!*where) *where = atoi(number + 1);
        }
        if (gap) { *gap = 0; put(all, form)->kind |= TWO; }
    }
    fclose(f);
    for (size_t i = 0; i < sizeof KINDS / sizeof *KINDS; i++) {
        strcpy(line, KINDS[i].words);
        for (char *w = strtok(line, " "); w; w = strtok(NULL, " ")) put(all, w)->kind |= KINDS[i].kind;
    }
}

/* ---- counting */

typedef struct { uint64_t pair; uint32_t n, last; } Count;  /* last: the document it was seen in */

static Count *counts;
static uint64_t mask, used;
static uint32_t document = 1;

static Count *slot(uint64_t pair) {
    uint64_t h = pair * 0x9E3779B97F4A7C15ull;
    for (h = (h ^ h >> 29) & mask; counts[h].pair && counts[h].pair != pair; h = (h + 1) & mask) {}
    return &counts[h];
}

static void room(void) {  /* twice as much when it gets narrow */
    if (counts && used * 10 < mask * 7) return;
    Count *old = counts;
    uint64_t size = old ? mask + 1 : 0;
    mask = old ? size * 2 - 1 : (1 << 20) - 1;
    counts = calloc(mask + 1, sizeof(Count));
    if (!counts) { fputs("no memory\n", stderr); exit(1); }
    for (uint64_t i = 0; i < size; i++) if (old[i].pair) *slot(old[i].pair) = old[i];
    free(old);
}

static void tell(int way, int noun, int thing) {
    if (!noun || !thing) return;
    room();
    uint64_t pair = (uint64_t)way << 60 | (uint64_t)noun << 30 | (uint64_t)thing;
    Count *c = slot(pair);
    if (!c->pair) { c->pair = pair; used++; }
    if (c->last != document) { c->last = document; c->n++; }
}

/* ---- the last words read */

#define KEPT 64

static struct Word {
    char text[LENGTH];
    int kind, thing, one, many;
    int apart;  /* what stands before it: 0 a space, 1 a comma, 2 the end of a sentence, a bracket or a figure */
    int dash;  /* it hangs on the word before by a dash */
} words[KEPT];

#define W(i) (&words[(i) & (KEPT - 1)])
#define NOUN(i) (W(i)->one ? W(i)->one : W(i)->many)

static int is(long i, const char *text) { return !strcmp(W(i)->text, text); }

static int phrase(long i, long last) {  /* the thing named by the noun phrase that starts at word i */
    if (W(i)->apart) return 0;
    if (W(i)->kind & DET) i++;
    if (W(i)->apart) return 0;
    long j = i, end = -1;
    for (; j <= last && j < i + 5; j++) {
        if ((j > i && W(j)->apart) || (W(j)->kind & (DET | STOP | VERB))) break;
        end = j;
    }
    if (end < 0 || j > last || (!W(j)->apart && W(j)->kind & VERB && !(W(j)->kind & WHO))) return 0;
    while (end > i && !W(end)->thing && !W(end)->one) end--;  /* "a bell rang" */
    if (end > i && (W(end - 1)->kind & TWO)) {  /* a name of two words goes before one of one */
        char two[2 * LENGTH + 1];
        snprintf(two, sizeof two, "%s %s", W(end - 1)->text, W(end)->text);
        Slot *s = at(twos, two);
        if (s->word) return s->thing;
    }
    return W(end)->thing;
}

static int subject(long i) {  /* what "like" at word i is said of, or 0 */
    if (W(i - 1)->kind & HELPS) return 0;  /* "would like a" */
    for (long j = i - 1; j > i - 6; j--) {
        if (W(j + 1)->apart) return 0;
        int kind = W(j)->kind, close = j == i - 1;
        if (kind & (VERB | SKIP)) continue;
        if (kind & (DET | STOP | HELPS)) return 0;
        int what = NOUN(j);
        if (!what) continue;  /* "her hair fell softly like" */
        if (close && !W(j)->one && kind & DOES && !W(j)->apart && W(j - 1)->one) continue;  /* "the car drives like" */
        for (long k = j - 1; k > j - 6; k--) {
            int before = W(k)->kind;
            if (W(k + 1)->apart) return close ? 0 : what;
            if (before & THE || is(k, "with")) { if (close && !W(j)->one) return 0; goto found; }  /* "the children like" */
            if (before & DET) { if (close) return 0; goto found; }
            if (before & JOINS) return close ? 0 : what;
            if (before & (STOP | VERB | HELPS)) return 0;
            continue;
        found:
            for (k--; !W(k + 1)->apart && k > j - 7 && W(k)->kind & SKIP; k--) {}
            if (W(k + 1)->apart) return what;
            if (close && W(k)->kind & HELPS) return 0;  /* "does the child like" */
            return W(k)->kind & STOP && !(W(k)->kind & (JOINS | SKIP)) && !is(k + 1, "with") ? 0 : what;  /* not "went through the door like" */
        }
        return close ? 0 : what;
    }
    return 0;
}

static int head(long i, long last) {  /* the last noun of the noun phrase that goes on at word i, or 0 */
    int found = 0;
    for (long j = i; j <= last && j < i + 4 && !W(j)->apart && !(W(j)->kind & (DET | STOP | VERB)); j++) {
        if (NOUN(j)) found = NOUN(j);
        else if (found) break;
    }
    return found;
}

static void look(long i, long last) {  /* is something likened to something by the "like" at word i? */
    if (!is(i, "like") || W(i)->apart || W(i + 1)->apart) return;
    if (!W(i)->dash) tell(1, subject(i), phrase(i + 1, last));
    else if (!W(i - 1)->dash && !W(i + 1)->dash) tell(2, head(i + 1, last), W(i - 1)->thing);
}

/* ---- reading */

static long nwords;
static char word[LENGTH];
static int length, apart = 2, dash;

static void take(void) {  /* a word has ended */
    if (!length) return;
    word[length] = 0;
    struct Word *w = W(nwords);
    memcpy(w->text, word, length + 1);
    Slot *s = at(all, word);
    w->kind = s->kind;
    w->thing = s->thing;
    w->one = s->one;
    w->many = s->many;
    w->apart = apart;
    w->dash = dash;
    nwords++;
    length = apart = dash = 0;
    if (nwords > 10) look(nwords - 10, nwords - 1);  /* nine words after "like" are known */
}

int main(int argc, char **argv) {
    if (argc != 2) { fprintf(stderr, "usage: likened words.tsv < text\n"); return 2; }
    read_tables(argv[1]);
    room();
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
                stop = strchr(".!?;:()\n{}0123456789\"", c) != NULL;
            }
            int ends = length;
            take();
            dash = ends && c == '-';
            if (stop) { apart = 2; if (c == '\n') document++; }
            else if (c == ',' && !apart) apart = 1;
        }
    }
    for (uint64_t i = 0; i <= mask; i++) if (counts[i].pair) {
        uint64_t p = counts[i].pair;
        printf("%d\t%d\t%d\t%u\n", (int)(p >> 60), (int)(p >> 30 & 0x3fffffff), (int)(p & 0x3fffffff), counts[i].n);
    }
    return 0;
}
