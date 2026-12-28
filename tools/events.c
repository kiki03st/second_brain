/* Who does what to what, counted in web text.

       zcat c4-train.*.json.gz | events words.tsv events.bin

   `words.tsv` has one form per line: N, tab, number, tab, form for one thing; P for more than one of it; then for verbs B for the
   plain form, S with -s, D for what was done, I with -ing. Numbers start from 1; a form may stand for a noun and a verb.

   Counted are sentences such as "the dog chewed up my shoe", "a cat was sleeping on the piano", "cows give milk" and "the ceiling
   collapsed", as (who, verb, small word, whom). Somebody who is only "I" or "she" or not named at all, as in "to climb a tree",
   is number 0, and so is a missing whom. With verb 0 come things that belong together: "the monster under my bed", "the smell of
   rain", and "my dad's socks" as (socks, of, dad). With small word 63 comes what a thing is for: "a knife for cutting bread".
   The output has 16 bytes per row: the key and how often it was seen, both as whole numbers of 8 bytes. The key is, from the
   low end: whom 16 bits, small word 6, verb 14, who 16, then one bit each for whom being many, for who being many. */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WORDS (1 << 20)
#define SLOTS (1u << 26)
#define FULL (SLOTS / 10 * 7)
#define MOST 60  /* words of a sentence */
#define LONG 24  /* letters of a word */
#define OF 18    /* their places among the small words */
#define FOR 16

typedef struct { char form[LONG]; uint16_t one, many, base, does, did, doing; uint8_t kind, small; } Word;
enum { OTHER, DET, SMALL, WAS, WERE, HAS, BEGAN, TO, WHO, CAN, STOP, NOT, IS };

static Word *words;
static uint64_t *keys;
static uint32_t *counts, held;

static uint32_t mix(const char *s, int n) {
    uint32_t h = 2166136261u;
    for (int i = 0; i < n; i++) h = (h ^ (unsigned char)s[i]) * 16777619u;
    return h ^ h >> 15;
}

static Word *look(const char *s, int n, int make) {
    if (n >= LONG) return NULL;
    for (uint32_t h = mix(s, n);; h++) {
        Word *w = &words[h & (WORDS - 1)];
        if (!w->form[0]) {
            if (!make) return NULL;
            memcpy(w->form, s, n);
            return w;
        }
        if (!strncmp(w->form, s, n) && !w->form[n]) return w;
    }
}

static uint32_t place(uint64_t key) {
    uint32_t h = (uint32_t)((key * 11400714819323198485ull) >> 38);
    while (keys[h] && keys[h] != key) h = (h + 1) & (SLOTS - 1);
    return h;
}

static void thin(void) {  /* what was seen only once so far is forgotten when there is no more room */
    uint64_t *old = keys;
    uint32_t *seen = counts;
    keys = calloc(SLOTS, sizeof *keys);
    counts = calloc(SLOTS, sizeof *counts);
    held = 0;
    for (uint32_t i = 0; i < SLOTS; i++) if (old[i] && seen[i] > 1) { uint32_t h = place(old[i]); keys[h] = old[i]; counts[h] = seen[i]; held++; }
    free(old);
    free(seen);
}

static void add(int who, int several, int verb, int small, int whom, int many) {
    uint64_t key = (uint64_t)whom | (uint64_t)small << 16 | (uint64_t)verb << 22 | (uint64_t)who << 36 | (uint64_t)many << 52 | (uint64_t)several << 53;
    if (held >= FULL) thin();
    uint32_t h = place(key);
    if (!keys[h]) { keys[h] = key; held++; }
    counts[h]++;
}

static void tell(char *list, int kind) {
    int n = 0;
    for (char *w = strtok(list, " "); w; w = strtok(NULL, " ")) { Word *x = look(w, (int)strlen(w), 1); x->kind = kind; x->small = kind == SMALL ? ++n : 0; }
}

static Word *said[MOST + 4];
static Word blank;

static int whose[MOST + 4];  /* which noun is written with 's at this place */

static int noun(const Word *w, int *many) {
    if (w->kind) return 0;
    if (w->one) { *many = 0; return w->one; }
    *many = w->many != 0;
    return w->many;
}

