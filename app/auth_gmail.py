from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from pathlib import Path
import os
import sqlite3

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]

CREDENTIALS_FILE = Path('/credentials/client_secret_185654323324-hjd9atmg2m5364s884emcnktvgk91r31.apps.googleusercontent.com.json')
profile_id = os.environ.get('PROFILE_ID')
if not profile_id or not profile_id.isdecimal():
    raise SystemExit('Indica un PROFILE_ID numérico para conectar Gmail a un perfil privado.')
with sqlite3.connect('/data/profiles.db') as db:
    if not db.execute('SELECT 1 FROM profiles WHERE id=? AND active=1 AND admin=0', (int(profile_id),)).fetchone():
        raise SystemExit('El perfil indicado no existe o no es un perfil privado activo.')
os.umask(0o077)

flow = InstalledAppFlow.from_client_secrets_file(
    CREDENTIALS_FILE,
    SCOPES
)

oauth_port = int(os.environ.get('GMAIL_OAUTH_PORT', '0'))
creds = flow.run_local_server(
    host='localhost',
    bind_addr='0.0.0.0' if oauth_port else None,
    port=oauth_port,
    open_browser=not oauth_port,
    access_type="offline",
    prompt="consent"
)
gmail_address = build('gmail', 'v1', credentials=creds).users().getProfile(userId='me').execute()['emailAddress']

token_path = Path('/data/profiles') / profile_id / 'token.json'
token_path.parent.mkdir(parents=True, exist_ok=True)
with token_path.open('w') as token:
    token.write(creds.to_json())
token_path.chmod(0o600)

print(f'Gmail conectado: {gmail_address}')

