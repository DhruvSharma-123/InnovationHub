"""GramPath local demonstration server. Python standard library only."""
import json, os, re, sqlite3
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlsplit
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
DB = Path(os.environ.get('GRAMPATH_DB', ROOT / 'data' / 'grampath.sqlite3'))
CATALOG = json.loads((ROOT / 'data/catalog.json').read_text(encoding='utf-8'))
GUIDANCE = [
 ('verify|authentic|genuine|सत्यापन|असली|verify document', 'A scan cannot establish authenticity. Check the issuing authority or an authorized DigiLocker workflow.', 'स्कैन से प्रमाणपत्र की असलियत साबित नहीं होती। जारीकर्ता या अधिकृत DigiLocker सेवा से जाँच करें।', 'https://www.digilocker.gov.in/'),
 ('income|certificate|domicile|आय|इनकम|सर्टिफिकेट|प्रमाण', 'Check your state e-District instructions for the required documents, fees and application process. GramPath processing times are practice estimates.', 'आय या निवास प्रमाणपत्र के लिए राज्य की e-District सेवा पर दस्तावेज़ और आवेदन प्रक्रिया देखें। डेमो का समय वास्तविक सरकारी समय नहीं है।', 'https://services.india.gov.in/service/detail/uttar-pradesh-e-district-services'),
 ('payment|pay|dbt|bank|money|पेमेंट|भुगतान|पैसे', 'Check the official scholarship and payment status, then contact the authorized bank or scheme helpdesk if needed. Never share OTPs or passwords.', 'आधिकारिक पोर्टल पर भुगतान स्थिति देखें। जरूरत हो तो बैंक या योजना हेल्पडेस्क से संपर्क करें। OTP साझा न करें।', 'https://pfms.nic.in/'),
 ('offline|internet|इंटरनेट|नेट', 'Previously loaded guidance and checklists can work offline. Live government checks require connectivity.', 'सेव की गई जानकारी ऑफलाइन देख सकते हैं। सरकारी स्थिति की जाँच के लिए इंटरनेट चाहिए।', 'https://www.myscheme.gov.in/'),
 ('help|office|csc|centre|center|केंद्र|सहायता', 'Use Local Assistance to search for nearby CSCs. Confirm services, fees and hours before visiting.', 'स्थानीय सहायता से नजदीकी CSC खोजें। जाने से पहले सेवा और समय की पुष्टि करें।', 'https://www.myscheme.gov.in/'),
 ('eligibility|eligible|scheme|scholarship|योग्यता|छात्रवृत्ति', 'Use Eligibility Check to try the practice rules. Actual eligibility depends on the official notice, not this demo.', 'योग्यता जाँच में अभ्यास नियम देखें। वास्तविक पात्रता आधिकारिक सूचना पर निर्भर है।', 'https://scholarships.gov.in/'),
 ('photo|scan|blur|image|फोटो|स्कैन', 'Use Document Lab for a local resolution, brightness and contrast check. It does not read text or verify authenticity.', 'Document Lab में फोटो की गुणवत्ता जाँचें। यह प्रमाणपत्र सत्यापन या OCR नहीं करता।', 'https://www.digilocker.gov.in/'),
]
@contextmanager
def database():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con: yield con
    finally: con.close()

