// The installer. It downloads the newest version from the address in Made.cs (setup.py writes that from app/update.py), or has the whole app as a zip behind it. Named Uninstall.exe it is the uninstaller.
// No administrator needed: the app goes into the person's own programs folder, where it can also update itself.
using System; using System.Diagnostics; using System.Drawing; using System.IO; using System.IO.Compression; using System.Linq; using System.Net; using System.Security.Cryptography; using System.Collections.Generic; using System.Web.Script.Serialization; using System.Reflection; using System.Text; using System.Threading; using System.Windows.Forms; using Microsoft.Win32;
[assembly: AssemblyTitle("Create a Horse Setup")] [assembly: AssemblyProduct("Create a Horse")] [assembly: AssemblyCompany("@thestarsaround")]

class Part : Stream {                       // a stretch of a file as a file of its own
  Stream f; long a, n, p; public Part(Stream f, long a, long n) { this.f = f; this.a = a; this.n = n; }
  public override bool CanRead { get { return true; } } public override bool CanSeek { get { return true; } } public override bool CanWrite { get { return false; } }
  public override long Length { get { return n; } } public override long Position { get { return p; } set { p = value; } } public override void Flush() { }
  public override int Read(byte[] b, int o, int c) { if (p >= n) return 0; f.Position = a + p; int r = f.Read(b, o, (int)Math.Min(c, n - p)); p += r; return r; }
  public override long Seek(long o, SeekOrigin w) { p = w == SeekOrigin.Begin ? o : w == SeekOrigin.Current ? p + o : n + o; return p; }
  public override void SetLength(long v) { throw new NotSupportedException(); } public override void Write(byte[] b, int o, int c) { throw new NotSupportedException(); }
}

class Setup : Form {
  const string N = "Create a Horse", EXE = "Create a Horse.exe", REG = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\CreateAHorse"; static readonly byte[] MARK = Encoding.ASCII.GetBytes("CAHSETUP");
  static string dir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", N), me = Application.ExecutablePath; static bool test, quiet, web; static long at, len;
  Label head = new Label(), text = new Label(); ProgressBar bar = new ProgressBar(); Button go = new Button(), no = new Button(); CheckBox desk = new CheckBox(); bool busy, stop, done;
  static readonly Color dark = Color.FromArgb(36, 52, 109), pink = Color.FromArgb(208, 47, 113), pale = Color.FromArgb(253, 240, 246);

