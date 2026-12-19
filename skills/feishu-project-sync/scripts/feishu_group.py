"""Read-only discovery of shared project links. Run on demand."""
import sys, json, os, re, subprocess, tempfile
from pathlib import Path

# An installed entry must never pick up another customer's working directory.
installation = next((p for p in Path(__file__).resolve().parents
                     if p.name == "ts-skills" and p.parent.name == ".local"), None)
if installation:
    ROOT = installation.parent.parent
else:
    ROOT = next((p for p in (Path.cwd(), *Path.cwd().parents)
                 if (p / "feishu.json").is_file()), None)
if ROOT is None:
    raise SystemExit("Missing feishu.json in this project")
os.umask(0o077)

config = json.loads((ROOT / "feishu.json").read_text())
GROUPS = tuple(g["name"] for g in config["groups"])
if (config.get("readonly") is not True or not GROUPS or
        any(not isinstance(g,str) or not g.strip() for g in GROUPS)
        or len(set(GROUPS)) != len(GROUPS)):
    raise SystemExit("Check readonly and unique group names")
GROUP = GROUPS[0]
INDEX = ROOT / ".local/feishu/group-links.json"
URL = re.compile(r'https://[a-zA-Z0-9-]+\.(?:feishu\.cn|larksuite\.com)/(?:wiki|docx?|sheets|base|mindnotes|slides|file)/[A-Za-z0-9]+')

def pages(command, *args):
    seen = set()
    cursor = []
    while True:
        p = subprocess.run([ROOT/'scripts/lark-cli','im',command,'--as','user',
                            '--page-size','50',*args,*cursor],
                           capture_output=True, text=True, timeout=90)
        response = json.loads(p.stdout or p.stderr)
        if p.returncode or response.get('ok') is False:
            raise SystemExit(response.get('error',{}).get('message','飞书请求失败'))
        data = response.get('data',response)
        rows = next((data[k] for k in ('items','chats','messages','results') if isinstance(data.get(k),list)),None)
        if rows is None:
            raise SystemExit('请核对返回字段 '+str(list(data)))
        yield from rows
        if not data.get('has_more'):
            return
        token = data.get('page_token') or data.get('next_page_token')
        if not token or token in seen:
            raise SystemExit('分页异常，未更新索引')
        seen.add(token)
        cursor = ['--page-token',token]

def collect(rows, chat):
    links = set()
    for row in rows:
        if row.get('chat_id',chat) != chat:
            raise SystemExit('群标识不匹配')
        links.update(URL.findall(json.dumps(row,ensure_ascii=False).replace(r'\/','/')))
    return links

def metadata(*args):
    p = subprocess.run([ROOT/'scripts/lark-cli', *args, '--as','user'],
                       capture_output=True,text=True,timeout=30)
    if p.returncode:
        return {}
    return json.loads(p.stdout).get('data',{})

def titles_for(links):
    titles, direct = {}, {}
    for url in sorted(links):
        kind, token = url.split('/')[-2:]
        if kind == 'wiki':
            node = metadata('wiki','spaces','get_node','--params',json.dumps({'token':token})).get('node',{})
            if node.get('title'):
                titles[url] = node['title']
        elif kind in ('base','sheets','docx','doc','file','slides','mindnotes'):
            direct[token] = (url,{'base':'bitable','sheets':'sheet','mindnotes':'mindnote'}.get(kind,kind))
    docs = [dict(doc_token=t,doc_type=v[1]) for t,v in direct.items()]
    for start in range(0,len(docs),100):
        data = metadata('drive','metas','batch_query','--data',json.dumps({'request_docs':docs[start:start+100]}))
        for m in data.get('metas') or []:
            if m.get('doc_token') in direct and m.get('title'):
                titles[direct[m['doc_token']][0]] = m['title']
    return titles

def scan(name, pinned):
    ids = {r['chat_id'] for r in pages('+chat-search','--query',name) if r.get('name') == name}
    if len(ids)!=1 or (pinned and pinned not in ids):
        raise SystemExit(name+' 无唯一匹配或群 ID 改变，停止')
    chat = ids.pop()
    urls = collect(pages('+messages-search','--chat-id',chat,
                   '--include-attachment-type','link','--no-reactions'),chat)
    if not urls:
        raise SystemExit(name+' 未提取到链接，保留原索引')
    return chat, urls

def main():
    from concurrent.futures import ThreadPoolExecutor
    INDEX.parent.mkdir(parents=True,exist_ok=True)
    old = json.loads(INDEX.read_text()) if INDEX.exists() else {}
    pins = old.get('chat_ids',{GROUP:old.get('chat_id')})
    if old and set(pins) != set(GROUPS):
        raise SystemExit("Group list changed. Archive the old index before reindexing.")
    with ThreadPoolExecutor(2) as pool:
        jobs = {g:pool.submit(scan,g,pins.get(g)) for g in GROUPS}
        results = {g:j.result() for g,j in jobs.items()}
    ids = {g:r[0] for g,r in results.items()}
    keys = old.get('tokens',{})
    canonical = {}
    sources = old.get('sources',{u:[GROUP] for u in old.get('links',[])})
    previous = set()
    found = set()
    def register(url, groups):
        token = url.split('/')[-1]
        if '/wiki/' in url:
            if url not in keys or '--refresh-titles' in sys.argv:
                node = metadata('wiki','spaces','get_node','--params',json.dumps({'token':token})).get('node',{})
                if node.get('obj_token'):
                    keys[url] = node['obj_token']
                else:
                    print('知识库节点解析失败，按链接去重')
            token = keys.get(url,url)
        target = canonical.setdefault(token,url)
        sources[target] = sorted(set(sources.get(target,[])) | set(groups))
        return target
    for u in old.get('links',[]):
        previous.add(register(u,sources[u]))
    for g,(_,urls) in results.items():
        print(g,len(urls))
        for u in sorted(urls):
            found.add(register(u,[g]))
    links = sorted(previous|found)
    sources = {u:sources[u] for u in links}
    titles = {u:t for u,t in old.get('titles',{}).items() if u in sources}
    titles.update(titles_for((previous|found)-titles.keys() if '--refresh-titles' not in sys.argv else previous|found))
    print('已识别标题',len(titles))
    with tempfile.NamedTemporaryFile('w',dir=INDEX.parent,delete=False) as f:
        json.dump(dict(chat_ids=ids,titles=titles,links=links,sources=sources,tokens=keys),f,indent=2,sort_keys=True,ensure_ascii=False)
    os.replace(f.name,INDEX)
    print('本次发现',len(found),'新增',len(found-previous),'累计',len(previous|found))

    if '--find' in sys.argv:
        keyword = sys.argv[sys.argv.index('--find')+1].casefold()
        for url,title in titles.items():
            if keyword in title.casefold():
                print(' / '.join(sources[url]),json.dumps(title,ensure_ascii=False),url)

if __name__=='__main__':
    main()
