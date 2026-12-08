using System;
using System.IO;
using System.Diagnostics;
using System.Threading;
using System.Windows.Forms;
class SmartPixel {
 [STAThread]
 static int Main(string[] args) {
  string root=AppDomain.CurrentDomain.BaseDirectory;
  string temp=Path.Combine(root,"temp");
  Directory.CreateDirectory(temp);
  bool created;
  using(var mutex=new Mutex(true,@"Local\SmartPixelLauncher-5ffa80d9",out created)) {
   if(!created) return 2;
   try {
    bool test=args.Length==1 && args[0]=="--self-test";
    var script=Path.Combine(root,test?@"tests\close_reset_acceptance.py":"pixel_app.py");
    if(!File.Exists(script)) throw new FileNotFoundException("PIXEL source is missing.",script);
    var p=new ProcessStartInfo(test?"python.exe":"pythonw.exe","-B \""+script+"\"");
    p.WorkingDirectory=root;
    p.UseShellExecute=false; p.CreateNoWindow=true;
    p.EnvironmentVariables["TEMP"]=temp; p.EnvironmentVariables["TMP"]=temp;
    p.EnvironmentVariables["PYTHONDONTWRITEBYTECODE"]="1";
    p.EnvironmentVariables["HF_HUB_OFFLINE"]="1"; p.EnvironmentVariables["TRANSFORMERS_OFFLINE"]="1";
    if(test) {p.RedirectStandardOutput=true;p.RedirectStandardError=true;}
    using(var child=Process.Start(p)) {
     if(test) {
      var stdout=child.StandardOutput.ReadToEndAsync();
      var stderr=child.StandardError.ReadToEndAsync();
      child.WaitForExit();
      File.WriteAllText(Path.Combine(temp,"exe-self-test.log"),stdout.Result+"\n"+stderr.Result);
     } else child.WaitForExit();
     return child.ExitCode;
    }
   } catch(Exception e) {
    File.WriteAllText(Path.Combine(temp,"launcher-error.log"),e.ToString());
    if(args.Length==0) MessageBox.Show("PIXEL could not start. Check Python and Pillow. "+e.Message,"SMART PIXEL");
    return 1;
   }
  }
 }
}
