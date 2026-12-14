#!/usr/bin/env python3
"""Collect links, not judgments or machine-generated holdings. Daily freshness target; twice-daily collection with retries."""
import argparse, concurrent.futures, datetime as dt, hashlib, json, os, re, sys
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from dateutil import parser as dates
ROOT=Path(__file__).resolve().parent
DB=ROOT/'site/radar.json'; UA='LexRadarCivile/1.0 (public index monitor)'
NOW=dt.datetime.now(dt.timezone.utc)
MONTHS={'gennaio':1,'febbraio':2,'marzo':3,'aprile':4,'maggio':5,'giugno':6,'luglio':7,'agosto':8,'settembre':9,'ottobre':10,'novembre':11,'dicembre':12}
EXCLUDE=re.compile(r'\b(penale|penali|reat[oi]|imputat[oi]|stalking|tributari[oaie]|imposte|iva|irpef|fiscali|fiscale|gip|gup|cass\.\s*pen\.|legge di bilancio|disegno di legge|decreto legge|circolare)\b',re.I)
CASS=re.compile(r'\b(?:cassazione|cass\.|corte suprema|sezioni unite)\b|\bcass\.',re.I)
MERIT=re.compile(r'\b(?:tribunale|trib\.|corte (?:d[’\']appello|di appello)|c\.\s*app\.|giudice di pace|g\.d\.p\.)',re.I)
DEC=re.compile(r'\b(?:sentenz[ae]|ordinanz[ae]|decret[oi]|pronunc[ei]|provvediment[oi])\b|\b(?:sent|ord)\.',re.I)
AREAS=[('Famiglia e successioni',r'famiglia|divorz|coniug|succession|ered|affidamento|minori'),('Bancario',r'ban[ck]|fideiussion|mutuo|usura|corrent|finanziament'),('Esecuzioni',r'pignor|esecuzione|esecutiv|precetto|espropriaz'),('Societario e crisi',r'societ|concordato|insolvenza|liquidazione|sovraindebit|impresa|marchio'),('Lavoro e previdenza',r'lavor|previden|pension|licenzi|contribut'),('Processo e giustizia',r'processo|ricorso|appello|notific|giurisdizion|competenza|impugnaz'),('Civile e locazioni',r'locaz|contratt|condomin|risarc|responsabil|propriet|compravend')]
def clean(x):return ' '.join(x.split())
def iso_date(s):
    m=re.search(r'\b(\d{1,2})\s+('+'|'.join(MONTHS)+r')\s+(20\d{2})\b',s,re.I)
    if m:
        try:return dt.date(int(m[3]),MONTHS[m[2].lower()],int(m[1])).isoformat()
        except ValueError:return None
    m=re.search(r'\b(\d{1,2})[/.\-](\d{1,2})[/.\-](20\d{2}|\d{2})\b',s)
    if m:
        try:return dt.date(int(m[3])+ (2000 if len(m[3])==2 else 0),int(m[2]),int(m[1])).isoformat()
        except ValueError:return None
    return None
def canonical(base,href):
    u=urlsplit(urljoin(base,href)); b=urlsplit(base)
    if u.scheme!='https' or (u.hostname or '').removeprefix('www.')!=(b.hostname or '').removeprefix('www.'):return None
    if u.path==b.path and u.query==b.query:return None
    return urlunsplit((u.scheme,u.netloc,u.path,u.query,''))
def classify(s,title,context):
    if EXCLUDE.search(title):return None
    if s['mode']=='cass':return 'Legittimità'
    # Editorial sources need an identifiable judicial reference, not simply the word merito.
    if CASS.search(title):return 'Legittimità'
    if MERIT.search(title):return 'Merito'
    # Context is confined to the closest card, not whole list.
    c=bool(CASS.search(context));m=bool(MERIT.search(context))
    if c!=m and DEC.search(context) and not EXCLUDE.search(context):return 'Legittimità' if c else 'Merito'
    if s['mode']=='impresa' and m and not c:return 'Merito'
    return None
