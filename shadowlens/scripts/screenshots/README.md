# Screenshot harness

Takes full-page screenshots of every dashboard screen (sign-in, Needs attention,
Transcripts, a transcript, Incidents, Usage trends, Findings report, Upload,
Organisation) at 1440 px and 390 px wide. Used to compare the UI before and
after a change (issue #67). No local browser or Node version is needed: it
runs in the official Playwright Docker image.

Screenshots go to `.impeccable/review/<label>/` and are never committed. Each run
also writes `_sheet.png`, a labelled overview of all of them.

## Run

1. Start the app: `docker compose up --build -d` (from `shadowlens/`).
2. Create a temporary admin in the organisation you want to capture:

   ```bash
   export SL_EMAIL=screenshots@example.test
   export SL_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"
   printf '%s\n' "$SL_PASSWORD" | docker compose exec -T backend \
     python -m app.create_admin --email "$SL_EMAIL" --name "Screenshots" \
     --organisation ShadowLens --password-stdin
   ```

3. Capture (from `shadowlens/`):

   ```bash
   docker run --rm --network host --user "$(id -u):$(id -g)" -e HOME=/tmp \
     -v "$PWD":/work -w /work/scripts/screenshots \
     -e SL_EMAIL -e SL_PASSWORD mcr.microsoft.com/playwright:v1.49.1-jammy \
     sh -c "npm i --no-save playwright@1.49.1 >/dev/null && node capture.mjs --label before"
   ```

   `SL_BASE_URL` overrides the default `http://localhost:5173`.

4. Delete the temporary account afterwards:

   ```bash
   docker compose exec -T backend python -c "from app import db; c = db.get_conn(); c.execute('DELETE FROM users WHERE email = ?', ('$SL_EMAIL',)); c.commit()"
   ```
