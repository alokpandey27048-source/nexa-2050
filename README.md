# NEXA 2050 (Educational demo bank — asli paisa nahi)

## Computer par chalao
    pip install -r requirements.txt
    python app.py        # http://localhost:5000
Admin ke liye pehle ADMIN_PASSWORD (10+ characters) set karo.
Linux/Mac:  export ADMIN_PASSWORD='apna-lamba-password'
PowerShell: $env:ADMIN_PASSWORD='apna-lamba-password'

## Render par deploy (GPT wale bank se alag naya repo)
1. github.com par naya khali repo banao: nexa-2050
2. Zip extract karo, us folder me terminal kholo:
       git init
       git add .
       git commit -m "nexa 2050"
       git branch -M main
       git remote add origin https://github.com/USERNAME/nexa-2050.git
       git push -u origin main
3. Render > New > Web Service > repo chuno
   Build: pip install -r requirements.txt
   Start: gunicorn app:app --workers 1 --threads 4
4. Environment me SECRET_KEY (lamba random text), ADMIN_PASSWORD (10+).
   AI ke liye ANTHROPIC_API_KEY (optional, paid). Bina key ke FAQ bot chalega.

Note: Render free plan par SQLite data restart ya redeploy par mit jata hai.

## Optional settings (Render > Environment)
- DATABASE_URL: naya Neon PostgreSQL database (HASDEO wala mat lagao). Isse data permanent rahta hai.
- RESEND_API_KEY + OWNER_EMAIL: support email (OWNER_EMAIL = Resend account wala email).
- ANTHROPIC_API_KEY: asli AI jawab (paid).
