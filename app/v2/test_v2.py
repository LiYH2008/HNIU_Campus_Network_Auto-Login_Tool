"""无网络、无真实登录、无真实注册表写入的回归检查。"""
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from controller import Controller
import network
import portal
from profiles import Profiles
from smoke import FakeNetwork


class Checks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.store = Profiles(self.folder)
        self.draft = dict(user="2026001", password="local-only-example!", provider="中国联通",
                          remember=True, auto=True)
        self.store.success(self.draft)
        self.store.prefs["interval"] = 1
        self.jobs, self.log = [], []
        self.time = 100
        self.io = FakeNetwork()
        self.c = Controller(self.store,lambda k,v:self.log.append((k,v)),io=self.io,
                           launch=lambda work, done:self.jobs.append((work,done)),clock=lambda:self.time)
        self.c.next_signature = self.c.next_ext = self.c.next_sample = 1e6
        self.c.next_check = 1e6

    def finish(self,index=0,result=None,error=None):
        work, done = self.jobs.pop(index)
        if result is None and error is None:
            result=work()
        done(result,error)
        self.c.tick()

    def online(self):
        self.io.online=True
        self.c.probe()
        self.finish()
        self.assertEqual(self.c.state,"online")
        self.jobs.clear()
        self.c.testing_link=False
        self.c.sampling=False
        self.c.next_sample=self.c.next_ext=1e6

    def test_startup_waits_and_skips_online(self):
        self.io.online=True
        self.c.action("ready")
        self.time+=1
        self.c.tick()
        self.assertEqual(len(self.jobs),1)
        self.finish()
        self.assertIsNone(self.c.job)
        self.assertEqual(self.c.state,"online")

    def test_autologin_then_rejection_pauses_retries(self):
        self.c.action("ready")
        self.finish()
        self.assertEqual(self.c.job,"login")
        self.finish(error=portal.Rejected())
        self.time+=70
        self.c.tick()
        self.finish()
        self.assertEqual(self.c.paused,"rejected")
        self.assertIsNone(self.c.job)

    def test_late_check_cannot_override_success(self):
        self.c.action("ready")
        late=self.io.probe()
        self.c.login(self.draft)
        self.finish(1)
        self.finish(1)
        self.finish(0,late)
        self.assertEqual(self.c.state,"online")

    def test_double_click_login_one_submission(self):
        self.c.login(self.draft)
        self.finish()
        self.c.login(self.draft)
        self.c.probe("guard")
        self.assertEqual(len(self.jobs),1)
        self.finish()
        self.assertTrue(self.io.online)

    def test_manual_logout_wins_over_inflight_guard(self):
        self.online()
        self.c.probe("guard")
        self.c.logout()
        self.finish(1)
        self.finish(0)
        self.assertEqual((self.c.paused,self.c.state,self.c.job),("logout","offline",None))
        self.time+=121
        self.c.tick()
        self.finish()
        self.assertFalse(self.io.online)
        self.assertIsNone(self.c.job)

    def test_timeout_invalidates_late_login_and_probes(self):
        self.c.login(self.draft)
        self.finish()
        cancel=self.c.cancel
        self.time+=16
        self.c.tick()
        self.assertTrue(cancel.is_set())
        self.assertEqual(self.c.job,"probe")
        self.finish(0,dict(result=1))
        self.assertNotEqual(self.c.state,"online")
        self.finish()
        self.assertEqual(self.c.state,"offline")
        self.assertEqual(self.c.paused,"timeout")

    def test_guard_does_not_submit_on_network_errors(self):
        for reason in ["startup","guard"]:
            self.c.probe(reason)
            self.finish(error=TimeoutError())
            self.assertEqual((self.c.state,self.c.job),("unknown",None))
            self.assertFalse(self.jobs)

    def fail_reconnect(self):
        self.assertEqual(self.c.job,"probe")
        self.finish()
        self.assertEqual(self.c.job,"login")
        self.finish(error=ConnectionError())
        self.assertEqual(self.c.job,"probe")
        self.finish()
        self.assertFalse(self.jobs)

    def test_backoff_ladder_and_limit(self):
        for minutes in (1,5,10):
            self.store.prefs["interval"]=minutes
            self.c.reset_retry()
            self.c.visibility(False)
            self.c.probe("guard")
            for delay in (5,10,20,40,80,minutes*60,minutes*60):
                self.fail_reconnect()
                wait=min(delay,minutes*60)
                self.assertEqual(self.c.remaining(),wait)
                self.time+=wait-1
                self.c.tick()
                self.assertFalse(self.jobs)
                self.assertEqual(self.log[-1][1]["retry"],1)
                self.time+=1
                self.c.tick()
                self.assertEqual(len(self.jobs),1)
            self.finish()
            self.finish()
            self.assertEqual(self.c.failures,0)
            self.io.online=False
            self.c.confirm_after=0

    def test_manual_login_interrupts_backoff(self):
        self.c.probe("guard")
        self.fail_reconnect()
        self.c.login(self.draft)
        self.assertEqual(self.c.remaining(),0)
        self.finish()
        self.finish()
        self.assertTrue(self.io.online)
        self.assertEqual(self.c.failures,0)
        self.assertEqual(self.c.next_guard,self.time+60)

    def test_timeout_checks_server_before_retry(self):
        self.c.probe("guard")
        self.finish()
        self.time+=16
        self.c.tick()
        self.assertEqual(self.c.probe_reason,"recover")
        self.finish(0,dict(result=1))
        self.finish()
        self.assertEqual(self.c.remaining(),5)
        self.time+=5
        self.c.tick()
        self.io.online=True
        self.finish()
        self.assertEqual(self.c.state,"online")
        self.assertEqual(self.c.failures,0)
        self.assertIsNone(self.c.job)

    def test_no_credentials_when_gateway_unreachable(self):
        self.c.probe("guard")
        self.fail_reconnect()
        self.time+=5
        self.c.tick()
        self.finish(error=TimeoutError())
        self.assertEqual(self.c.remaining(),10)
        self.assertFalse(self.jobs)
        self.c.signature=()
        self.c.inspect_link()
        self.finish()
        self.assertEqual(self.c.failures,0)
        self.assertEqual(self.c.probe_reason,"network")

    def test_rejected_retry_cancels_plan(self):
        self.c.probe("guard")
        self.fail_reconnect()
        self.time+=5
        self.c.tick()
        self.finish()
        self.finish(error=portal.Rejected())
        self.assertEqual(self.c.paused,"rejected")
        self.assertEqual(self.c.failures,0)
        self.assertEqual(self.c.remaining(),0)

    def test_disable_guard_during_backoff(self):
        self.c.probe("guard")
        self.fail_reconnect()
        self.c.action("save",dict(self.store.prefs,interval=0,boot=False,
                                  active=self.store.active,remember=True))
        self.time+=6
        self.c.tick()
        self.assertFalse(self.jobs)
        self.assertEqual(self.c.remaining(),0)

    def test_guard_works_while_hidden_after_diagnostics(self):
        self.online()
        self.c.probe("diagnose")
        self.finish()
        self.finish()
        self.c.visibility(False)
        self.io.online=False
        self.time+=61
        self.c.tick()
        self.assertEqual(len(self.jobs),1)
        self.finish()
        self.assertEqual(self.c.job,"login")
        self.finish()
        self.assertTrue(self.io.online)
        self.assertEqual(self.jobs,[])

    def test_meter_keeps_sampling_when_hidden_and_stops_on_close(self):
        self.online()
        self.c.page="settings"
        self.c.meter(True)
        self.c.visibility(False)
        self.assertTrue(self.c.eco)
        self.c.tick()
        self.finish()
        self.time+=1
        self.c.tick()
        self.finish()
        self.assertEqual(self.log[-1],("samples",[[0,100,200]]))
        self.c.meter(False)
        self.time+=2
        self.c.tick()
        self.assertFalse(self.jobs)
        self.assertFalse(self.c.history)

    def test_meter_legacy_defaults_and_persistence(self):
        legacy=self.store.prefs.copy()
        for key in ("floating","transparency","ball_position"):
            legacy.pop(key)
        self.store.commit(self.store.accounts,self.store.active,legacy)
        store=Profiles(self.folder)
        self.assertTrue(store.prefs["floating"])
        self.assertEqual(store.credential()["password"],self.draft["password"])
        store.settings(dict(store.prefs,active=store.active,remember=True,boot=False,
                            floating=False,transparency=45))
        store.commit(store.accounts,store.active,dict(store.prefs,ball_position=[-720,80]))
        updated=Profiles(self.folder)
        self.assertEqual(updated.prefs["ball_position"],[-720,80])
        self.assertFalse(updated.prefs["floating"])
        self.assertEqual(updated.prefs["transparency"],45)

    def test_meter_settings_preserve_retry_timer(self):
        self.c.probe("guard")
        self.fail_reconnect()
        self.c.action("save",dict(self.store.prefs,active=self.store.active,remember=True,
                                 boot=False,transparency=55))
        self.assertEqual(self.c.remaining(),5)
        self.assertEqual(self.store.prefs["transparency"],55)

    def test_details_update_overview_and_clear_old_samples(self):
        self.online()
        self.io.online=False
        self.c.history=[(99,50,40)]
        self.c.action("page","detail")
        self.finish()
        self.assertEqual(self.c.state,"offline")
        self.assertFalse(self.c.history)
        self.assertEqual(self.c.session,{})

    def test_switch_network_cancels_old_task(self):
        self.c.signature=(("192.0.2.9","old"),)
        self.c.login(self.draft)
        self.finish()
        token=self.c.cancel
        self.c.inspect_link()
        self.finish(1)
        self.assertTrue(token.is_set())
        self.finish(0,dict(result=1))
        self.assertEqual(self.c.state,"checking")

    def test_failed_password_does_not_replace_saved_one(self):
        self.c.login(dict(self.draft,password="wrong"))
        self.finish()
        self.finish(error=portal.Rejected())
        self.c.action("theme","dark")
        self.assertEqual(self.store.credential()["password"],self.draft["password"])
        self.assertNotIn("local-only-example",json.dumps(self.log))

    def test_two_encrypted_accounts_and_remove(self):
        first=self.store.active
        self.store.success(dict(self.draft,user="2026002"))
        loaded=Profiles(self.folder)
        self.assertEqual(len(loaded.accounts),2)
        self.assertNotIn(b"local-only-example",loaded.path.read_bytes())
        self.assertNotIn("password",json.dumps(loaded.public()))
        data=dict(loaded.prefs,boot=False,active=first,remember=True,scale="1.5")
        loaded.settings(data)
        self.assertEqual(loaded.credential()["user"],"2026001")
        loaded.remove(first)
        self.assertEqual(len(Profiles(self.folder).accounts),1)
        self.assertFalse(loaded.active)
        self.assertFalse(loaded.prefs["auto"])

    def test_v1_import_and_suffix(self):
        self.store.import_v1(dict(account="120045@unicom",suffix="@unicom", password="test",
                                  guard_minutes=5,remember=True,auto=True,dark_mode=True))
        self.assertEqual(self.store.credential()["user"],"120045")
        self.assertEqual(self.store.prefs["theme"],"dark")
        self.assertEqual(self.store.prefs["interval"],5)

    def test_failed_disk_write_rolls_back_boot(self):
        self.store.testing=False
        before=self.store.path.read_bytes()
        with patch("profiles.startup_command",return_value="old"),patch("profiles.set_startup_command") as setter, \
             patch("profiles.os.replace",side_effect=PermissionError()):
            with self.assertRaises(PermissionError):
                self.store.commit([], "", self.store.prefs, True)
            self.assertEqual(setter.call_args.args,("old",))
        self.assertEqual(before,self.store.path.read_bytes())

    def test_absent_numbers_not_reported_as_zero(self):
        for data in [{},{"oltime":"?","ispid":None,"fee":"bad","actdf":"-1"}]:
            s=network.session(data)
            self.assertIsNone(s["rx"])
            self.assertIsNone(s["balance"])
            self.assertIsNone(s["duration"])
        self.assertEqual(network.session({"actuf":"0"})["rx"],0)

    def test_restore_server_session_after_restart(self):
        self.io.online=True
        self.c.action("ready")
        data=self.io.probe()
        data["response"].update(actt="12531",oltime=864060,actdf=69064,actuf=1024605,
                                act6df=11,act6uf=77)
        self.finish(result=data)
        s=self.c.session
        self.assertEqual((s["duration"],s["rx"],s["tx"]),(12531,1024605,69064))
        self.assertEqual((s["rx6"],s["tx6"]),(77,11))
        self.assertIsNotNone(s["stamp"])
        self.assertIsNone(network.session({})["stamp"])
        self.assertIsNone(network.session({"oltime":864060})["duration"])
        self.assertEqual(network.session({"actt":0})["duration"],0)

    def test_card_download_and_upload(self):
        from types import SimpleNamespace
        with patch("network.psutil.net_io_counters",return_value={"nic":SimpleNamespace(bytes_recv=753,bytes_sent=21)}):
            self.assertEqual(network.counters({"name":"nic"}),(753,21))

    def test_no_submission_after_cancel(self):
        cancel=threading.Event()
        cancel.set()
        dr=portal.DrCOM([("192.0.2.4","020000000042")],cancelled=cancel)
        with patch.object(dr,"_probe_wlan_ac_ip",return_value="test"),patch("portal._jsonp") as send:
            with self.assertRaises(RuntimeError):
                dr.login("demo","test")
            send.assert_not_called()

    def test_original_login_modes_and_logout_fallbacks(self):
        dr=portal.DrCOM([("192.0.2.4","020000000042")])
        with patch.object(dr,"_probe_wlan_ac_ip",return_value="test"):
            for mode in [0,1,9]:
                with patch("portal._jsonp",side_effect=[{"data":{"login_method":mode}},{"result":1}]) as send:
                    dr.login("demo@unicom","test")
                    base,path,args,timeout,ip=send.call_args.args
                    self.assertEqual(path,"/login")
                    self.assertEqual(args["user_account" if mode else "DDDDD"],"demo@unicom")
                    self.assertEqual(args["user_password" if mode else "upass"],"test")
                    self.assertEqual(ip,"192.0.2.4")
                    self.assertEqual(base,dr.PORTAL_API if mode else "http://10.253.0.1/drcom")
            with patch("portal._jsonp",side_effect=[{"result":0},{"result":0},{"result":1}]) as send:
                dr.logout("demo")
                self.assertEqual([c.args[1] for c in send.call_args_list],["/mac/unbind","/logout","/drcom/logout"])


if __name__=="__main__":
    unittest.main()