/* Whom the verb at `at` is done to, and what small word it takes. */
static void done(int who, int several, int verb, int at, int n, int bare) {
    int k = at + 1, small = 0, many = 0, whom = 0;
    if (said[k]->small || said[k]->kind == TO) { small = said[k]->kind == TO ? 1 : said[k]->small; k++; }
    if (k >= n || said[k]->kind == STOP) { if (bare) add(who, several, verb, small, 0, 0); return; }
    int fixed = said[k]->kind == DET;
    k += fixed;
    if (noun(said[k], &many) && noun(said[k + 1], &many)) k++;  /* the last of two nouns: "her tennis ball" */
    else if (fixed && !noun(said[k], &many) && !said[k]->kind) k++;  /* "a red ball" */
    if (k < n && (whom = noun(said[k], &many))) {
        if (!small && said[k + 1]->small && (k + 2 >= n || said[k + 2]->kind == STOP)) small = said[k + 1]->small;  /* "blew the candle out" */
        add(who, several, verb, small, whom, many);
    }
}

/* "the monster under my bed", "my dad's socks", "a knife for cutting" */
static void together(int i, int n) {
    int several = 0, many = 0, whom, one = noun(said[i], &several);
    if (whose[i] && (whom = noun(said[i + 1], &many) ? i + 1 : !said[i + 1]->kind && noun(said[i + 2], &many) ? i + 2 : 0) && whom < n) {
        if (noun(said[whom + 1], &many) && whom + 1 < n) whom++;
        add(noun(said[whom], &many), many, 0, OF, whose[i], 0);
    }
    if (!one || i + 2 >= n || !said[i + 1]->small || !(said[i - 1]->kind == DET || (i > 1 && said[i - 2]->kind == DET && !said[i - 1]->kind))) return;
    if (said[i + 1]->small == FOR && !said[i + 2]->kind && said[i + 2]->doing && !noun(said[i + 2], &many)) {
        int k = i + 3 + (said[i + 3]->kind == DET);
        add(one, several, said[i + 2]->doing, 63, k < n ? noun(said[k], &many) : 0, many);
        return;
    }
    int k = i + 2, fixed = said[k]->kind == DET;
    k += fixed;
    if (noun(said[k], &many) && noun(said[k + 1], &many)) k++;
    else if (fixed && !noun(said[k], &many) && !said[k]->kind) k++;
    if (k < n && (whom = noun(said[k], &many))) add(one, several, 0, said[i + 1]->small, whom, many);
}

static void sentence(int n) {
    for (int i = n; i < n + 4; i++) { said[i] = &blank; whose[i] = 0; }
    for (int i = 1; i < n; i++) together(i, n);
    for (int i = 1; i < n; i++) {
        int who, several = 0, verb = 0, at = i;  /* at: the verb's place */
        Word *w = said[i];
        if (!w->kind && said[i - 1]->kind == TO && w->base) { done(0, 0, w->base, i, n, 0); continue; }  /* "to climb a tree" */
        if (!w->kind && w->doing && said[i + 1]->kind == DET && !w->one && said[i - 1]->kind != WAS && said[i - 1]->kind != WERE && said[i - 1]->kind != IS) { done(0, 0, w->doing, i, n, 0); continue; }  /* "riding a bike" */
        if (said[i - 1]->kind == WHO) who = 0;
        else {
            if (!(who = noun(said[i - 1], &several))) continue;
            int det = i > 1 && said[i - 2]->kind == DET ? i - 2 : i > 2 && said[i - 3]->kind == DET && !said[i - 2]->kind ? i - 3 : -1;
            if (det < 0) {  /* "cows give milk", only at the beginning and only what is always so */
                if (i > 1 || !several || w->kind || !w->base) continue;
                verb = w->base;
            } else if (det > 0 && (said[det - 1]->kind == SMALL || said[det - 1]->kind == TO)) continue;  /* "the owner of the dog barked" */
        }
        if (!verb) {
            if (w->kind == WAS || w->kind == WERE || w->kind == IS) { at = i + 1 + (said[i + 1]->kind == NOT); verb = said[at]->kind ? 0 : said[at]->doing; }
            else if (w->kind == BEGAN) { at = i + 1; if (said[at]->kind == TO) at++; verb = at == i + 1 ? said[at]->doing : said[at]->base; }
            else if (w->kind == CAN) { at = i + 1; verb = said[at]->kind ? 0 : said[at]->base; }
            else if (!w->kind) verb = w->did ? w->did : several || said[i - 1]->kind == WHO ? w->base : w->does;
        }
        if (!verb) continue;
        done(who, several, verb, at, n, 1);
    }
}

