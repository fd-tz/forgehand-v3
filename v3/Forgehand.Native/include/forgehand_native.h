#pragma once
#include <windows.h>

#ifdef __cplusplus
extern "C" {
#endif

__declspec(dllexport) void* fh_job_create(void);
__declspec(dllexport) int fh_job_assign(void* job, void* process);
__declspec(dllexport) void fh_job_terminate(void* job);
__declspec(dllexport) void fh_job_close(void* job);

#ifdef __cplusplus
}
#endif
