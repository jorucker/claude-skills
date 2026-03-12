---
name: push-to-prod
description: Commit and push metascroll changes to main so Vercel auto-deploys. Use when the user says "ship it", "push to prod", "deploy", or "push changes".
allowed-tools:
  - Bash
---

# Push to Production — Metascroll

Vercel auto-deploys on every push to `main`. Run these steps in order.

## Step 1 — Set git identity

```bash
git config user.email "38536863+distortion2112@users.noreply.github.com"
git config user.name "distortion2112"
```

Required every time — wrong identity (e.g. work email) blocks Vercel's author check.

## Step 2 — Quality gates

```bash
npm run build && npm run typecheck
```

Fix any errors before proceeding.

## Step 3 — Commit and push

```bash
git add <files>
git commit -m "type(scope): description

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
git push
```

## Step 4 — Confirm deploy

Check that Vercel picks it up:
```bash
sleep 10 && curl -s -o /dev/null -w "%{http_code}" https://metascroll.vercel.app
```

Should return 200. Full deploy takes ~45 seconds.

## Notes

- `main` → production at metascroll.vercel.app
- Feature branches → auto preview URL on push
- If deploy fails, check commit author email matches distortion2112's GitHub account
