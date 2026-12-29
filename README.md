# 🍽️ SmartBite: Smart College Canteen Management System

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask)
![MySQL](https://img.shields.io/badge/MySQL-8-4479A1?logo=mysql&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

Students pre-order food and collect it with a token number. Staff track orders, stock and sales.

![Home page](docs/screenshots/home.png)

## Features
- **Online ordering** with a live total including 5% GST, and UPI / Cash / Card as the recorded payment mode
- **Token numbers** for pickup
- **Festival specials** shown only between their start and end dates
- **Staff area** (password and session based) for order status and restocking
- **Reports:** popular items, daily sales and expired batches
- **Stock safety:** a database trigger prevents overselling, even with simultaneous orders

## Screenshots
| Menu and order | Order token |
|---|---|
| ![Menu](docs/screenshots/menu.png) | ![Success](docs/screenshots/success.png) |

| Kitchen and stock | Reports |
|---|---|
| ![Admin](docs/screenshots/admin.png) | ![Reports](docs/screenshots/reports.png) |

*Screenshots use demo data.*

## How an order works
```mermaid
flowchart LR
  A[Student places order] --> B[Flask app]
  B --> C[Trigger checks and deducts stock]
  C -->|enough stock| D[Stored procedure calculates bill]
  D --> E[Payment saved, token shown]
  C -->|not enough| F[Whole order rolled back]
```

## Database design
```mermaid
erDiagram
  students ||--o{ orders : places
  orders ||--|{ order_items : contains
  menu_items ||--o{ order_items : "ordered as"
  orders ||--o| payments : "paid by"
  menu_items ||--o{ seasonal_items : "featured in"
  menu_items ||--o{ expiry_tracker : "tracked by"
  menu_items ||--o{ stock_logs : "logged in"
```

| Database object | Purpose |
|---|---|
| `trg_order_stock` | Deducts stock and rejects orders that exceed it |
| `trg_new_expiry` | Records an expiry date for new perishable items |
| `trg_restock` | Logs restocks and tracks the new batch's expiry |
| `calculate_bill` | Calculates the order subtotal |
| `mark_expired_items` | Flags and logs expired batches |

## Results
8/8 end-to-end checks pass (`tests/test_app.py`, run on MariaDB, a MySQL-compatible server).

| Check | Result |
|---|---|
| Public pages load | ✅ |
| Admin pages redirect visitors to login | ✅ |
| Wrong password rejected, correct one accepted | ✅ |
| Order reduces stock | ✅ |
| GST bill: 3 × ₹12 = ₹37.80 | ✅ |
| Over-ordering refused and rolled back | ✅ |
| 30 simultaneous orders for 10 items | ✅ 10 accepted, 20 refused, stock 0 |

**Concurrency fix:** an earlier version of the stock trigger deadlocked in this test (26 of 30 requests failed).
Checking and deducting stock in a single `UPDATE` inside a `BEFORE INSERT` trigger solved it.

## Getting started
You need Python 3.10+ and MySQL Server 8.

```bash
git clone https://github.com/bristibisai/SmartBite.git
cd SmartBite
pip install -r requirements.txt
```
1. Copy `config_local.example.py` to `config_local.py` and enter your MySQL password.
2. Run `python setup_db.py` (**this erases any existing `smartbite` database**).
3. Run `python app.py` and open http://127.0.0.1:5000

The default staff password is `admin123`. Change it in `config_local.py`.

To run the checks (also erases the database): `python tests/test_app.py --reset`

## Project structure
```
SmartBite/
├── app.py                  # Flask routes
├── config.py               # Default settings
├── config_local.example.py # Template for your private settings
├── schema.sql              # Tables, triggers, procedures, sample data
├── setup_db.py             # Creates the database
├── templates/              # HTML pages
├── static/                 # CSS
├── tests/                  # End-to-end checks
└── docs/screenshots/       # Images used above
```

## Limitations and future work
- Students order with name and email; there are no student accounts yet
- Payment mode is recorded only; no payment gateway
- No CSRF protection or login rate limiting
- Expired batches are reported but not automatically removed from stock

## License
[MIT](LICENSE)
