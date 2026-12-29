using System;
using System.ComponentModel;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Windows.Forms;

namespace Hniu
{
    // Independent top-level window: hiding the main WebView must not hide the meter.
    public sealed class FloatingBall : Form
    {
        const int W = 222, H = 70;
        const int WS_EX_LAYERED = 0x80000, WS_EX_TOOLWINDOW = 0x80;
        [StructLayout(LayoutKind.Sequential, Pack=1)]
        struct Blend { public byte op, flags, alpha, format; }
        [DllImport("user32.dll",SetLastError=true)]
        static extern bool UpdateLayeredWindow(IntPtr hwnd,IntPtr screen,ref Point dst,
            ref Size size,IntPtr source,ref Point origin,int key,ref Blend blend,int flags);
        [DllImport("gdi32.dll")] static extern IntPtr CreateCompatibleDC(IntPtr dc);
        [DllImport("gdi32.dll")] static extern IntPtr SelectObject(IntPtr dc, IntPtr obj);
        [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr obj);
        [DllImport("gdi32.dll")] static extern bool DeleteDC(IntPtr dc);
        [DllImport("user32.dll")] static extern IntPtr MonitorFromPoint(Point pt, uint flags);
        [DllImport("shcore.dll")] static extern int GetDpiForMonitor(IntPtr h,int type,out uint x,out uint y);

        public event EventHandler OpenHome;
        public event EventHandler PositionSaved;
        public event EventHandler CloseRequested;
        public int Transparency { get; private set; }
        public bool Dark { get; private set; }
        public void SetDark(bool value)
        {
            if (Dark==value) return;
            Dark=value;
            Render();
        }
        Color Pair(int light, int dark)
        {
            return Color.FromArgb(unchecked((int)0xff000000) | (Dark ? dark : light));
        }
        public string Status { get; private set; }
        public string Upload { get; private set; }
        public string Download { get; private set; }
        string tone = "busy";
        float factor = 1;
        Point start, initial;
        bool pressed, dragging, positioned, hovering;

        public FloatingBall()
        {
            FormBorderStyle = FormBorderStyle.None;
            AutoScaleMode = AutoScaleMode.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            TopMost = true;
            Cursor = Cursors.Hand;
            Text = AccessibleName = "HNIU 校园网悬浮球";
            Status = "检测中";
            Upload = Download = "—";
            Size = new Size(W,H);
        }

