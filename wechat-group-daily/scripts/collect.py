"""Collect two calendar days of local WeChat group messages through wx-cli."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, time, timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def cli(args):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date',required=True,type=date.fromisoformat)
    p.add_argument('--work-dir',required=True,type=Path)
    p.add_argument('--wx',default=shutil.which('wx') or str(Path(os.environ.get('LOCALAPPDATA',''))/'wx-cli/wx.exe'))
    p.add_argument('--chat',action='append',default=[],help='Exact group name or group ID; repeatable')
    p.add_argument('--timezone',default='Asia/Shanghai')
    return p.parse_args(args)


def main(argv=None):
    a=cli(argv)
    try: tz=ZoneInfo(a.timezone)
    except ZoneInfoNotFoundError:
        if a.timezone!='Asia/Shanghai':raise
        from datetime import timezone
        tz=timezone(timedelta(hours=8))
    target=a.date; prior=target-timedelta(days=1); end=target+timedelta(days=1)
    lower=int(datetime.combine(prior,time.min,tzinfo=tz).timestamp())
    upper=int(datetime.combine(end,time.min,tzinfo=tz).timestamp())
    a.work_dir.mkdir(parents=True,exist_ok=True)
    if not Path(a.wx).is_file() and not shutil.which(a.wx):raise RuntimeError('wx CLI 不存在：'+a.wx)

    def query(label,args):
        out=a.work_dir/(label+'.json'); err=a.work_dir/(label+'.stderr.txt')
        with out.open('wb') as f,err.open('wb') as e:
            p=subprocess.run([a.wx,*args,'--with-meta','--json'],stdin=subprocess.DEVNULL,stdout=f,stderr=e,
                             close_fds=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=240)
        if p.returncode:raise RuntimeError(err.read_text(encoding='utf-8',errors='replace')[-1200:])
        return json.loads(out.read_text(encoding='utf-8-sig'))

    index=query('sessions',['sessions','-n','10000'])
    groups=[s for s in index.get('sessions',[]) if s.get('is_group') or s.get('chat_type')=='group']
    selected=[s for s in groups if s.get('timestamp',0)>=lower]
    if a.chat:
        selected=[]
        for query_name in a.chat:
            hits=[s for s in groups if query_name in (s.get('chat'),s.get('username'))]
            if len(hits)!=1:raise RuntimeError(f'群名称或 ID 无法唯一匹配：{query_name}（{len(hits)} 个）')
            if hits[0] not in selected:selected.append(hits[0])

    def collect(item):
        i,s=item;rows={};metas=[];offset=0
        try:
            while True:
                page=query(f'group-{i:03d}-{offset}',['history',s['username'],'--since',str(prior),
                           '--until',str(target),'-n','5000','--offset',str(offset)])
                if page.get('username')!=s['username']:raise RuntimeError('结果群 ID 不匹配')
                metas.append(page.get('meta',{}));messages=page['messages']
                for m in messages:
                    ts=int(m['timestamp'])
                    if lower<=ts<upper:rows[(ts,m['local_id'],m.get('sender_username',''))]=m
                if len(messages)<5000:break
                offset+=5000
            return {'session':s,'messages':sorted(rows.values(),key=lambda m:(m['timestamp'],m['local_id'])),
                    'meta_pages':metas,'days':dict(Counter(datetime.fromtimestamp(m['timestamp'],tz).date().isoformat() for m in rows.values()))}
        except Exception as e:return {'session':s,'error':str(e),'meta_pages':metas}

    results=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for f in as_completed([pool.submit(collect,x) for x in enumerate(selected)]):
            c=f.result();results.append(c)
            print(json.dumps({'chat':c['session']['chat'],'days':c.get('days',{}),'error':c.get('error')},ensure_ascii=False),flush=True)
    data={'report_date':str(target),'previous_date':str(prior),'timezone':a.timezone,
          'collected_at':datetime.now(tz).isoformat(timespec='seconds'),
          'groups_in_index':len(groups),'queried_groups':len(selected),'explicit_scope':bool(a.chat),
          'session_meta':index.get('meta',{}),'conversations':results,'session_index':groups}
    path=a.work_dir/'messages.json';path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'archive':str(path),'groups_in_index':len(groups),'queried':len(selected),
          'errors':sum('error' in c for c in results)},ensure_ascii=False))

if __name__=='__main__':main()
