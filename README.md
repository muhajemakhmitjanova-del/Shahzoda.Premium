# Shahzoda.Premium

Bilingual (Russian / Kyrgyz) website with a price calculator for a curtain sewing studio.
Django 5.2, SQLite. No online payments, carts or customer accounts.

## Install on Windows (PowerShell)

### 1. Install Python
Download Python 3.12 or 3.13 from https://www.python.org/downloads/windows/ and tick
**Add python.exe to PATH** in the installer. Then open a new PowerShell window and check:

    py --version

### 2. Extract the ZIP
In the folder that contains the ZIP:

    Expand-Archive .\Shahzoda.Premium.zip -DestinationPath "$HOME\Documents"
    cd "$HOME\Documents\Shahzoda.Premium"

If you use "Extract All" in Explorer instead, `cd` into the folder that contains `manage.py`.

### 3. Install the requirements

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt

(These commands do not need "activating" the environment, so PowerShell script restrictions do not matter.)

### 4. Create the database

    .\.venv\Scripts\python.exe manage.py migrate

Optional, recommended for the first look: load demonstration data (example prices and drawn
illustrations, clearly labelled on the site):

    .\.venv\Scripts\python.exe manage.py seed_demo

### 5. Create the administrator

    .\.venv\Scripts\python.exe manage.py createsuperuser

The password is not shown while you type. Use at least 8 characters.

### 6. Start the website

    .\.venv\Scripts\python.exe manage.py runserver

- Website: http://127.0.0.1:8000/
- Admin dashboard: http://127.0.0.1:8000/admin/

Press Ctrl+C to stop. Next time only step 6 is needed.

### Open it on your phone (same Wi-Fi)
Find the computer's IPv4 address with `ipconfig` (for example 192.168.1.20), then:

    Copy-Item .env.example .env
    notepad .env

Set `DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,192.168.1.20`, save, and run:

    .\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000

Open http://192.168.1.20:8000/ on the phone. Allow Python through the Windows firewall on **private** networks only.

## Filling the site with your real content (in /admin)

The RU / KY buttons at the top of the admin change its language.

1. **Company information**: phone, WhatsApp (with country code), Telegram username, address,
   texts and the main photo, in both languages.
2. **Fabrics, styles, colors, decorations, services**: names in both languages, photo, price.
   Prices can also be changed directly in the list; press **Save**.
3. **Calculation settings**: fullness, allowances, spare fabric %, sewing area method.
4. **Our works**: select several photos at once in "Add photographs". To reorder, use the ↑ ↓
   buttons and press **Save**. The first photo is the cover.
5. Delete the demonstration items you do not need, then switch off
   "Show the demonstration data warning" in Company information.

Unticking "Show on the website" hides an item without deleting it.
A demo project also has its own "demonstration example" tick; leave it off only for real work.

## How the price is calculated

For each window (W = width, H = height, in metres):

    fabric m² = (W × fullness + side allowance) × (H + hem allowance)
                × fabric coefficient × (1 + spare %) × number of windows

- fullness: from the curtain style, or the default in Calculation settings
- fabric cost = fabric m² × fabric price
- color surcharge = fabric m² × color surcharge
- sewing cost = sewing area × style price. The sewing area is chosen in Calculation settings:
  W × fullness × H (default), W × H, or the fabric m²; all multiplied by the number of windows
- decorations and services: per piece (per window), per window, per metre of window width,
  per m² of window, or once per order (services)

Each line is rounded to whole som and the lines are added up. An empty price is shown as
"not specified" and the result is marked incomplete. A price of 0 means free.
Saved results keep the prices from the moment of calculation; new calculations use current prices.

**Check the default coefficients against how your workshop really cuts fabric.** The formula
does not model roll width or pattern repeat; use the fabric coefficient for that.

## Backup
Copy `db.sqlite3`, the `media` folder and `.env` / `.secret_key` somewhere safe.

## Forgotten admin password

    .\.venv\Scripts\python.exe manage.py changepassword YOUR_LOGIN

After 5 failed logins the login page is locked for 15 minutes (restarting the server also clears it).

## Automated tests

    .\.venv\Scripts\python.exe manage.py test

## Publishing on the internet
`runserver` is for your own computer only. For a public site use a hosting service with HTTPS and a
WSGI server (`config.wsgi:application`), keep the database and `media` on persistent storage, run
`manage.py collectstatic`, and set in `.env`: `DJANGO_DEBUG=0`, `DJANGO_ALLOWED_HOSTS`,
`DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_HTTPS=1`, `DJANGO_SECRET_KEY`.
Behind a reverse proxy, the login lock-out sees the proxy's address, so add rate limiting at the proxy.

## Files
    config/            settings and URLs
    studio/            models, calculator, views, admin, PDF, translations (i18n.py), tests
    templates/         pages
    static/            CSS, JavaScript, images
    seed_assets/       demonstration illustrations used by seed_demo

Interface texts are in `studio/i18n.py`. Fonts in `studio/fonts` are DejaVu (licence included).
