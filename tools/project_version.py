"""Verify first and subsequent independent Mivuo project release versions."""
from pathlib import Path
import hashlib,json,re


def encoded(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def version(value):
    if not isinstance(value,str) or not re.fullmatch(r'(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)',value):
        raise ValueError('无效统一三段项目版本')
    return tuple(map(int,value.split('.')))


def root_version(root):
    text=(root/'VERSION').read_text(encoding='utf-8')
    val=text.strip()
    if text!=val+'\n':raise ValueError('VERSION 需单行准确数字及换行')
    version(val)
    readme=(root/'README.md').read_text(encoding='utf-8')
    if re.findall(r'(?m)^\*\*项目版本：V([0-9.]+)\*\* .*$',readme)!=[val]:
        raise ValueError('README统一项目版本不一致')
    return val


def snapshot(v2,compat):
    records={k:{'version':v['version'],'current_files_sha256':hashlib.sha256(encoded(v['versions'][v['version']])).hexdigest()} for k,v in v2['skills'].items()}
    b=compat['skills']['skillforge-update']; records['legacy-bootstrap:skillforge-update']={'version':b['version'],'current_files_sha256':hashlib.sha256(encoded(b['versions'][b['version']])).hexdigest()}
    return records


def release_history(root,v2,compat,history,record=False):
    val=root_version(root)
    if v2['project_version']!=val:raise ValueError('项目清单版本不一致')
    current=snapshot(v2,compat)
    history=history if history is not None else {'schema':1,'releases':[]}
    if not isinstance(history,dict) or set(history)!={'schema','releases'} or history['schema']!=1 or not isinstance(history['releases'],list):raise ValueError('无效项目发行历史')
    releases=history['releases']
    prev=None
    for entry in releases:
        if not isinstance(entry,dict) or set(entry)!={'version','skills'}:raise ValueError('无效项目发行快照')
        v=entry['version'];version(v)
        if prev is None and v!='1.0.0':raise ValueError('项目首次总版本必须保持1.0.0')
        if not isinstance(entry['skills'],dict) or set(entry['skills'])!=set(current):raise ValueError('无效技能发行快照')
        for n,info in entry['skills'].items():
            if not isinstance(n,str) or not isinstance(info,dict) or set(info)!={'version','current_files_sha256'}:raise ValueError('无效历史技能版本')
            version(info['version'])
            if not re.fullmatch('[a-f0-9]{64}',info['current_files_sha256']):raise ValueError('无效历史技能指纹')
        if prev is not None and (version(v)<=version(prev['version']) or prev['skills']==entry['skills']):raise ValueError('重复/倒退/无技能变化发行记录')
        prev=entry
    if not prev:
        if val!='1.0.0':raise ValueError('本项目首个整体版本必须为1.0.0')
        if not record:raise ValueError('需要显式记录首次正式候选发行')
    else:
        if prev['skills']==current:
            if prev['version']!=val:raise ValueError('无技能变化，请勿增加项目版本')
            return history
        if version(val)<=version(prev['version']):raise ValueError('有技能更新，必须提升项目 VERSION')
        if not record:raise ValueError('新版须使用 --record-release 显式记录候选发行批次')
    return {'schema':1,'releases':[*releases,{'version':val,'skills':current}]}
