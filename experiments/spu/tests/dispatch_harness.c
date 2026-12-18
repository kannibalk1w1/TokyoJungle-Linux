/* Link-level registration/dispatch check for the prepared SPU set.
 *
 * Links the title's UNMODIFIED src/gen/spu_workloads.c with every prepared
 * lifted object. Runtime entry points the lifted code references are test
 * doubles that abort if any guest code actually runs: this proves symbol
 * closure, registration and fingerprint -> entry uniqueness only, NOT SPU
 * execution. Fingerprint is the runtime's FNV-1a-64 (spu_workload.c).
 *
 * usage: dispatch_harness <image files...>   (spujob_*.bin / spuelf_*.elf)
 */
#include "spu_workload.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAXREG 64
#define MAXFN 16384
static struct { uint64_t fp; spu_lifted_entry_fn fn; int id; const char *name; } reg[MAXREG];
static int nreg;
static int cur_image;
static struct { int image; uint32_t addr; void *fn; } fns[MAXFN];
static int nfns;

void spu_begin_image(int image_id) { cur_image = image_id; }
void spu_workload_register_img(uint64_t fp, spu_lifted_entry_fn fn, int id, const char *name)
{ reg[nreg].fp = fp; reg[nreg].fn = fn; reg[nreg].id = id; reg[nreg].name = name; nreg++; }
void spu_register_function(uint32_t addr, void (*fn)(spu_context *))
{ if (nfns < MAXFN) { fns[nfns].image = cur_image; fns[nfns].addr = addr; fns[nfns].fn = (void *)fn; } nfns++; }

/* abort-only runtime doubles live in dispatch_doubles.c (no headers) */
SPU_THREAD_LOCAL void (*g_spu_trampoline_fn)(spu_context *);

static uint64_t fnv(const unsigned char *p, size_t n)
{ uint64_t h = 1469598103934665603ULL; for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; } return h; }

int main(int argc, char **argv)
{
    int fail = 0;
    /* constructor already ran tj_spu_register_all() */
    printf("registrations=%d registered_functions=%d\n", nreg, nfns);
    for (int i = 0; i < nreg; i++)
        for (int j = i + 1; j < nreg; j++)
            if (reg[i].fp == reg[j].fp || reg[i].id == reg[j].id || reg[i].fn == reg[j].fn) {
                printf("DUPLICATE %s/%s\n", reg[i].name, reg[j].name); fail = 1; }
    for (int i = 0; i < nreg; i++) {
        int count = 0, entry_ok = 0;
        for (int k = 0; k < nfns && k < MAXFN; k++)
            if (fns[k].image == reg[i].id) { count++; if (fns[k].fn == (void *)reg[i].fn) entry_ok = 1; }
        for (int k = 0; k < nfns && k < MAXFN; k++)          /* per-image address uniqueness */
            for (int m = k + 1; m < nfns && m < MAXFN; m++)
                if (fns[k].image == reg[i].id && fns[m].image == reg[i].id && fns[k].addr == fns[m].addr) {
                    printf("%s duplicate addr 0x%X\n", reg[i].name, fns[k].addr); fail = 1; }
        if (!count || !entry_ok) { printf("%s: %d fns, entry registered=%d\n", reg[i].name, count, entry_ok); fail = 1; }
    }
    int matched = 0;
    for (int a = 1; a < argc; a++) {
        FILE *f = fopen(argv[a], "rb"); if (!f) { perror(argv[a]); return 2; }
        fseek(f, 0, SEEK_END); long n = ftell(f); fseek(f, 0, SEEK_SET);
        unsigned char *b = malloc(n); if (fread(b, 1, n, f) != (size_t)n) return 2; fclose(f);
        uint64_t fp = fnv(b, n); int hits = 0; const char *nm = "?";
        for (int i = 0; i < nreg; i++) if (reg[i].fp == fp) { hits++; nm = reg[i].name; }
        const char *base = strrchr(argv[a], '/'); base = base ? base + 1 : argv[a];
        printf("%-40s fp=%016llX -> %s (%d match)\n", base, (unsigned long long)fp, nm, hits);
        if (hits != 1) fail = 1; else matched++;
        free(b);
    }
    printf("%s: %d/%d images dispatch to exactly one registered entry, %d registrations\n",
           fail ? "FAIL" : "PASS", matched, argc - 1, nreg);
    return fail;
}
