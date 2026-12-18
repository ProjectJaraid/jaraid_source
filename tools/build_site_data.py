#!/usr/bin/env python3
"""Build the data files of the Jarāʾid website from the TEI master and authority files.

Usage: build_site_data.py MASTER.xml AUTHORITY.xml OUTDIR [COMMIT]

Writes OUTDIR/periodicals.json, names.json, meta.json and updates the English
part of OUTDIR/content.json (introduction, credits, copyright, bibliography,
abbreviation legends). The Arabic texts and the Remarks pages in content.json
are not in the master and are kept as they are.
Standard library only. Run by the GitHub Action in ProjectJaraid/jaraid_source.
"""
import re,json,html,os,sys,datetime,collections as C,unicodedata as U
from xml.etree import ElementTree as E
T='{http://www.tei-c.org/ns/1.0}';X='{http://www.w3.org/XML/1998/namespace}'
MASTER,AUTH,OUT=sys.argv[1:4];COMMIT=sys.argv[4] if len(sys.argv)>4 else ''
t=E.parse(MASTER).getroot()
au=E.parse(AUTH).getroot()
ws=lambda s:re.sub(r'\s+',' ',s)
tx=lambda e:ws(''.join(e.itertext())).strip()
AR=re.compile('[\u0600-\u06ff]')
def segs(c):
    o=[]
    def w(e):
        if e.text:o.append(e.text)
        for x in e:
            if not isinstance(x.tag,str):pass
            elif x.tag==T+'ref' and re.match('https?:|#t1r',x.get('target') or ''):
                u=re.sub(r'^https?:(?=https?:)','',x.get('target'));o.append([tx(x),u])
            else:w(x)
            if x.tail:o.append(x.tail)
    w(c);r=[]
    for s in o:
        if isinstance(s,str) and r and isinstance(r[-1],str):r[-1]+=s
        else:r.append(s)
    r=[ws(s) if isinstance(s,str) else s for s in r]
    if r and isinstance(r[0],str):r[0]=r[0].lstrip(' ,')
    if r and isinstance(r[-1],str):r[-1]=r[-1].rstrip()
    r=[s for s in r if s];return r
K={'p':('persName','pers','6','11','person'),'l':('placeName','place','5','12','place'),'o':('orgName','org','6','11','org')}
auth={}
for k,(nm,u,_,_,tag) in K.items():
    for p in au.iter(T+tag):
        ids=[i.text for i in p.findall(T+'idno') if i.get('type')=='jaraid']
        N=[(n.get(X+'lang'),tx(n)) for n in p.findall(T+nm) if n.get('type')!='flattened' and tx(n)]
        for i in ids:
            d={'n':N,'i':{i.get('type'):i.text for i in p.findall(T+'idno')}}
            g=p.find('.//'+T+'geo')
            if g is not None and g.text:d['g']=[round(float(x),3) for x in re.split(r'[,\s]+',g.text.strip())[:2]]
            auth[k,i]=d
rows=[(r.get(X+'id'),{c.get('n'):c for c in r.findall(T+'cell')},r) for r in t.iter(T+'row') if r.get('role')!='label']
def idn(e,u):
    m=re.search(r'jaraid:%s:(\d+)'%u,e.get('ref')or'');return m and m[1]
ent={};rel={k:C.defaultdict(list) for k in K}
fix=lambda s:s.rstrip(',').replace("Tawfīq 'Azzūz",'Tawfīq ʿAzzūz')
for k,(nm,u,a,b,_) in K.items():
    by={};sp=C.defaultdict(C.Counter);ar=C.defaultdict(C.Counter);nn=0
    for i,c,_ in rows:
        for e in c[a].iter(T+nm):
            if idn(e,u) and tx(e):by.setdefault(fix(tx(e)),idn(e,u))
    for i,c,_ in rows:
        for e in c[b].iter(T+nm):
            if idn(e,u) and AR.search(tx(e)):ar[idn(e,u)][tx(e)]+=1
        A=[e for e in c[a].iter(T+nm) if not idn(e,u)];B=[tx(e) for e in c[b].iter(T+nm) if not idn(e,u) and AR.search(tx(e))]
        for e in c[a].iter(T+nm):
            s=fix(tx(e))
            if not s or s=='?':continue
            if k=='l' and s.endswith('?') and s[:-1] in by:s=s[:-1]
            if s not in by:nn+=1;by[s]='n%d'%nn
            q=by[s];sp[q][s]+=1
            if not idn(e,u) and len(A)==len(B)==1:ar[q][B[0]]+=0
            if q not in rel[k][i]:rel[k][i].append(q)
    for q,c in sp.items():
        v=sorted(c,key=lambda s:(-c[s],'?' in s,'=' in s,len(s),s));d={'n':v[0]}
        D=auth.get((k,q))
        if not D and k!='l':
            D=next((x for (kk,_),x in auth.items() if kk==k and any(y==v[0] for _,y in x['n'])),None)
        arn=ar[q].most_common(1)[0][0] if ar[q] else next((y for l,y in D['n'] if l=='ar'),None) if D else None
        if arn and AR.search(arn):d['a']=arn
        al=[s for s in v[1:]]
        if D:
            al+=[y for l,y in D['n'] if y not in (v[0],arn) and y not in al]
            for z,w in(('viaf','V'),('geon','G')):
                if D['i'].get(z):d[w]=D['i'][z]
            if D.get('g'):d['g']=D['g']
        if v[1:]:d['v']=v[1:]
        if al:d['x']=list(dict.fromkeys(al))
        ent[k+q]=d
