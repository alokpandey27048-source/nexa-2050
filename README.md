# NEXA 2050 (demo bank, no real money)

## Upload and deploy
1. Extract the zip. Upload ALL files and folders (static, templates, app.py ...) to the GitHub repo and commit.
2. Render redeploys automatically. Start command stays: gunicorn app:app --workers 1 --threads 4

## Render > Environment
- SECRET_KEY: long random text
- ADMIN_PASSWORD: 10+ characters (admin portal: your-site/admin)
- DATABASE_URL (recommended): free Neon PostgreSQL link. Without it accounts are erased on redeploy or restart.
- GEMINI_API_KEY (recommended, has a free tier): all-round AI chat (banking first, plus studies, writing, coding, general questions) in any language, AI ticket replies, more site languages.
  Get it from Google AI Studio (aistudio.google.com) > Get API key. On the free tier Google may use chats to improve its products.
- GEMINI_MODEL (optional): defaults to gemini-3.5-flash-lite
- ANTHROPIC_API_KEY (optional, paid): alternative to Gemini
- Without any key the built-in helper answers common banking questions in English, Hindi and Hinglish.
- RESEND_API_KEY and OWNER_EMAIL (optional): support requests also arrive by email

## Control chain
Owner (`/owner`) controls admins. Admins (`/admin`) control customers.
- Owner > Admins: add an admin (name, user ID, password), switch off, set a new password or delete.
- An added admin logs in on `/admin` with user ID and password. Changes apply to them at once.
- The main admin logs in on `/admin` with the user ID left empty and `ADMIN_PASSWORD`.
- Only the owner and the main admin can download the backup.

## Owner panel
Open `/owner`. Set `OWNER_PASSWORD` on the server first (10+ characters, different from `ADMIN_PASSWORD`).
