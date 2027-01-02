"""Actual canonical-only package and update transaction fixtures; no live device calls."""
import contextlib,copy,hashlib,io,json,runpy,shutil,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
H=runpy.run_path(str(ROOT/'skills/mio-skillforge-update/scripts/update.py'))
MAN=json.loads((ROOT/'manifest-v3.json').read_text());NAME='mio-dot-device-connect';BASE='dot-device-connect'
class Source:
    revision='f'*40
    def read(self,p):return (ROOT/p).read_bytes()
class FreshDevicePackage(unittest.TestCase):
    def setUp(self):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);self.parent=Path(td.name).resolve();self.root=self.parent/'skills';self.root.mkdir()
    def get(self):
        p=self.root/NAME;shutil.copytree(ROOT/'skills'/NAME,p);return H['scan_files'](p)
    def audit(self,safe=True):
        p=self.parent/'audit.json';p.unlink(missing_ok=True)
        H['write_host_audit'](self.root,p,[],[BASE] if safe else [],[],True);return p
    def update(self,source=Source(),apply=True,selected=(NAME,),audit=None):
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            return H['run_updates'](self.root,source,apply,selected,(),audit,False)
    def backups(self):
        p=self.parent/'skillforge-backups';return sorted(x for x in p.iterdir() if x.is_dir()) if p.exists() else []
    def future(self):
        data=copy.deepcopy(MAN);body=(ROOT/'skills'/NAME/'SKILL.md').read_bytes().replace(b'1.0.0',b'1.0.1',1)
        rec=data['skills'][NAME];files=copy.deepcopy(rec['versions']['1.0.0']);files['SKILL.md']['sha256']=hashlib.sha256(body).hexdigest();rec['versions']['1.0.1']=files;rec['version']='1.0.1'
        class Future(Source):
            def read(self,p):
                if p=='manifest-v3.json':return json.dumps(data).encode()
                if p==f'skills/{NAME}/SKILL.md':return body
                return super().read(p)
        return Future()
    def test_exact_identity_and_prepublished_version_history(self):
        self.assertEqual(H['all_names'](BASE),(NAME,));self.assertEqual(len(MAN['skills']),13);self.assertEqual(len(MAN['aliases']),24)
        self.assertEqual(H['read_index'](Source()),MAN);self.assertEqual(set(MAN['skills'][NAME]['versions']),{'1.0.0'});self.assertEqual(MAN['skills'][NAME]['legacy'],[])
        self.assertNotIn(BASE,MAN['aliases']);self.assertNotIn('mivuo-'+BASE,MAN['aliases']);self.assertFalse((ROOT/'skills'/BASE).exists());self.assertFalse((ROOT/'skills'/('mivuo-'+BASE)).exists())
        old=json.loads((ROOT/'tools/project-releases.json').read_text())['releases'];new=json.loads((ROOT/'tools/project-releases-v3.json').read_text())['releases'];self.assertEqual(new[:-1],old);self.assertEqual(new[-1]['version'],'2.1.0');self.assertEqual(len(new[-1]['skills']),13)
        v2like=copy.deepcopy(MAN);del v2like['skills'][NAME];v2like['project_version']='2.0.0';self.assertEqual(H['validate_v3'](v2like),v2like)
        for mutation in (lambda x:x['skills'].pop(NAME),lambda x:x['aliases'].__setitem__(BASE,{}),lambda x:x['skills'][NAME]['legacy'].append(x['skills'][NAME]['versions']['1.0.0']),lambda x:x['skills'][NAME]['versions'].__setitem__('0.9.0',x['skills'][NAME]['versions']['1.0.0']),lambda x:x.update(project_version='2.0.0')):
            bad=copy.deepcopy(MAN);mutation(bad)
            with self.assertRaises(H['UpdateError']):H['validate_v3'](bad)
    def test_absent_update_no_new_install_or_fake_old_alias(self):
        self.assertEqual(self.update(),0);self.assertEqual(self.update(selected=()),0);self.assertEqual(list(self.root.iterdir()),[]);self.assertEqual(self.backups(),[])
        for alias in (BASE,'mivuo-'+BASE):
            with self.assertRaises(H['UpdateError']):self.update(selected=(alias,))
        v2like=copy.deepcopy(MAN);del v2like['skills'][NAME];v2like['project_version']='2.0.0'
        class Old(Source):
            def read(self,p):return json.dumps(v2like).encode() if p=='manifest-v3.json' else super().read(p)
        self.assertEqual(self.update(Old(),selected=()),0)
        with self.assertRaises(H['UpdateError']):self.update(Old(),selected=(NAME,))
    def test_new_current_valid_and_custom_conflict(self):
        fp=self.get();self.assertEqual(self.update(),0);self.assertEqual(self.backups(),[])
        for custom in (BASE,'mivuo-'+BASE):
            p=self.root/custom;p.mkdir();(p/'SKILL.md').write_text('custom');self.assertEqual(self.update(),1);self.assertEqual((p/'SKILL.md').read_text(),'custom');self.assertEqual(H['scan_files'](self.root/NAME),fp);shutil.rmtree(p)
        (self.root/NAME/'README.md').write_text('custom');self.assertEqual(self.update(),1);self.assertEqual(self.backups(),[])
    def test_new_same_name_needs_current_audit_and_real_rollback(self):
        fp=self.get();self.assertEqual(self.update(self.future()),1);self.assertEqual(self.update(self.future(),audit=self.audit(False)),1)
        def no_host_stop():raise AssertionError('same-name must not require process stop')
        with patch.dict(H['shutdown_invariant'].__globals__,{'process_observation':no_host_stop}):
            self.assertEqual(self.update(self.future(),audit=self.audit()),0)
            b=self.backups()[0];record=json.loads((b/'record.json').read_text());self.assertEqual(record['schema'],6);self.assertEqual(set(record['before']),{NAME});self.assertEqual(record['state'],'finalized');self.assertEqual(H['scan_files'](b/NAME),fp)
            self.assertEqual(set(p.name for p in self.root.iterdir()),{NAME});after=H['scan_files'](self.root/NAME);self.assertNotEqual(after,fp)
            with self.assertRaises(H['UpdateError']):H['rollback'](self.root,b.name)
            cfg=self.parent/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{self.root/NAME}/SKILL.md"\nenabled=false\n')
            with self.assertRaises(H['UpdateError']):H['rollback'](self.root,b.name,self.audit())
            self.assertEqual(H['scan_files'](self.root/NAME),after);cfg.unlink()
            H['rollback'](self.root,b.name,self.audit());self.assertEqual(H['scan_files'](self.root/NAME),fp)
            bad=copy.deepcopy(record);bad['schema']=5;bad.pop('binding_invariant');bad['host_invariant']={}
            with self.assertRaises(H['UpdateError']):H['check_state'](bad)
    def test_new_host_protection_and_no_12_row_approval(self):
        fp=self.get();a=self.audit();obj=json.loads(a.read_text());del obj['bindings'][BASE];a.write_text(json.dumps(obj))
        self.assertEqual(self.update(self.future(),audit=a),1)
        for n in H['reserved_names'](BASE):
            cfg=self.parent/'config.toml';cfg.write_text(f'[[skills.config]]\npath="{self.root/n}/SKILL.md"\nenabled=false\n');a=self.audit()
            self.assertEqual(json.loads(a.read_text())['bindings'][BASE],'protected');self.assertEqual(self.update(self.future(),audit=a),1);cfg.unlink()
        self.assertEqual(H['scan_files'](self.root/NAME),fp);self.assertEqual(self.backups(),[])
    def test_explicit_skill_document_routes_and_no_live_helper(self):
        package=ROOT/'skills'/NAME;read=(package/'SKILL.md').read_text();doc=(package/'README.md').read_text();install=(ROOT/'tools/INSTALLATION.md').read_text()
        self.assertEqual({p.name for p in package.iterdir()},{'SKILL.md','README.md','tutorial.svg'})
        for cmd in ('新增Dot设备','查看连接设备','重新连接指定设备'):
            self.assertIn(cmd,read);self.assertIn(cmd,doc)
        for phrase in ('等待用户授权','普通 Codex','不替换或解绑','不能因看到新设备就自动附着','Tailscale','同名','不发卡','安装或启动任务'):
            self.assertIn(phrase,read)
        self.assertIn(NAME,install);self.assertIn('模拟',(package/'tutorial.svg').read_text())
        for phrase in ("控制这台电脑","保持唤醒","用户明确需要 Codex 配对"):
            self.assertIn(phrase,read)
        self.assertIn("独立授权",doc);self.assertIn("不替代配对或自动开启唤醒",doc)
