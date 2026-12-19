namespace Forgehand.Host;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        var allowMulti = Environment.GetEnvironmentVariable("FORGEHAND_ALLOW_MULTI") == "1";
        Mutex? mutex = null;
        var created = true;
        if (!allowMulti) mutex = new Mutex(true, "Forgehand.Host.v3", out created);
        try
        {
            if (!allowMulti && !created)
            {
                MessageBox.Show("Forgehand 已经在运行。", "Forgehand · 锻匠",
                    MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            ApplicationConfiguration.Initialize();
            Application.Run(new MainForm());
        }
        finally
        {
            mutex?.Dispose();
        }
    }
}
