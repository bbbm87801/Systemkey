
# MSK License System

This folder contains all the files for the MSK License Management System.

## Files Structure:
- `main.py` - Main application with Flask API and Discord bot
- `pyproject.toml` - Project configuration and dependencies
- `requirements.txt` - Python dependencies
- `runtime.txt` - Python runtime version
- `Procfile` - Deployment configuration
- `licenses.db` - SQLite database (created at runtime)
- `replit.md` - Project documentation
- `generated-icon.png` - Project icon
- `attached_assets/` - Additional assets folder

## Usage:
Run `python main.py` to start both the Flask API server and Discord bot.

## API Endpoints:
- GET `/api/status` - Check server status
- GET `/api/verify?key=<license_key>&hwid=<hardware_id>` - Verify license
- GET `/api/admin/licenses` - Get all licenses (requires admin API key)

## Discord Commands:
- `/createkey` - Create new license key
- `/removekey` - Disable a license key
- `/showalldata` - Display all license data
