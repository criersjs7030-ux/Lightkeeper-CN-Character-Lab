// Read-only view owned by this particular CN test window. Never loads or writes
// game modules, takes screen captures or installs input hooks.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Web.Script.Serialization;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Input;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Shapes;
using System.Windows.Threading;

public class Entry {
    public int id { get; set; }
    public string name { get; set; }
    public string group { get; set; }
    public string key { get; set; }
    public string source { get; set; }
    public string detail { get; set; }
    public string test { get; set; }
}
public sealed class Relic113 : Window {
    [StructLayout(LayoutKind.Sequential)] struct RectI {public int l,t,r,b;}
    [StructLayout(LayoutKind.Sequential)] struct Pt {public int x,y;}
    [DllImport("user32.dll")] static extern bool GetClientRect(IntPtr h, out RectI r);
    [DllImport("user32.dll")] static extern bool ClientToScreen(IntPtr h, ref Pt p);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindow(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();

    static readonly int[][] sections = {
        new int[]{1841,1842,1845}, new int[]{1848,1849,1851},
        new int[]{171,2203,2204,2207,2208}, new int[]{813,824}, new int[]{912,902,904}};
    static readonly string[] labels = {"焚","禁","超能","被动与精通","特性"};
    static readonly string[] hints = {"Q","V","F","",""};
    const string Gold="#FFCF84", Light="#F7F3EB", Grey="#BFC8D3";
    readonly Dictionary<int,Entry> entries = new Dictionary<int,Entry>();
    readonly Process game;
    readonly IntPtr parent;
    readonly DispatcherTimer timer = new DispatcherTimer();
    readonly string menu;
    IntPtr hwnd;
    int section, selected=1841;
    bool expanded=true, requested;
    string previous="";
    long offset;
    string tail="";
    DateTime entered;
    bool pending;
    const string log="runtime/relic113.log";
    static void Note(string s) {
        try {File.AppendAllText(log,DateTime.Now.ToString("HH:mm:ss.fff ")+s+Environment.NewLine, Encoding.UTF8);} catch(IOException) {}
    }
    static SolidColorBrush Ink(string hex) {
        var p=new SolidColorBrush((Color)ColorConverter.ConvertFromString(hex));p.Freeze();return p;
    }
    static TextBlock Txt(string s,double size,string color,bool bold=false) {
        return new TextBlock {Text=s,FontSize=size,Foreground=Ink(color),FontWeight=bold?FontWeights.SemiBold:FontWeights.Normal,
            VerticalAlignment=VerticalAlignment.Center,TextWrapping=TextWrapping.Wrap,TextTrimming=TextTrimming.CharacterEllipsis};
    }
    static void At(Canvas c,FrameworkElement item,double x,double y,double width,double height) {
        item.Width=width;item.Height=height;Canvas.SetLeft(item,x);Canvas.SetTop(item,y);c.Children.Add(item);
    }
    static void Line(Canvas c,double x,double y,double width,string color) {
        At(c,new Border {Background=Ink(color)},x,y,width,1);
    }
    static void Click(Border b,Action action) {
        b.Cursor=Cursors.Hand;
        b.MouseLeftButtonUp += delegate(object o, MouseButtonEventArgs e) { e.Handled=true; action(); };
        var bg=b.Background;
        b.MouseEnter += delegate {b.Background=Ink("#704D3A");};
        b.MouseLeave += delegate {b.Background=bg;};
    }
    static Border Box(string color,string stroke) {
        return new Border {Background=Ink(color),BorderBrush=Ink(stroke),BorderThickness=new Thickness(1)};
    }
    static Border ButtonText(string text,int size,string fg,string bg,string border,Action click) {
        var b=Box(bg,border);
        b.Child=Txt(text,size,fg,true);b.HorizontalAlignment=HorizontalAlignment.Stretch;
        ((TextBlock)b.Child).TextAlignment=TextAlignment.Center;
        Click(b,click);return b;
    }
    static FrameworkElement Sun() {
        var c=new Canvas {Width=52,Height=52};
        for(int i=0;i<12;i++){
            double a=Math.PI/6*i, u=Math.Cos(a),v=Math.Sin(a),r=i%3==0?25:21;
            c.Children.Add(new System.Windows.Shapes.Line {X1=26+u*14,Y1=26+v*14,X2=26+u*r,Y2=26+v*r,Stroke=Ink(Gold),StrokeThickness=2});
        }
        At(c,new Ellipse {Stroke=Ink(Gold),StrokeThickness=2},16,16,20,20);
        At(c,new Ellipse {Fill=Ink(Gold)},22,22,8,8);
        return c;
    }
    void Choose(int group,int id) {
        section=group;selected=id;expanded=true;Render();
        Note("selected "+id);
    }
    void Toggle() {expanded=!expanded; Render();Note(expanded?"expanded":"collapsed");}
    void Render() {
        if(!expanded) {
            Content=new Viewbox {Stretch=Stretch.Fill,Child=ButtonText("◇   遗物技能    113",19,Gold,"#F11D232C","#C19254",Toggle)};
            ((Viewbox)Content).Child.SetValue(FrameworkElement.WidthProperty,212.0);
            ((Viewbox)Content).Child.SetValue(FrameworkElement.HeightProperty,48.0);
            return;
        }
        var item=entries[selected];
        var c=new Canvas {Width=924,Height=560,ClipToBounds=true};
        var wash=new LinearGradientBrush(Ink("#29333E").Color,Ink("#10151C").Color,58);
        wash.GradientStops.Add(new GradientStop(Ink("#1B232E").Color,.5)); c.Background=wash;
        At(c,new Border {BorderBrush=Ink("#58616C"),BorderThickness=new Thickness(1)},0,0,924,560);
        Line(c,0,0,924,Gold);
        At(c,Sun(),19,10,52,52);
        At(c,Txt("奥西里斯",28,Light,true),83,16,170,45);
        At(c,Txt("遗物技能   /   113",18,Grey),252,21,220,32);
        At(c,ButtonText("收起   −",17,Grey,"#303945","#56606B",Toggle),799,16,104,38);
        for(int i=0;i<sections.Length;i++){
            int j=i;
            bool on=i==section;
            string text=labels[i]+(hints[i].Length>0?"  "+hints[i]:"");
            var tab=ButtonText(text,20,on?"#241D15":Light,on?"#F3CC93":"#28303A",on?Gold:"#414D58",
                delegate {Choose(j,sections[j][0]);});
            At(c,tab,20+178*i,74,172,46);
        }
        int row=0;
        foreach(int id in sections[section]){
            int which=id;var entry=entries[which]; bool on=which==selected;
            var b=Box(on?"#584838":"#1D2631",on?Gold:"#47515F");
            var inner=new Canvas();
            At(inner,new Border{Background=Ink(on?Gold:"#5A6672")},0,0,4,68);
            At(inner,Txt(entry.name,entry.name.Length>9?17:20,on?Gold:Light,true),17,5,282,30);
            At(inner,Txt(entry.key,16,Grey),17,36,270,26);
            b.Child=inner; Click(b,delegate {Choose(section,which);});
            At(c,b,20,139+76*row++,311,70);
        }
        At(c,Txt(item.name,item.name.Length>10?25:30,Gold,true),358,135,454,49);
        At(c,Txt(item.id.ToString(),17,Grey),832,148,65,26);
        Line(c,358,189,539,"#59616C");
        At(c,Txt("原始记录",16,Gold,true),358,199,110,24);
        At(c,Txt(item.source,18,Light),358,227,538,56);
        At(c,Txt("技能说明  ·  据资料整理",16,Gold,true),358,286,510,23);
        At(c,Txt(item.detail,19,Light),358,313,538,88);
        At(c,Txt("本机测试规则",16,Gold,true),358,405,260,23);
        At(c,Txt(item.test,18,Grey),358,432,538,85);
        Line(c,20,523,883,"#515B66");
        At(c,Txt("保留开发记录中的名称与术语。未找到完整技能正文。",16,Grey),24,528,767,27);
        At(c,Txt("国服测试",16,Gold),815,528,84,27);
        Content=new Viewbox {Stretch=Stretch.Fill,Child=c};
    }
    // A menu transition alone is not proof of a missing role. Require a matching
    // loader report from the same launch before expanding into the blank region.
    void ReadMenu() {
        string state=File.Exists(menu)?File.ReadAllText(menu):"";
        if(state!=previous) {
            previous=state;
            pending=state.StartsWith("open ");
            entered=DateTime.UtcNow;
            requested=false;
            if(IsVisible)Hide();
        }
        using(var f=new FileStream("runtime/drloader.log", FileMode.Open,FileAccess.Read,FileShare.ReadWrite|FileShare.Delete)){
            if(f.Length<offset) {offset=0;tail="";}
            if(f.Length>offset) {
                f.Position=Math.Max(offset,f.Length-131072);
                byte[] buffer=new byte[f.Length-f.Position];
                int n=f.Read(buffer,0,buffer.Length);offset=f.Position;
                string x=tail+Encoding.UTF8.GetString(buffer,0,n);
                tail=x.Substring(Math.Max(0,x.Length-54));
                if(pending && (x.Contains("UpdateCurRoleReliquaryRedDot") || x.Contains("GetCurRoleCharID"))) {
                    requested=true;pending=false;expanded=true;Render();Note("open role h113");
                }
            }
        }
        if(pending && (DateTime.UtcNow-entered).TotalSeconds>2.0 && !requested) {
            // Repeated client diagnostics may be suppressed on later visits.
            expanded=false;requested=true;Render();Note("menu shortcut");
        }
    }
    void Follow(object sender,EventArgs e){
        if(game.HasExited || !IsWindow(parent)){timer.Stop();Close();Application.Current.Shutdown();return;}
        try{ReadMenu();}catch(IOException) {return;}
        IntPtr fg=GetForegroundWindow();
        if(!requested || IsIconic(parent) || !IsWindowVisible(parent) || (fg!=parent && fg!=hwnd)) {
            if(IsVisible)Hide();
            return;
        }
        RectI r; Pt p=new Pt();
        if(!GetClientRect(parent,out r)||!ClientToScreen(parent,ref p)||r.r<300||r.b<160)return;
        var src=HwndSource.FromHwnd(hwnd);
        if(src==null || src.CompositionTarget==null)return;
        var m=src.CompositionTarget.TransformFromDevice;
        double sx=r.r*m.M11,sy=r.b*m.M22;
        double scale=Math.Min(sx/854.0,sy/480.0);
        Width=scale*(expanded?604:166); Height=scale*(expanded?366:38);
        Left=p.x*m.M11+sx*.5+scale*(expanded?-194:-190);
        Top=p.y*m.M22+sy*.5+scale*(expanded?-166:-165);
        if(!IsVisible)Show();
    }
    Relic113(Process g,IntPtr handle) {
        game=g;parent=handle;menu="runtime/relic113.menu";
        foreach(Entry item in new JavaScriptSerializer().Deserialize<Entry[]>(File.ReadAllText("relic113.json",Encoding.UTF8)))entries.Add(item.id,item);
        foreach(var group in sections)foreach(int id in group)if(!entries.ContainsKey(id))throw new InvalidDataException("Missing entry "+id);
        Title="奥西里斯 · 遗物技能";
        FontFamily=new FontFamily("Microsoft YaHei UI, Microsoft YaHei, Segoe UI");
        WindowStyle=WindowStyle.None;ResizeMode=ResizeMode.NoResize;ShowInTaskbar=false;ShowActivated=false;
        WindowStartupLocation=WindowStartupLocation.Manual;Background=Ink("#151B24");
        var owner=new WindowInteropHelper(this);owner.Owner=parent;hwnd=owner.EnsureHandle();
        Render();
        KeyDown+=delegate(object sender, KeyEventArgs e) {
            if(e.Key==Key.Escape){expanded=false;Render();e.Handled=true;}
            if(e.Key==Key.Left || e.Key==Key.Right) {
                int next=(section+(e.Key==Key.Right?1:sections.Length-1))%sections.Length;
                Choose(next,sections[next][0]);e.Handled=true;
            }
        };
        timer.Interval=TimeSpan.FromMilliseconds(130);timer.Tick+=Follow;timer.Start();
        Note("ready pid="+game.Id);
    }
    [STAThread] static int Main(string[] args){
        if(args.Length!=1)return 1;
        try {
            int pid=int.Parse(args[0]);
            var g=Process.GetProcessById(pid);
            if(!g.ProcessName.Equals("drloader",StringComparison.OrdinalIgnoreCase))return 2;
            for(int i=0;i<360 && !g.HasExited;i++){
                g.Refresh();
                if(g.MainWindowHandle!=IntPtr.Zero){
                    var app=new Application{ShutdownMode=ShutdownMode.OnExplicitShutdown};
                    var window=new Relic113(g,g.MainWindowHandle);
                    app.MainWindow=window;return app.Run();
                }
                System.Threading.Thread.Sleep(180);
            }
        } catch(Exception e){Note(e.ToString());return 3;}
        return 0;
    }
}
