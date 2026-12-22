"""Safe launcher: only starts PostgreSQL mode when the database address is configured (.env.supabase.postgres)."""
import argparse,os,subprocess,sys
from urllib.parse import urlsplit
from pathlib import Path
root=Path(__file__).resolve().parent

KEY_NAMES=('SUPABASE_SECRET_KEY','SUPABASE_SERVICE_ROLE_KEY','BM_STORAGE_ENDPOINT','BM_STORAGE_BUCKET','BM_STORAGE_KEY_ID',
           'BM_STORAGE_SECRET','BM_STORAGE_REGION')

def home_keys_file():
    """Keys kept outside the app folder, so a new version (unzipped to a new folder) still has them."""
    return Path(os.environ.get('BM_KEYS_FILE') or (Path.home()/'.boilermech'/'keys.env'))

def _read_keys(file):
    out={}
    try:text=Path(file).read_text(encoding='utf-8-sig')
    except OSError:return out
    for raw in text.splitlines():
        line=raw.strip()
        if '=' in line and not line.startswith('#'):
            k,v=line.split('=',1);k=k.strip();v=v.strip().strip('"').strip("'")
            if k in KEY_NAMES and v:out[k]=v
    return out

def load_keys(files):
    """Keys from the app's .env files win; anything missing comes from the remembered copy in the user's home folder.
    Whatever the app files hold is remembered for the next version. Returns where each key came from."""
    found={}
    for f in files:
        for k,v in _read_keys(f).items():found.setdefault(k,v)
    home=home_keys_file();saved=_read_keys(home)
    merged=dict(saved);merged.update(found)
    if found and merged!=saved:
        try:
            home.parent.mkdir(parents=True,exist_ok=True)
            tmp=home.with_name(home.name+'.tmp')
            tmp.write_text('# BoilerMech keys remembered from the app folder (keep private, do not share)\n'
                           +''.join(f'{k}={merged[k]}\n' for k in KEY_NAMES if k in merged),encoding='utf-8')
            try:os.chmod(tmp,0o600)
            except OSError:pass
            tmp.replace(home)
        except OSError:pass
    src={}
    for k,v in merged.items():
        if k not in os.environ:os.environ[k]=v;src[k]='app folder' if k in found else 'remembered copy'
    return src

# 1C57c: settings files that follow the user from one version folder to the next.
ENV_FILES=('.env.postgres','.env.supabase.postgres','.env.ai')
# A filled-in example file stands in for its real file (people often type their settings straight into the example).
EXAMPLE_FOR={'.env.ai.example':('.env.ai',),'.env.postgres.example':('.env.postgres','.env.supabase.postgres'),
             '.env.supabase.postgres.example':('.env.supabase.postgres',)}
_MAIN_KEYS=('BOILERMECH_DATABASE_URL','ANTHROPIC_API_KEY','GEMINI_API_KEY')

def _text(p):
    try:return Path(p).read_text(encoding='utf-8-sig')
    except OSError:return ''

def env_filled(text):
    """True when the text sets a real database address or AI key (not an empty or placeholder value)."""
    for raw in text.splitlines():
        line=raw.strip()
        if line.startswith('#') or '=' not in line:continue
        k,v=line.split('=',1);v=v.strip().strip('"').strip("'")
        if k.strip() in _MAIN_KEYS and v and not any(t in v for t in ('CHANGE_','YOUR_','<','...')):return True
    return False

def _put(p,text):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_name(p.name+'.tmp');tmp.write_text(text,encoding='utf-8')
    try:os.chmod(tmp,0o600)
    except OSError:pass
    tmp.replace(p)

def settle_env_files(app=None,home=None):
    """Puts the settings where the program reads them, so a new version needs no copying by hand:
    1) a filled-in example file (newer than its real file, or the real file missing/empty) becomes the real file;
    2) a real file that is missing comes from the copy remembered in the home folder (~/.boilermech);
    3) every filled real file is remembered there for the next version. Returns a list of what was done."""
    if os.environ.get('BM_HOSTED')=='1' or os.environ.get('VERCEL'):return []
    app=Path(app or root);home=Path(home or home_keys_file().parent);done=[]
    try:
        for ex,targets in EXAMPLE_FOR.items():
            et=_text(app/ex)
            if not env_filled(et):continue
            for t in targets:
                tp=app/t;tt=_text(tp)
                if tt==et:continue
                if not env_filled(tt) or (app/ex).stat().st_mtime>tp.stat().st_mtime:
                    _put(tp,et);done.append(f'{t} ← {ex}')
        for n in ENV_FILES:
            p=app/n;saved=home/('app'+n);pt=_text(p)
            if env_filled(pt):
                if _text(saved)!=pt:_put(saved,pt)
            elif n=='.env.postgres' and env_filled(_text(app/'.env.supabase.postgres')):continue   # 1C97: one database file is enough
            elif env_filled(_text(saved)):
                _put(p,_text(saved));done.append(f'{n} ← remembered copy')
    except OSError as e:
        done.append(f'settings files: {e.__class__.__name__}')
    return done

