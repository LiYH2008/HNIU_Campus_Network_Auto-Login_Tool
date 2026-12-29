"""Windows 托盘菜单原生渲染测试。窗口透明，不操作用户的实际托盘。"""
import ctypes
from pathlib import Path
import unittest

ctypes.windll.ole32.CoInitializeEx(None, 2)
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
import clr

ROOT = Path(__file__).resolve().parent
for reference in ("System.Drawing", "System.Windows.Forms", str(ROOT / "lib/Hniu.Tray.dll")):
    clr.AddReference(reference)
from System import Single, Array, Object
from System.Drawing import Bitmap, Point, Rectangle, Size, Graphics, Color
from System.Drawing.Imaging import ImageFormat
from System.Reflection import BindingFlags
from System.Windows.Forms import Application, Keys
from Hniu import TrayMenu, FloatingBall


def make_menu():
    menu = TrayMenu(str(ROOT / "icons"))
    for key, label in (("open","打开客户端"),("login","登录默认账号"),("logout","注销下线"),
                       ("settings","设置"),("floating","关闭悬浮球"),("exit","退出客户端")):
        if key == "exit":
            menu.AddDivider()
        menu.AddAction(key,label)
    return menu


def invoke(menu, method, arg):
    flags = BindingFlags.NonPublic | BindingFlags.Instance
    return menu.GetType().GetMethod(method,flags).Invoke(menu,Array[Object]([arg]))


def render(menu, factor, dark):
    menu.SetTheme("dark" if dark else "light")
    menu.UpdateStatus("warn" if dark else "ok", "网关无响应" if dark else "已认证 · 中国联通",
                      "重连已暂停" if dark else "重连间隔 5 分钟")
    menu.Items[2].Enabled=dark
    menu.Items[3].Enabled=not dark
    invoke(menu, "Measure", Single(factor))
    menu.Items[4 if dark else 1].Select()
    bitmap = Bitmap(menu.Width,menu.Height)
    menu.DrawToBitmap(bitmap,Rectangle(0,0,bitmap.Width,bitmap.Height))
    return bitmap


