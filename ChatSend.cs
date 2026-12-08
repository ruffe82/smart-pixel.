using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Automation;
using System.Windows.Forms;

class ChatSend {
 [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
 [DllImport("user32.dll")] static extern bool SetForegroundWindow(IntPtr h);
 [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h,int n);
 class Target { public IntPtr Handle; public AutomationElement Root, Composer; public string Url; }
 static ValuePattern Value(AutomationElement e) {
  object p; return e.TryGetCurrentPattern(ValuePattern.Pattern,out p)?(ValuePattern)p:null;
 }
 static string Address(AutomationElement root) {
  var edits=root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Edit));
  foreach(AutomationElement e in edits) {
   if(e.Current.ClassName!="OmniboxViewViews")continue;
   var v=Value(e); if(v==null)continue;
   string s=v.Current.Value; Uri uri;
   if(!s.StartsWith("https://",StringComparison.OrdinalIgnoreCase))s="https://"+s;
   if(Uri.TryCreate(s,UriKind.Absolute,out uri)&&uri.Scheme=="https"&&uri.Host=="chatgpt.com"&&uri.AbsolutePath.StartsWith("/c/",StringComparison.Ordinal)&&uri.AbsolutePath.Length>3)
    return uri.GetLeftPart(UriPartial.Path);
  }
  return null;
 }
 static List<AutomationElement> Find(AutomationElement root,Func<AutomationElement,bool> match) {
  var result=new List<AutomationElement>(); var stack=new Stack<AutomationElement>(); stack.Push(root);
  var walk=TreeWalker.RawViewWalker; int n=0;
  while(stack.Count>0&&n++<6000) {
   var e=stack.Pop();
   try {
    if(match(e))result.Add(e);
    for(var child=walk.GetFirstChild(e);child!=null;child=walk.GetNextSibling(child))stack.Push(child);
   } catch(ElementNotAvailableException) {}
  }
  if(stack.Count>0)throw new Exception("UI tree incomplete");
  return result;
 }
 static bool Composer(AutomationElement e) {
  return e.Current.ControlType==ControlType.Edit&&e.Current.ClassName.Contains("ProseMirror")&&!e.Current.IsOffscreen&&e.Current.IsEnabled;
 }
 static bool SendButton(AutomationElement e) {
  if(e.Current.ControlType!=ControlType.Button||e.Current.IsOffscreen||!e.Current.IsEnabled)return false;
  string n=e.Current.Name.ToLowerInvariant();
  return n=="send"||n=="send message"||n=="отправить"||n=="отправить сообщение"||e.Current.AutomationId=="send-button";
 }
 static Target Locate() {
  var ts=new List<Target>();
  foreach(var p in Process.GetProcessesByName("chrome")) {
   if(p.MainWindowHandle==IntPtr.Zero)continue;
   var root=AutomationElement.FromHandle(p.MainWindowHandle); var url=Address(root);
   if(url!=null)ts.Add(new Target{Handle=p.MainWindowHandle,Root=root,Url=url});
  }
  if(ts.Count!=1)throw new Exception("Open one ChatGPT conversation in Chrome");
  var t=ts[0]; var cs=Find(t.Root,Composer);
  if(cs.Count!=1)throw new Exception("Chat composer unavailable");
  t.Composer=cs[0]; return t;
 }
 static bool Same(Target t) { return Address(t.Root)==t.Url; }
 static bool Focused(Target t) {
  return GetForegroundWindow()==t.Handle&&Same(t)&&Automation.Compare(AutomationElement.FocusedElement,t.Composer);
 }
 static bool SameText(string a,string b) {return a.Replace("\r","").Trim()==b.Replace("\r","").Trim();}
 [STAThread] static int Main(string[] args) {
  bool inserted=false, invoked=false;
  try {
   var t=Locate();
   if(args.Length==1&&args[0]=="--probe"){Console.WriteLine("CHAT_COMPOSER_FOUND");return 0;}
   if(args.Length==1&&args[0]=="--target"){Console.WriteLine(t.Handle.ToInt64()+"|"+t.Url);return 0;}
   if(args.Length!=2||args[0]!="--send")return 3;
   if(args[1]!=t.Handle.ToInt64()+"|"+t.Url)throw new Exception("Selected chat changed");
   Console.InputEncoding=System.Text.Encoding.UTF8; Console.OutputEncoding=new System.Text.UTF8Encoding(false); string expected=Console.In.ReadToEnd();
   if(!expected.StartsWith("PIXEL: ")||expected.Length>6000)throw new Exception("Invalid PIXEL reference");
   var v=Value(t.Composer);
   if(v==null||v.Current.IsReadOnly||!String.IsNullOrWhiteSpace(v.Current.Value))throw new Exception("Chat input is not empty");
   // Busy chat must not be interrupted. The button must become available only after paste.
   if(Find(t.Root,e=>e.Current.ControlType==ControlType.Button&&!e.Current.IsOffscreen&&
    (e.Current.Name.ToLowerInvariant()=="stop"||e.Current.Name.ToLowerInvariant()=="stop generating"||e.Current.Name=="Остановить"||e.Current.Name=="Остановить генерацию")).Count>0)throw new Exception("Chat is busy");
   if(IsIconic(t.Handle))ShowWindow(t.Handle,9);
   SetForegroundWindow(t.Handle);t.Composer.SetFocus();Thread.Sleep(120);
   if(!Focused(t)||!String.IsNullOrWhiteSpace(v.Current.Value))throw new Exception("Chat focus or draft changed");
   Clipboard.SetText(expected);
   if(!Focused(t)||!SameText(Clipboard.GetText(),expected))throw new Exception("Chat focus or clipboard changed");
   inserted=true;
   try {v.SetValue(expected);}catch(InvalidOperationException){}catch(COMException){}
   Thread.Sleep(120);
   if(!SameText(v.Current.Value,expected)){
    if(!Focused(t)||!String.IsNullOrWhiteSpace(v.Current.Value))throw new Exception("Unexpected chat draft");
    SendKeys.SendWait("^v");
   }
   for(int i=0;i<15;i++){Thread.Sleep(100);if(!Same(t))throw new Exception("Chat changed");if(SameText(v.Current.Value,expected))break;}
   if(!Focused(t)||!SameText(v.Current.Value,expected))throw new Exception("Paste not verified");
   var buttons=Find(t.Root,SendButton);
   if(buttons.Count!=1)throw new Exception("Send button unavailable");
   object inv; if(!buttons[0].TryGetCurrentPattern(InvokePattern.Pattern,out inv))throw new Exception("Send action unavailable");
   if(!Focused(t)||!SameText(v.Current.Value,expected))throw new Exception("Chat changed before send");
   invoked=true;((InvokePattern)inv).Invoke();
   for(int i=0;i<15;i++){
    Thread.Sleep(100);
    if(!Same(t))throw new Exception("Chat changed after send");
    var editors=Find(t.Root,Composer);
    if(editors.Count==1){var current=Value(editors[0]);if(current!=null&&String.IsNullOrWhiteSpace(current.Current.Value)){Console.WriteLine("SENT");return 0;}}
   }
   throw new Exception("Send outcome unconfirmed");
  }catch(Exception e){
   Console.WriteLine((invoked?"UNKNOWN: ":inserted?"INSERTED: ":"NOT_SENT: ")+e.Message);
   return invoked?5:inserted?4:3;
  }
 }
}