leg=next(d for d in t.iter(T+'div') if d.get(X+'id')=='dAbbr');H={}
for p in leg.iter(T+'p'):
    h=p.get(X+'id')
    if h:H[h]={'n':tx(next(p.iter(T+'abbr'))),'e':tx(next(p.iter(T+'expan')))}
rec=[];bad=0
MON='January February March April May June July August September October November December'.split()
for i,c,r in rows:
    d=next(c['1'].iter(T+'date'),None);g=lambda d,*a:next((d.get(x) for x in a if d is not None and d.get(x)),'')
    k1=g(d,'when','notBefore','notAfter','from');shown=re.search(r'1[789]\d\d',tx(c['1']))
    y=int(shown[0]) if shown else int(k1[:4])
    if not k1.startswith(str(y)):k1=str(y)+k1[4:] if k1[4:] else str(y);bad+=1
    if d is not None and d.get('notBefore') and not d.get('when'):k1=d.get('notBefore')[:7]
    e=next(c['3'].iter(T+'date'),None)
    o={'i':int(i[3:]),'y':y,'k':k1,'d':tx(c['1']),'t':tx(c['4'])}
    D2=tx(c['2'])
    m=re.fullmatch(r'([A-Za-z]+)/(\d+)',D2)
    if m:D2=m[2]+' '+m[1]
    if D2:o['m']=D2
    if tx(c['3']):o['e']=tx(c['3'])
    A=tx(c['10'])
    if AR.search(A):o['a']=A
    for k in K:
        if rel[k][i]:o[k]=rel[k][i]
    o['P']=tx(c['6']);o['L']=tx(c['5'])
    for z,n in(('c','7'),('s','8'),('h','9')):
        s=segs(c[n])
        if s:o[z]=s
    for z,n in(('Q','11'),('M','12')):
        if AR.search(tx(c[n])):o[z]=tx(c[n])
    hh=[]
    for q in c['9'].iter(T+'rs'):
        h=(q.get('ref')or'')[1:];h={'hUCH':'hCh'}.get(h,h)
        if h in H and h not in hh:hh.append(h)
    if hh:o['b']=[h[1:] for h in hh]
    if any(x.get('target','').startswith('http') for x in c['9'].iter(T+'ref')):o['w']=1
    lg=list(dict.fromkeys({'colloquial Arabic':'Colloquial Arabic'}.get(tx(x),tx(x)) for x in c['7'].iter(T+'lang')))
    if lg:o['g']=lg
    rec.append({k:v for k,v in o.items() if v not in('',None)})
js=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'))

js=lambda x:json.dumps(x,ensure_ascii=False,separators=(',',':'))
os.makedirs(OUT,exist_ok=True)
def put(f,s):
    open(os.path.join(OUT,f),'w',encoding='utf-8').write(s)
put('periodicals.json','[\n'+',\n'.join(map(js,rec))+'\n]')
out=[dict(id=k,**v) for k,v in ent.items()]+[dict(id='h'+k[1:],**v) for k,v in H.items()]
put('names.json','[\n'+',\n'.join(map(js,out))+'\n]')
# ---- texts from the master's front and back matter
D={d.get(X+'id'):d for d in t.iter(T+'div') if d.get(X+'id')}
esc=lambda s:html.escape(re.sub(r'\s+',' ',s or ''),quote=False)
def inl(e):
    o=esc(e.text)
    for x in e:
        g=x.tag.replace(T,'');a=inl(x)
        if g=='ref':
            u=x.get('target','');lab=a.strip() or esc(u)
            o+=f'<a href="{html.escape(u)}" target="_blank" rel="noopener">{lab}</a>' if u.startswith('http') else lab
        elif g=='hi' and 'italic' in (x.get('rend') or ''):o+='<i>'+a+'</i>'
        elif g=='lb':o+='<br>'
        elif g=='note':o+=a
        else:o+=a
        o+=esc(x.tail)
    return o
def blk(d,lvl=3):
    o=''
    for x in d:
        g=x.tag.replace(T,'')
        if g=='head':o+=f'<h{lvl}>{inl(x).strip()}</h{lvl}>'
        elif g in('p','note'):
            c=x.find(T+'choice')
            if c is not None:o+=f'<p class="ab"><b>{inl(c.find(T+"abbr")).strip()}</b> <span>{inl(c.find(T+"expan")).strip()}</span></p>'
            else:o+=f'<p>{inl(x).strip()}</p>'
        elif g=='list':o+='<ul>'+''.join(f'<li>{inl(i).strip()}</li>' for i in x.findall(T+'item'))+'</ul>'
        elif g=='div':o+=blk(x,lvl+(0 if x.get(X+'id') in('dMajS','dMinS','dCat') else 1))
    return o
ti=D['dTitle'];hs=ti.findall(T+'head');ps=ti.findall(T+'p')
en={'credits':''.join(f'<p>{inl(p).strip()}</p>' for p in ps),
'intro':''.join(f'<section id="{i}">'+blk(D[i])+'</section>' for i in['dIntro','dVersionHist','dTrans','dPer','dDef','dAvail','dFut','dRef']),
'copyright':blk(D['dCopyright']),'biblio':blk(D['dBibl'],2),'legend':blk(D['dAgLeg']),'links':blk(D['dLinks'])}

cp=os.path.join(OUT,'content.json')
old=json.load(open(cp,encoding='utf-8')) if os.path.exists(cp) else {'en':{},'ar':{}}
old['en'].update(en)
put('content.json',json.dumps(old,ensure_ascii=False))
put('meta.json',js({'built':datetime.date.today().isoformat(),'commit':COMMIT[:7],'n':len(rec)}))
print('periodicals',len(rec),'names',len(out))
