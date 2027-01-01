import copy,json,pathlib,tempfile,unittest,sys
from tools.project_version import release_history,root_version,snapshot
from tools.release_check import ROOT

V2=json.loads((ROOT/'manifest-v2.json').read_text())
V1=json.loads((ROOT/'manifest.json').read_text())
HISTORY=json.loads((ROOT/'tools/project-releases.json').read_text())


class TotalVersion(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=pathlib.Path(tmp.name)
        self.set('1.0.0')
    def set(self,v):
        (self.root/'VERSION').write_text(v+'\n')
        (self.root/'README.md').write_text(f'# Mivuo SkillForge\n**项目版本：V{v}** · 测试\n')
    def changed(self):
        v2=copy.deepcopy(V2)
        item=v2['skills']['mivuo-dot-video']
        item['versions']['2.0.1']=copy.deepcopy(item['versions'][item['version']])
        item['versions']['2.0.1']['SKILL.md']['sha256']='1'*64
        item['version']='2.0.1'
        return v2

    def test_first_real_version_agrees_and_no_synthetic_history(self):
        self.assertEqual(root_version(ROOT),'1.0.0')
        self.assertEqual(V2['project_version'],'1.0.0')
        self.assertEqual(HISTORY['releases'],[{'version':'1.0.0','skills':snapshot(V2,V1)}])
        self.assertEqual(release_history(ROOT,V2,V1,HISTORY),HISTORY)
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,None)
        self.assertEqual(release_history(self.root,V2,V1,None,True),HISTORY)

    def test_skill_change_requires_total_increase_and_explicit_release(self):
        changed=self.changed()
        with self.assertRaisesRegex(ValueError,'提升项目'):
            release_history(self.root,changed,V1,HISTORY,True)
        self.set('1.0.1');changed['project_version']='1.0.1'
        with self.assertRaisesRegex(ValueError,'显式'):
            release_history(self.root,changed,V1,HISTORY)
        result=release_history(self.root,changed,V1,HISTORY,True)
        self.assertEqual(result['releases'][:-1],HISTORY['releases'])
        self.assertEqual(result['releases'][-1]['version'],'1.0.1')
        self.assertEqual(release_history(self.root,changed,V1,result),result)

    def test_bridge_update_also_requires_total(self):
        v1=copy.deepcopy(V1);b=v1['skills']['skillforge-update']
        b['versions']['1.1.1']=copy.deepcopy(b['versions']['1.1.0']);b['versions']['1.1.1']['README.md']['sha256']='a'*64;b['version']='1.1.1'
        with self.assertRaisesRegex(ValueError,'提升项目'):
            release_history(self.root,V2,v1,HISTORY,True)

    def test_no_changes_no_bump_no_duplicate_or_rollback(self):
        self.set('1.0.1');v=copy.deepcopy(V2);v['project_version']='1.0.1'
        with self.assertRaisesRegex(ValueError,'无技能变化'):
            release_history(self.root,v,V1,HISTORY,True)
        self.set('1.0.0')
        bad=copy.deepcopy(HISTORY);bad['releases'].append(copy.deepcopy(bad['releases'][0]))
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,bad)
        bad=copy.deepcopy(HISTORY);bad['releases'][0]['version']='0.9.0'
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,bad)

    def test_version_display_manifest_and_root_must_agree(self):
        self.set('1.0.1')
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,HISTORY)
        (self.root/'README.md').write_text('**项目版本：V1.0.0** · test\n')
        with self.assertRaises(ValueError):root_version(self.root)
        (self.root/'VERSION').write_text('V1.0.0\n')
        with self.assertRaises(ValueError):root_version(self.root)

    def test_same_skill_version_content_change_not_hidden(self):
        v=copy.deepcopy(V2);skill=v['skills']['mivuo-dot-video'];skill['versions'][skill['version']]['README.md']['sha256']='9'*64
        with self.assertRaisesRegex(ValueError,'提升项目'):
            release_history(self.root,v,V1,HISTORY,True)


if __name__=='__main__':unittest.main()