def extract(s,html):
    soup=BeautifulSoup(html,'html.parser'); found={}
    for a in soup.select('a[href]'):
        href=canonical(s['url'],a['href']); title=clean(a.get_text(' ',strip=True));
        if not href:continue
        cass_ref=None;cass_date=None;cass_pub=None
        if s['mode']=='cass':
            if not title.lower().startswith('vai al documento'):continue
            title=re.sub(r'^vai al documento\s*','',title,flags=re.I)
            m=re.search(r'\s+del\s+(\d{1,2}/\d{1,2}/(?:20\d{2}|\d{2}))$',title,re.I)
            if m:cass_pub=iso_date(m[1]);title=title[:m.start()]
            for previous in a.find_all_previous('a',limit=12):
                if canonical(s['url'],previous.get('href',''))==href:
                    t=clean(previous.get_text(' ',strip=True))
                    if re.match(r'^(Sentenza|Ordinanza|Decreto)\b',t,re.I):cass_ref=t;cass_date=iso_date(t);break
            if not cass_ref:continue
        if len(title)<25 or len(title)>400 or title.lower().startswith(('leggi','scopri','visualizza','continua')):continue
        # Accept only content link shapes on institutional and dedicated archives.
        if s['mode']=='cass' and not re.search(r'(?:contentId=|dettaglio)',href,re.I):continue
        if s['mode']=='impresa' and not re.search(r'/sentenz[ae]/',urlsplit(href).path):continue
        # Keep closest useful context; avoid scanning multiple cards at once.
        parent=a.find_parent(['article','li','tr']); context=clean(parent.get_text(' ',strip=True)) if parent else ''
        if len(context)>1200:context=''
        if not context:
            p=a.parent.parent if a.parent and a.parent.parent else a.parent
            c=clean(p.get_text(' ',strip=True)) if p else ''
            if len(c)<=1000:context=c
        kind=classify(s,title,context)
        if not kind:continue
        if s['mode']!='cass' and not (DEC.search(title+' '+context) or s['mode']=='impresa'):continue
        if s['mode']=='cass' and re.search(r'\b(questione|rinvio pregiudiziale)\b',title,re.I) and not DEC.search(title):continue
        if EXCLUDE.search(title):continue
        area=s['area'] or next((label for label,pat in AREAS if re.search(pat,title,re.I)),'Civile generale')
        # Do not mistake source publication date for decision date. Unknown is left blank.
        publication=None;decision=None
        # In a headline the explicit court/date citation is a decision date only if clearly in the same title.
        if (CASS.search(title) or MERIT.search(title)) and DEC.search(title):decision=iso_date(title)
        if s['mode']=='cass':
            publication=cass_pub;decision=cass_date
        # Avoid republishing editorial titles in bulk: retain a short identification label.
        label=title[:145].rstrip();
        if len(title)>145:label+='…'
        ident=hashlib.sha256(href.encode()).hexdigest()[:20]
        ref='Estremi da verificare nella fonte';
        if s['mode']=='cass':ref=cass_ref+' · '+s['name']
        elif s['mode']=='impresa':ref='Scheda dell’archivio di giurisprudenza'
        found[ident]=dict(id=ident,kind=kind,area=area,title=label,ref=ref,summary='',source=s['name'],url=href,status='Segnalazione da verificare',decision_date=decision,published=publication,first_seen=NOW.isoformat(),local=bool(re.search(r'\bLecce\b',title+' '+context,re.I)))
        if len(found)>=25:break
    return list(found.values())
def fetch_source(s):
    session=requests.Session();session.headers['User-Agent']=UA
    base=urlsplit(s['url']);robots=urlunsplit((base.scheme,base.netloc,'/robots.txt','',''))
    try:
        rr=session.get(robots,timeout=(6,12));
        if rr.status_code==200:
            rp=RobotFileParser();rp.parse(rr.text.splitlines());
            if not rp.can_fetch(UA,s['url']):return [],'Esclusa da robots.txt'
        elif rr.status_code not in (404,410):return [],'robots.txt non disponibile; saltata'
        r=session.get(s['url'],timeout=(8,25));r.raise_for_status()
        if len(r.content)>5_000_000:return [],'Risposta troppo grande; saltata'
        items=extract(s,r.text);return items,'OK' if items else 'Nessun link riconosciuto; controllare selettore'
    except requests.RequestException as exc:return [],'Non raggiungibile: '+type(exc).__name__
def due(db, now):
    prev=db.get('last_attempt')
    if not prev:return True
    health=db.get('health',[])
    partial=not health or any(x.get('status')!='OK' for x in health)
    return now-dt.datetime.fromisoformat(prev)>=dt.timedelta(hours=5 if partial else 11)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--force',action='store_true');args=ap.parse_args()
    db=json.loads(DB.read_text());sources=json.loads((ROOT/'sources.json').read_text());prev=db.get('last_attempt')
    if not args.force and not due(db,NOW):print('Ciclo non ancora dovuto');return
    current={x['id']:x for x in db['items']};health=[];success=0;added=0
    auto=[s for s in sources if s['mode']!='manual']
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for s,(items,status) in zip(auto,pool.map(fetch_source,auto)):
            health.append(dict(name=s['name'],status=status,count=len(items)))
            if status=='OK':success+=1
            for x in items:
                if x['id'] not in current:current[x['id']]=x;added+=1
    db.update(last_attempt=NOW.isoformat(),sources=sources,health=health,last_coverage={'successful':success,'total':len(auto),'new':added},items=sorted(current.values(),key=lambda x:x.get('published') or x.get('first_seen') or x.get('decision_date') or '',reverse=True))
    if success:db['last_success']=NOW.isoformat()
    if success==len(auto) and success:db['last_complete']=NOW.isoformat()
    temp=DB.with_suffix('.tmp');temp.write_text(json.dumps(db,ensure_ascii=False,indent=2));os.replace(temp,DB)
    print(f'{success}/{len(auto)} fonti con risultati; {added} nuove segnalazioni; {len(current)} in archivio')
    if not success:print('::warning::Nessuna fonte ha restituito risultati: archivio precedente conservato')
if __name__=='__main__':main()
