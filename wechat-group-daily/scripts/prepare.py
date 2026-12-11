"""Build a statistics-based draft for an agent to complete from source messages."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

def timezone_for(name):
    try:return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name=='Asia/Shanghai':return timezone(timedelta(hours=8))
        raise

def report_bounds(archive):
    end=date.fromisoformat(archive['report_date'])
    start=date.fromisoformat(archive.get('report_start',archive['report_date']))
    if start>end:
        raise ValueError('报告开始日期晚于结束日期')
    return start,end


def build(archive):
    day=archive['report_date'];previous=archive['previous_date'];tz=timezone_for(archive['timezone'])
    start,end=report_bounds(archive)
    weekly='report_start' in archive
    active=[];total=[];prev=[];seen_urls=set();failures=[]
    for c in archive['conversations']:
        if c.get('error'):
            failures.append(c['session']['chat']+'：'+c['error']);continue
        for meta in c.get('meta_pages',[]):
            if meta.get('unknown_shards'):failures.append(c['session']['chat']+'：存在未识别的消息分片')
        messages=c.get('messages',[])
        current=[m for m in messages if start<=datetime.fromtimestamp(m['timestamp'],tz).date()<=end]
        prior=[m for m in messages if datetime.fromtimestamp(m['timestamp'],tz).date().isoformat()==previous]
        total.extend(current);prev.extend(prior)
        if not current:continue
        h=Counter(datetime.fromtimestamp(m['timestamp'],tz).hour for m in current)
        urls=[]
        for m in current:
            found=([m['url']] if m.get('url') else [])+re.findall(r'https?://[^\s<>]+',m.get('content',''))
            for url in found:
                if 'support.weixin.qq.com' in url:continue
                seen_urls.add(url)
                if not any(u['url']==url for u in urls):urls.append({'url':url,'title':m.get('content','')[:100]})
        members={}
        for m in current:
            sid=m.get('sender_username')
            if not sid or m.get('type')=='系统':continue
            record=members.setdefault(sid,{'id':sid,'name':'','count':0})
            record['name']=m.get('sender_group_nickname') or m.get('sender') or m.get('sender_contact_display') or sid
            record['count']+=1
        leaderboard=sorted(members.values(),key=lambda item:(-item['count'],item['name'].casefold(),item['id']))
        unidentifiable=sum(1 for m in current if m.get('type')!='系统' and not m.get('sender_username'))
        active.append({'id':c['session']['username'],'name':c['session']['chat'],'count':len(current),
                       'previousCount':len(prior),'hours':[h[i] for i in range(24)],
                       'types':dict(Counter(m['type'] for m in current)),'firstTime':current[0]['time'],
                       'lastTime':current[-1]['time'],'resources':urls,'summary':'','intro':'','topics':[],'limited':False,
                       'activeMemberCount':len(members),'unidentifiedMessageCount':unidentifiable,
                       'leaderboard':leaderboard[:10],'openQuestions':[],'portraits':[]})
    active.sort(key=lambda g:g['count'],reverse=True)
    h=Counter(datetime.fromtimestamp(m['timestamp'],tz).hour for m in total)
    report={'date':day,'previousDate':previous,'timezone':archive['timezone'],
            'generatedAt':datetime.now(tz).isoformat(timespec='seconds'),'collectedAt':archive['collected_at'],
            'totalGroups':len(archive['conversations']) if archive.get('explicit_scope') else archive['groups_in_index'],
            'activeGroups':len(active),'readableReports':0,'totalMessages':len(total),'previousMessages':len(prev),
            'hours':[h[i] for i in range(24)],'types':dict(Counter(m['type'] for m in total)),
            'resourceLinkCount':len(seen_urls),'groups':active,'overview':[],'highlights':[],
            'featured':[],'followups':[],'failures':failures,
            'scopeNote':'依据本机已有消息整理；会话索引的范围不一定包含所有历史群。图片、语音、视频和附件正文以实际解析情况为准。'+(' 读取异常：'+'；'.join(failures) if failures else '')}

    if archive.get('demo') is True:
        report['demo']=True
    if weekly:
        dates=[start+timedelta(days=i) for i in range((end-start).days+1)]
        day_counts=Counter(datetime.fromtimestamp(m['timestamp'],tz).date() for m in total)
        report['period']={
            'start':str(start),'end':str(end),
            'days':[{'date':d.isoformat(),'count':day_counts[d]} for d in dates],
        }
        report['scopeNote']+=' 无本机记录的日期不代表该群未发言。'
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
    archive=json.loads(a.input.read_text(encoding='utf-8-sig'));draft=build(archive)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(draft,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'draft':str(a.output),'groups':draft['activeGroups'],'messages':draft['totalMessages'],'failures':len(draft['failures'])},ensure_ascii=False))
if __name__=='__main__':main()
