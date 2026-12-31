# MSMS — Medical Store Management Software

A **Django + SQLite** pharmacy management and POS billing system, packaged as a standalone **Windows desktop application** (`setup_msms.exe`) with an offline machine-locked activation flow.

Built with Python's Django MVT architecture and converted into a native desktop window (no browser bar, no terminal console) using Waitress, `pywebview`, PyInstaller, and Inno Setup.

---

## Key Features

- **Inventory & Batch Tracking:** Track medicine stock with batch numbers, expiry dates, and unit rates.
- **Expired-Medicine Sale Blocking:** Prevents expired batches from being sold at checkout.
- **POS Billing & Cashier Tracking:** Records the logged-in cashier, payment method, cash received, and change returned on every sale.
- **Numbered Printable Invoices:** Generates sequential invoices (e.g., `MSMS-2627-00001`) with a dynamic store header, terms & conditions, and print-friendly styling.
- **Dynamic Store Profile (Superuser-Only):** Captures Store Name, Address, Contact Number, and optional 15-character GSTIN during first-time setup. Editing is restricted exclusively to superuser accounts inside Django Admin (add/delete disabled; hidden from non-superuser cashier staff), so owners can update contact details or add GSTIN later once issued.
- **Desktop Packaging & Licensing (Release Installer):**
  - Native Windows window with custom MSMS branding, animated startup splash screen, and a top `Navigation` menu (`Dashboard`, `Admin Panel`, `Back`, `Reload`).
  - Zero-console execution storing SQLite data and logs safely under `%LOCALAPPDATA%\MSMS\`.
  - First-run GUI setup for **Ed25519 machine-locked activation**, initial Admin account creation, and Store Profile details.

---

## For Medical Store Owners (Windows Desktop App)

Store owners and staff **do not need Python, VS Code, or Command Prompt** to use MSMS.

### 1. Download & Install
1. Open the **Releases** section on the right side of this GitHub repository and download **`setup_msms.exe`**.
2. Run `setup_msms.exe` on **Windows 10 or Windows 11**.
   - *Note:* Because the installer is currently unsigned, Windows SmartScreen may display **"Windows protected your PC"**. Click **More info** → **Run anyway**.
3. Launch **Medical Store Management Software** from the new Desktop shortcut.

### 2. Activate Your Copy
1. On first launch, the activation screen displays your PC's unique **Machine ID** (`MSMS-XXXX-XXXX-XXXX-XXXX`). Click **Copy ID**.
2. Send an email to **`msms.activation@gmail.com`** with:
   - **Subject:** `MSMS Activation Request`
   - **Store Name & City**
   - **Contact Person & Phone Number**
   - **Exact Machine ID** copied from the app
3. Once verified, you will receive your machine-locked **Activation Key** by email.
4. Paste the Activation Key into the setup screen, create your **Admin Username/Password**, enter your **Store Name, Address, Contact Number**, and optional **GST No.**, then click **Activate & Launch MSMS**.

> **Licensing note:** Each activation key is cryptographically bound to one Windows installation. Reinstalling Windows or moving to another PC generates a different Machine ID and requires a replacement key.

### 3. Updating Store Details or Adding GSTIN Later
1. Click **Navigation → Admin Panel** in the top menu bar and sign in with your **Admin (superuser)** account.
2. Open **Store Profile**, update the address, contact number, or 15-character GST No., and click **Save**.
3. New and reprinted invoices reflect the updated details immediately.

---

## For Developers & Reviewers (Django MVT Source)

This repository publishes the **core Django MVT web application** for code review and portfolio evaluation. Desktop wrapper, installer script, and private signing tools (`launcher.py`, `license_guard.py`, `setup_msms.iss`, `keygen.py`, `private_key.pem`) are intentionally excluded from version control; the compiled desktop experience is distributed via **GitHub Releases**.

### Tech Stack
- **Backend:** Python, Django, SQLite
- **Frontend:** HTML5, CSS3, JavaScript (Django templates; offline-safe inline SVG branding on login and invoices)
- **Desktop Runtime (Release build):** Waitress WSGI server, `pywebview` (WebView2), PyInstaller, Inno Setup, `cryptography` (Ed25519 signature verification)

### Project Structure (Core MVT)
- `MSMS/` — Django project configuration (`settings.py`, URL routing, WSGI entry point; configured to store `db.sqlite3` in `%LOCALAPPDATA%\MSMS\` when frozen with PyInstaller, and in the project root during local development).
- `inventory/` — Main application containing:
  - `models.py` — Medicine/batch/sale models plus the single-row `StoreProfile` model.
  - `admin.py` — Superuser-only `StoreProfileAdmin` permissions and admin configuration.
  - `context_processors.py` — Exposes `store_profile` globally to templates, including invoices.
  - `migrations/` & `templates/` — Database schema migrations, dashboard/POS screens, and printable invoice templates.
- `templates/registration/login.html` — Custom red-and-navy Staff Login template with password visibility toggle.

### Run Locally (`manage.py runserver`)
```powershell
git clone [https://github.com/lkshay26/MSMS.git](https://github.com/lkshay26/MSMS.git)
cd MSMS
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Open `http://127.0.0.1:8000/` in your browser, sign in, and visit `/admin/` to add a **Store Profile** entry for invoice branding.

*(Note: `requirements.txt` includes desktop packaging packages such as `pywebview` and `cryptography` from the build environment. If you are testing only the Django web app on macOS/Linux and encounter platform-specific wheel issues, installing `django`, `waitress`, and `whitenoise` is sufficient to run `runserver`.)*

---

## Author & Rights

Developed by **Lakshay** — Contact: `msms.activation@gmail.com`, `0124 232 4072`

© 2026 Lakshay. All rights reserved. This repository is published for portfolio review and demonstration purposes; unauthorized commercial redistribution or reselling of the application or compiled installer is not permitted without permission.

## Project Structure

```text
MSMS/
├── manage.py
├── requirements.txt
├── medical_store_project/          # Project settings, root URLs, WSGI
├── inventory/
│   ├── admin.py                    # Customized admin registrations & inline SaleItems
│   ├── forms.py                    # MedicineForm & StaffUserCreationForm
│   ├── migrations/                 # Database schema migrations
│   ├── models.py                   # Supplier, Medicine, Sale, SaleItem
│   ├── tests.py
│   ├── urls.py                     # App routes
│   ├── views.py                    # Dashboard, POS, payment, invoice, search API, staff creation
│   └── templates/inventory/
│       ├── add_medicine.html
│       ├── create_user.html
│       ├── dashboard.html
│       ├── invoice.html
│       ├── payment_page.html
│       └── pos_interface.html
└── templates/
    ├── admin/base.html             # Red admin theme override
    └── registration/login.html     # Staff login template