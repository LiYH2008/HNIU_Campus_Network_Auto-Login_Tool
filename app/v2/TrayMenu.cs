using System;
using System.ComponentModel;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Win32;

namespace Hniu
{
    // Retain WinForms menu semantics (keyboard navigation, dismissal, accessibility).
    public sealed class TrayMenu : ContextMenuStrip
    {
        const int CardWidth = 260, BannerHeight = 76, MarginSize = 8;
        readonly Bitmap day, night;
        float scale = 1;
        bool dark;
        string theme = "system", status = "正在启动", tone = "busy", guard = "";
        Point anchor;

        [DllImport("user32.dll")]
        static extern IntPtr MonitorFromPoint(Point pt, uint flags);
        [DllImport("shcore.dll")]
        static extern int GetDpiForMonitor(IntPtr monitor, int type, out uint x, out uint y);

        public TrayMenu(string icons)
        {
            day = new Bitmap(Path.Combine(icons, "campus-light.png"));
            night = new Bitmap(Path.Combine(icons, "campus-dark.png"));
            AccessibleName = "HNIU 校园网";
            ShowImageMargin = ShowCheckMargin = ShowItemToolTips = false;
            DropShadowEnabled = true;
            AutoSize = false;
            Renderer = new Surface(this);
            DoubleBuffered = true;
            Items.Add(new Heading { AutoSize = false, Margin = Padding.Empty });
            SetAppearance();
        }

        public ToolStripMenuItem AddAction(string key, string text)
        {
            var row = new Row(this) { Name = key, Text = text, AutoSize = false,
                Margin = Padding.Empty, Padding = Padding.Empty };
            Items.Add(row);
            return row;
        }

        public void AddDivider()
        {
            Items.Add(new Rule(this) { AutoSize = false, Margin = Padding.Empty });
        }

        public void UpdateStatus(string color, string label, string hint)
        {
            if (tone == color && status == label && guard == hint) return;
            tone = color;
            status = label;
            guard = hint;
            AccessibleDescription = label + " " + hint;
            Items[0].AccessibleName = "HNIU 校园网 · " + label;
            Invalidate(true);
        }

        public void SetTheme(string value)
        {
            theme = value;
            SetAppearance();
            Invalidate(true);
        }

