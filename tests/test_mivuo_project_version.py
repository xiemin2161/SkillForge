import copy,json,pathlib,tempfile,unittest,sys,hashlib
from tools.project_version import release_history,root_version,snapshot,version,encoded
from tools.release_check import ROOT

V2=json.loads((ROOT/'manifest-v2.json').read_text())
V1=json.loads((ROOT/'manifest.json').read_text())
HISTORY=json.loads((ROOT/'tools/project-releases.json').read_text())
CURRENT=V2['project_version']

def next_patch(value):
    a,b,c=version(value)
    return f'{a}.{b}.{c+1}'

def first_release_inputs():
    """Derive historical input using the recorded first version's actual
    published files; never backfill the production history or substitute new."""
    entry=HISTORY['releases'][0]
    v2,v1=copy.deepcopy(V2),copy.deepcopy(V1)
    v2['project_version']=entry['version']
    for n,s in entry['skills'].items():
        item=(v1['skills']['skillforge-update'] if n=='legacy-bootstrap:skillforge-update' else v2['skills'][n])
        item['version']=s['version']
        assert item['version'] in item['versions']
    return v2,v1,{'schema':1,'releases':[entry]}

class TotalVersion(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=pathlib.Path(tmp.name)
        self.set(CURRENT)
    def set(self,v):
        (self.root/'VERSION').write_text(v+'\n')
        (self.root/'README.md').write_text(f'# Mivuo SkillForge\n**项目版本：V{v}** · 测试\n')
    def changed(self):
        v2=copy.deepcopy(V2)
        item=v2['skills']['mivuo-dot-video']
        nv=next_patch(item['version'])
        self.assertNotIn(nv,item['versions'])
        item['versions'][nv]=copy.deepcopy(item['versions'][item['version']])
        item['versions'][nv]['SKILL.md']['sha256']='1'*64
        item['version']=nv
        return v2

    def test_first_real_version_agrees_and_no_synthetic_history(self):
        self.assertEqual(root_version(ROOT),json.loads((ROOT/'manifest-v3.json').read_text())['project_version'])
        self.assertEqual(V2['project_version'],CURRENT)
        self.assertEqual(HISTORY['releases'][0]['version'],'1.0.0')
        self.assertEqual(HISTORY['releases'][-1],{'version':CURRENT,'skills':snapshot(V2,V1)})
        self.set(CURRENT)
        self.assertEqual(release_history(self.root,V2,V1,HISTORY),HISTORY)
        first_v2,first_v1,first_history=first_release_inputs()
        self.set('1.0.0')
        with self.assertRaises(ValueError):release_history(self.root,first_v2,first_v1,None)
        self.assertEqual(release_history(self.root,first_v2,first_v1,None,True),first_history)
        self.assertEqual(release_history(self.root,first_v2,first_v1,first_history),first_history)
        if CURRENT!='1.0.0':
            self.set(CURRENT)
            with self.assertRaisesRegex(ValueError,'首个整体版本'):
                release_history(self.root,V2,V1,None,True)

    def test_the_actual_release_history_matches_all_published_fingerprints(self):
        self.assertEqual(HISTORY['releases'][0]['version'],'1.0.0')
        seen={}
        for entry in HISTORY['releases']:
            for name,record in entry['skills'].items():
                item=V1['skills']['skillforge-update'] if name=='legacy-bootstrap:skillforge-update' else V2['skills'][name]
                published=item['versions'][record['version']]
                self.assertEqual(record['current_files_sha256'],hashlib.sha256(encoded(published)).hexdigest(),(entry['version'],name))
                before=seen.get(name)
                if before:
                    self.assertGreaterEqual(version(record['version']),version(before['version']))
                    if record['version']==before['version']:self.assertEqual(record,before)
                seen[name]=record

    def test_skill_change_requires_total_increase_and_explicit_release(self):
        changed=self.changed()
        with self.assertRaisesRegex(ValueError,'提升项目'):
            release_history(self.root,changed,V1,HISTORY,True)
        new=next_patch(CURRENT);self.set(new);changed['project_version']=new
        with self.assertRaisesRegex(ValueError,'显式'):
            release_history(self.root,changed,V1,HISTORY)
        result=release_history(self.root,changed,V1,HISTORY,True)
        self.assertEqual(result['releases'][:-1],HISTORY['releases'])
        self.assertEqual(result['releases'][-1]['version'],new)
        self.assertEqual(release_history(self.root,changed,V1,result),result)

    def test_bridge_update_also_requires_total(self):
        v1=copy.deepcopy(V1);b=v1['skills']['skillforge-update']
        nv=next_patch(b['version']);self.assertNotIn(nv,b['versions'])
        b['versions'][nv]=copy.deepcopy(b['versions'][b['version']]);b['versions'][nv]['README.md']['sha256']='a'*64;b['version']=nv
        with self.assertRaisesRegex(ValueError,'提升项目'):
            release_history(self.root,V2,v1,HISTORY,True)

    def test_no_changes_no_bump_no_duplicate_or_rollback(self):
        new=next_patch(CURRENT);self.set(new);v=copy.deepcopy(V2);v['project_version']=new
        with self.assertRaisesRegex(ValueError,'无技能变化'):
            release_history(self.root,v,V1,HISTORY,True)
        self.set(CURRENT)
        bad=copy.deepcopy(HISTORY);bad['releases'].append(copy.deepcopy(bad['releases'][-1]))
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,bad)
        bad=copy.deepcopy(HISTORY);bad['releases'][0]['version']='0.9.0'
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,bad)
        if len(HISTORY['releases'])>1:
            bad=copy.deepcopy(HISTORY);bad['releases'][-2],bad['releases'][-1]=bad['releases'][-1],bad['releases'][-2]
            with self.assertRaises(ValueError):release_history(self.root,V2,V1,bad)

    def test_version_display_manifest_and_root_must_agree(self):
        new=next_patch(CURRENT);self.set(new)
        with self.assertRaises(ValueError):release_history(self.root,V2,V1,HISTORY)
        (self.root/'README.md').write_text(f'**项目版本：V{CURRENT}** · test\n')
        with self.assertRaises(ValueError):root_version(self.root)
        (self.root/'VERSION').write_text(f'V{CURRENT}\n')
        with self.assertRaises(ValueError):root_version(self.root)

    def test_same_skill_version_content_change_not_hidden(self):
        v=copy.deepcopy(V2);skill=v['skills']['mivuo-dot-video'];skill['versions'][skill['version']]['README.md']['sha256']='9'*64
        with self.assertRaisesRegex(ValueError,'提升项目'):
            release_history(self.root,v,V1,HISTORY,True)


if __name__=='__main__':unittest.main()
