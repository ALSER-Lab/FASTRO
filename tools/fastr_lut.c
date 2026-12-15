/*
 * fastr_lut.c
 *
 * Implements the FASTR quality LUT described in dummy_lut.txt:
 *
 *   scaled_value   = min(phred, 62) + 1        (encode, 1..63)
 *   stored_on_disk = scaled_value - 1          (encode, 0..62)
 *   phred_quality  = stored_on_disk            (decode, 0..62 -- capped)
 *   N bases        = always decoded to a fixed quality (from the 'N' row)
 *
 * This program actually PARSES the LUT file (rather than hardcoding the
 * mapping) so it stays correct if the LUT file is ever edited, then uses
 * the resulting tables to encode and decode quality values.
 *
 * Build:
 *   gcc -O2 -Wall -o fastr_lut fastr_lut.c
 *
 * Run:
 *   ./fastr_lut dummy_lut.txt
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>

#define MAX_PHRED   93      /* highest phred value the LUT defines (0-93) */
#define NUM_PHRED   (MAX_PHRED + 1)   /* 94 possible input values        */
#define NUM_SLOTS   63      /* number of distinct storage slots (1-63)   */

typedef struct {
    int encode_table[NUM_PHRED];   /* phred(0..93)   -> stored (0..62)   */
    int decode_table[NUM_SLOTS];   /* stored (0..62) -> phred  (0..62)   */
    int n_quality;                  /* fixed quality assigned to 'N' bases */
    int have_phred[NUM_PHRED];      /* which phred rows were seen, for validation */
} fastr_lut_t;

/* Parse the LUT text file into a fastr_lut_t. Returns 0 on success. */
static int load_lut(const char *path, fastr_lut_t *lut) {
    FILE *fp = fopen(path, "r");
    if (!fp) {
        fprintf(stderr, "Could not open LUT file '%s': %s\n", path, strerror(errno));
        return -1;
    }

    memset(lut, 0, sizeof(*lut));
    lut->n_quality = -1;

    char line[256];
    while (fgets(line, sizeof(line), fp)) {
        /* skip comments / blank lines */
        char *p = line;
        while (isspace((unsigned char)*p)) p++;
        if (*p == '#' || *p == '\0' || *p == '\n') continue;

        if (p[0] == 'N') {
            int q;
            if (sscanf(p, "N %d", &q) == 1) {
                lut->n_quality = q;
            }
            continue;
        }

        int phred, scaled;
        if (sscanf(p, "%d %d", &phred, &scaled) == 2) {
            if (phred < 0 || phred > MAX_PHRED) continue; /* out of range, ignore */
            int stored = scaled - 1;               /* on-disk value is scaled-1 */
            lut->encode_table[phred] = stored;
            lut->have_phred[phred] = 1;
        }
    }
    fclose(fp);

    /* Build decode_table properly: for each slot, decode to the smallest
     * phred that encodes to it (this recovers the "capped" original value,
     * per the LUT's documented Phred 63-93 -> capped to Phred 62 rule). */
    for (int s = 0; s < NUM_SLOTS; s++) lut->decode_table[s] = -1;
    for (int ph = 0; ph <= MAX_PHRED; ph++) {
        if (!lut->have_phred[ph]) continue;
        int s = lut->encode_table[ph];
        if (s >= 0 && s < NUM_SLOTS && lut->decode_table[s] == -1) {
            lut->decode_table[s] = ph;
        }
    }

    /* Validate every phred 0-93 was present, as the LUT header requires */
    for (int ph = 0; ph <= MAX_PHRED; ph++) {
        if (!lut->have_phred[ph]) {
            fprintf(stderr, "Warning: LUT missing required phred value %d\n", ph);
        }
    }
    if (lut->n_quality < 0) {
        fprintf(stderr, "Warning: LUT missing required 'N' row\n");
    }

    return 0;
}

/* Encode a single Phred quality value (0-93) to its on-disk stored value (0-62). */
static int fastr_encode(const fastr_lut_t *lut, int phred) {
    if (phred < 0) phred = 0;
    if (phred > MAX_PHRED) phred = MAX_PHRED;
    return lut->encode_table[phred];
}

/* Decode an on-disk stored value (0-62) back to a Phred quality.
 * is_n_base: pass nonzero if this base is an 'N', to use the fixed N quality
 * instead of the stored table value. */
static int fastr_decode(const fastr_lut_t *lut, int stored, int is_n_base) {
    if (is_n_base) return lut->n_quality;
    if (stored < 0) stored = 0;
    if (stored >= NUM_SLOTS) stored = NUM_SLOTS - 1;
    return lut->decode_table[stored];
}

int main(int argc, char **argv) {
    const char *lut_path = (argc > 1) ? argv[1] : "dummy_lut.txt";

    fastr_lut_t lut;
    if (load_lut(lut_path, &lut) != 0) {
        return 1;
    }

    printf("Loaded LUT from %s\n", lut_path);
    printf("N-base fixed quality: %d\n\n", lut.n_quality);

    /* --- Demo 1: round-trip every phred value 0-93, show what's lossless --- */
    printf("phred -> stored -> decoded   (lossless?)\n");
    printf("---------------------------------------\n");
    int sample_points[] = {0, 1, 30, 40, 55, 61, 62, 63, 70, 80, 93};
    for (size_t i = 0; i < sizeof(sample_points)/sizeof(sample_points[0]); i++) {
        int ph = sample_points[i];
        int stored  = fastr_encode(&lut, ph);
        int decoded = fastr_decode(&lut, stored, 0);
        printf("%5d -> %6d -> %7d        %s\n",
               ph, stored, decoded, (ph == decoded) ? "yes" : "no (capped)");
    }

    /* --- Demo 2: encode/decode a small quality array, with an N base --- */
    printf("\nDemo read: bases + qualities\n");
    const char *bases       = "ACGTNACGT";
    int quals[]              = {2, 35, 40, 93, 10 /* ignored for N */, 62, 0, 20, 75};
    int n_bases = (int)strlen(bases);

    unsigned char stored_qual[64];
    printf("Encoding:\n");
    for (int i = 0; i < n_bases; i++) {
        int is_n = (bases[i] == 'N');
        int s = fastr_encode(&lut, quals[i]);
        stored_qual[i] = (unsigned char)s;
        printf("  base=%c  input_phred=%-3d -> stored=%d%s\n",
               bases[i], quals[i], s, is_n ? "  (N base; quality ignored on decode)" : "");
    }

    printf("Decoding:\n");
    for (int i = 0; i < n_bases; i++) {
        int is_n = (bases[i] == 'N');
        int ph = fastr_decode(&lut, stored_qual[i], is_n);
        printf("  base=%c  stored=%-3d -> decoded_phred=%d\n",
               bases[i], stored_qual[i], ph);
    }

    return 0;
}
