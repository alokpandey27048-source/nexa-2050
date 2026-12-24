# NEXA 2050 (demo bank, no real money)

## Upload and deploy
1. Extract the zip. Upload ALL files and folders (static, templates, app.py ...) to the GitHub repo and commit.
2. Render redeploys automatically. Start command stays: gunicorn app:app --workers 1 --threads 4

## Render > Environment
- SECRET_KEY: long random text
- ADMIN_PASSWORD: 10+ characters (admin portal: your-site/admin)
- DATABASE_URL (recommended): free Neon PostgreSQL link. Without it accounts are erased on redeploy or restart.
- ANTHROPIC_API_KEY (optional, paid): real AI answers in any language, AI ticket replies, more site languages
- RESEND_API_KEY and OWNER_EMAIL (optional): support requests also arrive by email
