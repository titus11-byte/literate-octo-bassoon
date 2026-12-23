# M-PESA Analytics Pro

A personal M-PESA transaction management and financial analytics application.

## Features

- Import and classify M-PESA transaction messages.
- View transaction history and financial summaries.
- Analyse received, sent, withdrawn and deposited amounts.
- Filter and sort transactions.
- View financial insights and charts.
- Export reports to PDF and Excel.
- Maintain local backups and transaction audit history.
- Register and authenticate cloud accounts.
- Synchronise supported transactions with Supabase.
- Windows Hello authentication where supported.

## Architecture

- Desktop application: Python and Tkinter.
- API: FastAPI.
- Authentication and cloud services: Supabase.
- Local storage: SQLite.
- Windows authentication helper: .NET.

## Requirements

- Windows 10 or Windows 11.
- Python 3.11 or later (a compatible tested version is recommended).
- Internet connection for cloud authentication and synchronisation.
- .NET Desktop Runtime for the Windows Hello helper, where required.

## Local setup

1. Clone this repository.
2. Create a Python virtual environment.
3. Install the dependencies listed in `requirements.txt`.
4. Copy `.env.example` to `.env`.
5. Configure your own Supabase project credentials.
6. Initialise your local database using the application's database setup.
7. Start the desktop application.

## Security and privacy

Transaction databases, backups, environment files, signing keys and personal exports must remain private.

Each cloud account must access only its own records. Supabase Row Level Security (RLS) must remain enabled and correctly configured.

Never publish a Supabase service-role key or personal transaction data.

## Project status

This project is under active development. Windows packaging, Android packaging and production cloud deployment must be completed and verified before being described as production-ready.

## Repository

https://github.com/titus11-byte/literate-octo-bassoon
