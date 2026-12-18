/* Abort-only doubles for runtime symbols lifted SPU code references. Kept in a
 * header-free TU so signatures need not match: none may execute in the
 * registration/dispatch check. */
#include <stdio.h>
#include <stdlib.h>
#define TRAP(sym) void sym(void) { fprintf(stderr, "test double " #sym " executed\n"); abort(); }
TRAP(yz_lockstep_tick) TRAP(spu_wrch) TRAP(spu_task_launch_check) TRAP(spu_take_interrupt)
TRAP(spu_stop) TRAP(spu_rdch) TRAP(spu_indirect_branch) TRAP(spu_img_restore)
TRAP(spu_rchcnt) TRAP(spu_halt)
_Thread_local int g_task9a00_transfer_diagnostics;
