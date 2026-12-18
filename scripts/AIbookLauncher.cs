using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Windows.Forms;

internal static class AIbookLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string script = Path.Combine(root, "scripts", "launch-aibook.ps1");
        if (!File.Exists(script))
        {
            ShowError("No se encontro el lanzador:\n" + script);
            return 1;
        }

        var builder = new StringBuilder();
        builder.Append("-NoProfile -ExecutionPolicy Bypass -File \"").Append(script).Append("\"");
        foreach (string arg in args)
        {
            builder.Append(" \"").Append(arg.Replace("\"", "\\\"")).Append("\"");
        }

        var info = new ProcessStartInfo("powershell.exe", builder.ToString())
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = root,
        };

        try
        {
            using (var process = Process.Start(info))
            {
                string output = process.StandardOutput.ReadToEnd();
                string error = process.StandardError.ReadToEnd();
                process.WaitForExit();
                if (process.ExitCode != 0)
                {
                    string detail = (error + "\n" + output).Trim();
                    if (detail.Length > 1200)
                    {
                        detail = detail.Substring(detail.Length - 1200);
                    }
                    ShowError("AIbook Studio no se pudo iniciar.\n\n" + detail);
                    return process.ExitCode;
                }
            }
            return 0;
        }
        catch (Exception exc)
        {
            ShowError("AIbook Studio no se pudo iniciar:\n" + exc.Message);
            return 1;
        }
    }

    private static void ShowError(string message)
    {
        try
        {
            MessageBox.Show(message, "AIbook Studio", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        catch
        {
            // no interactive desktop available
        }
    }
}
