#include "forgehand_native.h"
#include <filesystem>
#include <string>
#include <unordered_set>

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

unsigned long long fh_count_files(const wchar_t* root) {
    if (!root) return 0;
    namespace fs = std::filesystem;
    std::error_code ec;
    std::unordered_set<std::wstring> skip = {
        L".git", L".harness", L".agent_logs", L".agent_cache",
        L"bin", L"obj", L"build", L"dist", L"node_modules",
        L".venv", L"__pycache__"
    };
    unsigned long long count = 0;
    fs::recursive_directory_iterator it(root, fs::directory_options::skip_permission_denied, ec);
    const fs::recursive_directory_iterator end;
    while (it != end && !ec) {
        const auto name = it->path().filename().wstring();
        if (it->is_directory(ec) && skip.count(name)) {
            it.disable_recursion_pending();
        } else if (it->is_regular_file(ec)) {
            ++count;
        }
        it.increment(ec);
        if (ec) { ec.clear(); break; }
    }
    return count;
}

}
