/* What follows from what, out of web text: whole sentences of people, cut in two.

       zcat c4-train.00000-of-01024.json.gz | clauses > pairs.tsv

   The text is JSON lines. The output has one line per sentence: a letter, tab, its first part, tab, its second part, in small
   letters. Sentences with names in them (a capital inside), figures or brackets are left out, and so are long ones. The letters:

       w  without music, parties would be boring             music | parties would be boring
       n  if there were no clocks, we would be late          clocks | we would be late
       i  if everyone could fly, roads would be empty        everyone could fly | roads would be empty
       e  when i opened the box, a cat jumped out            i opened the box | a cat jumped out
       b  the dog barked because the bell rang               the dog barked | the bell rang
       m  to keep birds away, hang up old discs              keep birds away | hang up old discs
       q  what if shoes could talk                           shoes could talk | */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LONG 170  /* letters of a sentence */
#define FEW 3
#define MANY 26  /* words of a sentence */

static int begins(const char *s, const char *with) { return !strncmp(s, with, strlen(with)); }

static int any(const char *s, const char *const *list) {  /* the length of the one it begins with, or 0 */
    for (; *list; list++) if (begins(s, *list)) return (int)strlen(*list);
    return 0;
}

static int has(const char *s, const char *const *list) {
    for (; *list; list++) if (strstr(s, *list)) return 1;
    return 0;
}

static int count(const char *s) {
    int n = *s != 0;
    for (; *s; s++) n += *s == ' ';
    return n;
}

static void tell(char kind, char *first, char *second, int least) {
    while (*second == ' ') second++;
    int a = count(first), b = count(second);
    if (a < 1 || a > 14 || b < least || b > 16) return;
    printf("%c\t%s\t%s\n", kind, first, second);
}

static const char *const WOULD[] = {" would ", " could ", " wouldn't ", " couldn't ", " cannot ", " can't ", " will ", " won't ", " might ", "'d ", "'ll ", NULL};
static const char *const COULD[] = {" would ", " could ", " wouldn't ", " couldn't ", " might ", "'d ", NULL};
static const char *const NO[] = {"if there were no ", "if there was no ", "if there is no ", "if there are no ", "if there weren't any ", "if we had no ", "if people had no ", NULL};
static const char *const WHO[] = {"everyone ", "everybody ", "every one ", "no one ", "nobody ", "people ", "all people ", "we ", "humans ", "all of us ", "none of us ", "the world ",
    "animals ", "all ", "children ", "men ", "women ", "cars ", "trees ", "dogs ", "cats ", "the sun ", "the earth ", "money ", "it ", "you ", NULL};
static const char *const DID[] = {"i opened ", "i got ", "i went ", "i woke ", "i looked ", "i walked ", "i came ", "i turned ", "i arrived ", "i entered ", "i sat ", "i reached ", "i saw ",
    "i was ", "we got ", "we went ", "we were ", "we came ", "we arrived ", "we opened ", "we looked ", "the kids ", "the children ", "the teacher ", "my friend ", "he opened ", "she opened ", NULL};
static const char *const AIM[] = {"reduce ", "prevent ", "stop ", "avoid ", "keep ", "help ", "improve ", "save ", "protect ", "fix ", "get rid ", "remember ", "find ", "remove ", "increase ",
    "encourage ", "teach ", "clean ", "catch ", "hold ", "carry ", "repair ", "warm ", "cool ", "measure ", "make ", NULL};
static const char *const DO[] = {"use ", "install ", "put ", "place ", "build ", "create ", "give ", "let ", "make ", "turn ", "try ", "add ", "hang ", "plant ", "wear ", "ask ", "tie ", "wrap ",
    "paint ", "set ", "attach ", "fill ", "cut ", "stick ", "cover ", "offer ", "start ", "provide ", NULL};

static void sentence(char *s) {
    int words = count(s), skip;
    if (words < FEW || words > MANY) return;
    char *comma = strstr(s, ", "), *second = comma ? comma + 2 : NULL, *because;
    if (begins(s, "what if ")) { char none[1] = ""; if (words <= 16) tell('q', s + 8, none, 0); return; }
    if (second && begins(s, "without ") && !begins(s + 8, "a doubt") && !begins(s + 8, "further")) {
        char *would = strstr(second, " ");
        if (would && has(second, WOULD)) { *comma = 0; if (count(s + 8) <= 5) tell('w', s + 8, second, 3); }
        return;
    }
    if (second && (skip = any(s, NO))) { *comma = 0; if (count(s + skip) <= 5 && has(second, WOULD)) tell('n', s + skip, second, 3); return; }
    if (second && begins(s, "if ") && any(s + 3, WHO)) { *comma = 0; if (has(second, COULD)) tell('i', s + 3, begins(second, "then ") ? second + 5 : second, 3); return; }
    if (second && begins(s, "when ") && any(s + 5, DID)) { *comma = 0; tell('e', s + 5, second, 3); return; }
    if (second && begins(s, "to ") && any(s + 3, AIM) && any(second, DO)) { *comma = 0; tell('m', s + 3, second, 2); return; }
    if ((because = strstr(s, " because ")) && !begins(because + 9, "of ")) {
        char *b = because + 9;
        *because = 0;
        if (because[-1] == ',') because[-1] = 0;
        if (count(s) <= 8 && count(b) <= 8 && !strstr(b, " because ")) tell('b', s, b, 3);
    }
}

int main(void) {
    char *line = NULL;
    size_t room = 0;
    static char s[LONG + 8];
    while (getline(&line, &room, stdin) > 0) {
        char *t = strstr(line, "\"text\":\"");
        if (!t) continue;
        int n = 0, bad = 0, capital = 0, fresh = 1;  /* fresh: no word of the sentence was read yet */
        for (t += 8; *t && *t != '"'; t++) {
            int c = (unsigned char)*t, end = 0;
            if (c == '\\') {
                c = *++t;
                if (c == 'n' || c == 'r' || c == 't') { end = 1; bad |= c == 'n' && n > 0; }  /* a line that breaks off is no sentence */
                else if (c == 'u') { c = strncmp(t + 1, "2019", 4) ? '#' : '\''; t += 4; }
                else if (c != '"' && c != '/') c = '#';
                else if (c == '"') c = '#';
            } else if (c == 0xE2 && (unsigned char)t[1] == 0x80 && (unsigned char)t[2] == 0x99) { c = '\''; t += 2; }
            if (c == '.' || c == '!' || c == '?') { if (t[1] == ' ' || t[1] == '"' || t[1] == '\\') end = 2; else { bad = 1; } }
            if (end) {
                while (n && (s[n - 1] == ' ' || s[n - 1] == ',')) n--;
                s[n] = 0;
                if (n > 8 && !bad && !capital && end == 2) sentence(s);
                n = bad = capital = 0;
                fresh = 1;
                continue;
            }
            if (c == ' ') { if (n && s[n - 1] != ' ' && n < LONG) s[n++] = ' '; continue; }
            if (c >= 'A' && c <= 'Z') {
                int next = (unsigned char)t[1], alone = c == 'I' && (next == ' ' || next == '\'' || next == ',');
                if (!fresh && !alone) capital = 1;
                c += 32;
            } else if (!((c >= 'a' && c <= 'z') || c == '\'' || c == ',' || c == '-')) bad = 1;
            fresh = 0;
            if (n >= LONG) bad = 1; else s[n++] = (char)c;
        }
    }
    free(line);
    return 0;
}
