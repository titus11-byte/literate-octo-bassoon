# M-PESA Analytics Pro

A Windows desktop application for managing, reviewing and analysing personal M-PESA transaction records.

## Windows Desktop Release — 1.0.0

The current distributable release is the Windows desktop application, built with Python and Tkinter and packaged as a standalone Windows installer.

### Desktop features

- Manage and review M-PESA transaction records.
- Classify transaction types, including received, sent, withdrawal, deposit, Paybill and Buy Goods.
- View transaction history and financial summaries.
- Filter and sort transactions.
- Analyse cash flow and transaction activity.
- View financial insights and charts.
- Export financial reports to PDF and Excel.
- Maintain local database backups and backup history.
- Review transaction audit history.
- Create a local database automatically on first launch.

## Installation

1. Open the repository's GitHub Releases page.
2. Download `M-PESA-Analytics-Pro-Setup-1.0.0.exe` from the 1.0.0 release assets.
3. Run the installer and follow the installation instructions.
4. Launch M-PESA Analytics Pro from the Start Menu or desktop shortcut.

The installer is intended for compatible Windows 10 and Windows 11 PCs.

## Data storage and privacy

- Transaction records are stored in a local SQLite database.
- The application creates its database in the current user's local application-data directory when installed.
- Personal transaction databases, backups and exported reports are not included in the public source repository or installer.
- Keep your transaction records and backups private.
- Never commit environment files, API secrets, signing keys or personal financial data.

## Technology

- Python
- Tkinter
- SQLite
- Matplotlib
- ReportLab
- OpenPyXL
- FastAPI and Supabase components in the wider project

## Development setup

For developers wishing to work on the source code:

1. Clone this repository.
2. Create a Python virtual environment.
3. Install the dependencies listed in `requirements.txt`, where applicable.
4. Configure local environment variables using `.env.example` if working on the API or cloud components.
5. Run the desktop source from the project directory.

Do not use real personal transaction data when developing or demonstrating the application.

## Development roadmap

The following wider-project components are not represented as completed production features in this Windows desktop release:

- Production cloud API deployment and verified end-to-end synchronisation.
- Completed Android application and distributable APK.
- Integrated biometric authentication across supported Windows and Android devices.
- Full cross-device account and data synchronisation.

These components remain under development and require their own implementation and verification.

## Repository

https://github.com/titus11-byte/literate-octo-bassoon

## Release

Version: 1.0.0
Platform: Windows desktop
Installer: M-PESA-Analytics-Pro-Setup-1.0.0.exe

