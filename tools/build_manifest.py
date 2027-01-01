#!/usr/bin/env python3
"""Mivuo canonical index plus the one historical v1 bootstrap item."""
import argparse
import json
from pathlib import Path
import runpy
import sys
from project_version import root_version,release_history
ROOT=Path(__file__).resolve().parents[1]
H=runpy.run_path(str(ROOT/'skills/mivuo-skillforge-update/scripts/update.py'))
UpdateError=H['UpdateError']
CANONICAL=ROOT/'manifest-v2.json'
COMPAT=ROOT/'manifest.json'
HISTORY=ROOT/'tools/legacy-manifest-v1.json'
PROJECT_HISTORY=ROOT/'tools/project-releases.json'
OLD='skillforge-update'


def record(path,name,previous):
    files=H['scan_files'](path)
    version=H['metadata_version']((path/'SKILL.md').read_bytes(),name)
    versions=dict(previous['versions']) if previous else {}
    legacy=previous['legacy'] if previous else []
    if previous and H['version_key'](version)<H['version_key'](previous['version']):
        raise UpdateError(f"{name} 禁止降低已发布版本")
    if version in versions and versions[version]!=files:
        raise UpdateError(f"{name} {version} 内容改变，请升版")
    versions[version]=files
    return {'version':version,'versions':versions,'legacy':legacy}


def build(older,compat,previous):
    old=older['skills']
    if set(old)!=H['OFFICIAL_LEGACY']:
        raise UpdateError('历史官方项目范围不匹配')
    oldcompat=compat['skills'].get(OLD)
    oldbase=old[OLD]
    # The initial transition may read old full v1 file; only this exact
    # old recorded bridge lineage may remain in the compatibility index.
    if set(compat['skills'])!=set(old):raise UpdateError('旧兼容清单必须保留12个公开旧ID')
    for previous_name,previous_item in compat['skills'].items():
        if previous_name!=OLD and previous_item!=old[previous_name]:raise UpdateError('禁止改变公开旧兼容档案')
    if oldcompat is None or any(oldcompat['versions'].get(k)!=v for k,v in oldbase['versions'].items()) or oldcompat['legacy']!=oldbase['legacy']:
        raise UpdateError('旧更新器历史记录发生变化')
    compat_skill=record(ROOT/'skills'/OLD,OLD,oldcompat)
    v1=H['validate_manifest']({'schema':1,'skills':{**old,OLD:compat_skill}})
    aliases={}
    for k,val in old.items():
        rec=compat_skill if k==OLD else val
        aliases[k]={'name':H['PREFIX']+k,'versions':rec['versions'],'legacy':rec['legacy']}
    if previous:
        for k,old_alias in previous['aliases'].items():
            a=aliases[k]
            if old_alias['legacy']!=a['legacy'] or any(a['versions'].get(v)!=files for v,files in old_alias['versions'].items()):
                raise UpdateError('禁止重写已发布旧名称指纹')
    skills={}
    for p in sorted((ROOT/'skills').iterdir()):
        if not p.is_dir() or p.is_symlink():
            raise UpdateError('非法技能目录')
        if p.name in H['OFFICIAL_LEGACY']:
            if p.name!=OLD and H['scan_files'](p)!=old[p.name]['versions'][old[p.name]['version']]:
                raise UpdateError('旧兼容公开档案必须与实际发布旧版完全一致')
            continue
        if p.name not in {x['name'] for x in aliases.values()}:
            raise UpdateError('不认识的新版官方ID')
        before=previous['skills'].get(p.name) if previous else None
        skills[p.name]=record(p,p.name,before)
    v2=H['validate_v2']({'schema':2,'project_version':root_version(ROOT),'skills':skills,'aliases':aliases})
    return v1,v2


def load(path,validator):
    return validator(H['parse_json'](path.read_bytes()))


def main():
    parser=argparse.ArgumentParser(description=__doc__);options=parser.add_mutually_exclusive_group();options.add_argument('--check',action='store_true');options.add_argument('--record-release',action='store_true');args=parser.parse_args()
    try:
        old=load(HISTORY,H['validate_manifest'])
        compat=load(COMPAT,H['validate_manifest'])
        prev=load(CANONICAL,H['validate_v2']) if CANONICAL.exists() else None
        v1,v2=build(old,compat,prev)
        history=H['parse_json'](PROJECT_HISTORY.read_bytes()) if PROJECT_HISTORY.exists() else None
        approved_history=release_history(ROOT,v2,v1,history,args.record_release)
        for path,value in [(COMPAT,v1),(CANONICAL,v2),(PROJECT_HISTORY,approved_history)]:
            contents=json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)+'\n'
            if args.check:
                if not path.is_file() or path.read_text(encoding='utf-8')!=contents:raise UpdateError('版本清单需要重建：'+path.name)
            else:path.write_text(contents,encoding='utf-8')
        print('官方12项版本清单与旧自举桥校验通过' if args.check else '两份版本清单已生成')
        return 0
    except (UpdateError,OSError,ValueError,KeyError) as error:
        print(error,file=sys.stderr);return 1
if __name__=='__main__':sys.exit(main())