def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with database() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS schemes(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS guidance(id INTEGER PRIMARY KEY, keywords TEXT, english TEXT, hindi TEXT, source TEXT);
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, state TEXT NOT NULL, updated TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS eligibility_checks(id INTEGER PRIMARY KEY, session_id TEXT, scheme TEXT, eligible INTEGER, checked TEXT DEFAULT CURRENT_TIMESTAMP);''')
        for s in CATALOG['schemes']: c.execute('INSERT OR IGNORE INTO schemes VALUES (?,?)',(s['id'],json.dumps(s)))
        for k,v in CATALOG['docs'].items(): c.execute('INSERT OR IGNORE INTO documents VALUES (?,?)',(k,json.dumps(v)))
        for i,g in enumerate(GUIDANCE,1): c.execute('INSERT OR IGNORE INTO guidance VALUES (?,?,?,?,?)',(i,*g))

def catalog(c):
    return {'schemes':[json.loads(r['data']) for r in c.execute('SELECT data FROM schemes ORDER BY rowid')], 'docs':{r['id']:json.loads(r['data']) for r in c.execute('SELECT * FROM documents')}}

def clean_state(p,cat):
    if p.get('scheme') not in [s['id'] for s in cat['schemes']]: raise ValueError('Unknown scheme')
    d=p.get('docStatus'); pay=p.get('pay')
    if not isinstance(d,dict) or set(d)!=set(cat['docs']) or any(v not in ('ready','missing','processing') for v in d.values()): raise ValueError('Invalid checklist')
    if pay not in ('dbt','pending','rejected','unknown'): raise ValueError('Invalid payment case')
    return {'scheme':p['scheme'],'docStatus':d,'pay':pay}

def eligibility(p,cat):
    s=next((x for x in cat['schemes'] if x['id']==p.get('scheme')),None)
    if not s: raise ValueError('Unknown scheme')
    income,marks=p.get('income'),p.get('marks')
    if type(income) not in (int,float) or type(marks) not in (int,float) or not 0<=income<=100000000 or not 0<=marks<=100: raise ValueError('Invalid income or marks')
    if p.get('state') not in ('UP','OTHER') or p.get('level') not in ('ug','pg','diploma','class11_12','training'): raise ValueError('Invalid profile')
    r=s['rules']; checks=[{'label':'Residence','pass':r['state']=='ANY' or r['state']==p['state'],'detail':'Practice residence: '+r['state']},{'label':'Education level','pass':p['level'] in r['levels'],'detail':'Allowed levels: '+', '.join(r['levels'])},{'label':'Family income','pass':income<=r['max_income'],'detail':f"Practice limit: ₹{r['max_income']:,}"},{'label':'Previous marks','pass':marks>=r['min_marks'],'detail':f"Practice minimum: {r['min_marks']}%"}]
    return {'eligible':all(x['pass'] for x in checks),'checks':checks,'source':s['source'],'mode':'SQLite practice rules · not official eligibility'}

def guide(c,p,cat):
    q=p.get('question','')
    if not isinstance(q,str) or not 1<=len(q.strip())<=400: raise ValueError('Enter a question of 1–400 characters')
    q=q.lower(); hi=bool(re.search('[\u0900-\u097f]',q))
    if re.search('deadline|last date|late|समय|डेडलाइन|अंतिम तारीख',q):
        s=next((x for x in cat['schemes'] if x['id']==p.get('scheme')),cat['schemes'][0]); d=p.get('docStatus',{}); d=d if isinstance(d,dict) else {}; pending=[k for k in s['required'] if d.get(k)!='ready']; critical=max((cat['docs'][k]['days'][1]+(0 if d.get(k)=='processing' else 2) for k in pending),default=0)
        answer=f"Practice deadline: {s['deadline']} days. Missing/in-progress documents: {len(pending)}. Estimated critical path: {critical} days. Confirm real dates on the official portal."
        if hi: answer=f"अभ्यास समय सीमा: {s['deadline']} दिन। बाकी दस्तावेज़: {len(pending)}। अनुमानित तैयारी: {critical} दिन। वास्तविक तारीख आधिकारिक पोर्टल पर देखें।"
        return {'answer':answer,'source':s['source']}
    for row in c.execute('SELECT * FROM guidance ORDER BY id'):
        if any(k in q for k in row['keywords'].split('|')): return {'answer':row['hindi' if hi else 'english'],'source':row['source']}
    return {'answer':'इस प्रश्न का प्रमाणित उत्तर उपलब्ध नहीं है। आधिकारिक पोर्टल देखें।' if hi else 'No matching guidance is available. Try a question about eligibility, certificates, deadlines or payment. Check the official portal.','source':'https://www.myscheme.gov.in/'}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/'public'),**kw)
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        super().end_headers()
    def reply(self,obj,status=200):
        b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if urlsplit(self.path).path.startswith('/api/'): self.handle_api('GET')
        else: super().do_GET()
    def do_POST(self): self.handle_api('POST')
    def do_PUT(self): self.handle_api('PUT')
    def handle_api(self,method):
        route=urlsplit(self.path).path; sid=self.headers.get('X-Gram-Session','')
        if not re.fullmatch('[a-f0-9]{32}',sid): return self.reply({'error':'Invalid session'},400)
        try:
            p={}
            if method!='GET':
                if self.headers.get_content_type()!='application/json': raise ValueError('Expected JSON')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=16384: raise ValueError('Invalid body size')
                p=json.loads(self.rfile.read(n))
                if not isinstance(p,dict): raise ValueError('Expected an object')
            with database() as c:
                cat=catalog(c)
                if (method,route)==('GET','/api/catalog'): out=cat
                elif (method,route)==('GET','/api/state'):
                    r=c.execute('SELECT state FROM sessions WHERE id=?',(sid,)).fetchone(); out={'state':json.loads(r['state']) if r else None}
                elif (method,route)==('PUT','/api/state'):
                    v=clean_state(p,cat); c.execute('INSERT INTO sessions(id,state) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state,updated=CURRENT_TIMESTAMP',(sid,json.dumps(v))); out={'saved':True}
                elif (method,route)==('POST','/api/eligibility'):
                    out=eligibility(p,cat); c.execute('INSERT INTO eligibility_checks(session_id,scheme,eligible) VALUES (?,?,?)',(sid,p['scheme'],int(out['eligible'])))
                elif (method,route)==('POST','/api/guide'): out=guide(c,p,cat)
                elif (method,route)==('GET','/api/database'):
                    r=c.execute('SELECT updated FROM sessions WHERE id=?',(sid,)).fetchone(); out={'schemes':len(cat['schemes']),'documents':len(cat['docs']),'guidance':c.execute('SELECT count(*) FROM guidance').fetchone()[0],'saved':bool(r),'updated':r['updated'] if r else None,'checks':c.execute('SELECT count(*) FROM eligibility_checks WHERE session_id=?',(sid,)).fetchone()[0],'database':DB.name}
                else: return self.reply({'error':'Not found'},404)
            self.reply(out)
        except (ValueError,TypeError,KeyError) as e: self.reply({'error':str(e)},400)
        except sqlite3.Error: self.reply({'error':'Database unavailable'},503)

if __name__=='__main__':
    init_db(); port=int(os.environ.get('PORT','8000')); print(f'GramPath AI running at http://localhost:{port}',flush=True); ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
