"""Conservative deterministic transformations. Decline ambiguous instructions."""
import re
from fractions import Fraction

DIGITS='零一二三四五六七八九'
CN='[零一二三四五六七八九十两]{1,3}'
NUM=r'[+-]?(?:\d{1,14}(?:\.\d{1,12})?|\.\d{1,12})'
UNIT={'毫米':1,'厘米':10,'分米':100,'米':1000,'千米':1000000,'公里':1000000,
      'mm':1,'cm':10,'dm':100,'m':1000,'km':1000000}
PAT=re.compile(rf'{CN}分之{CN}|{NUM}\s*/\s*{NUM}|{NUM}(?:\s*(?:{"|".join(UNIT)}|%))?')

def small(n):
    if n.isdigit():return int(n)
    n=n.replace('两','二')
    if n in DIGITS and len(n)==1:return DIGITS.index(n)
    if not re.fullmatch('[一二三四五六七八九]?十[一二三四五六七八九]?',n):raise ValueError
    a,b=n.split('十')
    return 10*(DIGITS.index(a) if a else 1)+DIGITS.index(b)

def quantity(raw):
    s=''.join(raw.split())
    if '分之' in s:
        d,n=s.split('分之')
        return 'number',Fraction(small(n),small(d))
    if '/' in s:
        n,d=s.split('/')
        return 'number',Fraction(n)/Fraction(d)
    if s.endswith('%'):return 'number',Fraction(s[:-1])/100
    for u in UNIT:
        if s.endswith(u):return 'length',Fraction(s[:-len(u)])*UNIT[u]
    return 'number',Fraction(s)

def transform(text):
    if len(text)>650 or re.search('不要(?!改字|改变原文|改动原字)|不用|请勿|禁止|解释|过程|示例|如何|为什么|代码|去重|JSON|表格|转换成|统一成|换算成|绝对值|保留.*小数',text,re.I):return
    if re.search('倒序|逆序|反转|倒过来',text) and not re.search('从大|从小|排序|按词|按单词',text):
        pieces=re.findall('[“「"]([一-鿿a-zA-Z0-9]{2,120})[”」"]',text)
        if len(pieces)==1 and re.search('字|字符|重排|倒过来',text) and not re.search('逗号|分号|顿号|换行|原样输出|去掉',text):
            if re.search('倒序的含义|什么意思|是否|判断|回文|写成诗',text):return
            sep=' ' if '空格' in text else ''
            if re.search('两个空格|不加空格|没有空格',text):return
            return sep.join(reversed(pieces[0]))
    if '拼音' in text and '首字母' in text and '空格' in text and '排序' in text and '倒序' not in text:
        return initials(text)
    desc=re.search('降序|递减|大到小|长到短|高到低|多到少|大至小|长至短',text)
    asc=re.search('升序|递增|小到大|短到长|低到高|少到多|小至大|短至长',text)
    if bool(desc)==bool(asc):return
    if '空格' in text:sep=' '
    elif '顿号' in text:sep='、'
    elif '换行' in text or '每行' in text:sep='\n'
    elif '逗号' in text:sep=',' if '英文' in text else '，'
    elif '小于号' in text and asc:sep='<'
    elif '大于号' in text and desc:sep='>'
    else:return
    books=re.findall(r'《([^》]+)》\s*(\d+)页',text)
    if books and '书名' in text and len(books)==text.count('《')>=2:
        return sep.join(b for b,n in sorted(books,key=lambda t:int(t[1]),reverse=bool(desc)))
    matches=list(PAT.finditer(text))
    if not 2<=len(matches)<=64:return
    if any(not re.fullmatch(r'[、,，;；\s]+',text[a.end():b.start()]) for a,b in zip(matches,matches[1:])):return
    if re.search(r'[\d./一二三四五六七八九十百千万分之负−]$',text[:matches[0].start()]):return
    if re.match(r'[\d./a-zA-Z%千米厘毫分克斤元岁年月日点时吨秒]',text[matches[-1].end():]):return
    fields=[m[0] for m in matches]
    try:values=[quantity(x) for x in fields]
    except (ZeroDivisionError,ValueError):return
    if len({v[0] for v in values})!=1:return
    return sep.join(x for _,x in sorted(zip(values,fields),key=lambda pair:pair[0][1],reverse=bool(desc)))

def initials(text):
    import json,subprocess
    from pathlib import Path
    tool=Path(__file__).resolve().parents[1]/'MacOS/Embed'
    groups=re.findall('[“「"]([一-鿿、，, ]+)[”」"]',text)
    if len(groups)!=1 or not tool.is_file():return
    words=re.split('[、，, ]+',groups[0].strip())
    if not 2<=len(words)<=50 or not all(words):return
    try:
        result=subprocess.run([str(tool),'--pinyin'],input=json.dumps(words).encode(),capture_output=True,timeout=3,check=True)
        keys=json.loads(result.stdout)
        if len(keys)!=len(words) or not all(re.match('[a-z]',k) for k in keys):return
        return ' '.join(w for k,w in sorted(zip(keys,words),key=lambda x:x[0][0],reverse=bool(re.search('降序|从后到前',text))))
    except (OSError,ValueError,subprocess.SubprocessError):return
