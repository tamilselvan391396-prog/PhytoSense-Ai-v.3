# PhytoSense AI — DeepSeek plant disease edition

A mobile-friendly plant-photo screening app for farmers. This version removes all audio recording and sound analysis. It uses DeepSeek Vision (`deepseek-flash`) to inspect a plant image and return:

- likely crop and disease/disorder name, with uncertainty and alternative causes
- visible symptom evidence
- practical first steps / remedies
- cautious Tamil traditional and botanical crop practices where relevant
- prevention guidance and follow-up checks
- optional location-aware general guidance (village/town/district or approximate GPS)

**Important:** this is an AI screening tool, not a laboratory diagnosis. Do not apply a pesticide or botanical mixture solely because the AI suggests it. Confirm serious, spreading or high-value crop problems with your KVK, State Agriculture Department, agricultural university or diagnostic lab. Traditional practices are identified as adjunctive; the model is instructed not to invent recipes, concentrations or cure claims.

## 1. Get a DeepSeek API key

1. Create/sign in to your DeepSeek API account: https://platform.deepseek.com/
2. Create an API key in the API console.
3. The app uses `deepseek-flash` because DeepSeek's official Vision guide documents image input for that model: https://api-docs.deepseek.com/guides/vision/
4. Do **not** put the key in `app.js`, `index.html`, or any browser setting.

## 2. Run locally

Python 3.11+ is recommended.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Set the secret environment variable:

```bash
# macOS/Linux
export DEEPSEEK_API_KEY="your_real_key_here"
# Windows PowerShell
$env:DEEPSEEK_API_KEY="your_real_key_here"
```

Start the server from the project root:

```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000 . The frontend and API are served by the same FastAPI app.

## 3. Deploy without Render — recommended: Vercel

Vercel supports FastAPI with its Python runtime. This project includes a `pyproject.toml` entrypoint for that deployment path.

1. Create a GitHub repository and upload the contents of this ZIP (not the ZIP file itself).
2. Sign in at https://vercel.com/ and choose **Add New → Project**.
3. Import the GitHub repository. Keep the project root as the repository root.
4. In **Project → Settings → Environment Variables**, add:
   - Name: `DEEPSEEK_API_KEY`
   - Value: your DeepSeek secret key
   - Environment: Production (and Preview if you want preview deployments)
5. Deploy. Open the generated Vercel URL. Visit `/health` and check that `api_key_configured` is `true`.
6. Test with clear photos of real crop symptoms. If you change environment variables, redeploy.

Vercel's free/Hobby limits and function execution constraints can change. DeepSeek API usage may also cost money even if hosting is free. Check current plan and API prices before using it with many farmers.

Official Vercel FastAPI guide: https://vercel.com/kb/guide/ship-a-fastapi-app-on-vercel

## 4. Other hosting option

Railway also deploys FastAPI from GitHub, but it is not a permanently unlimited free Render replacement. Its current Free plan includes limited monthly usage credit; check https://docs.railway.com/pricing before choosing it.

## 5. Environment variables

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `DEEPSEEK_API_KEY` | Yes | empty | Secret DeepSeek API key |
| `DEEPSEEK_MODEL` | No | `deepseek-flash` | DeepSeek vision-capable model |
| `DEEPSEEK_BASE_URL` | No | `https://api.deepseek.com` | API base URL |
| `ALLOWED_ORIGINS` | No | `*` | Comma-separated allowed browser origins |

## 6. Location privacy

The farmer may type a district/town, or press **Use my location**. GPS permission is optional. If granted, approximate coordinates are sent to the backend and reverse-geocoded with OpenStreetMap Nominatim for this scan. Do not request location if it is not needed. The AI is instructed not to invent local outbreaks, weather or advisories.

## 7. Accuracy and field testing

A working API connection does not guarantee correct disease identification. Before field use, test the app using a diverse, expert-labelled dataset from the crops and districts you support. Include healthy leaves, nutrient deficiencies, pest damage, multiple diseases, different lighting and phone cameras. Track false positives/negatives and have local agronomists review the recommendations. Keep a human confirmation path for uncertain results.

## Project structure

```text
index.html
app.js
styles.css
manifest.webmanifest
sw.js
assets/icon.svg
backend/main.py
requirements.txt
pyproject.toml
vercel.json
```
