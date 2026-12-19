"""Project-local, versioned installs. No edits to existing project instructions."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

SRC = Path(__file__).resolve().parents[1]
VERSION = (SRC / 'VERSION').read_text().strip()
PIN = 'ed1250820a5838b150a94488a8ecde50a0bdf009'
NAMES = ['figma-design-sync','feishu-project-sync']
OFFICIAL = ['lark-'+s for s in 'shared doc wiki drive base sheets markdown'.split()]

def run(*cmd):
    subprocess.run(cmd,check=True)

def main(action):
    p = argparse.ArgumentParser()
    p.add_argument('--project',type=Path,required=True)
    a = p.parse_args()
    root = a.project.resolve(strict=True)
    if not root.is_dir() or root == SRC:
        p.error('Choose an existing target project')
    base = root/'.local/ts-skills'
    active = base/'current'
    for folder in ['.local','.local/ts-skills','.agents','.agents/skills','scripts']:
        if (root/folder).is_symlink():
            sys.exit('Unexpected symlink: '+folder)
    links = {root/'.agents/skills'/n:active/n for n in NAMES+OFFICIAL}
    for n,script in zip(NAMES,['figma_design.py','feishu_group.py']):
        links[root/'scripts'/script]=active/n/'scripts'/script
    links[root/'scripts/lark-cli']=active/'node_modules/@larksuite/cli/bin/lark-cli'
    targets = {k:os.path.relpath(v,k.parent) for k,v in links.items()}
    for path,target in targets.items():
        if os.path.lexists(path) and (not path.is_symlink() or os.readlink(path)!=target):
            sys.exit('Conflict, left unchanged: '+str(path))
    if active.is_symlink():
        if active.resolve().parent != base:
            sys.exit('Invalid current version')
    elif active.exists():
        sys.exit('Unexpected current path')
    if action=='uninstall':
        for path in links:
            if path.is_symlink():
                path.unlink()
        if active.is_symlink():
            active.unlink()
        print('Removed managed links. Retained versions, configuration and cache.')
        return
    if action=='doctor':
        missing=[str(k) for k in links if not k.exists()]
        missing += [x for x in ['codex','curl','git','npm'] if not shutil.which(x)]
        missing += [x for x in ['feishu.json','figma.json'] if not (root/x).is_file()]
        if missing:
            sys.exit('Missing: '+', '.join(missing))
        print('Installed',active.resolve().name)
        run(root/'scripts/lark-cli','--version')
        run('codex','--version')
        return
    os.umask(0o077)
    base.mkdir(parents=True,exist_ok=True)
    files=sorted(f for f in (SRC/'skills').rglob('*') if f.suffix in ('.py','.md'))
    digest=hashlib.sha256(Path(__file__).read_bytes())
    for f in files:
        digest.update(str(f.relative_to(SRC)).encode())
        digest.update(f.read_bytes())
    dest=base/(VERSION+'-'+digest.hexdigest()[:12])
    if dest.is_symlink():
        sys.exit('Invalid release directory')
    if active.is_symlink() and active.resolve()!=dest and action!='update':
        sys.exit('Use update.py to change versions')
    if not dest.exists():
        import tempfile
        with tempfile.TemporaryDirectory(dir=base) as tmp:
            stage=Path(tmp)/'release'
            for f in files:
                out=stage/f.relative_to(SRC/'skills')
                out.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(f,out)
            run('npm','install','--no-audit','--no-fund','--prefix',stage,'@larksuite/cli@1.0.101')
            upstream=Path(tmp)/'cli'
            run('git','clone','-q','--depth=1','--branch','v1.0.101','https://github.com/larksuite/cli.git',upstream)
            if subprocess.check_output(['git','-C',upstream,'rev-parse','HEAD'],text=True).strip()!=PIN:
                sys.exit('Unexpected upstream revision')
            for n in OFFICIAL:
                shutil.copytree(upstream/'skills'/n,stage/n)
            shutil.copyfile(upstream/'LICENSE',stage/'LICENSE-lark')
            run(stage/'node_modules/@larksuite/cli/bin/lark-cli','--version')
            stage.rename(dest)
    for k,target in targets.items():
        k.parent.mkdir(parents=True,exist_ok=True)
        if not k.is_symlink():
            k.symlink_to(target)
    next_link=base/('next-'+str(os.getpid()))
    next_link.symlink_to(dest.name)
    next_link.replace(active)
    print('Active',dest.name)

if __name__=='__main__':
    main(Path(sys.argv[0]).stem)
