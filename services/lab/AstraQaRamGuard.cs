using System;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class AstraQaRamGuard
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Auto)]
    private struct MemoryStatusEx
    {
        public uint Length;
        public uint MemoryLoad;
        public ulong TotalPhysical;
        public ulong AvailablePhysical;
        public ulong TotalPageFile;
        public ulong AvailablePageFile;
        public ulong TotalVirtual;
        public ulong AvailableVirtual;
        public ulong AvailableExtendedVirtual;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool GlobalMemoryStatusEx(ref MemoryStatusEx status);

    private static readonly object Gate = new object();
    private static Timer timer;
    private static string clientPath;
    private static string stopPath;
    private static string tracePath;
    private static int stopAtMiB;
    private static int busy;

    public static void Start(string executable, string stopFile, string readyFile, string traceFile, int stopAt)
    {
        Stop();
        lock (Gate)
        {
            clientPath = Path.GetFullPath(executable);
            stopPath = stopFile;
            tracePath = traceFile;
            stopAtMiB = stopAt;
            File.WriteAllText(tracePath, "utc,free_mib,qa_working_mib,qa_private_mib" + Environment.NewLine, new UTF8Encoding(false));
            Check(null);
            if (File.Exists(stopPath)) throw new InvalidOperationException("Cannot monitor QA memory");
            timer = new Timer(Check, null, 750, 750);
            File.WriteAllText(readyFile, "ok", new UTF8Encoding(false));
        }
    }

    public static void Stop()
    {
        lock (Gate)
        {
            if (timer != null)
            {
                timer.Dispose();
                timer = null;
            }
        }
    }

    private static void Check(object state)
    {
        if (Interlocked.Exchange(ref busy, 1) != 0) return;
        try
        {
            var memory = new MemoryStatusEx();
            memory.Length = (uint)Marshal.SizeOf(typeof(MemoryStatusEx));
            if (!GlobalMemoryStatusEx(ref memory))
            {
                StopClient("MEMORY_UNKNOWN", -1);
                return;
            }

            var freeMiB = (long)(memory.AvailablePhysical / (1024UL * 1024UL));
            long workingMiB = 0;
            long privateMiB = 0;
            Process qa = null;
            var matches = 0;
            var name = Path.GetFileNameWithoutExtension(clientPath);
            foreach (var candidate in Process.GetProcessesByName(name))
            {
                try
                {
                    if (String.Equals(Path.GetFullPath(candidate.MainModule.FileName), clientPath, StringComparison.OrdinalIgnoreCase))
                    {
                        if (qa != null) qa.Dispose();
                        matches++;
                        qa = candidate;
                    }
                    else
                    {
                        candidate.Dispose();
                    }
                }
                catch
                {
                    candidate.Dispose();
                }
            }

            if (matches == 1 && qa != null)
            {
                workingMiB = qa.WorkingSet64 / (1024 * 1024);
                privateMiB = qa.PrivateMemorySize64 / (1024 * 1024);
            }

            var line = DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture) + "," +
                       freeMiB.ToString(CultureInfo.InvariantCulture) + "," +
                       workingMiB.ToString(CultureInfo.InvariantCulture) + "," +
                       privateMiB.ToString(CultureInfo.InvariantCulture) + Environment.NewLine;
            File.AppendAllText(tracePath, line, new UTF8Encoding(false));

            if (freeMiB < stopAtMiB && matches == 1)
            {
                StopClient("LOW_RAM", freeMiB);
            }
            if (qa != null) qa.Dispose();
        }
        catch
        {
            StopClient("MEMORY_MONITOR_ERROR", -1);
        }
        finally
        {
            Interlocked.Exchange(ref busy, 0);
        }
    }

    private static void StopClient(string reason, long freeMiB)
    {
        try
        {
            var json = "{\"status\":\"BLOCKED\",\"reason\":\"" + reason + "\",\"free_ram_mib\":" +
                       freeMiB.ToString(CultureInfo.InvariantCulture) + ",\"stop_ram_mib\":" +
                       stopAtMiB.ToString(CultureInfo.InvariantCulture) + "}";
            File.WriteAllText(stopPath, json, new UTF8Encoding(false));
            var name = Path.GetFileNameWithoutExtension(clientPath);
            foreach (var process in Process.GetProcessesByName(name))
            {
                try
                {
                    if (String.Equals(Path.GetFullPath(process.MainModule.FileName), clientPath, StringComparison.OrdinalIgnoreCase))
                    {
                        if (!process.CloseMainWindow() || !process.WaitForExit(750)) process.Kill();
                    }
                }
                catch { }
                finally { process.Dispose(); }
            }
        }
        catch { }
        Stop();
    }
}