  [STAThread] static int Main(string[] A) {
    foreach (string a in A) { if (a.StartsWith("/dir=")) { dir = a.Substring(5); test = true; } if (a == "/quiet") quiet = true; }      // for tests: another folder, no traces outside it
    bool remove = !Find() && Path.GetFileName(me).StartsWith("Uninstall", StringComparison.OrdinalIgnoreCase); web = len == 0 && !remove; ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072; Application.EnableVisualStyles();
    if (remove && !test) dir = Path.GetDirectoryName(me);
    if (quiet) { try { if (remove) Remove(); else Install(delegate { return true; }, true); return 0; } catch (Exception e) { File.WriteAllText(Path.Combine(Path.GetTempPath(), "cah_setup.txt"), e.ToString()); return 1; } }
    if (remove) {
      if (!File.Exists(Path.Combine(dir, EXE))) { MessageBox.Show("This installer is incomplete. Please download it again.", N); return 1; }
      if (MessageBox.Show("Remove Create a Horse from this computer?\n\nThe horses you saved stay in your Documents, and horses in your games stay there too.", N, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return 0;
      while (Running()) if (MessageBox.Show("Create a Horse is still open. Close it first, then press Retry.", N, MessageBoxButtons.RetryCancel) != DialogResult.Retry) return 0;
      try { Remove(); MessageBox.Show("Create a Horse is removed.", N); } catch (Exception e) { MessageBox.Show("Some files could not be removed:\n" + e.Message, N); return 1; } return 0;
    }
    Application.Run(new Setup()); return 0;
  }
  static bool Find() { using (FileStream f = File.OpenRead(me)) { byte[] b = new byte[16]; if (f.Length < 32) return false; f.Position = f.Length - 16; f.Read(b, 0, 16); if (!b.Skip(8).SequenceEqual(MARK)) return false; len = BitConverter.ToInt64(b, 0); at = f.Length - 16 - len; return at > 0; } }
  static bool Running() { string x = Path.Combine(dir, EXE); if (!File.Exists(x)) return false; try { using (File.Open(x, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) return false; } catch (IOException) { return true; } catch (UnauthorizedAccessException) { return true; } }

  // ---- from the web: every file is checked against the list, and the list against the maker's signature
  static string Text_(string url) { HttpWebRequest q = Ask(url); using (WebResponse r = q.GetResponse()) using (StreamReader s = new StreamReader(r.GetResponseStream(), Encoding.UTF8)) return s.ReadToEnd(); }
  static HttpWebRequest Ask(string url) { if (!url.StartsWith("https://") && !url.StartsWith("http://127.0.0.1:")) throw new IOException("address"); HttpWebRequest q = (HttpWebRequest)WebRequest.Create(url); q.UserAgent = "CreateAHorse"; q.Timeout = 30000; q.ReadWriteTimeout = 30000; return q; }
  static bool Genuine(string data, string sign) {
    byte[] n = Bytes(Made.KEY); using (RSACryptoServiceProvider r = new RSACryptoServiceProvider()) { r.PersistKeyInCsp = false; r.ImportParameters(new RSAParameters { Modulus = n, Exponent = new byte[] { 1, 0, 1 } }); return r.VerifyData(Encoding.UTF8.GetBytes(data), "SHA256", Bytes(sign)); }
  }
  static byte[] Bytes(string h) { byte[] b = new byte[h.Length / 2]; for (int i = 0; i < b.Length; i++) b[i] = Convert.ToByte(h.Substring(2 * i, 2), 16); return b; }
  static string Sha(string p) { using (SHA256 h = SHA256.Create()) using (FileStream f = File.OpenRead(p)) return BitConverter.ToString(h.ComputeHash(f)).Replace("-", "").ToLowerInvariant(); }
  static void Fetch(Dictionary<string, object> x, string to, Action<long> tell) {
    long size = Convert.ToInt64(x["size"]); string sha = (string)x["sha"]; byte[] b = new byte[1 << 17]; int bad = 0;
    if (File.Exists(to) && new FileInfo(to).Length > size) File.Delete(to);
    while (true) {
      long had = File.Exists(to) ? new FileInfo(to).Length : 0; tell(had);
      if (had == size) { if (Sha(to) == sha) return; File.Delete(to); if (++bad > 1) throw new IOException("The download arrived damaged. Please try again."); continue; }
      try {
        HttpWebRequest q = Ask((string)x["url"]); if (had > 0) q.AddRange(had);
        using (HttpWebResponse r = (HttpWebResponse)q.GetResponse()) { bool on = r.StatusCode == HttpStatusCode.PartialContent;
          using (Stream i = r.GetResponseStream()) using (FileStream o = new FileStream(to, on ? FileMode.Append : FileMode.Create)) { long now = on ? had : 0; int n; while ((n = i.Read(b, 0, b.Length)) > 0) { now += n; if (now > size) throw new IOException("size"); o.Write(b, 0, n); tell(now); bad = 0; } } }
        if (new FileInfo(to).Length < size) throw new IOException("short");
      } catch (OperationCanceledException) { throw; } catch (Exception) { if (++bad > 6) throw new IOException("The connection broke off. Press Install to go on where it stopped."); for (int i = 0; i < 10 * bad; i++) { tell(had); Thread.Sleep(200); } }
    }
  }
  static bool Ours(string n) { string[] p = n.Split('/'); return p.Length > 1 && (p[0] == "library" || p[0] == "fonts") && !p.Any(s => s == "" || s == "." || s == ".." || s.Contains(":") || s.Contains("\\")); }
  static void FromWeb(Func<int, bool> tell, bool desktop) {
    Dictionary<string, object> J; JavaScriptSerializer js = new JavaScriptSerializer { MaxJsonLength = 1 << 24 };
    try { Dictionary<string, object> o = js.Deserialize<Dictionary<string, object>>(Text_(Made.WHERE)); if (!Genuine((string)o["data"], (string)o["sign"])) throw new IOException("signature"); J = js.Deserialize<Dictionary<string, object>>((string)o["data"]); }
    catch (WebException) { throw new IOException("The download page cannot be reached. Please check your internet connection."); } catch (Exception) { throw new IOException("The download is not genuine or damaged. Nothing was installed."); }
    List<Dictionary<string, object>> P = ((System.Collections.ArrayList)J["packs"]).Cast<Dictionary<string, object>>().ToList(); Dictionary<string, object> E = (Dictionary<string, object>)J["exe"]; P.Add(E);
    string root = Path.GetFullPath(dir) + Path.DirectorySeparatorChar, tmp = Path.Combine(dir, "update"); Directory.CreateDirectory(tmp); long all = P.Sum(x => Convert.ToInt64(x["size"])), past = 0;
    if (new DriveInfo(Path.GetPathRoot(root)).AvailableFreeSpace < 2 * all) throw new IOException("There is not enough free space. Installing needs " + (2 * all / 1e9).ToString("0") + " GB, afterwards about half of that is free again.");
    byte[] b = new byte[1 << 20];
    foreach (Dictionary<string, object> x in P) {
      string f = Path.Combine(tmp, ((string)x["sha"]).Substring(0, 16)); long before = past;       // named after what is in it: broken off, it goes on there
      Action<long> t = delegate(long v) { say = string.Format("Downloading\u2026 {0:0.00} of {1:0.00} GB", (before + v) / 1e9, all / 1e9); if (!tell((int)((before + v) * 1000 / all))) throw new OperationCanceledException(); };
      string had = f + ".done"; if (!File.Exists(had)) { Fetch(x, f, t); }
      past += Convert.ToInt64(x["size"]); if (x == E) { File.Copy(f, Path.Combine(dir, EXE), true); continue; }
      if (File.Exists(had)) continue;
      say = "Unpacking\u2026"; if (!tell((int)(past * 1000 / all))) throw new OperationCanceledException();
      using (ZipArchive z = ZipFile.OpenRead(f)) foreach (ZipArchiveEntry e in z.Entries) { if (!Ours(e.FullName)) throw new IOException("name"); string p = Path.Combine(root, e.FullName.Replace('/', '\\')); Directory.CreateDirectory(Path.GetDirectoryName(p)); int r; using (Stream i = e.Open()) using (FileStream o = File.Create(p)) while ((r = i.Read(b, 0, b.Length)) > 0) o.Write(b, 0, r); }
      if (x.ContainsKey("gone")) foreach (string n in (System.Collections.ArrayList)x["gone"]) if (Ours(n)) File.Delete(Path.Combine(root, n.Replace('/', '\\')));
      File.WriteAllText(had, ""); File.Delete(f);
    }
    Directory.Delete(tmp, true); File.Copy(me, Path.Combine(dir, "Uninstall.exe"), true); Finish(3L << 30, desktop);
  }
  static string say;

  static void Install(Func<int, bool> tell, bool desktop) {
    if (web) { FromWeb(tell, desktop); return; }
    string root = Path.GetFullPath(dir) + Path.DirectorySeparatorChar; Directory.CreateDirectory(root); long all = 0, now = 0; string later = Path.Combine(dir, "update"); if (Directory.Exists(later)) Directory.Delete(later, true);
    using (FileStream f = new FileStream(me, FileMode.Open, FileAccess.Read, FileShare.Read, 1 << 20)) using (ZipArchive z = new ZipArchive(new Part(f, at, len), ZipArchiveMode.Read)) {
      foreach (ZipArchiveEntry e in z.Entries) all += e.Length;
      if (new DriveInfo(Path.GetPathRoot(root)).AvailableFreeSpace < all + (300L << 20)) throw new IOException("There is not enough free space. Create a Horse needs " + (all / 1e9 + .3).ToString("0.0") + " GB.");
      byte[] b = new byte[1 << 20];
      foreach (ZipArchiveEntry e in z.Entries) {
        string p = Path.GetFullPath(Path.Combine(root, e.FullName)); if (!p.StartsWith(root, StringComparison.OrdinalIgnoreCase)) throw new IOException("damaged"); if (e.FullName.EndsWith("/")) continue;
        Directory.CreateDirectory(Path.GetDirectoryName(p)); long had = 0; int r;
        using (Stream i = e.Open()) using (FileStream o = File.Create(p)) while ((r = i.Read(b, 0, b.Length)) > 0) { o.Write(b, 0, r); had += r; now += r; if (!tell((int)(now * 1000 / all))) throw new OperationCanceledException(); }
        if (had != e.Length) throw new IOException("This installer is damaged. Please download it again.");
      }
      using (FileStream o = File.Create(Path.Combine(dir, "Uninstall.exe"))) { f.Position = 0; long left = at; while (left > 0) { int r = f.Read(b, 0, (int)Math.Min(b.Length, left)); if (r == 0) break; o.Write(b, 0, r); left -= r; } }
    }
    Finish(all, desktop);
  }
  static void Finish(long all, bool desktop) {
    Link(Environment.SpecialFolder.Programs); if (desktop) Link(Environment.SpecialFolder.DesktopDirectory);
    if (!test) using (RegistryKey k = Registry.CurrentUser.CreateSubKey(REG)) { k.SetValue("DisplayName", N); k.SetValue("Publisher", "@thestarsaround"); k.SetValue("DisplayIcon", Path.Combine(dir, EXE)); k.SetValue("InstallLocation", dir); k.SetValue("UninstallString", "\"" + Path.Combine(dir, "Uninstall.exe") + "\""); k.SetValue("NoModify", 1); k.SetValue("NoRepair", 1); k.SetValue("EstimatedSize", (int)(all / 1024)); }
  }
  static string LinkAt(Environment.SpecialFolder w) { return Path.Combine(test ? Path.Combine(dir, "test " + w) : Environment.GetFolderPath(w), N + ".lnk"); }
  static void Link(Environment.SpecialFolder w) {
    string p = LinkAt(w); Directory.CreateDirectory(Path.GetDirectoryName(p)); Type t = Type.GetTypeFromProgID("WScript.Shell"); object s = Activator.CreateInstance(t); object l = t.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, s, new object[] { p }); Type y = l.GetType();
    y.InvokeMember("TargetPath", BindingFlags.SetProperty, null, l, new object[] { Path.Combine(dir, EXE) }); y.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, l, new object[] { dir }); y.InvokeMember("Save", BindingFlags.InvokeMethod, null, l, null);
  }
  static void Remove() {                    // only what the installer and the updates put there
    foreach (Environment.SpecialFolder w in new[] { Environment.SpecialFolder.Programs, Environment.SpecialFolder.DesktopDirectory }) { string p = LinkAt(w); if (File.Exists(p)) File.Delete(p); if (test && Directory.Exists(Path.GetDirectoryName(p))) Directory.Delete(Path.GetDirectoryName(p)); }
    foreach (string d in new[] { "library", "fonts", "update" }) { string p = Path.Combine(dir, d); if (Directory.Exists(p)) Directory.Delete(p, true); }
    foreach (string n in new[] { EXE, EXE + ".old", "Read me.txt" }) { string p = Path.Combine(dir, n); if (File.Exists(p)) File.Delete(p); }
    if (!test) Registry.CurrentUser.DeleteSubKeyTree(REG, false);
    ProcessStartInfo i = new ProcessStartInfo("cmd.exe", "/c ping -n 3 127.0.0.1 >nul & del \"" + Path.Combine(dir, "Uninstall.exe") + "\" & rd \"" + dir + "\""); i.CreateNoWindow = true; i.UseShellExecute = false; i.WorkingDirectory = Path.GetTempPath(); Process.Start(i);      // itself last; the folder only when it is empty
  }

  Setup() {
    Text = N; try { Icon = Icon.ExtractAssociatedIcon(me); } catch (Exception) { } AutoScaleMode = AutoScaleMode.Dpi; AutoScaleDimensions = new SizeF(96, 96); ClientSize = new Size(480, 250); FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false; StartPosition = FormStartPosition.CenterScreen; BackColor = Color.White; Font = new Font("Segoe UI", 10F);
    head.Text = "CREATE A HORSE"; head.Font = new Font("Segoe UI", 19F, FontStyle.Bold); head.ForeColor = Color.White; head.BackColor = dark; head.TextAlign = ContentAlignment.MiddleCenter; head.SetBounds(0, 0, 480, 68);
    text.Text = "This puts Create a Horse on your computer.\nIt needs about " + (web ? "7 GB of space while installing, 3.5 GB afterwards,\nand " : "3.5 GB of space and ") + "keeps itself up to date."; text.ForeColor = dark; text.SetBounds(28, 80, 430, 58); desk.Text = "Shortcut on the desktop"; desk.Checked = true; desk.ForeColor = dark; desk.SetBounds(30, 142, 300, 26); bar.SetBounds(30, 146, 420, 18); bar.Maximum = 1000; bar.Visible = false;
    Look(go, "Install", pink, Color.White, 322); Look(no, "Cancel", pale, dark, 186); Controls.AddRange(new Control[] { head, text, desk, bar, go, no }); AcceptButton = go; go.Click += delegate { if (done) { Process.Start(new ProcessStartInfo(Path.Combine(dir, EXE)) { WorkingDirectory = dir }); Close(); } else Begin(); }; no.Click += delegate { Close(); };
    FormClosing += delegate(object s, FormClosingEventArgs e) { if (busy) { e.Cancel = true; stop = true; } };
  }
  static void Look(Button b, string t, Color back, Color fore, int x) { b.Text = t; b.FlatStyle = FlatStyle.Flat; b.FlatAppearance.BorderSize = 0; b.BackColor = back; b.ForeColor = fore; b.Font = new Font("Segoe UI", 10F, FontStyle.Bold); b.SetBounds(x, 192, 128, 38); }
  void Begin() {
    if (Running()) { MessageBox.Show(this, "Create a Horse is open. Please close it first.", N); return; }
    busy = true; stop = false; go.Enabled = false; desk.Visible = false; bar.Visible = true; text.Text = "Installing\u2026 This takes a few minutes."; int shown = -1; string told = null; bool d = desk.Checked;
    new Thread(delegate() {
      string bad = null; try { Install(delegate(int v) { if (v != shown) { shown = v; BeginInvoke((Action)delegate { bar.Value = Math.Max(0, Math.Min(1000, v)); }); } if (say != null && say != told) { told = say; string s = say; BeginInvoke((Action)delegate { text.Text = s; }); } return !stop; }, d); } catch (OperationCanceledException) { bad = "Cancelled. Press Install to start again."; } catch (Exception e) { bad = e.Message; }
      BeginInvoke((Action)delegate { busy = false; go.Enabled = true; bar.Visible = false; if (bad == null) { done = true; text.Text = "Create a Horse is installed."; go.Text = "Open it"; no.Text = "Close"; } else { text.Text = bad; desk.Visible = true; } });
    }) { IsBackground = true }.Start();
  }
}
