# Medical Store Management System (MSMS)

A full-stack **Medical Store Management System** built with **Django** and **SQLite** for pharmacy inventory tracking, searchable Point-of-Sale (POS) billing, payment confirmation, and printable invoices.

## Features

- **Inventory Dashboard:** Tracks total unique medicines, total stock quantity, total inventory value, low-stock alerts (50 units or fewer), medicines expiring within 90 days (or already expired), daily and 7-day sales totals, and top 5 selling items over the last 30 days.
- **Medicine & Supplier Management:** Stores medicines (brand name, generic name, batch number, description, unit price, stock quantity, expiry date, and supplier) and provides a front-end form to add new stock.
- **Searchable POS Interface:** Live AJAX medicine search (`/api/search_medicine/`) by brand name, generic name, or batch number (2-character minimum, 300ms debounce). Expired batches and out-of-stock items are visibly flagged and blocked from selection.
- **Multi-Step Payment Confirmation:** Dedicated payment page (`/sale/payment/`) that recalculates totals server-side from database prices, supports **Cash**, **UPI**, and **Card**, calculates live **Change Due**, and prevents submitting short cash amounts.
- **Atomic Checkout & Stock Protection:** Wraps sale finalization in `transaction.atomic()` with `select_for_update()` row locking (in sorted ID order) and blocks expired or insufficient-stock sales at the model level via `Medicine.sell_stock()`.
- **Unique Printable Invoices:** Generates financial-year invoice numbers (e.g., `MSMS-2627-00001`), stores immutable `SaleItem` snapshots (`medicine_name`, `batch_no`, `expiry_date`), persists cashier and payment details on `Sale`, and renders a print/PDF-ready invoice with a **No Exchange / No Return Policy** box.
- **Customized Admin Panel & Auth:** Protects application routes with Django authentication (`/login/`, `/logout/`), includes a superuser-only staff creation page (`/staff/add/`), and customizes the Django Admin branding and red color theme.

## Tech Stack

- **Backend:** Python, Django (MVT architecture)
- **Database:** SQLite
- **Frontend:** HTML, CSS, Vanilla JavaScript (AJAX search via `fetch`)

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