namespace Forgehand.Host;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        using var mutex = new Mutex(true, "Forgehand.Host.v3", out var created);
        if (!created)
        {
            MessageBox.Show("Forgehand 已经在运行。", "Forgehand · 锻匠",
                MessageBoxButtons.OK, MessageBoxIcon.Information);
            return;
        }
        ApplicationConfiguration.Initialize();
        Application.Run(new MainForm());
    }
}
