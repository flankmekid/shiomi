# shiomi quick start

## installation

### basic installation (no optional modules)
```bash
pip install -e .
```

### install with recommended modules (excluding problematic ones)
```bash
pip install -e ".[recommended]"
```

### install all modules (may fail on Windows/Python 3.14)
```bash
pip install -e ".[full]" --only-binary=:all:
```

### python 3.14 on windows compatibility note
Python 3.14 is very new and many packages don't have pre-built wheels yet. If you encounter compilation errors (like Pillow/zlib):
1. **recommended:** use Python 3.13 instead
2. **workaround:** install with `--only-binary=:all:` flag:
   ```bash
   pip install -e ".[all]" --only-binary=:all:
   ```
3. **alternative:** install modules one by one, skipping those that fail

## optional module setup

### ghunt
GHunt requires Google authentication:
```bash
ghunt login
```
Follow the OAuth flow. Credentials will be stored in `~/.config/ghunt/cookies.json`.

### theharvester
TheHarvester is a Python module that should work after installation.

## usage

Run the tool:
```bash
shiomi
```

Optional: pre-fill profile fields:
```bash
shiomi --email you@example.com --username yourusername --phone +40123456789
```

The browser will open automatically. If it doesn't, open the URL shown in the terminal.

## how it works

1. Enter email, username, or phone (at least one required)
2. Click "Start Scan" → redirects to scan page
3. Modules run concurrently, showing live progress:
   - WhatsMyName (username/email across 600+ sites)
   - Sherlock (username across 300+ platforms)
   - Maigret (deep username OSINT)
   - GHunt (Google account OSINT, requires `ghunt login`)
   - theHarvester (email/host/subdomain harvesting)
   - Pastebin Dumps (paste site search)
   - Ahmia (dark web via Tor, optional)
4. Results appear in real-time with severity indicators
5. Graph view shows entity relationships
6. Export encrypted results with password (client-side encryption)

## troubleshooting

### DNS errors / "cannot connect to host"
If you see DNS resolution failures, your AdGuard, VPN, or DNS filter may be blocking Shiomi's data sources.

Run the diagnostic tool:
```bash
python diagnose.py
```

**Most common causes:**
1. **AdGuard Home** blocking OSINT domains
   - Fix: Filters > Custom filtering rules, add: `@@||domain.com^`

2. **Mullvad/ProtonVPN** overriding DNS
   - Fix: Disconnect VPN during scan OR use Custom DNS

3. **Pi-hole** blocking security tools
   - Fix: Whitelist domains in Pi-hole admin

Then flush DNS: `ipconfig /flushdns`

## dependencies

- Python 3.11+
- FastAPI, uvicorn, aiohttp, jinja2
- Optional: Tor for dark web scanning (Ahmia module)
- Optional modules:
  - `sherlock-project`: username search
  - `ghunt`: Google account OSINT (requires authentication)
  - `theHarvester`: email/host harvesting
  - `maigret`: deep username OSINT (note: may have Pillow dependency issues on Python 3.14/Windows)

## development

```bash
pip install -e ".[dev]"  # install dev dependencies
pytest                    # run tests
```

## architecture

- **No disk writes** - everything in-memory
- **Module system** - drop `.py` files in `modules/` to add sources
- **SSE for live updates** - server-sent events stream results
- **Client-side encryption** - export/import never touches server