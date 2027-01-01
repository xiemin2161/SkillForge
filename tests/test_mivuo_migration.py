import contextlib, copy, hashlib, io, json, os, pathlib, runpy, shutil, subprocess,sys,tempfile,unittest
from unittest.mock import patch
from urllib.error import HTTPError

ROOT=pathlib.Path(__file__).resolve().parents[1]
H=runpy.run_path(str(ROOT/'skills/mivuo-skillforge-update/scripts/update.py'))
NAMES=sorted(H['OFFICIAL_LEGACY'])
INDEX=json.loads((ROOT/'manifest-v2.json').read_text())
OLD_INDEX=json.loads((ROOT/'tools/legacy-manifest-v1.json').read_text())
BRIDGE_INDEX=json.loads((ROOT/'manifest.json').read_text())
def fp(p):return H['scan_files'](p)
def hash_files(raw):
    return {p:{'sha256':hashlib.sha256(v).hexdigest(),'executable':False} for p,v in raw.items()}


class Fixture:
    revision='a'*40
    def __init__(self,version='2.0.0',old_version='1.0.0'):
        self.old={};self.payload={};self.v2={'schema':2,'project_version':'1.0.0','skills':{},'aliases':{}}
        for old in NAMES:
            name='mivuo-'+old
            data={'SKILL.md':f'---\nname: {name}\ndescription: test\nmetadata:\n  version: "{version}"\n---\n'.encode(),'README.md':b'new doc','scripts/verify.py':b'import sys;print("new",sys.argv[1:])\n'}
            hist={'SKILL.md':f'---\nname: {old}\ndescription: test\nmetadata:\n  version: "{old_version}"\n---\n'.encode(),'README.md':b'old doc','scripts/verify.py':b'print("old")\n'}
            self.old[old]=hist
            self.v2['skills'][name]={'version':version,'versions':{version:hash_files(data)},'legacy':[]}
            self.v2['aliases'][old]={'name':name,'versions':{old_version:hash_files(hist)},'legacy':[]}
            for r,b in data.items():self.payload[f'skills/{name}/{r}']=b
    def read(self,path):
        if path=='manifest-v2.json':return json.dumps(self.v2).encode()
        return self.payload[path]
    @staticmethod
    def files(path,data):
        path.mkdir()
        for rel,raw in data.items():
            f=path/rel;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(raw)
    def install_old(self,root,name):
        self.files(root/name,self.old[name])
        return root/name
    def install_new(self,root,name):
        data={k.split('/',2)[2]:v for k,v in self.payload.items() if k.startswith('skills/'+name+'/')}
        self.files(root/name,data);return root/name


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.temp=pathlib.Path(tmp.name).resolve();self.root=self.temp/'skills';self.root.mkdir();self.fx=Fixture()
        # Real user/host processes are never inspected in tests; fixture
        # explicitly supplies a synthetic observed closed process table.
        observer=patch.dict(H['shutdown_invariant'].__globals__,{"process_observation":lambda:0})
        observer.start();self.addCleanup(observer.stop)
    def audit(self,root=None,safe=None,protected=(),evidence=(),complete=True):
        actual=root or self.root
        safes=list(safe if safe is not None else set(NAMES)-set(protected));p=actual.parent/'audit.json'
        if p.exists():p.unlink()
        H['write_host_audit'](actual,p,list(evidence),safes,list(protected),complete)
        return p
    def update(self,selected=(),apply=True,protected=(),source=None,root=None,audit='fixture',closed=True):
        out=io.StringIO();actual=root or self.root
        with contextlib.redirect_stdout(out),contextlib.redirect_stderr(out):
            host_audit=self.audit(actual,protected=protected) if audit=="fixture" else audit
            rc=H['run_updates'](actual,source or self.fx,apply,selected,protected,host_audit,closed)
        return rc,out.getvalue()
    def backup(self,root=None):
        base=(root or self.root).parent/'skillforge-backups'
        return [p for p in base.iterdir() if p.is_dir()]
    def test_canonical_real_history_and_bridge_only(self):
        self.assertEqual(len(INDEX['skills']),12)
        self.assertEqual(set(INDEX['skills']),{'mivuo-'+x for x in NAMES})
        self.assertEqual(set(BRIDGE_INDEX['skills']),set(NAMES))
        for name in NAMES:
            if name!='skillforge-update':self.assertEqual(BRIDGE_INDEX['skills'][name],OLD_INDEX['skills'][name]);self.assertEqual(fp(ROOT/'skills'/name),OLD_INDEX['skills'][name]['versions'][OLD_INDEX['skills'][name]['version']])
            rec=OLD_INDEX['skills'][name];alias=INDEX['aliases'][name]
            self.assertEqual(alias['name'],'mivuo-'+name)
            self.assertEqual(alias['legacy'],rec['legacy'])
            for version,files in rec['versions'].items(): self.assertEqual(alias['versions'][version],files)
        self.assertEqual(fp(ROOT/'skills/skillforge-update'),BRIDGE_INDEX['skills']['skillforge-update']['versions']['1.1.0'])
        self.assertEqual((ROOT/'skills/skillforge-update/scripts/update.py').read_bytes(),(ROOT/'skills/mivuo-skillforge-update/scripts/update.py').read_bytes())

    def test_full_migration_no_duplicate_and_new_installs_not_created(self):
        for old in NAMES[:4]:self.fx.install_old(self.root,old)
        before={x:fp(self.root/x) for x in NAMES[:4]}
        rc,report=self.update(apply=False);self.assertEqual(rc,0);self.assertIn('可迁移',report);self.assertFalse((self.temp/'skillforge-backups').exists())
        self.assertEqual(self.update()[0],0)
        self.assertEqual({p.parent.name for p in self.root.glob('*/SKILL.md')},{'mivuo-'+n for n in NAMES[:4]})
        self.assertEqual(len(self.backup()),4)
        for n in NAMES[:4]:
            self.assertTrue((self.root/n/'scripts/verify.py').is_file())
            b=next(x for x in self.backup() if f'-mivuo-{n}-' in x.name)
            self.assertEqual(fp(b/n),before[n])
        self.assertEqual(self.update()[0],0);self.assertEqual(len(self.backup()),4)

    def test_single_alias_dedup_and_old_route_preservation(self):
        old=NAMES[0];self.fx.install_old(self.root,old);self.fx.install_old(self.root,NAMES[1])
        fake_config=self.temp/'AGENTS.md';fake_config.write_text('python oldpath script\n快捷口令、禁用状态与用户设置')
        tool_binding=self.temp/'toolbox.json';tool_binding.write_text('{"shortcut":"更新技能","source":"old"}')
        cb=fake_config.read_bytes();tb=tool_binding.read_bytes()
        self.assertEqual(self.update([old,'mivuo-'+old])[0],0)
        self.assertTrue((self.root/NAMES[1]/'SKILL.md').is_file())
        self.assertFalse((self.root/old/'SKILL.md').exists())
        out=subprocess.check_output([sys.executable,'-B',str(self.root/old/'scripts/verify.py'),'hello'],text=True)
        self.assertIn("new ['hello']",out)
        self.assertEqual(fake_config.read_bytes(),cb);self.assertEqual(tool_binding.read_bytes(),tb)
        self.assertEqual(len(self.backup()),1)
        bad=self.root/('mivuo-'+old)/'scripts/verify.py';bad.write_text('raise RuntimeError("not approved")')
        r=subprocess.run([sys.executable,'-B',str(self.root/old/'scripts/verify.py')],text=True,capture_output=True)
        self.assertNotEqual(r.returncode,0);self.assertIn('未经核实',r.stderr);self.assertNotIn('not approved',r.stderr)
        self.assertEqual(self.update([old])[0],1)

    def test_new_install_does_not_make_old_alias(self):
        old=NAMES[0];new='mivuo-'+old;self.fx.install_new(self.root,new)
        self.assertEqual(self.update([old])[0],0);self.assertFalse((self.root/old).exists())
        self.assertFalse((self.temp/'skillforge-backups').exists())

    def test_unknown_custom_hardlink_symlink_and_dual_preserved(self):
        old=NAMES[0];p=self.fx.install_old(self.root,old);(p/'README.md').write_text('private local notes')
        custom=fp(p)
        self.assertEqual(self.update([old])[0],1);self.assertEqual(fp(p),custom)
        self.assertFalse((self.root/('mivuo-'+old)).exists())
        self.assertFalse((self.temp/'skillforge-backups').exists())
        old=NAMES[1];p=self.fx.install_old(self.root,old);d=self.fx.install_new(self.root,'mivuo-'+old)
        self.assertEqual(self.update([old])[0],1);self.assertTrue(p.is_dir());self.assertTrue(d.is_dir())
        old=NAMES[2];p=self.fx.install_old(self.root,old);outside=self.temp/'private';outside.write_bytes((p/'README.md').read_bytes())
        (p/'README.md').unlink();os.link(outside,p/'README.md')
        self.assertEqual(self.update([old])[0],1);self.assertEqual(outside.read_bytes(),b'old doc')
        old=NAMES[3];p=self.fx.install_old(self.root,old);(p/'local-link').symlink_to(outside)
        self.assertEqual(self.update([old])[0],1);self.assertTrue((p/'local-link').is_symlink())

    def test_protected_old_disabled_and_toolbox_paths_not_moved(self):
        old=NAMES[0];other=NAMES[1]
        p=self.fx.install_old(self.root,old);self.fx.install_old(self.root,other)
        guard=self.temp/'config.toml';guard.write_text(f'[[skills.config]]\npath="{p}/SKILL.md"\nenabled=false\n')
        identity=guard.read_bytes();before=fp(p)
        self.assertEqual(self.update(protected=[old])[0],1)
        self.assertEqual(fp(p),before);self.assertFalse((self.root/('mivuo-'+old)).exists())
        self.assertTrue((self.root/('mivuo-'+other)/'SKILL.md').is_file())
        self.assertEqual(guard.read_bytes(),identity)

    def test_rollback_preserves_both_and_no_unknown_changes(self):
        old=NAMES[0];new='mivuo-'+old;p=self.fx.install_old(self.root,old);before=fp(p)
        self.assertEqual(self.update([old])[0],0)
        b=self.backup()[0];H['rollback'](self.root,b.name,self.audit(),True)
        self.assertEqual(fp(p),before);self.assertFalse((self.root/new).exists())
        self.assertEqual(len(self.backup()),2)
        self.assertEqual(self.update([old])[0],0)
        b=next(i for i in self.backup() if json.loads((i/'record.json').read_text())['operation']=='migration' and (i/old).exists() and fp(i/old)==before)
        (self.root/new/'custom').write_text('mine')
        with self.assertRaises(H['UpdateError']):H['rollback'](self.root,b.name,self.audit(),True)
        self.assertTrue((self.root/new/'custom').exists())

    def test_new_version_updates_old_thin_alias_on_each_verified_upgrade(self):
        old=NAMES[0];new='mivuo-'+old;self.fx.install_old(self.root,old)
        self.assertEqual(self.update([old])[0],0);prior=(self.root/old/'scripts/verify.py').read_bytes()
        fx=Fixture('2.0.1')
        fx.v2['skills'][new]['versions']['2.0.0']=self.fx.v2['skills'][new]['versions']['2.0.0']
        # Same script bytes at 2.0.1 except actual changed helper payload:
        raw=b'print("new verified version 2.0.1")\n'
        fx.payload[f'skills/{new}/scripts/verify.py']=raw
        fx.v2['skills'][new]['versions']['2.0.1']['scripts/verify.py']=hash_files({'scripts/verify.py':raw})['scripts/verify.py']
        self.assertEqual(self.update([old],source=fx)[0],0)
        self.assertNotEqual((self.root/old/'scripts/verify.py').read_bytes(),prior)
        self.assertEqual(subprocess.check_output([sys.executable,'-B',str(self.root/old/'scripts/verify.py')],text=True).strip(),'new verified version 2.0.1')

    def test_failed_switch_rolls_back_and_never_overwrites_raced_path(self):
        old=NAMES[0];new='mivuo-'+old;p=self.fx.install_old(self.root,old);before=fp(p)
        fn=H['exclusive_rename'];count=[0]
        def fail(a,b):
            count[0]+=1
            if b==self.root/new:raise OSError('simulated failure')
            fn(a,b)
        with patch.dict(H['transaction'].__globals__,{'exclusive_rename':fail}):
            self.assertEqual(self.update([old])[0],1)
        self.assertEqual(fp(p),before);self.assertFalse((self.root/new).exists())
        record=json.loads((self.backup()[0]/'record.json').read_text());self.assertEqual(record['state'],'restored')
        a=self.temp/'from';b=self.temp/'to';a.mkdir();b.mkdir()
        with self.assertRaises(H['UpdateError']):fn(a,b)
        self.assertTrue(a.is_dir());self.assertTrue(b.is_dir())

    def test_process_interrupt_recovery_stale_lock_and_wrong_root(self):
        old=NAMES[0];new='mivuo-'+old;p=self.fx.install_old(self.root,old);before=fp(p)
        al=self.fx.v2['aliases'][old];rec=self.fx.v2['skills'][new];files=rec['versions']['2.0.0'];alias=H['alias_expected'](H['alias_payload'](old,new,al,files))
        before_state={old:{'kind':'skill','files':before},new:{'kind':'skill','files':None}}
        after_state={old:{'kind':'alias','files':alias},new:{'kind':'skill','files':files}}
        base=H['backup_base'](self.root)
        backup,record=H['txrecord'](self.root,base,old,new,before_state,after_state,'migration')
        H['exclusive_rename'](p,backup/old);self.fx.install_new(self.root,new)
        (base/'.update-lock').mkdir()
        self.assertEqual(self.update([old])[0],1)
        with self.assertRaises(H['UpdateError']):H['recover'](self.root,backup.name)
        self.assertTrue((base/'.update-lock').exists());(base/'.update-lock').rmdir() # explicit synthetic process termination
        self.assertEqual(self.update([old])[0],1) # even with no stale lock, prepared journal blocks
        other=self.temp/'other';other.mkdir()
        with self.assertRaises(H['UpdateError']):H['recover'](other,backup.name)
        H['recover'](self.root,backup.name,self.audit(),True)
        self.assertEqual(fp(p),before);self.assertFalse((self.root/new).exists())
        self.assertEqual(json.loads((backup/'record.json').read_text())['state'],'restored')
        self.assertEqual(self.update([old])[0],0)

    def test_multi_root_scope_isolation(self):
        other=self.temp/'second';other.mkdir();other=other/'skills';other.mkdir()
        old=NAMES[0];p=self.fx.install_old(self.root,old);q=self.fx.install_old(other,old);before=fp(q)
        self.assertEqual(self.update([old])[0],0);self.assertEqual(fp(q),before)
        self.assertFalse((other/('mivuo-'+old)).exists());self.assertTrue((self.root/('mivuo-'+old)).exists())
        self.assertEqual(self.update([old],root=other)[0],0)

    def test_bad_manifest_and_download_never_fallback_or_write(self):
        old=NAMES[0];new='mivuo-'+old;p=self.fx.install_old(self.root,old);before=fp(p)
        for mutate in (lambda v:v['aliases'].setdefault('bad',{}),lambda v:v['aliases'][old].update(name='mivuo-'+NAMES[1]),lambda v:v['skills'][new]['versions']['2.0.0'].setdefault('../escape',{'sha256':'0'*64,'executable':False})):
            bad=Fixture();mutate(bad.v2)
            with self.assertRaises(H['UpdateError']):self.update([old],source=bad)
            self.assertEqual(fp(p),before)
        self.fx.payload[f'skills/{new}/README.md']=b'corrupt'
        self.assertEqual(self.update([old])[0],1);self.assertEqual(fp(p),before)

    def test_actual_old_script_routes_and_executable_retained(self):
        class Public:
            revision='c'*40
            def read(self,path):return (ROOT/path).read_bytes()
        # Build verified previous real public script fixtures from unchanged
        # scripts plus exact historical before-tree on the maintainer's source.
        # A source-independent synthetic payload exercises the same flags.
        old='update-all-skills';new='mivuo-'+old
        fx=Fixture();hist=fx.old[old]
        fx.v2['aliases'][old]['versions']['1.0.0']['scripts/verify.py']['executable']=True
        fx.v2['skills'][new]['versions']['2.0.0']['scripts/verify.py']['executable']=True
        p=fx.install_old(self.root,old);(p/'scripts/verify.py').chmod(0o755)
        self.assertEqual(self.update([old],source=fx)[0],0)
        self.assertTrue((p/'scripts/verify.py').stat().st_mode & 0o100)
        if os.name!='nt':
            r=subprocess.run([str(p/'scripts/verify.py'),'direct'],capture_output=True,text=True)
            # The wrapper uses the actual command shell Python path. It must
            # be usable, never invoke an external model or hidden shell.
            self.assertEqual(r.returncode,0,r.stderr);self.assertIn('direct',r.stdout)
        self.assertFalse((p/'SKILL.md').exists())

    def test_root_ancestor_alias_and_older_manifest_fail_safely(self):
        actual=self.temp/'real';actual.mkdir()
        linked=self.temp/'linked';linked.symlink_to(actual,target_is_directory=True)
        (actual/'skills').mkdir()
        with self.assertRaises(H['UpdateError']):H['checked_root'](linked/'skills')
        self.assertEqual(H['checked_root'](actual/'skills'),actual/'skills')
        self.fx.install_new(self.root,'mivuo-'+NAMES[0])
        class Old:
            revision='d'*40
            def read(self,path):
                if path=='manifest-v2.json':raise KeyError(path)
                return json.dumps(BRIDGE_INDEX).encode()
        with self.assertRaises(H['UpdateError']):self.update(source=Old())
        self.assertFalse((self.temp/'skillforge-backups').exists())

    def test_default_update_refuses_legacy_migration_even_with_protect_option_omitted(self):
        old=NAMES[0];p=self.fx.install_old(self.root,old)
        cfg=self.temp/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{p}/SKILL.md"\nenabled=false\n')
        before=fp(p);config=cfg.read_bytes()
        for selected in ((),[old],['mivuo-'+old]):
            result,msg=self.update(selected,audit=None)
            self.assertEqual(result,1);self.assertIn('缺少当前宿主',msg)
            self.assertEqual(fp(p),before);self.assertFalse((self.root/('mivuo-'+old)).exists())
            self.assertFalse((self.temp/'skillforge-backups').exists())
        self.assertEqual(cfg.read_bytes(),config)
        rc,msg=self.update([old],apply=False,audit=None);self.assertEqual(rc,0);self.assertIn('待宿主',msg)
        protected=self.audit(safe=NAMES);data=json.loads(protected.read_text());self.assertEqual(data['bindings'][old],'protected')
        self.assertEqual(self.update([old],audit=protected)[0],1)
        self.assertEqual(fp(p),before)

    def test_actual_host_audit_unknown_stale_wrong_and_late_binding_changes(self):
        old=NAMES[0];p=self.fx.install_old(self.root,old);before=fp(p)
        unknown=self.audit(safe=[],complete=False)
        self.assertEqual(self.update([old],audit=unknown)[0],1)
        complete=self.audit(safe=[old])
        value=json.loads(complete.read_text());value['checked_at']-=301;complete.write_text(json.dumps(value))
        self.assertEqual(self.update([old],audit=complete)[0],1)
        complete=self.audit(safe=[old]);value=json.loads(complete.read_text());value['root_identity']['inode']+=1;complete.write_text(json.dumps(value))
        self.assertEqual(self.update([old],audit=complete)[0],1)
        complete=self.audit(safe=[old]);(self.temp/'AGENTS.md').write_text('读取 '+old+' 固定绑定')
        self.assertEqual(self.update([old],audit=complete)[0],1)
        complete=self.audit(safe=[old]);self.assertEqual(json.loads(complete.read_text())['bindings'][old],'protected')
        self.assertEqual(self.update([old],audit=complete)[0],1)
        self.assertEqual(fp(p),before);self.assertFalse((self.temp/'skillforge-backups').exists())

    def test_late_actual_config_changed_between_stage_and_commit_is_rejected(self):
        old=NAMES[0];p=self.fx.install_old(self.root,old);before=fp(p);audit=self.audit(safe=[old])
        stage=H['stage_files']
        def change(*args):
            stage(*args)
            (self.temp/'config.toml').write_text(f'[[skills.config]]\npath="{p}/SKILL.md"\nenabled=false\n')
        with patch.dict(H['run_updates'].__globals__,{'stage_files':change}):
            self.assertEqual(self.update([old],audit=audit)[0],1)
        self.assertEqual(fp(p),before);self.assertFalse((self.root/('mivuo-'+old)).exists())

    def test_canonical_update_does_not_require_legacy_host_audit(self):
        old=NAMES[0];new='mivuo-'+old;self.fx.install_new(self.root,new)
        newer=Fixture('2.0.1');newer.v2['skills'][new]['versions']['2.0.0']=self.fx.v2['skills'][new]['versions']['2.0.0']
        self.assertEqual(self.update([new],source=newer,audit=None)[0],0)
        self.assertEqual(fp(self.root/new),newer.v2['skills'][new]['versions']['2.0.1'])
        self.assertFalse((self.root/old).exists())

    def test_real_v1_selected_single_old_name_known_and_normal_old_update_works(self):
        old='dot-video';old_updater=ROOT/'tests/fixtures/old-updater-1.0.8'
        h=runpy.run_path(str(old_updater/'scripts/update.py'))
        prior=ROOT/'tests/fixtures/old-video-1.2.5'
        self.assertEqual(fp(prior),OLD_INDEX['skills'][old]['versions']['1.2.5'])
        shutil.copytree(prior,self.root/old)
        class Public:
            revision='e'*40
            def read(self,path):return (ROOT/path).read_bytes()
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(h['run_updates'](self.root,Public(),True,[old]),0)
        self.assertIn('1.2.5 -> 1.2.6 更新完成',out.getvalue())
        self.assertEqual(fp(self.root/old),OLD_INDEX['skills'][old]['versions']['1.2.6'])
        self.assertTrue((self.root/old/'SKILL.md').exists())
        self.assertFalse((self.root/('mivuo-'+old)).exists())
        # Old program cannot auto-infer new behavior, even when dot-video
        # selected. Explicitly update the old updater itself, then retry
        # the original scope. No global scope is inferred.
        shutil.copytree(old_updater,self.root/'skillforge-update')
        with contextlib.redirect_stdout(out):
            self.assertEqual(h['run_updates'](self.root,Public(),True,['skillforge-update']),0)
        bridge=runpy.run_path(str(self.root/'skillforge-update/scripts/update.py'))
        fixture_observer=patch.dict(bridge['shutdown_invariant'].__globals__,{'process_observation':lambda:0})
        fixture_observer.start();self.addCleanup(fixture_observer.stop)
        with contextlib.redirect_stdout(out):
            self.assertEqual(bridge['run_updates'](self.root,Public(),True,[old]),1)
            self.assertEqual(bridge['run_updates'](self.root,Public(),True,[old],[],self.audit(safe=[old]),True),0)
        self.assertEqual(fp(self.root/('mivuo-'+old)),INDEX['skills']['mivuo-'+old]['versions']['2.0.0'])
        self.assertTrue((self.root/'skillforge-update'/'SKILL.md').exists())

    def test_public_old_archives_are_not_new_install_enumeration(self):
        names=set(INDEX['skills'])
        self.assertEqual(len(names),12)
        self.assertTrue(all(n.startswith('mivuo-') for n in names))
        fresh=self.temp/'brand-new';fresh.mkdir()
        class Public:
            revision='f'*40
            def read(self,path):return (ROOT/path).read_bytes()
        for name in names:
            H['stage_files'](Public(),name,INDEX['skills'][name],fresh/name)
        self.assertEqual({x.parent.name for x in fresh.glob('*/SKILL.md')},names)
        self.assertTrue(all(not (fresh/n).exists() for n in NAMES))

    def test_missing_real_shutdown_confirmation_or_open_host_rejects_migration(self):
        old='dot-video';p=self.fx.install_old(self.root,old);before=fp(p);audit=self.audit(safe=[old])
        rc,report=self.update([old],audit=audit,closed=False);self.assertEqual(rc,1);self.assertIn('停扫',report)
        self.assertEqual(fp(p),before);self.assertFalse((self.temp/'skillforge-backups').exists())
        with patch.dict(H['shutdown_invariant'].__globals__,{'process_observation':lambda:1}):
            self.assertEqual(self.update([old],audit=audit)[0],1)
        self.assertEqual(fp(p),before)
        with patch.dict(H['shutdown_invariant'].__globals__,{'process_observation':lambda:0}):
            self.assertEqual(self.update([old],audit=audit)[0],0)

    def test_os_process_observer_handles_known_live_bundle_and_failure(self):
        # The observer reads comm only, with no actual process access here.
        fn=H['process_observation'];g=fn.__globals__
        class Result:
            stdout='1 /sbin/launchd\n22 /Applications/ChatGPT.app/Contents/MacOS/ChatGPT\n'
        with patch.object(g['subprocess'],'run',return_value=Result()):
            with self.assertRaises(H['UpdateError']):fn()
        Result.stdout='1 /sbin/launchd\n22 /Applications/Mivuo Agent Tools.app/Contents/MacOS/Mivuo Agent Tools\n'
        with patch.object(g['subprocess'],'run',return_value=Result()):
            with self.assertRaises(H['UpdateError']):fn()
        Result.stdout='1 /sbin/launchd\n19 /usr/bin/python3\n'
        with patch.object(g['subprocess'],'run',return_value=Result()):self.assertEqual(fn(),0)
        Result.stdout='bad record\n'
        with patch.object(g['subprocess'],'run',return_value=Result()):
            with self.assertRaises(H['UpdateError']):fn()

    def test_casefold_real_mac_old_binding_spelling_rejected(self):
        old='dot-video';p=self.fx.install_old(self.root,old);upper=self.root/'DOT-VIDEO'/'SKILL.md'
        # Mac case-insensitive APFS fixture should designate the same file;
        # case-sensitive platforms still conservatively recognise spelling.
        if upper.exists():self.assertTrue(upper.samefile(p/'SKILL.md'))
        cfg=self.temp/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{upper}"\nenabled=false\n')
        audit=self.audit(safe=[old]);self.assertEqual(json.loads(audit.read_text())['bindings'][old],'protected')
        self.assertEqual(self.update([old],audit=audit)[0],1);self.assertTrue((p/'SKILL.md').exists())
        # Lexical '..' and original symlink-spelled parent resolve to same
        # actual old file; do not treat them as different IDs.
        inter=self.root/'other';inter.mkdir();p2=inter/'..'/old/'SKILL.md'
        cfg.write_text(f'[[skills.config]]\npath="{p2}"\nenabled=true\n')
        audit=self.audit(safe=[old]);self.assertEqual(json.loads(audit.read_text())['bindings'][old],'protected')
        self.assertEqual(self.update([old],audit=audit)[0],1)
        link=self.temp/'old-link';link.symlink_to(p,target_is_directory=True)
        cfg.write_text(f'[[skills.config]]\npath="{link}/SKILL.md"\nenabled=true\n')
        audit=self.audit(safe=[old]);self.assertEqual(json.loads(audit.read_text())['bindings'][old],'protected')
        self.assertEqual(self.update([old],audit=audit)[0],1)

    def test_prepare_move_commit_races_keep_exact_layout_until_fresh_audit(self):
        old='dot-video';new='mivuo-'+old
        for edge in ('prepared','before-old-move','after-old-move','after-new-install','after-alias-install','verified','committed','finalized'):
            with self.subTest(edge=edge):
                case=self.temp/edge;case.mkdir();root=case/'skills';root.mkdir();p=self.fx.install_old(root,old);before=fp(p)
                audit=self.audit(root,safe=[old])
                fn=H['exclusive_rename'];record_write=H['write_record'];changed=[False]
                def poison():
                    if not changed[0]:
                        changed[0]=True
                        (case/'config.toml').write_text(f'[[skills.config]]\npath="{p}/SKILL.md"\nenabled=false\n')
                def writer(path,record):
                    record_write(path,record)
                    if edge==record['state']:poison()
                def rename(a,b):
                    if edge=='before-old-move' and a==p:poison()
                    fn(a,b)
                    if edge=='after-old-move' and a==p:poison()
                    if edge=='after-new-install' and b==root/new:poison()
                    if edge=='after-alias-install' and b==root/old and 'stage-' in str(a):poison()
                with patch.dict(H['transaction'].__globals__,{'write_record':writer,'exclusive_rename':rename}):
                    self.assertEqual(self.update([old],root=root,audit=audit)[0],1)
                self.assertTrue(changed[0]);backup=self.backup(root)[0]
                rec=json.loads((backup/'record.json').read_text())
                self.assertEqual(rec['schema'],3)
                if edge=='prepared':
                    self.assertEqual(fp(p),before);self.assertFalse((root/new).exists())
                    self.assertEqual(rec['state'],'restored')
                else:
                    self.assertEqual(rec['state'],'prepared');self.assertEqual(fp(backup/old),before)
                    self.assertFalse((p/'SKILL.md').exists())
                    self.assertEqual((root/new/'SKILL.md').exists(),edge not in ('before-old-move','after-old-move'))
                    with self.assertRaises(H['UpdateError']):H['recover'](root,backup.name,self.audit(root),True)
                    (case/'config.toml').unlink()
                    H['recover'](root,backup.name,self.audit(root),True)
                    self.assertEqual(fp(p),before);self.assertFalse((root/new).exists())
                self.assertIn('audit_sha256',rec['host_invariant']);self.assertNotIn('config.toml',json.dumps(rec['host_invariant']))

    def test_provisional_commit_crash_recovers_old_even_when_host_proof_has_changed(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_old(self.root,old);audit=self.audit(safe=[old]);before=fp(p)
        guard=H['HostMigrationGuard'](self.root,old,audit,True)
        al=self.fx.v2['aliases'][old];rec=self.fx.v2['skills'][new];files=rec['versions']['2.0.0'];alias_payload=H['alias_payload'](old,new,al,files);alias=H['alias_expected'](alias_payload)
        before_state={old:{'kind':'skill','files':before},new:{'kind':'skill','files':None}}
        after_state={old:{'kind':'alias','files':alias},new:{'kind':'skill','files':files}}
        base=H['backup_base'](self.root);backup,record=H['txrecord'](self.root,base,old,new,before_state,after_state,'migration',guard.summary)
        H['exclusive_rename'](p,backup/old);self.fx.install_new(self.root,new);H['write_alias'](p,alias_payload)
        record['state']='committed';H['write_record'](backup/'record.json',record)
        (self.temp/'config.toml').write_text(f'[[skills.config]]\npath="{p}/SKILL.md"\nenabled=false\n')
        self.assertEqual(self.update([old],audit=audit)[0],1) # verified but uncommitted cannot be used as current
        with self.assertRaises(H['UpdateError']):H['recover'](self.root,backup.name,self.audit(),True)
        self.assertTrue((self.root/new/'SKILL.md').exists());self.assertFalse((p/'SKILL.md').exists())
        (self.temp/'config.toml').unlink() # synthetic user independently resolved binding
        H['recover'](self.root,backup.name,self.audit(),True)
        self.assertEqual(fp(p),before);self.assertFalse((self.root/new).exists())
        self.assertEqual(json.loads((backup/'record.json').read_text())['state'],'restored')

    def test_rollback_refuses_disabled_canonical_and_absent_target_old_binding(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_old(self.root,old)
        self.assertEqual(self.update([old])[0],0);backup=self.backup()[0]
        canonical=self.root/new;before=fp(canonical)
        cases=[canonical/'SKILL.md',p/'SKILL.md',self.root/'DOT-VIDEO'/'SKILL.md',self.root/'MIVUO-DOT-VIDEO'/'SKILL.md']
        for binding in cases:
            cfg=self.temp/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{binding}"\nenabled=false\n');raw=cfg.read_bytes()
            audit=self.audit(safe=[old]);self.assertEqual(json.loads(audit.read_text())['bindings'][old],'protected')
            for proof,closed in ((None,False),(audit,True)):
                with self.assertRaises(H['UpdateError']):H['rollback'](self.root,backup.name,proof,closed)
                self.assertEqual(fp(canonical),before);self.assertFalse((p/'SKILL.md').exists())
                self.assertEqual(cfg.read_bytes(),raw);self.assertEqual(len(self.backup()),1)
            cfg.unlink()
        notes=self.temp/'AGENTS.md';notes.write_text('固定选择 mivuo-dot-video，不要替换')
        audit=self.audit(safe=[old]);self.assertEqual(json.loads(audit.read_text())['bindings'][old],'protected')
        with self.assertRaises(H['UpdateError']):H['rollback'](self.root,backup.name,audit,True)
        self.assertEqual(fp(canonical),before);notes.unlink()
        H['rollback'](self.root,backup.name,self.audit(),True);self.assertTrue((p/'SKILL.md').exists())
        self.assertFalse(canonical.exists())
        reverse=next(x for x in self.backup() if json.loads((x/'record.json').read_text())['operation']=='rollback')
        row=json.loads((reverse/'record.json').read_text());self.assertEqual(row['schema'],3);self.assertEqual(row['state'],'finalized')
        cfg=self.temp/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{canonical}/SKILL.md"\nenabled=false\n')
        with self.assertRaises(H['UpdateError']):H['rollback'](self.root,reverse.name,self.audit(),True)
        self.assertTrue((p/'SKILL.md').exists());self.assertFalse(canonical.exists());cfg.unlink()
        H['rollback'](self.root,reverse.name,self.audit(),True)
        self.assertFalse((p/'SKILL.md').exists());self.assertEqual(fp(canonical),before)

    def test_normal_canonical_same_id_rollback_has_no_migration_gate(self):
        old='dot-video';new='mivuo-'+old;self.fx.install_new(self.root,new)
        newer=Fixture('2.0.1');newer.v2['skills'][new]['versions']['2.0.0']=self.fx.v2['skills'][new]['versions']['2.0.0']
        before=fp(self.root/new);self.assertEqual(self.update([new],source=newer,audit=None,closed=False)[0],0)
        b=self.backup()[0];H['rollback'](self.root,b.name)
        self.assertEqual(fp(self.root/new),before);self.assertFalse((self.root/old).exists())

    def test_rollback_race_after_prepared_new_disabled_restores_canonical(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_old(self.root,old);self.assertEqual(self.update([old])[0],0)
        canon=self.root/new;before=fp(canon);backup=self.backup()[0];audit=self.audit(safe=[old])
        fn=H['write_record'];changed=[False]
        def writer(path,record):
            fn(path,record)
            if record['operation']=='rollback' and record['state']=='prepared' and not changed[0]:
                changed[0]=True
                (self.temp/'config.toml').write_text(f'[[skills.config]]\npath="{canon}/SKILL.md"\nenabled=false\n')
        with patch.dict(H['transaction'].__globals__,{'write_record':writer}):
            with self.assertRaises(H['UpdateError']):H['rollback'](self.root,backup.name,audit,True)
        self.assertTrue(changed[0]);self.assertEqual(fp(canon),before);self.assertFalse((p/'SKILL.md').exists())
        records=[json.loads((b/'record.json').read_text()) for b in self.backup()]
        self.assertEqual([r['state'] for r in records if r['operation']=='rollback'],['restored'])

    def test_recover_crash_does_not_remove_current_new_disabled_binding_or_reactivate_absent_old_target(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_old(self.root,old);before=fp(p)
        guard=H['HostMigrationGuard'](self.root,old,self.audit(safe=[old]),True)
        al=self.fx.v2['aliases'][old];rec=self.fx.v2['skills'][new];files=rec['versions']['2.0.0'];payload=H['alias_payload'](old,new,al,files);alias=H['alias_expected'](payload)
        b={old:{'kind':'skill','files':before},new:{'kind':'skill','files':None}};a={old:{'kind':'alias','files':alias},new:{'kind':'skill','files':files}}
        base=H['backup_base'](self.root);backup,record=H['txrecord'](self.root,base,old,new,b,a,'migration',guard.summary)
        H['exclusive_rename'](p,backup/old);self.fx.install_new(self.root,new);H['write_alias'](p,payload)
        record['state']='verified';H['write_record'](backup/'record.json',record)
        canonical=self.root/new
        for bound in (canonical/'SKILL.md',p/'SKILL.md'):
            (self.temp/'config.toml').write_text(f'[[skills.config]]\npath="{bound}"\nenabled=false\n')
            with self.assertRaises(H['UpdateError']):H['recover'](self.root,backup.name,self.audit(),True)
            self.assertTrue((canonical/'SKILL.md').exists());self.assertFalse((p/'SKILL.md').exists())
            self.assertEqual(fp(backup/old),before);self.assertEqual(json.loads((backup/'record.json').read_text())['state'],'verified')
            (self.temp/'config.toml').unlink()
        H['recover'](self.root,backup.name,self.audit(),True)
        self.assertFalse(canonical.exists());self.assertEqual(fp(p),before)

    def test_recovery_race_never_creates_double_visible_names_and_keeps_original_backup(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_old(self.root,old);before=fp(p)
        guard=H['HostMigrationGuard'](self.root,old,self.audit(safe=[old]),True)
        al=self.fx.v2['aliases'][old];rec=self.fx.v2['skills'][new];files=rec['versions']['2.0.0'];payload=H['alias_payload'](old,new,al,files);alias=H['alias_expected'](payload)
        b={old:{'kind':'skill','files':before},new:{'kind':'skill','files':None}};a={old:{'kind':'alias','files':alias},new:{'kind':'skill','files':files}}
        base=H['backup_base'](self.root);backup,record=H['txrecord'](self.root,base,old,new,b,a,'migration',guard.summary)
        H['exclusive_rename'](p,backup/old);self.fx.install_new(self.root,new);H['write_alias'](p,payload)
        record['state']='verified';H['write_record'](backup/'record.json',record)
        canonical=self.root/new;current=fp(canonical);audit=self.audit(safe=[old]);rename=H['exclusive_rename'];changed=[False]
        def interrupt(a,b):
            rename(a,b)
            if a==canonical and not changed[0]:
                changed[0]=True
                (self.temp/'config.toml').write_text(f'[[skills.config]]\npath="{canonical}/SKILL.md"\nenabled=false\n')
            self.assertLessEqual(len({x.parent.name for x in self.root.glob('*/SKILL.md')}),1)
        with patch.dict(H['recover'].__globals__,{'exclusive_rename':interrupt}):
            with self.assertRaises(H['UpdateError']):H['recover'](self.root,backup.name,audit,True)
        # New binding appeared just after the actual remove. Do not perform
        # an unauthorized compensating registration move in either direction.
        self.assertTrue(changed[0]);self.assertFalse(canonical.exists())
        self.assertEqual(fp(backup/('recovered-'+new)),current)
        self.assertFalse((p/'SKILL.md').exists());self.assertEqual(fp(backup/old),before)
        self.assertEqual(json.loads((backup/'record.json').read_text())['state'],'prepared')
        with self.assertRaises(H['UpdateError']):H['recover'](self.root,backup.name,self.audit(),True)
        self.assertFalse(canonical.exists());self.assertFalse((p/'SKILL.md').exists())
        (self.temp/'config.toml').unlink()
        H['recover'](self.root,backup.name,self.audit(),True)
        self.assertFalse(canonical.exists());self.assertEqual(fp(p),before)

    def test_id_transition_exception_matrix_protects_newly_bound_actual_name_or_absent_target(self):
        old='dot-video';new='mivuo-'+old
        for direction in ('forward','reverse'):
            src,dst=(old,new) if direction=='forward' else (new,old)
            for which in (src,dst):
                for edge in ('prepared','after-src-move','before-dst-install','after-dst-install','verified','committed','finalized'):
                    with self.subTest(direction=direction,which=which,edge=edge):
                        case=self.temp/f'{direction}-{which}-{edge}';case.mkdir();root=case/'skills';root.mkdir()
                        self.fx.install_old(root,old)
                        if direction=='reverse':
                            self.assertEqual(self.update([old],root=root)[0],0)
                            prior=self.backup(root)[0]
                        initial=fp(root/src);audit=self.audit(root,safe=[old])
                        initial_ids={p.parent.name for p in root.glob('*/SKILL.md')};self.assertEqual(initial_ids,{src})
                        move=H['exclusive_rename'];write=H['write_record'];changed=[False]
                        def ids():return {p.parent.name for p in root.glob('*/SKILL.md')}
                        def poison():
                            if not changed[0]:
                                changed[0]=True
                                (case/'config.toml').write_text(f'[[skills.config]]\npath="{root/which/"SKILL.md"}"\nenabled=false\n')
                        def observe_move(a,b):
                            if edge=='before-dst-install' and b==root/dst:poison()
                            move(a,b);self.assertLessEqual(len(ids()),1)
                            if edge=='after-src-move' and a==root/src:poison()
                            if edge=='after-dst-install' and b==root/dst:poison()
                        def observe_write(p,row):
                            write(p,row)
                            if row['state']==edge:poison()
                        with patch.dict(H['transaction'].__globals__,{'write_record':observe_write,'exclusive_rename':observe_move}):
                            if direction=='forward':self.assertEqual(self.update([old],root=root,audit=audit)[0],1)
                            else:
                                with self.assertRaises(H['UpdateError']):H['rollback'](root,prior.name,audit,True)
                        self.assertTrue(changed[0]);cfg=case/'config.toml';saved=cfg.read_bytes()
                        record_paths=self.backup(root)
                        record_path=next(x for x in record_paths if json.loads((x/'record.json').read_text())['operation']==('migration' if direction=='forward' else 'rollback'))
                        row=json.loads((record_path/'record.json').read_text())
                        if edge=='prepared':
                            self.assertEqual(ids(),{src});self.assertEqual(fp(root/src),initial);self.assertEqual(row['state'],'restored')
                        else:
                            expected=set() if edge=='after-src-move' else {dst}
                            self.assertEqual(ids(),expected);self.assertEqual(fp(record_path/src),initial)
                            self.assertEqual(row['state'],'prepared')
                            with self.assertRaises(H['UpdateError']):H['recover'](root,record_path.name,self.audit(root),True)
                            self.assertEqual(ids(),expected);self.assertEqual(cfg.read_bytes(),saved)
                            self.assertEqual(self.update([old],root=root,audit=self.audit(root))[0],1)
                            cfg.unlink()
                            H['recover'](root,record_path.name,self.audit(root),True)
                            self.assertEqual(ids(),{src});self.assertEqual(fp(root/src),initial)
                        if cfg.exists():self.assertEqual(cfg.read_bytes(),saved)

    def test_lost_window_without_new_binding_retains_pending_and_resumes(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_old(self.root,old);initial=fp(p)
        audit=self.audit();step=[False];move=H['exclusive_rename']
        def transitioned(a,b):
            move(a,b)
            if b==self.root/new:step[0]=True
        with patch.dict(H['transaction'].__globals__,{'exclusive_rename':transitioned,'process_observation':lambda:1 if step[0] else 0}):
            self.assertEqual(self.update([old],audit=audit)[0],1)
        b=self.backup()[0]
        self.assertTrue((self.root/new/'SKILL.md').is_file())
        self.assertFalse((p/'SKILL.md').exists());self.assertEqual(fp(b/old),initial)
        self.assertEqual(json.loads((b/'record.json').read_text())['state'],'prepared')
        H['recover'](self.root,b.name,self.audit(),True)
        self.assertEqual(fp(p),initial);self.assertFalse((self.root/new).exists())

    def test_recovery_inverse_install_race_keeps_the_actual_bound_destination(self):
        old='dot-video';new='mivuo-'+old
        for direction in ('forward','reverse'):
            case=self.temp/('recover-'+direction);case.mkdir();root=case/'skills';root.mkdir();self.fx.install_old(root,old)
            if direction=='reverse':
                self.assertEqual(self.update([old],root=root)[0],0);prior=self.backup(root)[0]
            src,dst=(old,new) if direction=='forward' else (new,old)
            initial=fp(root/src);write=H['write_record'];move=H['exclusive_rename'];crash=[False]
            def crash_write(path,row):
                write(path,row)
                if row['state']=='verified' and not crash[0]:
                    crash[0]=True
                    # Synthetic abrupt termination: leave installed data and
                    # an invalid current observation so automatic restoration
                    # cannot move anything further.
                    (case/'config.toml').write_text(f'[[skills.config]]\npath="{root/dst/"SKILL.md"}"\nenabled=false\n')
            with patch.dict(H['transaction'].__globals__,{'write_record':crash_write}):
                if direction=='forward':self.assertEqual(self.update([old],root=root)[0],1)
                else:
                    with self.assertRaises(H['UpdateError']):H['rollback'](root,prior.name,self.audit(root),True)
            record=next(x for x in self.backup(root) if json.loads((x/'record.json').read_text())['operation']==('migration' if direction=='forward' else 'rollback'))
            cfg=case/'config.toml';cfg.unlink()
            self.assertEqual({p.parent.name for p in root.glob('*/SKILL.md')},{dst})
            audit=self.audit(root);changed=[False]
            def recover_move(a,b):
                move(a,b)
                if b==root/src and not changed[0]:
                    changed[0]=True;cfg.write_text(f'[[skills.config]]\npath="{root/src/"SKILL.md"}"\nenabled=false\n')
                self.assertLessEqual(len({p.parent.name for p in root.glob('*/SKILL.md')}),1)
            with patch.dict(H['recover'].__globals__,{'exclusive_rename':recover_move}):
                with self.assertRaises(H['UpdateError']):H['recover'](root,record.name,audit,True)
            self.assertTrue(changed[0]);self.assertEqual(fp(root/src),initial);self.assertFalse((root/dst/'SKILL.md').exists())
            self.assertEqual(json.loads((record/'record.json').read_text())['state'],'prepared')
            # Exact original layout needs no rename; preserve the current
            # legitimate binding rather than undoing it or forcing a re-enable.
            saved=cfg.read_bytes()
            H['recover'](root,record.name,self.audit(root),True)
            self.assertEqual(cfg.read_bytes(),saved);self.assertEqual(fp(root/src),initial)

    def test_clean_exception_both_directions_can_safely_inverse_after_install(self):
        old='dot-video';new='mivuo-'+old
        for direction in ('forward','reverse'):
            case=self.temp/('clean-'+direction);case.mkdir();root=case/'skills';root.mkdir()
            self.fx.install_old(root,old)
            if direction=='reverse':
                self.assertEqual(self.update([old],root=root)[0],0);prior=self.backup(root)[0]
            src,dst=(old,new) if direction=='forward' else (new,old)
            initial=fp(root/src);audit=self.audit(root);write=H['write_record'];failed=[False]
            def fail_once(path,row):
                write(path,row)
                if row['state']=='verified' and not failed[0]:
                    failed[0]=True
                    raise OSError('synthetic durable-write response failure')
            with patch.dict(H['transaction'].__globals__,{'write_record':fail_once}):
                if direction=='forward':self.assertEqual(self.update([old],root=root,audit=audit)[0],1)
                else:
                    with self.assertRaises(OSError):H['rollback'](root,prior.name,audit,True)
            self.assertTrue(failed[0]);self.assertEqual(fp(root/src),initial)
            self.assertFalse((root/dst/'SKILL.md').exists())
            rec=next(x for x in self.backup(root) if json.loads((x/'record.json').read_text())['operation']==('migration' if direction=='forward' else 'rollback'))
            self.assertEqual(json.loads((rec/'record.json').read_text())['state'],'restored')
            self.assertTrue((rec/('recovered-'+dst)/'SKILL.md').exists())

    def test_unrelated_changed_config_requires_new_proof_but_then_restores(self):
        old='dot-video';new='mivuo-'+old;other=next(n for n in NAMES if n!=old)
        p=self.fx.install_old(self.root,old);audit=self.audit();initial=fp(p)
        cfg=self.temp/'config.toml';rename=H['exclusive_rename']
        def change_unrelated(a,b):
            rename(a,b)
            if b==self.root/new:
                cfg.write_text(f'[[skills.config]]\npath="{self.root/other/"SKILL.md"}"\nenabled=false\n')
        with patch.dict(H['transaction'].__globals__,{'exclusive_rename':change_unrelated}):
            self.assertEqual(self.update([old],audit=audit)[0],1)
        rec=self.backup()[0];saved=cfg.read_bytes()
        self.assertTrue((self.root/new/'SKILL.md').exists());self.assertFalse((p/'SKILL.md').exists())
        self.assertEqual(json.loads((rec/'record.json').read_text())['state'],'prepared')
        fresh=self.audit();rows=json.loads(fresh.read_text())['bindings']
        self.assertEqual(rows[old],'safe');self.assertEqual(rows[other],'protected')
        H['recover'](self.root,rec.name,fresh,True)
        self.assertEqual(fp(p),initial);self.assertFalse((self.root/new).exists());self.assertEqual(cfg.read_bytes(),saved)

    def test_same_name_failed_install_restores_original_without_migration_proof(self):
        old='dot-video';new='mivuo-'+old;p=self.fx.install_new(self.root,new);initial=fp(p)
        cfg=self.temp/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{p/"SKILL.md"}"\nenabled=false\n')
        raw=cfg.read_bytes();newer=Fixture('2.0.1')
        newer.v2['skills'][new]['versions']['2.0.0']=self.fx.v2['skills'][new]['versions']['2.0.0']
        write=H['write_record'];failed=[False]
        def fail_once(path,row):
            write(path,row)
            if row['state']=='committed' and not failed[0]:
                failed[0]=True;raise OSError('synthetic commit response error')
        with patch.dict(H['transaction'].__globals__,{'write_record':fail_once,'process_observation':lambda:1}):
            self.assertEqual(self.update([new],source=newer,audit=None,closed=False)[0],1)
        self.assertTrue(failed[0]);self.assertEqual(fp(p),initial);self.assertEqual(cfg.read_bytes(),raw)
        self.assertFalse((self.root/old).exists())
        self.assertEqual(json.loads((self.backup()[0]/'record.json').read_text())['state'],'restored')

    def test_actual_old_current_program_self_bootstrap_then_real_new_update(self):
        old='skillforge-update';actual_old=ROOT/'tests/fixtures/old-updater-1.0.8'
        # Source checkout is the exact frozen public previous release in this isolated verification.
        self.assertEqual(fp(actual_old),OLD_INDEX['skills'][old]['versions']['1.0.8'])
        shutil.copytree(actual_old,self.root/old)
        old_helper=runpy.run_path(str(actual_old/'scripts/update.py'))
        class Public:
            revision='b'*40
            def read(self,path):return (ROOT/path).read_bytes()
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(old_helper['run_updates'](self.root,Public(),True,[old]),0)
        self.assertEqual(fp(self.root/old),BRIDGE_INDEX['skills'][old]['versions']['1.1.0'])
        self.assertFalse((self.root/'mivuo-skillforge-update').exists()) # old code really does not continue as new code
        bridge=runpy.run_path(str(self.root/old/'scripts/update.py'))
        fixture_observer=patch.dict(bridge['shutdown_invariant'].__globals__,{'process_observation':lambda:0})
        fixture_observer.start();self.addCleanup(fixture_observer.stop)
        with contextlib.redirect_stdout(out):
            self.assertEqual(bridge['run_updates'](self.root,Public(),True,[old],[],self.audit(),True),0)
        self.assertEqual(fp(self.root/'mivuo-skillforge-update'),INDEX['skills']['mivuo-skillforge-update']['versions']['2.0.0'])
        self.assertFalse((self.root/old/'SKILL.md').exists())
        old_path=self.root/old/'scripts/update.py'
        self.assertTrue(old_path.exists())
        result=subprocess.run([sys.executable,'-B',str(old_path),'--help'],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr);self.assertIn('--skills-dir',result.stdout)
        self.assertEqual(len(self.backup()),2)


if __name__=='__main__': unittest.main()