        public static bool ResolveDark(string mode)
        {
            if (mode == "system")
            {
                try {
                    var light = Registry.GetValue(
                        @"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                        "AppsUseLightTheme", 1);
                    return light is int && (int)light==0;
                }
                catch (System.Security.SecurityException) {}
                catch (UnauthorizedAccessException) {}
                catch (IOException) {}
            }
            return mode == "dark";
        }

        void SetAppearance()
        {
            dark = ResolveDark(theme);
            BackColor = C(0xffffff, 0x171f32);
            ForeColor = C(0x192445, 0xf1f4ff);
        }

        Color C(int light, int nightColor)
        {
            return Color.FromArgb(unchecked((int)0xff000000) | (dark ? nightColor : light));
        }

        int Px(float v) { return (int)Math.Round(v * scale); }

        static GraphicsPath Rounded(float x, float y, float w, float h, float r)
        {
            var p = new GraphicsPath();
            float d = 2*r;
            p.AddArc(x, y, d, d, 180, 90);
            p.AddArc(x+w-d, y, d, d, 270, 90);
            p.AddArc(x+w-d, y+h-d, d, d, 0, 90);
            p.AddArc(x, y+h-d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }

        void Measure(float value)
        {
            scale = value;
            SuspendLayout();
            var pad = Px(MarginSize);
            int total = pad * 2 + Px(BannerHeight+6);
            foreach (ToolStripItem entry in Items)
            {
                if (entry is Heading) {
                    entry.Size = new Size(Px(CardWidth)-2*pad, pad + Px(BannerHeight+6) - 2);
                    continue;
                }
                entry.Margin = new Padding(pad,0,0,0);
                int height = Px(entry is Rule ? 11 : 38);
                entry.Size = new Size(Px(CardWidth) - 2*pad, height);
                total += height;
            }
            Size = new Size(Px(CardWidth), total);
            ResumeLayout(true);
            using (var outline = Rounded(0, 0, Width, Height, Px(16)))
                Region = new Region(outline);
        }

        protected override void OnOpening(CancelEventArgs e)
        {
            anchor = Cursor.Position;
            SetAppearance();
            uint dx, dy;
            float factor = 1;
            try {
                if (GetDpiForMonitor(MonitorFromPoint(anchor, 2), 0, out dx, out dy) == 0)
                    factor = Math.Max(1, dx/96f);
            }
            catch (DllNotFoundException) {}
            catch (EntryPointNotFoundException) {}
            var area = Screen.FromPoint(anchor).WorkingArea;
            Measure(Math.Min(factor, Math.Min((area.Width - 16)/260f, (area.Height - 16)/345f)));
            base.OnOpening(e);
        }

        public static Point Placement(Rectangle work, Point cursor, Size menu, int gap)
        {
            int x = cursor.X - menu.Width;
            int y = cursor.Y - menu.Height - gap;
            if (x < work.Left + gap) x = cursor.X;
            if (y < work.Top + gap) y = cursor.Y + gap;
            return new Point(Math.Max(work.Left + gap, Math.Min(x, work.Right - menu.Width - gap)),
                             Math.Max(work.Top + gap, Math.Min(y, work.Bottom - menu.Height - gap)));
        }

        protected override void OnOpened(EventArgs e)
        {
            Location = Placement(Screen.FromPoint(anchor).WorkingArea, anchor, Size, Px(6));
            base.OnOpened(e);
        }

        sealed class Surface : ToolStripRenderer
        {
            readonly TrayMenu menu;
            internal Surface(TrayMenu owner) { menu = owner; }
            protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e)
            {
                var g = e.Graphics;
                var saved = g.Save();
                g.SmoothingMode = SmoothingMode.AntiAlias;
                using (var fill = new SolidBrush(menu.BackColor))
                    g.FillRectangle(fill, menu.ClientRectangle);
                menu.DrawHeader(g);
                g.Restore(saved);
            }
            protected override void OnRenderToolStripBorder(ToolStripRenderEventArgs e)
            {
                var g = e.Graphics;
                g.SmoothingMode = SmoothingMode.AntiAlias;
                using (var path = Rounded(0.5f,0.5f,menu.Width-1,menu.Height-1,menu.Px(16)))
                using (var pen = new Pen(menu.C(0xdbe1f0,0x37405a)))
                    g.DrawPath(pen, path);
            }
        }

        sealed class Heading : ToolStripLabel
        {
            public override bool CanSelect { get { return false; } }
            protected override void OnPaint(PaintEventArgs e) {}
        }

        sealed class Row : ToolStripMenuItem
        {
            readonly TrayMenu menu;
            internal Row(TrayMenu owner) { menu=owner; }
            protected override void OnPaint(PaintEventArgs e) { menu.DrawRow(e.Graphics,this); }
        }

        sealed class Rule : ToolStripSeparator
        {
            readonly TrayMenu menu;
            internal Rule(TrayMenu owner) { menu=owner; }
            protected override void OnPaint(PaintEventArgs e)
            {
                using (var pen = new Pen(menu.C(0xe6e9f3,0x323b51)))
                    e.Graphics.DrawLine(pen,menu.Px(11),Height/2,Width-menu.Px(11),Height/2);
            }
        }

        void Label(Graphics g, string text, Color color, float x, float y, float w, float h,
                   float em, bool bold = false, bool right = false)
        {
            g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
            using (var f = new Font("Microsoft YaHei UI", em*scale,
                    bold ? FontStyle.Bold : FontStyle.Regular, GraphicsUnit.Pixel))
            using (var b = new SolidBrush(color))
            using (var fmt = new StringFormat(StringFormat.GenericTypographic))
            {
                fmt.Alignment = right ? StringAlignment.Far : StringAlignment.Near;
                fmt.LineAlignment = StringAlignment.Center;
                fmt.FormatFlags = StringFormatFlags.NoWrap;
                fmt.Trimming = StringTrimming.EllipsisCharacter;
                g.DrawString(text, f, b, new RectangleF(Px(x),Px(y),Px(w),Px(h)),fmt);
            }
        }

        void DrawHeader(Graphics g)
        {
            int m = Px(MarginSize);
            var rect = new Rectangle(m,m,Width-2*m,Px(BannerHeight));
            var saved = g.Save();
            using (var clip = Rounded(rect.X,rect.Y,rect.Width,rect.Height,Px(11)))
            using (var art = new TextureBrush(dark ? night : day, WrapMode.Clamp))
            {
                art.TranslateTransform(m,m);
                art.ScaleTransform(rect.Width/(float)day.Width,rect.Height/(float)day.Height);
                g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                g.FillPath(art,clip);
            }
            g.Restore(saved);
            Label(g, "HNIU 校园网", ForeColor, 22,20,138,24,16,true);
            Color dot = tone=="ok" ? C(0x0c9566,0x52e6ab) : tone=="warn" ?
                C(0xe18a26,0xffc077) : tone=="busy" ? C(0x6554dd,0xafa4ff) : C(0x7c869e,0xafbbd5);
            using (var halo = new SolidBrush(Color.FromArgb(33,dot)))
                g.FillEllipse(halo,Px(20),Px(50),Px(13),Px(13));
            using (var b = new SolidBrush(dot))
                g.FillEllipse(b,Px(23),Px(53),Px(7),Px(7));
            Label(g, status, C(0x384565,0xe0e6ff), 38,46,128,21,12);
        }

        void DrawRow(Graphics g, Row row)
        {
            bool hot = row.Selected && row.Enabled, quit = row.Name=="exit";
            Color accent = C(0x5343d8,0xb3aaff), subdued = C(0x626e8a,0xb1bdd9);
            Color text = !row.Enabled ? C(0x9ca5ba,0x808ba6) :
                         quit ? C(0xc52f4b,0xff91aa) : hot ? accent : ForeColor;
            var saved = g.Save();
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (var bg = new SolidBrush(BackColor)) g.FillRectangle(bg,0,0,row.Width,row.Height);
            if (hot)
            {
                using (var shape=Rounded(0,0,row.Width,row.Height,Px(9)))
                    using (var bg=new SolidBrush(quit ? C(0xfff0f3,0x41253b) : C(0xefedff,0x30335d)))
                    g.FillPath(bg,shape);
            }
            Label(g,row.Text,text,42,0,138,38,14);
            if (row.Name=="settings" && guard.Length!=0)
                Label(g,guard,hot?accent:subdued,104,0,127,38,11.5f,false,true);
            var icon = !row.Enabled || hot || quit ? text : row.Name=="open" ? accent : subdued;
            g.ScaleTransform(scale,scale);
            g.TranslateTransform(11,9);
            using (var pen = new Pen(icon,1.65f))
            {
                pen.StartCap = pen.EndCap = LineCap.Round;
                pen.LineJoin = LineJoin.Round;
                switch(row.Name)
                {
                    case "open":
                        using (var p=Rounded(2,3,16,14,3)) g.DrawPath(pen,p);
                        g.DrawLine(pen,2,7,18,7);
                        g.DrawLine(pen,7,7,7,17);
                        pen.Color = hot ? accent : C(0x8b95ae,0x9aa6c3);
                        pen.Width=1.4f;
                        g.DrawLines(pen,new[]{new Point(211,14),new Point(219,6),new Point(212,6)});
                        g.DrawLine(pen,219,6,219,13);
                        break;
                    case "login":
                    case "logout":
                        g.DrawLines(pen,new[]{new Point(10,2),new Point(17,2),new Point(17,18),new Point(10,18)});
                        g.DrawLine(pen,2,10,12,10);
                        g.DrawLines(pen,row.Name=="logout" ?
                            new[]{new Point(6,6),new Point(2,10),new Point(6,14)} :
                            new[]{new Point(8,6),new Point(12,10),new Point(8,14)});
                        break;
                    case "floating":
                        using (var capsule=Rounded(1,4,18,12,6)) g.DrawPath(pen,capsule);
                        g.DrawEllipse(pen,5,8,4,4);
                        g.DrawLine(pen,12,9,15,9); g.DrawLine(pen,12,12,14,12);
                        break;
                    case "settings":
                        g.DrawLine(pen,2,6,5,6); g.DrawLine(pen,10,6,18,6);
                        g.DrawEllipse(pen,5,3.5f,5,5);
                        g.DrawLine(pen,2,14,10,14); g.DrawLine(pen,15,14,18,14);
                        g.DrawEllipse(pen,10,11.5f,5,5);
                        break;
                    case "exit":
                        g.DrawArc(pen,2.5f,3,15,15,-48,276);
                        g.DrawLine(pen,10,1.5f,10,10);
                        break;
                }
            }
            g.Restore(saved);
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) { day.Dispose(); night.Dispose(); }
            base.Dispose(disposing);
        }
    }
}
