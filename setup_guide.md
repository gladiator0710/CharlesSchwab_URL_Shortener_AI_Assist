# Project Setup and Deployment Guide

This guide walks you through extracting, configuring, and running the URL Shortener Service on a clean machine.

---

## 1. Prerequisites

Before starting, ensure you have **Python 3.10 or newer** installed:
- Check version: `python --version`

---

## 2. Extracting and Initial Setup

1. Extract the project ZIP archive to a folder of your choice.
2. Open your terminal and navigate to the project directory:
   ```bash
   cd path/to/extracted/project
   ```

---

## 3. Environment Configuration

Because Python virtual environments are machine-specific, you need to create a fresh virtual environment native to your system:

### Step 1: Create the Virtual Environment
```bash
python -m venv venv
```

### Step 2: Activate the Virtual Environment
- **On Windows (PowerShell)**:
  ```powershell
  .\venv\Scripts\activate
  ```
- **On Windows (Command Prompt)**:
  ```cmd
  .\venv\Scripts\activate.bat
  ```
- **On macOS / Linux (Terminal)**:
  ```bash
  source venv/bin/activate
  ```

Once activated, your terminal prompt will be prefixed with `(venv)`.

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

---

## 4. Running the Tests

To verify that the service is configured and functions correctly on your local machine, execute the test suite:

```bash
python -m pytest -v
```

All 12 unit and integration tests should pass successfully.

---

## 5. Starting the API Server

Start the local development server using Uvicorn:

```bash
python -m uvicorn app.main:app --reload
```

The server will start at `http://127.0.0.1:8000`. 
SQLite database files (`url_shortener.db`) are automatically created and initialized on startup.

---

## 6. Accessing the APIs

- **Swagger Interactive Documentation**: Open your browser and go to **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**. You can test shortening, redirection, and analytics aggregates directly from the UI.
- **Reference Payloads**: For curl and PowerShell commands to test the endpoints, please check the [testing_guide.md](testing_guide.md) file in this directory.
