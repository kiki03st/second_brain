/* What is as something as what, out of web text.

       zcat c4-train.00000-of-01024.json.gz | similes words.tsv > counts.tsv

   `words.tsv` holds the words to look for, one form per line: Q for a quality or T for a thing, tab, its number, tab, the
   form in small letters. Things may have two words, and their plurals get the number of their singular. The text is JSON
   lines. The output has one line per comparison: quality, thing, number of documents that make it. These count:

       as slow as a snail      as slow as snails, as slow as the snail      slow like a snail

   "As long as the war" and "as far as the door" compare nothing, for these two words only "as long as a" counts. Nor is
   the book like anything in "as good as the book was". */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* ---- words and what they are */

enum { DET = 1, STOP = 2, VERB = 4, VAGUE = 8, TWO = 16 };

static const struct { int kind; const char *words; } KINDS[] = {
    {DET, "a an the your my his her our their its this that these those some any every each another no"},
    {VERB, "is are was were am can could may might will would should must has have had do does did gets got goes went makes made feels felt feel "
           "looks looked look seems seemed seem becomes became become get turned grew smells smelled tastes tasted sounds sounded stayed remained "
           "stood lay hes shes theyre im youre that which who whom whose where when"},
    {STOP, "for to in on at of with by and or but if while because as than then from into onto over under after before during until through "
           "between against without within around up down off out it i you he she we they him me us them there here what why be been being "
           "not so very too also just only how since though although unless whether"},
    {VAGUE, "well much many soon few little more less most least such same other one two three four five six ten first second last next only own "
            "able available due sure said several various certain possible likely"},
};

#define LENGTH 32

typedef struct { char *word; int kind, thing, quality; } Slot;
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
        if (*line == 'Q') s->quality = atoi(number + 1);
        else if (!s->thing) s->thing = atoi(number + 1);
        if (gap) { *gap = 0; put(all, form)->kind |= TWO; }
    }
    fclose(f);
    for (size_t i = 0; i < sizeof KINDS / sizeof *KINDS; i++) {
        strcpy(line, KINDS[i].words);
        for (char *w = strtok(line, " "); w; w = strtok(NULL, " ")) put(all, w)->kind |= KINDS[i].kind;
    }
}

/* ---- counting */

typedef struct { uint64_t pair; uint32_t n; } Count;

static Count *counts;
static uint64_t mask, used;

static void add(uint64_t pair, uint32_t n) {
    uint64_t h = pair * 0x9E3779B97F4A7C15ull;
    for (h = (h ^ h >> 29) & mask; counts[h].pair && counts[h].pair != pair; h = (h + 1) & mask) {}
    if (!counts[h].pair) { counts[h].pair = pair; used++; }
    counts[h].n += n;
}

static void room(void) {  /* twice as much when it gets narrow */
    if (counts && used * 10 < mask * 7) return;
    Count *old = counts;
    uint64_t size = old ? mask + 1 : 0;
    mask = old ? size * 2 - 1 : (1 << 20) - 1;
    counts = calloc(mask + 1, sizeof(Count));
    if (!counts) { fputs("no memory\n", stderr); exit(1); }
    used = 0;
    for (uint64_t i = 0; i < size; i++) if (old[i].pair) add(old[i].pair, old[i].n);
    free(old);
}

static uint64_t told[4096];  /* pairs already seen in this document */
static int ntold;

static void tell(int quality, int thing) {
    if (!thing) return;
    uint64_t pair = (uint64_t)quality << 32 | (uint32_t)thing;
    for (int i = 0; i < ntold; i++) if (told[i] == pair) return;
    if (ntold < 4096) told[ntold++] = pair;
    room();
    add(pair, 1);
}

/* ---- the last words read */

#define KEPT 64

static struct Word {
    char text[LENGTH];
    int kind, thing, quality;
    int apart;  /* what stands before it: 0 a space, 1 a comma, 2 the end of a sentence, a bracket or a figure */
} words[KEPT];

#define W(i) (&words[(i) & (KEPT - 1)])

static int is(long i, const char *text) { return !strcmp(W(i)->text, text); }

static int a_or_an(long i) { return is(i, "a") || is(i, "an"); }

static int phrase(long i, long last) {  /* the thing named by the noun phrase that starts at word i */
    if (W(i)->apart) return 0;
    if (W(i)->kind & DET) i++;
    if (W(i)->apart) return 0;
    long j = i, end = -1;
    for (; j <= last && j < i + 5; j++) {
        if ((j > i && W(j)->apart) || (W(j)->kind & (DET | STOP | VERB))) break;
        end = j;
    }
    if (end < 0 || j > last || j >= i + 5 || (!W(j)->apart && (W(j)->kind & VERB))) return 0;
    if (end > i && (W(end - 1)->kind & TWO)) {  /* a name of two words goes before one of one */
        char two[2 * LENGTH + 1];
        snprintf(two, sizeof two, "%s %s", W(end - 1)->text, W(end)->text);
        Slot *s = at(twos, two);
        if (s->word) return s->thing;
    }
    return W(end)->thing;
}

static void look(long i, long last) {  /* is something compared at word i, the quality? */
    struct Word *w = W(i);
    if (!w->quality || (w->kind & (DET | STOP | VERB | VAGUE)) || W(i + 1)->apart) return;
    if (is(i - 1, "as") && !w->apart && is(i + 1, "as")) {
        if (a_or_an(i + 2) || (!is(i, "long") && !is(i, "far"))) tell(w->quality, phrase(i + 2, last));
    } else if (is(i + 1, "like") && a_or_an(i + 2)) {
        tell(w->quality, phrase(i + 2, last));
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
    Slot *s = at(all, word);
    w->kind = s->kind;
    w->thing = s->thing;
    w->quality = s->quality;
    w->apart = apart;
    nwords++;
    length = apart = 0;
    if (nwords > 10) look(nwords - 10, nwords - 1);  /* nine words after the quality are known */
}

int main(int argc, char **argv) {
    if (argc != 2) { fprintf(stderr, "usage: similes words.tsv < text\n"); return 2; }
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
            take();
            if (stop) { apart = 2; if (c == '\n') ntold = 0; }
            else if (c == ',' && !apart) apart = 1;
        }
    }
    for (uint64_t i = 0; i <= mask; i++) if (counts[i].pair) {
        printf("%d\t%d\t%u\n", (int)(counts[i].pair >> 32), (int)(uint32_t)counts[i].pair, counts[i].n);
    }
    return 0;
}
