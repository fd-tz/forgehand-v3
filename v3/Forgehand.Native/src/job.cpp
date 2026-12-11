#include "forgehand_native.h"

extern "C" {

void* fh_job_create(void) {
    HANDLE job = CreateJobObjectW(nullptr, nullptr);
    if (!job) return nullptr;
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION info{};
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation,
                                 &info, sizeof(info))) {
        CloseHandle(job);
        return nullptr;
    }
    return job;
}

int fh_job_assign(void* job, void* process) {
    if (!job || !process) return -1;
    return AssignProcessToJobObject(static_cast<HANDLE>(job),
                                    static_cast<HANDLE>(process)) ? 0 : -1;
}

void fh_job_terminate(void* job) {
    if (!job) return;
    TerminateJobObject(static_cast<HANDLE>(job), 1);
}

void fh_job_close(void* job) {
    if (!job) return;
    CloseHandle(static_cast<HANDLE>(job));
}

}
