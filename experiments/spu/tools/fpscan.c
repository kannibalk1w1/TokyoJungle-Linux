/* fpscan.c -- locate registered Tokyo Jungle SPU images inside a file by the
 * runtime's FNV-1a-64 fingerprint (runtime/spu/spu_workload.c).
 *
 * For every start offset aligned to ALIGN and every length that is a multiple
 * of 16 (SPURS sizeBinary is stored >>4) up to MAXLEN, the running FNV hash is
 * compared against the target set. Matches print "offset size fp name".
 *
 * usage: fpscan <file> [align=16] [maxlen=262144]
 * Build: cc -O2 -fopenmp -o fpscan fpscan.c
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static const struct { uint64_t fp; const char *name; } T[] = {
    {0xF523F26F69764538ULL, "socjob"},
    {0xD58063CD2A0236B5ULL, "socjob2"},
    {0xFDFFAAC1BCD5352EULL, "socjob3"},
    {0xABD49FC58F53F368ULL, "socjob4"},
    {0x1B6BDAC375C5438DULL, "socjob5"},
    {0x80435D36E623FAA0ULL, "socjob6"},
    {0x82D0BE145EC28AEEULL, "socjob7"},
    {0x49C1D6C47E80AF43ULL, "socjob8"},
    {0x5DA195169669A5FFULL, "socjob9"},
    {0x9804ABA84566F431ULL, "socjob10"},
    {0x48AF2BC79A72CB50ULL, "socjob11"},
    {0xFE031AF67ED048DEULL, "socjob12"},
    {0x78FEA84E1C23BB5CULL, "socjob13"},
    {0xD8945A0BA2D3D054ULL, "animationjob16"},
    {0xDD6F7BFDDFCF7894ULL, "geometryjob17"},
    {0x463CEB5F46CA2F82ULL, "survivaljob18"},
    {0x5D51D353BBB628ACULL, "task7000"},
    {0x8D485835BE6E8738ULL, "task9A00"},
};
#define NT (sizeof T / sizeof T[0])

int main(int argc, char **argv)
{
    if (argc < 2) { fprintf(stderr, "usage: %s file [align] [maxlen]\n", argv[0]); return 2; }
    long align = argc > 2 ? strtol(argv[2], 0, 0) : 16;
    long maxlen = argc > 3 ? strtol(argv[3], 0, 0) : 262144;
    FILE *f = fopen(argv[1], "rb");
    if (!f) { perror(argv[1]); return 2; }
    fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
    uint8_t *b = malloc(n);
    if (fread(b, 1, n, f) != (size_t)n) { perror("read"); return 2; }
    fclose(f);
    long hits = 0;
#pragma omp parallel for schedule(dynamic, 64) reduction(+:hits)
    for (long off = 0; off < n; off += align) {
        uint64_t h = 1469598103934665603ULL;
        long end = off + maxlen < n ? off + maxlen : n;
        for (long i = off; i < end; i++) {
            h ^= b[i];
            h *= 1099511628211ULL;
            if (((i + 1 - off) & 15) == 0) {
                for (unsigned k = 0; k < NT; k++)
                    if (h == T[k].fp) {
#pragma omp critical
                        printf("0x%08lX %ld 0x%016llX %s\n", off, i + 1 - off,
                               (unsigned long long)h, T[k].name);
                        hits++;
                    }
            }
        }
    }
    fprintf(stderr, "scanned %ld bytes align %ld maxlen %ld: %ld hits\n", n, align, maxlen, hits);
    return hits ? 0 : 1;
}