class TrayTests(unittest.TestCase):
    def setUp(self):
        self.menu=make_menu()
        self.addCleanup(self.menu.Dispose)

    def test_dpi_and_themes(self):
        menu=self.menu
        for factor in (1,1.25,1.5,2):
            backgrounds=[]
            for dark in (False,True):
                image=render(menu,factor,dark)
                try:
                    backgrounds.append(image.GetPixel(12,5).ToArgb())
                    bottom=0
                    for entry in menu.Items:
                        self.assertGreaterEqual(entry.Bounds.Top,bottom)
                        self.assertTrue(menu.ClientRectangle.Contains(entry.Bounds))
                        bottom=entry.Bounds.Bottom
                    self.assertGreaterEqual(menu.Items[1].Bounds.Top,84*factor)
                    self.assertGreaterEqual(menu.Height-bottom,7*factor)
                    self.assertFalse(menu.Items[0].CanSelect)
                finally:
                    image.Dispose()
            self.assertNotEqual(*backgrounds)

    def test_screen_edges(self):
        for rect in (Rectangle(0,0,1366,728), Rectangle(-1920,40,1920,1040),Rectangle(2560,-900,1440,860)):
            for x in (rect.Left-40,rect.Right+40,rect.Left+300):
                for y in (rect.Top-40,rect.Bottom+40,rect.Top+350):
                    size=Size(520,598)
                    pos=TrayMenu.Placement(rect,Point(x,y),size,12)
                    self.assertTrue(rect.Contains(Rectangle(pos,size)))

    def test_meter_rate_and_transparency(self):
        ball=FloatingBall()
        self.addCleanup(ball.Dispose)
        ball.SetReading("ok","已连接",2097152.0,512.0)
        self.assertEqual(ball.Download,"2.00 MB/s")
        self.assertEqual(ball.Upload,"512 B/s")
        self.assertEqual(ball.Rate(-1.0),"—")
        self.assertEqual(ball.Rate(0.0),"0 B/s")
        ball.SetTransparency(200)
        self.assertEqual(ball.Transparency,80)
        for factor in (1,1.25,1.5,2):
            shot=ball.Snapshot(Single(factor))
            self.assertEqual(shot.GetPixel(0,0).A,0)
            self.assertEqual(shot.GetPixel(shot.Width//2,shot.Height//2).A,255)
            shot.Dispose()

    def test_meter_light_and_dark_keep_data_and_opacity(self):
        ball=FloatingBall()
        self.addCleanup(ball.Dispose)
        ball.SetTransparency(37)
        for kind,caption in (("ok","已连接"),("idle","未登录"),("busy","检测中"),("warn","外网异常")):
            ball.SetReading(kind,caption,2097152.0,512.0)
            for dark in (False,True,False):
                ball.SetDark(dark)
                shot=ball.Snapshot(Single(2))
                try:
                    self.assertEqual(shot.GetPixel(230,66).GetBrightness()<0.5,dark)
                    self.assertEqual(shot.GetPixel(0,0).A,0)
                    self.assertEqual(ball.Transparency,37)
                    self.assertEqual(ball.Status,caption)
                    self.assertEqual(ball.Download,"2.00 MB/s")
                    self.assertEqual(ball.Upload,"512 B/s")
                finally:
                    shot.Dispose()

    def test_explicit_palette_is_independent_of_desktop(self):
        self.assertTrue(TrayMenu.ResolveDark("dark"))
        self.assertFalse(TrayMenu.ResolveDark("light"))
        self.assertIsInstance(TrayMenu.ResolveDark("system"),bool)

    def test_meter_mouse_and_shared_menu(self):
        ball=FloatingBall()
        self.addCleanup(ball.Dispose)
        ball.ContextMenuStrip=self.menu
        self.menu.Opacity=0
        ball.SetTransparency(80)
        ball.Place(300,250,True)
        events=[]
        ball.OpenHome+=lambda s,e:events.append("home")
        ball.PositionSaved+=lambda s,e:events.append("move")
        ball.Show()
        Application.DoEvents()
        handle=ctypes.c_void_p(ball.Handle.ToInt64())
        def mouse(msg,button,x=50,y=40):
            ctypes.windll.user32.SendMessageW(handle,msg,button,(y<<16)+x)
        mouse(0x201,1)
        mouse(0x202,0)
        self.assertEqual(events,["home"])
        start=ball.Location
        mouse(0x201,1)
        mouse(0x200,1,80,60)
        mouse(0x202,0)
        self.assertNotEqual(start,ball.Location)
        self.assertEqual(events,["home","move"])
        mouse(0x204,2)
        mouse(0x205,0)
        Application.DoEvents()
        self.assertTrue(self.menu.Visible)
        self.assertEqual(self.menu.Items[5].Name,"floating")
        self.menu.Close()
        ball.Hide()

    def test_click_and_escape_dismiss(self):
        menu=self.menu
        menu.Opacity=0
        hits=[]
        menu.Items[4].Click += lambda sender,e:hits.append(sender.Name)
        menu.Show(Point(100,100))
        Application.DoEvents()
        self.assertTrue(menu.Visible)
        item=menu.Items[4]
        handle=ctypes.c_void_p(menu.Handle.ToInt64())
        coords=((item.Bounds.Y+item.Height//2)<<16)+item.Bounds.X+20
        for msg,button in ((0x200,0),(0x201,1),(0x202,0)):
            ctypes.windll.user32.SendMessageW(handle,msg,button,coords)
        self.assertEqual(hits,["settings"])
        self.assertFalse(menu.Visible)
        menu.Show(Point(100,100))
        self.assertTrue(invoke(menu,"ProcessDialogKey",Keys.Escape))
        self.assertFalse(menu.Visible)


if __name__=="__main__":
    Application.EnableVisualStyles()
    unittest.main()