        protected override bool ShowWithoutActivation { get { return true; } }
        protected override CreateParams CreateParams {
            get { var p = base.CreateParams; p.ExStyle |= WS_EX_LAYERED | WS_EX_TOOLWINDOW; return p; }
        }
        public static string Rate(double bytes)
        {
            if (bytes < 0 || Double.IsNaN(bytes) || Double.IsInfinity(bytes)) return "—";
            string[] units = {"B/s","KB/s","MB/s","GB/s","TB/s"};
            int i=0;
            while(bytes >= 1024 && i < units.Length-1){ bytes/=1024; ++i; }
            return bytes.ToString(i==0 || bytes>=100 ? "0" : bytes>=10 ? "0.0" : "0.00",
                     CultureInfo.InvariantCulture) + " " + units[i];
        }
        public void SetReading(string color, string label, double down, double up)
        {
            string d=Rate(down), u=Rate(up);
            if (color==tone && Status==label && Download==d && Upload==u) return;
            tone=color; Status=label; Download=d; Upload=u;
            AccessibleDescription=Status+"，上传 "+u+"，下载 "+d;
            Render();
        }
        public void SetTransparency(int value)
        {
            value=Math.Min(80,Math.Max(0,value));
            if (value==Transparency) return;
            Transparency=value; Render();
        }
        public static Point Fit(Point pt, Size size, Rectangle work)
        {
            return new Point(Math.Max(work.Left, Math.Min(pt.X,work.Right-size.Width)),
                             Math.Max(work.Top, Math.Min(pt.Y,work.Bottom-size.Height)));
        }
        public void Place(int x,int y,bool saved)
        {
            var pt = saved ? new Point(x,y) : Screen.PrimaryScreen.WorkingArea.Location;
            var work = Screen.FromPoint(pt).WorkingArea;
            uint dx,dy;
            factor=GetDpiForMonitor(MonitorFromPoint(pt,2),0,out dx,out dy)==0 ? Math.Max(1,dx/96f) : 1;
            var size = new Size((int)Math.Round(W*factor),(int)Math.Round(H*factor));
            if (!saved) pt = new Point(work.Right-size.Width-(int)(16*factor),work.Top+(int)(92*factor));
            Bounds=new Rectangle(Fit(pt,size,work),size);
            positioned=true;
            Render();
        }
        protected override void OnVisibleChanged(EventArgs e)
        {
            base.OnVisibleChanged(e);
            if (Visible) {
                if (!positioned) Place(0,0,false);
                else Place(Left,Top,true);
            }
        }
        protected override void WndProc(ref Message m)
        {
            base.WndProc(ref m);
            if ((m.Msg==0x7e || m.Msg==0x2e0 || (m.Msg==0x1a && m.WParam.ToInt32()==47))
                && IsHandleCreated && Visible && positioned && !pressed)
                BeginInvoke(new Action(delegate { if (!IsDisposed && Visible) Place(Left,Top,true); }));
        }
        protected override void OnMouseEnter(EventArgs e)
        {
            base.OnMouseEnter(e); hovering=true; Render();
        }
        protected override void OnMouseLeave(EventArgs e)
        {
            base.OnMouseLeave(e); hovering=false; Render();
        }
        protected override void OnMouseDown(MouseEventArgs e)
        {
            base.OnMouseDown(e);
            if(e.Button!=MouseButtons.Left) return;
            start=PointToScreen(e.Location); initial=Location;
            pressed=true; dragging=false; Capture=true;
        }
        protected override void OnMouseMove(MouseEventArgs e)
        {
            base.OnMouseMove(e);
            if (!pressed || !Capture) return;
            var point=PointToScreen(e.Location);
            int dx=point.X-start.X,dy=point.Y-start.Y;
            if (!dragging && Math.Max(Math.Abs(dx),Math.Abs(dy))<4*factor) return;
            dragging=true;
            Location=Fit(new Point(initial.X+dx,initial.Y+dy),Size,Screen.FromPoint(point).WorkingArea);
        }
        protected override void OnMouseCaptureChanged(EventArgs e)
        {
            if (!Capture) pressed=false;
            base.OnMouseCaptureChanged(e);
        }
        protected override void OnMouseUp(MouseEventArgs e)
        {
            base.OnMouseUp(e);
            if (!pressed || e.Button!=MouseButtons.Left) return;
            pressed=false; Capture=false;
            if (dragging) {
                Place(Left,Top,true);
                if (PositionSaved!=null) PositionSaved(this,EventArgs.Empty);
            } else if (OpenHome!=null) OpenHome(this,EventArgs.Empty);
        }
        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (e.CloseReason==CloseReason.UserClosing && CloseRequested!=null) {
                e.Cancel=true; CloseRequested(this,EventArgs.Empty);
            }
            base.OnFormClosing(e);
        }
        static GraphicsPath Pill(float x,float y,float w,float h)
        {
            var path=new GraphicsPath();
            path.AddArc(x,y,h,h,90,180); path.AddArc(x+w-h,y,h,h,-90,180);
            path.CloseFigure(); return path;
        }
        static void TextAt(Graphics g,string value,float x,float y,float width,float em,
                           Color color,bool bold,bool right)
        {
            using (var f=new Font("Microsoft YaHei UI",em,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel))
            using (var brush=new SolidBrush(color))
            using (var format=new StringFormat(StringFormat.GenericTypographic))
            {
                format.Alignment=right?StringAlignment.Far:StringAlignment.Near;
                format.LineAlignment=StringAlignment.Center;
                format.FormatFlags=StringFormatFlags.NoWrap;
                g.DrawString(value,f,brush,new RectangleF(x,y-10,width,20),format);
            }
        }
        void Speed(Graphics g,string rate,bool up)
        {
            int cy=up?24:43, d=up?-1:1;
            Color color=up?Pair(0x6550dc,0xb4a3ff):Pair(0x008880,0x49dfcc);
            using (var pen=new Pen(color,1.9f)) {
                pen.StartCap=pen.EndCap=LineCap.Round;
                pen.LineJoin=LineJoin.Round;
                g.DrawLine(pen,114,cy-d*5,114,cy+d*5);
                g.DrawLines(pen,new[]{new Point(110,cy+d),new Point(114,cy+d*5),new Point(118,cy+d)});
            }
            string[] parts=rate.Split(' ');
            TextAt(g,parts[0],120,cy,43,12.4f,Pair(0x192445,0xf3f6ff),true,true);
            if (parts.Length>1) TextAt(g,parts[1],167,cy,40,10.5f,Pair(0x536080,0xbac5e4),false,false);
        }
        public Bitmap Snapshot(float zoom)
        {
            var image=new Bitmap((int)Math.Round(W*zoom),(int)Math.Round(H*zoom),PixelFormat.Format32bppPArgb);
            using(var g=Graphics.FromImage(image)) {
                g.SmoothingMode=SmoothingMode.AntiAlias;
                g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit;
                g.ScaleTransform(zoom,zoom);
                for(int i=7;i>=1;i--)
                    using(var shape=Pill(8-i,9-i,206+2*i,54+2*i))
                    using(var shadow=new SolidBrush(Color.FromArgb((Dark?14:10)-i,10,19,48))) g.FillPath(shadow,shape);
                using(var shape=Pill(8,6,206,54))
                using(var face=new LinearGradientBrush(new Point(8,6),new Point(214,60),
                      Pair(0xf9faff,0x242d49),Pair(0xffffff,0x121926)))
                using(var edge=new Pen(hovering?Pair(0x9280fa,0xab9aff):Pair(0xd6def3,0x465372),1)) {
                    g.FillPath(face,shape);g.DrawPath(edge,shape);
                }
                Color color=tone=="ok"?Pair(0x05865e,0x5ceaba):tone=="warn"?Pair(0xb35b0c,0xffc680):
                            tone=="busy"?Pair(0x5943cc,0xb8aaff):Pair(0x5d6b88,0xbdc9e3);
                using(var tint=new SolidBrush(Color.FromArgb(Dark?34:25,color)))
                    g.FillEllipse(tint,17,17,32,32);
                using(var pen=new Pen(color,2.1f))
                using(var brush=new SolidBrush(color)) {
                    pen.StartCap=pen.EndCap=LineCap.Round;
                    g.DrawArc(pen,21,26,24,24,222,96);
                    g.DrawArc(pen,26,31,14,14,222,96);
                    g.FillEllipse(brush,31,36,4,4);
                    if(tone=="idle" || tone=="warn") {
                        using(var gap=new Pen(Pair(0xf9faff,0x222b45),4f)) g.DrawLine(gap,24,24,42,42);
                        g.DrawLine(pen,25,25,41,41);
                    }
                }
                TextAt(g,"校园网",54,24,47,11,Pair(0x54627f,0xc0cbe7),false,false);
                TextAt(g,Status,53,42,49,Status.Length>3?11.4f:13,color,true,false);
                using(var line=new Pen(Pair(0xdce2ef,0x3b4865),1))g.DrawLine(line,102,18,102,48);
                Speed(g,Upload,true); Speed(g,Download,false);
            }
            return image;
        }
        void Render()
        {
            if(!IsHandleCreated || !Visible || IsDisposed) return;
            using (var bitmap=Snapshot(factor)) {
                var hbm=bitmap.GetHbitmap(Color.FromArgb(0));
                var dc=CreateCompatibleDC(IntPtr.Zero);
                var old=SelectObject(dc,hbm);
                try {
                    Point dst=Location, src=Point.Empty;
                    Size size=bitmap.Size;
                    var blend=new Blend{alpha=(byte)Math.Round(255*(100-Transparency)/100.0),format=1};
                    if (!UpdateLayeredWindow(Handle,IntPtr.Zero,ref dst,ref size,dc,ref src,0,ref blend,2))
                        throw new Win32Exception(Marshal.GetLastWin32Error());
                } finally {
                    SelectObject(dc,old); DeleteObject(hbm); DeleteDC(dc);
                }
            }
        }
    }
}
