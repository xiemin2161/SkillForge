#!/usr/bin/env python3
"""Build and verify MIO v3 release while freezing both public archive generations."""
import argparse,hashlib,json,runpy,sys
from pathlib import Path
from project_version import root_version,version,encoded,snapshot
ROOT=Path(__file__).resolve().parents[1]
H=runpy.run_path(str(ROOT/"skills/mio-skillforge-update/scripts/update.py"))
V1="819a71eef6a649f78a99e9c46968c76741a69b954ea05595c5992f20e49cf59e"
V2="f4c6f2cbaaf25ff1be699b44d8de06aaf367c82d57bd82e5d33a4b714d404703"
RH="8ef23969e2b9328f5a4d92ad54b17a2065a7c97091185827dec8c461c4954599"
LH="fec090b29beb8fe98ceb24c2d2ddcaf5a8c69007b440ceb9822f10bb46ba47e0"
INDEX=ROOT/"manifest-v3.json"; HISTORY=ROOT/"tools/project-releases-v3.json"
def pinned(rel,sha):
    raw=(ROOT/rel).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("禁止重写历史清单："+rel)
    return H["parse_json"](raw)
def v3_snapshot(data):
    return {k:{"version":v["version"],"current_files_sha256":hashlib.sha256(encoded(v["versions"][v["version"]])).hexdigest()} for k,v in data["skills"].items()}
def build(previous,history,record=False):
    v1=H["validate_manifest"](pinned("manifest.json",V1))
    v2=H["validate_v2"](pinned("manifest-v2.json",V2))
    l=pinned("tools/legacy-manifest-v1.json",LH)
    h=pinned("tools/project-releases.json",RH)
    assert set(l["skills"])==H["OFFICIAL_LEGACY"]
    for entry in h["releases"]:
        hist={}
        for n,r in entry["skills"].items():
            x=v1["skills"]["skillforge-update"] if n=="legacy-bootstrap:skillforge-update" else v2["skills"][n]
            hist[n]={"version":r["version"],"current_files_sha256":hashlib.sha256(encoded(x["versions"][r["version"]])).hexdigest()}
        if hist!=entry["skills"]:raise ValueError("旧发行指纹不匹配")
    aliases={};skills={}
    project=root_version(ROOT)
    active={n.removeprefix(H["PREFIX"]) for n in H["canonical_names"](project)}
    names={n for b in active for n in H["all_names"](b)}
    all_paths=set(p.name for p in (ROOT/"skills").iterdir())
    if all_paths!=names:raise ValueError("发现未授权或缺失技能目录")
    for b in sorted(active):
        identities=H["all_names"](b);new=identities[-1]
        archives=((identities[0],v1["skills"][identities[0]]),(identities[1],v2["skills"][identities[1]])) if b in H["OFFICIAL_LEGACY"] else ()
        for n,item in archives:
            actual=H["scan_files"](ROOT/"skills"/n)
            if actual!=item["versions"][item["version"]]:raise ValueError("历史发布包变化："+n)
            aliases[n]={"name":new,"versions":item["versions"],"legacy":item["legacy"]}
        path=ROOT/"skills"/new
        files=H["scan_files"](path);v=H["metadata_version"]((path/"SKILL.md").read_bytes(),new)
        before=previous["skills"].get(new) if previous else None
        records=dict(before["versions"]) if before else {}
        if before and version(v)<version(before["version"]):raise ValueError("MIO 版本不得倒退")
        if v in records and records[v]!=files:raise ValueError("MIO 同一发布版本内容变化："+new)
        records[v]=files
        skills[new]={"version":v,"versions":records,"legacy":[]}
    result=H["validate_v3"]({"schema":3,"project_version":project,"skills":skills,"aliases":aliases,"history":{"manifest.json":V1,"manifest-v2.json":V2}})
    if previous and previous["aliases"]!=aliases:raise ValueError("已公布历史映射变化")
    # Old snapshots remain unchanged in their own file and copied exactly once
    # into the new cross-generation history. Current v3 records bind real files.
    prior=h["releases"]
    if history is None:
        if not record:raise ValueError("需显式记录首个MIO发行")
        history={"schema":1,"releases":prior}
    if set(history)!={"schema","releases"} or history["schema"]!=1 or history["releases"][:len(prior)]!=prior:
        raise ValueError("历史发行记录前缀不一致")
    prev=None
    for entry in history["releases"][len(prior):]:
        if set(entry)!={"version","skills"} or set(entry["skills"])!=H["canonical_names"](entry["version"]):raise ValueError("无效MIO历史快照")
        if not set(entry["skills"]).issubset(skills):raise ValueError("历史技能不能消失")
        if version(entry["version"])<(2,0,0) or prev and (version(entry["version"])<=version(prev["version"]) or entry["skills"]==prev["skills"]):raise ValueError("MIO历史重复/倒退")
        for n,r in entry["skills"].items():
            if set(r)!={"version","current_files_sha256"} or r["version"] not in skills[n]["versions"] or r["current_files_sha256"]!=hashlib.sha256(encoded(skills[n]["versions"][r["version"]])).hexdigest():raise ValueError("历史MIO指纹不符")
            if prev and n in prev["skills"] and version(r["version"])<version(prev["skills"][n]["version"]):raise ValueError("MIO历史技能倒退")
        prev=entry
    current={"version":result["project_version"],"skills":v3_snapshot(result)}
    if prev==current:return result,history
    if prev and (version(current["version"])<=version(prev["version"]) or prev["skills"]==current["skills"]):raise ValueError("项目版本未正确提升")
    if not prev and version(current["version"])<(2,0,0):raise ValueError("首次MIO独立发行不能早于2.0.0")
    if not record:raise ValueError("须显式记录新版发行")
    return result,{"schema":1,"releases":[*history["releases"],current]}
def main():
    a=argparse.ArgumentParser(description=__doc__); g=a.add_mutually_exclusive_group(required=True);g.add_argument("--check",action="store_true");g.add_argument("--record-release",action="store_true");o=a.parse_args()
    previous=H["validate_v3"](H["parse_json"](INDEX.read_bytes())) if INDEX.exists() else None
    history=H["parse_json"](HISTORY.read_bytes()) if HISTORY.exists() else None
    result,history=build(previous,history,o.record_release)
    for p,v in ((INDEX,result),(HISTORY,history)):
        raw=json.dumps(v,ensure_ascii=False,indent=2,sort_keys=True)+"\n"
        if o.check:
            if not p.is_file() or p.read_text()!=raw:raise ValueError("版本清单须重建："+p.name)
        else:p.write_text(raw)
    print(f"MIO canonical {len(result['skills'])}、24 alias 及两代历史清单核验通过")
if __name__=="__main__":
    try:main()
    except (ValueError,OSError,H["UpdateError"],KeyError) as e:print(e,file=sys.stderr);sys.exit(1)