int main(int argc, char **argv) {
    if (argc != 3) return 2;
    words = calloc(WORDS, sizeof *words);
    keys = calloc(SLOTS, sizeof *keys);
    counts = calloc(SLOTS, sizeof *counts);
    FILE *f = fopen(argv[1], "r");
    char kind, form[256];
    int id;
    while (f && fscanf(f, " %c %d %255s", &kind, &id, form) == 3) {
        Word *w = look(form, (int)strlen(form), 1);
        if (!w) continue;
        uint16_t *to = kind == 'N' ? &w->one : kind == 'P' ? &w->many : kind == 'B' ? &w->base : kind == 'S' ? &w->does : kind == 'D' ? &w->did : &w->doing;
        if (!*to) *to = (uint16_t)id;
    }
    if (f) fclose(f);
    char det[] = "the a an my your his her its our their this that these those one two three some every each another no any many several most all";
    char small[] = "to up down out off into on in at from over under through around with for away of onto across behind like against back along by past about after without between inside above below near beneath beside as upon toward";
    char who[] = "i he she they we you it someone somebody everyone everybody nobody people who";
    char was[] = "was", were[] = "were are am", is[] = "is", has[] = "had has have did does do been be", began[] = "began started begins starts start begin", to[] = "to", not[] = "not never slowly suddenly still always just then quietly",
        can[] = "can could would will might should must may cannot can't won't couldn't wouldn't", stop[] = "and but or because when while so if until though which where than";
    tell(det, DET); tell(small, SMALL); tell(who, WHO); tell(was, WAS); tell(were, WERE); tell(is, IS); tell(has, HAS); tell(began, BEGAN); tell(not, NOT); tell(can, CAN); tell(stop, STOP); tell(to, TO);
    Word *comma = look(",", 1, 1);
    comma->kind = STOP;

    char *line = NULL;
    size_t room = 0;
    while (getline(&line, &room, stdin) > 0) {
        char *t = strstr(line, "\"text\":\""), word[LONG + 1];
        if (!t) continue;
        int n = 0, m = 0, bad = 0;  /* words of the sentence, letters of the word */
        for (t += 8;; t++) {
            int c = (unsigned char)*t, end = 0, edge = 0;
            if (!c || c == '"') end = edge = 1;
            else if (c == '\\') { c = *++t; edge = 1; if (c == 'n' || c == 'r' || c == 't') end = 1; else if (c == 'u') { t += 4; } }
            else if (c == 0xE2 && (unsigned char)t[1] == 0x80 && (unsigned char)t[2] == 0x99) { c = '\''; t += 2; }
            else if (c == '.' || c == '!' || c == '?' || c == ';' || c == ':') end = edge = 1;
            if (c >= 'A' && c <= 'Z' && !edge) c += 32;
            if (!edge && ((c >= 'a' && c <= 'z') || c == '\'')) { if (m < LONG) word[m++] = (char)c; continue; }
            if (m) {  /* a word is over */
                Word *w = m < LONG ? look(word, m, 0) : NULL;
                int owner = !w && m > 3 && m < LONG && word[m - 1] == 's' && word[m - 2] == '\'' && (w = look(word, m - 2, 0)) ? w->one : 0;
                if (n < MOST) { whose[n] = owner; said[n++] = owner ? &blank : w ? w : &blank; } else bad = 1;
                m = 0;
            }
            if (c == ',' && !edge) { if (n < MOST) { whose[n] = 0; said[n++] = comma; } }
            else if (!edge && c != ' ' && c != '-' && n < MOST) { whose[n] = 0; said[n++] = comma; }  /* figures, brackets and the like part what is on both sides */
            if (end) { if (n > 2 && !bad) sentence(n); n = bad = 0; }
            if (!*t || (*t == '"' && end)) break;
        }
    }
    f = fopen(argv[2], "wb");
    if (!f) return 1;
    for (uint32_t i = 0; i < SLOTS; i++) if (keys[i] && counts[i] > 1) { uint64_t row[2] = {keys[i], counts[i]}; fwrite(row, 8, 2, f); }
    fclose(f);
    fprintf(stderr, "%u rows held\n", held);
    return 0;
}
