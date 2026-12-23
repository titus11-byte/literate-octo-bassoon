using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using Windows.Security.Credentials.UI;

internal class Program
{
    private const string TargetPrefix = "M-PESA Analytics Pro:";
    private const int CRED_TYPE_GENERIC = 1;
    private const int CRED_PERSIST_LOCAL_MACHINE = 2;

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct CREDENTIAL
    {
        public uint Flags;
        public uint Type;
        public string TargetName;
        public string Comment;
        public System.Runtime.InteropServices.ComTypes.FILETIME LastWritten;
        public uint CredentialBlobSize;
        public IntPtr CredentialBlob;
        public uint Persist;
        public uint AttributeCount;
        public IntPtr Attributes;
        public string TargetAlias;
        public string UserName;
    }

    [DllImport("advapi32.dll", EntryPoint = "CredWriteW",
        CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool CredWrite(
        ref CREDENTIAL credential, uint flags);

    [DllImport("advapi32.dll", EntryPoint = "CredReadW",
        CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool CredRead(
        string target, uint type, uint flags, out IntPtr credential);

    [DllImport("advapi32.dll", EntryPoint = "CredDeleteW",
        CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool CredDelete(
        string target, uint type, uint flags);

    [DllImport("advapi32.dll")]
    private static extern void CredFree(IntPtr buffer);

    [DllImport("user32.dll")]
    private static extern IntPtr GetAncestor(IntPtr hwnd, uint flags);

    [DllImport("kernel32.dll")]
    private static extern IntPtr GetConsoleWindow();

    private static string Target(string email) =>
        TargetPrefix + email.Trim().ToLowerInvariant();

    private static void Save(string email)
    {
        string token = Console.In.ReadToEnd().Trim();

        if (string.IsNullOrWhiteSpace(token))
            throw new Exception("No refresh token was supplied.");

        byte[] bytes = Encoding.UTF8.GetBytes(token);
        if (bytes.Length > 2560)
            throw new Exception("Credential exceeds Windows storage limit.");

        IntPtr blob = Marshal.AllocHGlobal(bytes.Length);

        try
        {
            Marshal.Copy(bytes, 0, blob, bytes.Length);

            var credential = new CREDENTIAL
            {
                Type = CRED_TYPE_GENERIC,
                TargetName = Target(email),
                UserName = email,
                CredentialBlobSize = (uint)bytes.Length,
                CredentialBlob = blob,
                Persist = CRED_PERSIST_LOCAL_MACHINE
            };

            if (!CredWrite(ref credential, 0))
                throw new Exception(
                    "Windows credential storage failed. Error: " +
                    Marshal.GetLastWin32Error());

            Console.WriteLine("SAVED");
        }
        finally
        {
            Marshal.FreeHGlobal(blob);
            Array.Clear(bytes, 0, bytes.Length);
        }
    }

    private static string Read(string email)
    {
        if (!CredRead(Target(email), CRED_TYPE_GENERIC, 0, out IntPtr pointer))
            throw new Exception(
                "No saved credential found. Windows error: " +
                Marshal.GetLastWin32Error());

        try
        {
            var credential = Marshal.PtrToStructure<CREDENTIAL>(pointer);
            byte[] bytes = new byte[credential.CredentialBlobSize];
            Marshal.Copy(credential.CredentialBlob, bytes, 0, bytes.Length);
            try
            {
                return Encoding.UTF8.GetString(bytes);
            }
            finally
            {
                Array.Clear(bytes, 0, bytes.Length);
            }
        }
        finally
        {
            CredFree(pointer);
        }
    }

    private static void Delete(string email)
    {
        if (CredDelete(Target(email), CRED_TYPE_GENERIC, 0))
            Console.WriteLine("DELETED");
        else
            Console.WriteLine("NOT_FOUND");
    }

    private static async Task<int> Verify(IntPtr hwnd)
    {
        var result = await UserConsentVerifierInterop
            .RequestVerificationForWindowAsync(
                hwnd,
                "Verify your identity to access M-PESA Analytics Pro.");

        Console.WriteLine(result);
        return result == UserConsentVerificationResult.Verified ? 0 : 1;
    }

    static async Task<int> Main(string[] args)
    {
        try
        {
            if (args.Length < 2)
            {
                Console.WriteLine("Usage: save|unlock|delete email [window_handle]");
                return 2;
            }

            string operation = args[0].ToLowerInvariant();
            string email = args[1];

            switch (operation)
            {
                case "save":
                    Save(email);
                    return 0;

                case "delete":
                    Delete(email);
                    return 0;

                case "unlock":
                {
                    IntPtr hwnd = GetConsoleWindow();

                    if (args.Length >= 3 &&
                        long.TryParse(args[2], out long handle))
                        hwnd = GetAncestor(new IntPtr(handle), 2);

                    if (hwnd == IntPtr.Zero)
                        throw new Exception("No valid verification window.");

                    if (await Verify(hwnd) != 0)
                        return 1;

                    Console.WriteLine(Read(email));
                    return 0;
                }

                default:
                    Console.WriteLine("Unknown operation.");
                    return 2;
            }
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine("ERROR: " + ex.Message);
            return 4;
        }
    }
}
