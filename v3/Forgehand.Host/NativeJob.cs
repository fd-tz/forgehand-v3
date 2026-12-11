using System.Runtime.InteropServices;

namespace Forgehand.Host;

internal sealed class NativeJob : IDisposable
{
    private IntPtr _job;
    private bool _assigned;

    [DllImport("Forgehand.Native.dll", CallingConvention = CallingConvention.Cdecl)]
    private static extern IntPtr fh_job_create();

    [DllImport("Forgehand.Native.dll", CallingConvention = CallingConvention.Cdecl)]
    private static extern int fh_job_assign(IntPtr job, IntPtr process);

    [DllImport("Forgehand.Native.dll", CallingConvention = CallingConvention.Cdecl)]
    private static extern void fh_job_terminate(IntPtr job);

    [DllImport("Forgehand.Native.dll", CallingConvention = CallingConvention.Cdecl)]
    private static extern void fh_job_close(IntPtr job);

    public static NativeJob? TryCreate()
    {
        try
        {
            var job = new NativeJob { _job = fh_job_create() };
            return job._job == IntPtr.Zero ? null : job;
        }
        catch (DllNotFoundException) { return null; }
        catch (EntryPointNotFoundException) { return null; }
    }

    public bool Assign(IntPtr process)
    {
        if (_job == IntPtr.Zero) return false;
        _assigned = fh_job_assign(_job, process) == 0;
        return _assigned;
    }

    public void Terminate()
    {
        if (_job != IntPtr.Zero) fh_job_terminate(_job);
    }

    public void Dispose()
    {
        if (_job != IntPtr.Zero)
        {
            fh_job_close(_job);
            _job = IntPtr.Zero;
        }
    }
}
