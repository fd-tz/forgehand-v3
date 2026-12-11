using System.Runtime.InteropServices;

namespace Forgehand.Host;

internal static class NativeFs
{
    [DllImport("Forgehand.Native.dll", CallingConvention = CallingConvention.Cdecl,
        CharSet = CharSet.Unicode)]
    private static extern ulong fh_count_files(string root);

    public static ulong CountFiles(string root)
    {
        try { return fh_count_files(root); }
        catch (DllNotFoundException) { return 0; }
        catch (EntryPointNotFoundException) { return 0; }
    }
}
