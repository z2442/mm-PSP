#ifndef OOT_PSP_MEMORY_H
#define OOT_PSP_MEMORY_H

#include <stddef.h>

/* Startup only. Volatile allocations are restored by the asset loader on wake. */
void* OotPsp_AllocRenderCache(size_t size);

void* OotPsp_MemcpyVfpu(void* dst, const void* src, size_t size);

#endif