def _check_supabase(dsn):
    resolved=urlsplit(dsn)
    if not resolved.hostname or not (resolved.hostname.endswith('.supabase.com') or resolved.hostname.endswith('.supabase.co')):
        raise SystemExit('SUPABASE-ONLY: Active connection must use an official Supabase PostgreSQL host. Local database is blocked.')
    if resolved.path.lstrip('/')!='postgres':
        raise SystemExit('SUPABASE-ONLY: Database name must be postgres.')
    return resolved

def load_config():
    path=root/'.env.postgres'
    if not path.exists() and (root/'.env.supabase.postgres').exists():path=root/'.env.supabase.postgres'   # 1C97: .env.postgres is no longer needed
    if not path.exists() and os.environ.get('BOILERMECH_DATABASE_URL','').startswith(('postgresql://','postgres://')):
        # 1C23 hosting (Vercel, Docker): no .env files — the settings come from the host's environment variables
        dsn=os.environ['BOILERMECH_DATABASE_URL'].strip()
        if 'CHANGE_' in dsn or 'YOUR_' in dsn:raise SystemExit('Configure BOILERMECH_DATABASE_URL first')
        resolved=_check_supabase(dsn)
        print(f'ACTIVE DATABASE: {resolved.hostname}:{resolved.port or 5432}/{resolved.path.lstrip("/")} (SUPABASE-ONLY, from environment variables)')
        return dsn
    if not path.exists():raise SystemExit('Missing .env.supabase.postgres: copy .env.supabase.postgres.example to that name and fill in the database address (or set BOILERMECH_DATABASE_URL in the environment)')
    data={}
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        line=raw.strip()
        if not line or line.startswith('#'):continue
        if '=' not in line:raise SystemExit('Invalid line in '+path.name)
        k,v=line.split('=',1);data[k.strip()]=v.strip()
    dsn=data.get('BOILERMECH_DATABASE_URL','')
    if not dsn.startswith(('postgresql://','postgres://')) or 'CHANGE_' in dsn or 'CHANGE_' in data.get('POSTGRES_PASSWORD',''):
        raise SystemExit('Fill in BOILERMECH_DATABASE_URL in '+path.name+' first')
    resolved=urlsplit(dsn)
    expected_path=root/'.env.supabase.postgres'
    if not expected_path.exists():
        raise SystemExit('SUPABASE-ONLY: Missing .env.supabase.postgres; cannot confirm target')
    expected=''
    for raw in expected_path.read_text(encoding='utf-8-sig').splitlines():
        if raw.strip().startswith('BOILERMECH_DATABASE_URL='):
            expected=raw.split('=',1)[1].strip()
    try:
        exp=urlsplit(expected)
        if not (resolved.hostname==exp.hostname and resolved.port==exp.port and
                resolved.username==exp.username and resolved.path==exp.path):
            raise SystemExit('SUPABASE-ONLY: .env.postgres and .env.supabase.postgres target different databases')
    except ValueError:
        raise SystemExit('Invalid .env.supabase.postgres connection URL')
    if not resolved.hostname or not (resolved.hostname.endswith('.supabase.com') or resolved.hostname.endswith('.supabase.co')):
        raise SystemExit('SUPABASE-ONLY: Active connection must use an official Supabase PostgreSQL host. Local database is blocked.')
    if resolved.path.lstrip('/')!='postgres':
        raise SystemExit('SUPABASE-ONLY: Database name must be postgres.')
    print(f'ACTIVE DATABASE: {resolved.hostname}:{resolved.port or 5432}/{resolved.path.lstrip("/")} (SUPABASE-ONLY)')
    os.environ['BOILERMECH_DATABASE_URL']=dsn
    # V139B: optional deployment settings (BM_HOST, BM_PORT, BM_ALLOWED_ORIGINS, BM_TRUST_PROXY, BM_SECURE_COOKIES).
    for k,v in data.items():
        if k.startswith('BM_') and k not in os.environ:os.environ[k]=v
    # V1C22 / V1C23: the Supabase secret key and the cloud file storage (Cloudflare R2) keys
    load_keys([expected_path,path])
    return dsn

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=('check','serve','import-lcl2026'))
    action=parser.parse_args().action
    for line in settle_env_files():print('[Startup] Settings:',line,flush=True)
    load_config()
    if action=='check':
        import psycopg
        with psycopg.connect(os.environ['BOILERMECH_DATABASE_URL'],connect_timeout=8) as cx:
            print('PostgreSQL connection OK:',cx.execute('SELECT current_database()').fetchone()[0])
    elif action=='import-lcl2026':
        # V157A: create the LCL 2026 Excel quotations that are not in Supabase yet (never overwrites).
        subprocess.run([sys.executable,'-u',str(root/'backend'/'quotation_lcl2026_import.py')],check=True,cwd=root)
    else:
        import psycopg
        print('[Startup] Configuration validated. Starting server and checking PostgreSQL schema…',flush=True)
        # server.py validates four required tables before accepting HTTP traffic.
        # Avoid an additional redundant cloud database round-trip here.
        if os.environ.get('BM_HOSTED')=='1':   # 1C26 cloud container: the server takes the launcher's place (gets SIGTERM itself)
            os.chdir(root);os.execv(sys.executable,[sys.executable,'-u','server.py'])
        subprocess.run([sys.executable,'-u','server.py'],check=True,cwd=root)
