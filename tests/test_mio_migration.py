"""MIO v3 real published archive fixtures; no live host or network."""
import contextlib,copy,hashlib,io,json,os,runpy,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
H=runpy.run_path(str(ROOT/"skills/mio-skillforge-update/scripts/update.py"))
OLD=runpy.run_path(str(ROOT/"skills/mivuo-skillforge-update/scripts/update.py"))
RAW=(ROOT/"manifest-v3.json").read_bytes();MAN=json.loads(RAW)
class Source:
    revision="f"*40
    def read(self,path):return (ROOT/path).read_bytes()
class ThreeGeneration(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        self.temp=Path(td.name).resolve();self.root=self.temp/"skills";self.root.mkdir()
        self.observer=patch.dict(H["shutdown_invariant"].__globals__,{"process_observation":lambda:0})
        self.observer.start();self.addCleanup(self.observer.stop)
        self.b="dot-codex-repair";self.names=H["all_names"](self.b)
    def install(self,name):
        d=self.root/name;shutil.copytree(ROOT/"skills"/name,d)
        return H["scan_files"](d)
    def audit(self,safe=None):
        p=self.temp/"audit.json"
        if p.exists():p.unlink()
        H["write_host_audit"](self.root,p,[],[self.b] if safe is None else safe,[],True)
        return p
    def update(self,apply=True,sel=None,audit=None,closed=False,protected=()):
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            return H["run_updates"](self.root,Source(),apply,sel or [self.b],protected,audit,closed)
    def native(self):
        return {p.parent.name for p in self.root.glob("*/SKILL.md")}
    def backups(self):
        p=self.temp/"skillforge-backups"
        return sorted(q for q in p.iterdir() if q.is_dir()) if p.exists() else []
    def move_old_bridge(self,old,prev,before):
        a=MAN["aliases"][old]
        payload=OLD["alias_payload"](old,prev,a,before)
        self.assertTrue(payload)
        H["write_alias"](self.root/old,payload)
        self.assertEqual(H["scan_alias"](self.root/old),H["alias_expected"](payload))
    def test_actual_manifest_history(self):
        self.assertEqual(H["read_index"](Source()),MAN)
        self.assertEqual(len(MAN["skills"]),13);self.assertEqual(len(MAN["aliases"]),24)
        for b in H["OFFICIAL_LEGACY"]:
            for n in H["all_names"](b):
                r=MAN["skills"].get(n) or MAN["aliases"][n]
                fp=H["scan_files"](ROOT/"skills"/n)
                self.assertIn(fp,r["versions"].values())
        bad=copy.deepcopy(MAN);bad["aliases"][self.names[1]]["versions"]["2.0.1"]["SKILL.md"]["sha256"]="0"*64
        class Wrong(Source):
            def read(self,p):return json.dumps(bad).encode() if p=="manifest-v3.json" else super().read(p)
        with self.assertRaises(H["UpdateError"]):H["read_index"](Wrong())
    def test_read_only_and_no_install_missing(self):
        self.assertEqual(self.update(False),0);self.assertEqual(self.update(True),0);self.assertEqual(self.native(),set());self.assertEqual(self.backups(),[])
    def test_legacy_to_mio_and_inverse(self):
        old,prev,new=self.names;before=self.install(old)
        self.assertEqual(self.update(),1);self.assertEqual(self.native(),{old})
        self.assertEqual(self.update(True,[old,prev,new],self.audit(),True),0)
        self.assertEqual(self.native(),{new});self.assertEqual(len(self.backups()),1)
        self.assertEqual(H["scan_files"](self.backups()[0]/old),before)
        self.assertFalse((self.root/prev).exists())
        self.assertEqual(H["scan_files"](self.root/new),MAN["skills"][new]["versions"]["3.0.0"])
        backup=self.backups()[0]
        with self.assertRaises(H["UpdateError"]):H["rollback"](self.root,backup.name)
        H["rollback"](self.root,backup.name,self.audit(),True)
        self.assertEqual(self.native(),{old});self.assertEqual(H["scan_files"](self.root/old),before)
    def test_mivuo_to_mio_with_old_thin_bridge(self):
        old,prev,new=self.names;fp=self.install(prev);self.move_old_bridge(old,prev,fp)
        oldfp=H["scan_alias"](self.root/old)
        self.assertEqual(self.update(True,[prev],self.audit(),True),0)
        self.assertEqual(self.native(),{new})
        for n in (old,prev):
            expected=H["alias_expected"](H["_alias_payload"](n,new,MAN["aliases"][n],MAN["skills"][new]["versions"]["3.0.0"]))
            self.assertTrue(expected);self.assertEqual(H["scan_alias"](self.root/n),expected)
        backup=self.backups()[0]
        H["rollback"](self.root,backup.name,self.audit(),True)
        self.assertEqual(self.native(),{prev});self.assertEqual(H["scan_files"](self.root/prev),fp);self.assertEqual(H["scan_alias"](self.root/old),oldfp)
    def test_single_scope_and_missing_no_create(self):
        old,prev,new=self.names;self.install(prev)
        other="mivuo-dot-video";before=self.install(other)
        self.assertEqual(self.update(True,[self.b],self.audit(),True),0)
        self.assertEqual(H["scan_files"](self.root/other),before)
        self.assertEqual(self.native(),{new,other});self.assertFalse((self.root/old).exists())
    def test_custom_or_dual_never_move(self):
        old,prev,new=self.names;self.install(old);before=self.install(prev)
        self.assertEqual(self.update(True,[new],self.audit(),True),1);self.assertEqual(self.native(),{old,prev})
        shutil.rmtree(self.root/old)
        f=self.root/prev/"README.md";f.write_text("custom");self.assertEqual(self.update(True,[new],self.audit(),True),1);self.assertEqual(f.read_text(),"custom")
        self.assertEqual(self.backups(),[])
    def test_existing_disable_all_three_names(self):
        old,prev,new=self.names;self.install(prev)
        for n in self.names:
            config=self.temp/"config.toml";config.write_text(f'[[skills.config]]\npath="{self.root/n}/SKILL.md"\nenabled=false\n')
            a=self.audit();self.assertEqual(json.loads(a.read_text())["bindings"][self.b],"protected")
            self.assertEqual(self.update(True,[new],a,True),1);self.assertEqual(self.native(),{prev})
        self.assertEqual(self.backups(),[])
    def test_old_audit_not_accepted_and_active_writer(self):
        old,prev,new=self.names;self.install(prev);a=self.audit();raw=json.loads(a.read_text());raw["schema"]=1;a.write_text(json.dumps(raw))
        self.assertEqual(self.update(True,[new],a,True),1)
        with patch.dict(H["shutdown_invariant"].__globals__,{"process_observation":lambda:1}):
            self.assertEqual(self.update(True,[new],self.audit(),True),1)
        self.assertEqual(self.native(),{prev})
    def test_new_canonical_no_duplicate_when_current(self):
        old,prev,new=self.names;self.install(new);self.assertEqual(self.update(True,[old,prev,new]),0);self.assertEqual(self.native(),{new});self.assertEqual(self.backups(),[])
    def test_original_bridge_bytes_and_tamper(self):
        old,prev,new=self.names;fp=self.install(prev)
        exact=H["_alias_payload"](old,prev,MAN["aliases"][old],fp,historical=True)
        independent=OLD["alias_payload"](old,prev,MAN["aliases"][old],fp)
        self.assertEqual(exact,independent)
        H["write_alias"](self.root/old,exact)
        p=next((self.root/old/"scripts").iterdir());p.write_text("changed")
        self.assertEqual(self.update(True,[new],self.audit(),True),1);self.assertEqual(p.read_text(),"changed")
    def test_old_pending_blocks_and_lock_no_clear(self):
        old,prev,new=self.names;fp=self.install(prev)
        base=H["backup_base"](self.root)
        backup=base/("20270102T010101Z-"+prev+"-"+"a"*32);backup.mkdir()
        st={old:{"kind":"skill","files":None},prev:{"kind":"skill","files":fp}}
        record={"schema":2,"skills_dir":str(self.root),"name":prev,"legacy_name":old,"before":st,"after":st,"operation":"update","state":"prepared"}
        (backup/"record.json").write_text(json.dumps(record))
        self.assertEqual(self.update(True,[new],self.audit(),True),1);self.assertEqual(self.native(),{prev})
        self.assertEqual(json.loads((backup/"record.json").read_text()),record)
        record["state"]="committed";(backup/"record.json").write_text(json.dumps(record))
        (base/".update-lock").mkdir()
        self.assertEqual(self.update(True,[new],self.audit(),True),1);self.assertTrue((base/".update-lock").exists())
    def test_interrupted_guard_preserves_and_recover(self):
        old,prev,new=self.names;fp=self.install(prev)
        fn=H["exclusive_rename"]
        def fail(a,b):
            if b==self.root/new:raise OSError("synthetic")
            return fn(a,b)
        with patch.dict(H["transaction"].__globals__,{"exclusive_rename":fail}):
            self.assertEqual(self.update(True,[new],self.audit(),True),1)
        self.assertEqual(self.native(),{prev});self.assertEqual(H["scan_files"](self.root/prev),fp)
        self.assertEqual(json.loads((self.backups()[0]/"record.json").read_text())["state"],"restored")
    def test_window_change_after_first_move(self):
        old,prev,new=self.names;fp=self.install(prev)
        fn=H["exclusive_rename"];state={"open":False}
        def move(a,b):
            result=fn(a,b);state["open"]=True
            return result
        with patch.dict(H["transaction"].__globals__,{"exclusive_rename":move,"process_observation":lambda:int(state["open"])}):
            self.assertEqual(self.update(True,[new],self.audit(),True),1)
        self.assertEqual(self.native(),set())
        b=self.backups()[0];self.assertEqual(H["scan_files"](b/prev),fp)
        self.assertEqual(json.loads((b/"record.json").read_text())["state"],"prepared")
        H["recover"](self.root,b.name,self.audit(),True)
        self.assertEqual(self.native(),{prev});self.assertEqual(H["scan_files"](self.root/prev),fp)
    def test_all_canonical_unchanged_behavior_sources(self):
        for b in H["OFFICIAL_LEGACY"]:
            old,prev,new=H["all_names"](b)
            a=ROOT/"skills"/prev;c=ROOT/"skills"/new
            # Explicit brand paths only; original runtime API tokens and scripts
            # otherwise retain exact bytes. New updater intentionally rewritten.
            for f in a.rglob("*.py"):
                if b=="skillforge-update" and f.name=="update.py":continue
                expected=f.read_text().replace("mivuo-","mio-").replace("Mivuo","MIO").replace("米沃","MIO").replace("xiemin2161/SkillForge","xiemin2161/mio-skillforge")
                self.assertEqual(expected,(c/f.relative_to(a)).read_text(),str(f))

    def test_complete_v2_backup_preserved(self):
        old,prev,new=self.names;fp=self.install(prev)
        base=H["backup_base"](self.root)
        b=base/("20270102T010101Z-"+prev+"-"+"b"*32);b.mkdir()
        saved={old:{"kind":"skill","files":None},prev:{"kind":"skill","files":fp}}
        rec={"schema":2,"skills_dir":str(self.root),"name":prev,"legacy_name":old,"before":saved,"after":saved,"operation":"update","state":"committed"}
        (b/"record.json").write_text(json.dumps(rec));shutil.copytree(self.root/prev,b/prev)
        before=(b/"record.json").read_bytes()
        self.assertEqual(self.update(True,[new],self.audit(),True),0)
        self.assertEqual((b/"record.json").read_bytes(),before)
        self.assertEqual(H["scan_files"](b/prev),fp)
        self.assertEqual(self.native(),{new})
        with self.assertRaises(H["UpdateError"]):H["rollback"](self.root,b.name,self.audit(),True)
        self.assertEqual(self.native(),{new})
    def test_legacy_v1_known_same_name_backup(self):
        old,prev,new=self.names;fp=self.install(old)
        base=H["backup_base"](self.root);b=base/("20270102T010101Z-"+old+"-"+"b"*32);b.mkdir()
        shutil.copytree(self.root/old,b/"original")
        rec={"skills_dir":str(self.root),"name":old,"before":fp,"after":fp,"old_version":"1.0.0","new_version":"1.0.1"}
        (b/"record.json").write_text(json.dumps(rec));prior=(b/"record.json").read_bytes()
        self.assertEqual(self.update(True,[new],self.audit(),True),0)
        self.assertEqual((b/"record.json").read_bytes(),prior);self.assertEqual(H["scan_files"](b/"original"),fp)
        self.assertEqual(self.native(),{new})

    def test_v1_backup_unknown_incomplete_kept(self):
        old,prev,new=self.names;fp=self.install(prev)
        base=H["backup_base"](self.root);b=base/("20270102T010101Z-"+old+"-"+"c"*32);b.mkdir()
        original=ROOT/"skills"/old;prior=H["scan_files"](original);shutil.copytree(original,b/"original")
        other=copy.deepcopy(prior);other["README.md"]["sha256"]="1"*64
        record={"skills_dir":str(self.root),"name":old,"before":prior,"after":other,"old_version":"1.0.0","new_version":"1.0.1"}
        (b/"record.json").write_text(json.dumps(record))
        self.assertEqual(self.update(True,[new],self.audit(),True),1)
        self.assertEqual(self.native(),{prev});self.assertEqual(H["scan_files"](self.root/prev),fp)
    def test_triple_old_alias_and_mio_conflict_after_stage(self):
        old,prev,new=self.names;fp=self.install(prev)
        stage=H["stage_files"]
        def race(source,n,skill,folder):
            stage(source,n,skill,folder)
            shutil.copytree(ROOT/"skills"/old,self.root/old)
        with patch.dict(H["run_updates"].__globals__,{"stage_files":race}):
            self.assertEqual(self.update(True,[new],self.audit(),True),1)
        self.assertEqual(self.native(),{prev,old});self.assertEqual(H["scan_files"](self.root/prev),fp)
        self.assertFalse((self.root/new).exists())

    def future_source(self):
        old,prev,new=self.names
        data=copy.deepcopy(MAN)
        p=ROOT/"skills"/new/"SKILL.md"
        body=p.read_bytes().replace(b'3.0.0',b'3.0.1',1)
        rec=data["skills"][new];rec["version"]="3.0.1"
        files=copy.deepcopy(rec["versions"]["3.0.0"])
        files["SKILL.md"]["sha256"]=hashlib.sha256(body).hexdigest()
        rec["versions"]["3.0.1"]=files
        class Future(Source):
            def read(self,path):
                if path=="manifest-v3.json":return json.dumps(data).encode()
                if path==f"skills/{new}/SKILL.md":return body
                return super().read(path)
        return Future()
    def same_update(self,audit=None,apply=True):
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            return H["run_updates"](self.root,self.future_source(),apply,[self.b],(),audit,False)
    def test_same_name_no_audit_or_protected_or_unknown_no_write(self):
        old,prev,new=self.names;fp=self.install(new)
        self.assertEqual(self.same_update(),1);self.assertEqual(self.backups(),[])
        self.assertEqual(self.same_update(self.audit(safe=[])),1);self.assertEqual(self.backups(),[])
        for name in self.names:
            config=self.temp/"config.toml";config.write_text(f'[[skills.config]]\npath="{self.root/name}/SKILL.md"\nenabled=false\n')
            self.assertEqual(self.same_update(self.audit()),1)
            self.assertEqual(H["scan_files"](self.root/new),fp);self.assertEqual(self.backups(),[])
            config.unlink()
    def test_same_name_safe_update_rollback_without_process_gate(self):
        old,prev,new=self.names;fp=self.install(new)
        def fail_if_called():raise AssertionError("same-ID unexpectedly checked process closure")
        with patch.dict(H["shutdown_invariant"].__globals__,{"process_observation":fail_if_called}):
            self.assertEqual(self.same_update(self.audit()),0)
            first=self.backups()[0];after=H["scan_files"](self.root/new)
            self.assertNotEqual(fp,after);self.assertEqual(json.loads((first/"record.json").read_text())["schema"],6)
            with self.assertRaises(H["UpdateError"]):H["rollback"](self.root,first.name)
            config=self.temp/"AGENTS.md";config.write_text(new+"\n")
            with self.assertRaises(H["UpdateError"]):H["rollback"](self.root,first.name,self.audit())
            self.assertEqual(H["scan_files"](self.root/new),after)
            config.unlink()
            H["rollback"](self.root,first.name,self.audit())
            self.assertEqual(H["scan_files"](self.root/new),fp)
    def test_same_name_binding_changed_at_move_kept_exact_backup(self):
        old,prev,new=self.names;fp=self.install(new)
        fn=H["exclusive_rename"]
        def before_move(a,b):
            result=fn(a,b)
            if a==self.root/new:(self.temp/"AGENTS.md").write_text(new)
            return result
        with patch.dict(H["transaction"].__globals__,{"exclusive_rename":before_move}):
            self.assertEqual(self.same_update(self.audit()),1)
        backup=self.backups()[0]
        self.assertEqual(json.loads((backup/"record.json").read_text())["state"],"prepared")
        self.assertEqual(H["scan_files"](backup/new),fp);self.assertFalse((self.root/new).exists())
        with self.assertRaises(H["UpdateError"]):H["recover"](self.root,backup.name,self.audit())
        (self.temp/"AGENTS.md").unlink()
        H["recover"](self.root,backup.name,self.audit())
        self.assertEqual(H["scan_files"](self.root/new),fp)
    def test_unknown_sources_rejected_before_any_content_read(self):
        paths=[self.temp/"auth.json",self.temp/"arbitrary.md",self.temp/"plain.json",self.temp/"private"/"session.toml"]
        for x in paths:
            x.parent.mkdir(exist_ok=True);x.write_text("synthetic sensitive value")
        original=H["read_audit_file"]
        seen=[]
        def observing(p,*a,**k):
            seen.append(Path(p));return original(p,*a,**k)
        for x in paths:
            seen.clear()
            with patch.dict(H["make_host_audit"].__globals__,{"read_audit_file":observing}):
                with self.assertRaises(H["UpdateError"]):H["make_host_audit"](self.root,[x],[self.b],[],True)
            self.assertEqual(seen,[])
        a=self.audit();doc=json.loads(a.read_text());doc["binding_files"][str(paths[0])]="1"*64;a.write_text(json.dumps(doc))
        seen.clear()
        with patch.dict(H["validated_host_audit"].__globals__,{"read_audit_file":observing}):
            with self.assertRaises(H["UpdateError"]):H["validated_host_audit"](self.root,a)
        self.assertEqual(seen,[a])
    def test_minimal_private_summary_and_unknown_protected(self):
        old,prev,new=self.names;fp=self.install(new)
        s=self.temp/"skillforge-binding-summary.json"
        info=self.root.lstat()
        j={"schema":1,"host":"codex","root_identity":{"device":info.st_dev,"inode":info.st_ino},"bindings":{b:"safe" for b in H["OFFICIAL_BASES"]}}
        s.write_text(json.dumps(j));s.chmod(0o600)
        for result in ("unknown","protected"):
            j["bindings"][self.b]=result;s.write_text(json.dumps(j))
            a=self.audit();self.assertEqual(json.loads(a.read_text())["bindings"][self.b],result)
            self.assertEqual(self.same_update(a),1);self.assertEqual(H["scan_files"](self.root/new),fp)
        j["bindings"][self.b]="safe";s.write_text(json.dumps(j))
        a=self.audit();self.assertEqual(self.same_update(a),0)
        j["extra"]="forbidden";s.write_text(json.dumps(j))
        with self.assertRaises(H["UpdateError"]):self.audit()
    def test_summary_link_permissions_and_identity_denied_before_read(self):
        p=self.temp/"skillforge-binding-summary.json";target=self.temp/"synthetic-secret.json"
        target.write_text("synthetic")
        p.symlink_to(target)
        with self.assertRaises(H["UpdateError"]):self.audit()
        p.unlink();p.write_text("synthetic");p.chmod(0o644)
        with self.assertRaises(H["UpdateError"]):self.audit()
        p.chmod(0o600);p.write_text(json.dumps({"schema":1,"host":"codex","root_identity":{"device":0,"inode":0},"bindings":{}}))
        with self.assertRaises(H["UpdateError"]):self.audit()
