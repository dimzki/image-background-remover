using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

namespace BackgroundRemoverApp
{
    static class Program
    {
        [STAThread]
        static void Main(string[] args)
        {
            try
            {
                string appDir = AppDomain.CurrentDomain.BaseDirectory;
                string scriptPath = Path.Combine(appDir, "main.py");

                if (!File.Exists(scriptPath))
                {
                    MessageBox.Show(
                        "Cannot find 'main.py' in the application directory:\n" + appDir,
                        "Background Remover - Error",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return;
                }

                // Check for python executable
                string pythonExe = "python.exe";

                // Build argument string
                string arguments = "\"" + scriptPath + "\"";
                if (args.Length > 0)
                {
                    arguments += " " + string.Join(" ", args);
                }

                ProcessStartInfo psi = new ProcessStartInfo
                {
                    FileName = pythonExe,
                    Arguments = arguments,
                    WorkingDirectory = appDir,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };

                Process proc = Process.Start(psi);
                if (proc == null)
                {
                    MessageBox.Show(
                        "Failed to launch Python backend process.",
                        "Background Remover - Error",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                }
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Error launching AI Background Remover:\n\n" + ex.Message + "\n\nPlease ensure Python is installed and accessible in PATH.",
                    "Background Remover - Launch Error",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
            }
        }
    }
}
