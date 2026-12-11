"""Validate editorial content against a local archive and render the daily report."""
import argparse
from datetime import datetime
import html as html_lib
import json
import re
from pathlib import Path
import sys
from urllib.parse import unquote
from prepare import build, report_bounds, timezone_for
from weekly_images import export_weekly_images
from avatars import load_local_avatars, visible_member_ids

SKILL=Path(__file__).resolve().parent.parent

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',required=True,type=Path);p.add_argument('--draft',required=True,type=Path)
    p.add_argument('--output-dir',required=True,type=Path)
    p.add_argument('--wx-config', type=Path, help='wx-cli configuration to use for local avatars')
    p.add_argument('--no-avatars', action='store_true', help='Omit local WeChat avatar images')
    p.add_argument('--no-long-images', action='store_true', help='In range mode, only render HTML and Markdown')
    p.add_argument('--browser-executable', type=Path, help='Installed browser for weekly long images')
    a=p.parse_args()
    archive=json.loads(a.archive.read_text(encoding='utf-8-sig'));draft=json.loads(a.draft.read_text(encoding='utf-8-sig'))
    derived=build(archive);tz=timezone_for(archive['timezone']);day=archive['report_date']
    start,end=report_bounds(archive)
    weekly='period' in derived
    def in_period(message):
        return start<=datetime.fromtimestamp(message['timestamp'],tz).date()<=end
    period_label=f'{start:%Y-%m-%d} 至 {end:%Y-%m-%d}' if weekly else day
    report_name='微信群聊周报' if weekly else '微信群聊日报'
    overview_label='本周概况' if weekly else '今日概况'
    highlights_label='本周要点' if weekly else '今日要点'
    if draft.get('date')!=day or draft.get('period')!=derived.get('period'):
        raise ValueError('报告日期范围或逐日统计与实际数据不一致，请重新运行 prepare.py')
    if not derived['groups']:raise ValueError('指定日期没有读到群消息；不能生成空报告')
    if not draft.get('overview'):raise ValueError('请先填写跨群今日概况')
    editor={g['id']:g for g in draft['groups']}
    if set(editor)!={g['id'] for g in derived['groups']}:raise ValueError('草稿群列表与真实数据不一致')
    index={}
    for c in archive['conversations']:
        gid=c['session']['username']
        for m in c.get('messages',[]):
            if not in_period(m):continue
            key=(gid,m['local_id'],m['time'])
            index.setdefault(key,[]).append((c['session']['chat'],m))
    def source(ref):
        key=(ref.get('groupId'),ref.get('localId'),ref.get('time'))
        found=index.get(key,[])
        if len(found)!=1:raise ValueError(f'来源无法唯一定位：{key}')
        chat,m=found[0]
        text=m['content'].split('\n  ↳')[0]
        sender=m.get('sender','')
        if weekly:
            decoded=html_lib.unescape(text).lstrip()
            if decoded.startswith(('<?xml','<msg','<appmsg')) or re.search(r'(?i)\b(aeskey|cdnvideourl)=',decoded):
                text='[结构化附件未解析]'
            else:
                text=re.sub(r'https?://\S+','[外链省略]',text)
                text=re.sub(r'\b(?:1[3-9]\d{9}|\d{15,})\b','[敏感信息省略]',text)
            if '邀请加入' in sender:
                sender='群友'
        return {'chat':chat,'groupId':key[0],'localId':key[1],'time':m['time'],
                'sender':sender,'senderId':m.get('sender_username',''),'text':text[:1400]}
    def topic(t):
        if not t.get('title') or not t.get('text') or not t.get('sources'):raise ValueError('每个主题需要标题、摘要和至少一条来源')
        return {**t,'sources':[source(s) for s in t['sources']]}
    for g in derived['groups']:
        edit=editor[g['id']]
        if not edit.get('summary') or not edit.get('intro') or not edit.get('topics'):raise ValueError('群摘要未完成：'+g['name'])
        g.update(summary=edit['summary'],intro=edit['intro'],limited=bool(edit.get('limited')),topics=[topic(t) for t in edit['topics']])
        for field in ('featureHeadline', 'featureStory'):
            if isinstance(edit.get(field), str) and edit[field].strip():
                g[field] = edit[field].strip()
        g['openQuestions']=[topic(t) for t in edit.get('openQuestions',[])]
        g['portraits']=[]
        known={m.get('sender_username'):m for c in archive['conversations'] if c['session']['username']==g['id'] for m in c.get('messages',[]) if m.get('sender_username') and in_period(m)}
        for person in edit.get('portraits',[]):
            pid=person.get('senderId');items=person.get('contributions',[])
            if pid not in known or not items:raise ValueError('群友画像需要当日真实发送者和贡献：'+str(pid))
            if any(not item.get('text') or not item.get('sources') for item in items):raise ValueError('每条群友贡献需要文字和消息来源')
            contributions=[]
            for item in items:
                matched=[source(s) for s in item['sources']]
                if any(s['groupId']!=g['id'] for s in matched) or not any(s['senderId']==pid for s in matched):
                    raise ValueError('群友贡献需要该成员在本群的原消息：'+pid)
                contributions.append({'text':item['text'],'sources':matched})
            m=known[pid]
            g['portraits'].append({'senderId':pid,'name':m.get('sender_group_nickname') or m.get('sender') or m.get('sender_contact_display') or pid,
                                   'role':person.get('role',''),'contributions':contributions})
    derived['readableReports']=sum(not g['limited'] for g in derived['groups'])
    derived['overview']=draft['overview']
    derived['highlights']=[topic(t) for t in draft.get('highlights',[])]
    derived['followups']=[topic(t) for t in draft.get('followups',[])]
    derived['featured']=[]
    for item in draft.get('featured',[]):
        if not item.get('title') or not item.get('source'):raise ValueError('资源需要标题和消息来源')
        s=source(item['source']);r={**item,'chat':s['chat'],'source':s}
        if r.get('url') and (not r['url'].startswith(('http://','https://')) or r['url'] not in s['text']):
            # Link URLs can be in wx JSON's separate `url` field.
            m=index[(s['groupId'],s['localId'],s['time'])][0][1]
            if r['url']!=m.get('url') and r['url'] not in unquote(m.get('content','')):
                raise ValueError('资源网址未在原消息中找到：'+r['url'])
        derived['featured'].append(r)
    members = visible_member_ids(derived['groups'])
    avatars, avatar_status = ({}, 'disabled') if a.no_avatars or weekly else load_local_avatars(members, a.wx_config)
    derived['localAvatars'] = avatars
    derived['generatedAt']=datetime.now(tz).isoformat(timespec='seconds')
    if draft.get('scopeNote'):derived['scopeNote']+=' '+draft['scopeNote']
    template=(SKILL/'assets/reader.html').read_text(encoding='utf-8')
    data=json.dumps(derived,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    html=template.replace('__DAILY_DATA__',data).replace(
        '<title>微信群聊日报 · 2026-11-26</title>',
        f'<title>{report_name} · {period_label}</title>',
    ).replace('<span class="datebadge">昨日</span>',f'<span class="datebadge">{"周报" if weekly else "日报"}</span>')
    out=a.output_dir;out.mkdir(parents=True,exist_ok=True)
    stem=f'{report_name}_{start}_至_{end}' if weekly else f'{report_name}_{day}'
    if weekly and len(derived['groups'])==1:
        group_name=re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',derived['groups'][0]['name']).strip(' .')[:60]
        if group_name:stem=f'{group_name}_{stem}'
    html_path=out/f'{stem}.html';html_path.write_text(html,encoding='utf-8')
    def sources(items):
        if weekly:
            return '来源：'+'；'.join(f"{s['time']} / {s['sender']}" for s in items)
        return '来源：'+'；'.join(f"{s['chat']} / {s['time']} / {s['sender']} / 消息 {s['localId']}" for s in items)
    lines=[f'# {report_name}｜{period_label}',f"{derived['activeGroups']} 个群 · {derived['totalMessages']:,} 条消息",'', f'## {overview_label}','']
    for v in derived['overview']:lines.extend([v,''])
    lines.extend([f'## {highlights_label}',''])
    for t in derived['highlights']:lines.extend(['### '+t['title'],'',t['text'],'',sources(t['sources']),''])
    lines.extend(['## 资源与资料',''])
    for r in derived['featured']:lines.append('- '+(f"[{r['title']}]({r['url']})" if r.get('url') else r['title'])+'｜'+r['chat']+(('｜'+r['note']) if r.get('note') else ''))
    lines.extend(['','## 单群周报' if weekly else '## 单群日报',''])
    for g in derived['groups']:
        lines.extend([f"### {g['name']}｜{g['count']} 条",'',g['intro'],''])
        for t in g['topics']:lines.extend(['#### '+t['title'],'',t['text'],'',sources(t['sources']),''])
        if g['openQuestions']:
            lines.extend(['#### 待解决',''])
            for t in g['openQuestions']:lines.extend([f"- **{t['title']}**：{t['text']}",f"  {sources(t['sources'])}"])
        if g['leaderboard']:
            lines.extend(['','#### 发言排行（可识别成员）',''])
            for i,member in enumerate(g['leaderboard'],1):lines.append(f"{i}. {member['name']}：{member['count']} 条")
        if g['portraits']:
            lines.extend(['','#### 群友画像',''])
            for person in g['portraits']:
                lines.extend([f"**{person['name']}**"+(f"｜{person['role']}" if person['role'] else ''),''])
                for item in person['contributions']:lines.extend(['- '+item['text'],f"  {sources(item['sources'])}"])
                lines.append('')
    lines.extend(['## 后续关注',''])
    for t in derived['followups']:lines.extend([f"- **{t['title']}**：{t['text']}",f"  {sources(t['sources'])}"])
    lines.extend(['','---','',derived['scopeNote'],f"数据读取时间：{derived['collectedAt']}"])
    md=out/f'{stem}.md';md.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    images=export_weekly_images(html_path,derived['groups'],out,a.browser_executable) if weekly and not a.no_long_images else []
    print(json.dumps({'html':str(html_path),'markdown':str(md),'groups':derived['activeGroups'],'messages':derived['totalMessages'], 'long_images':[str(p) for p in images], 'avatars': {'matched': len(avatars), 'members': len(members), 'status': avatar_status}},ensure_ascii=False))
if __name__=='__main__':main()
