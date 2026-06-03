# TradingBridge 2.0
#### ============ config.json and .exe file should be in same folder ===================
A guide to packaging the **TradingBridge 2.0** Python application — a FastAPI/Uvicorn webhook server that relays TradingView (PineConnector-style) alerts to MetaTrader 5 — into a standalone Windows executable (`.exe`) using **PyInstaller**. Once built, the `.exe` runs on any compatible Windows machine without a separate Python installation.

## Introduction

This document explains how to convert the Python application into a standalone `.exe` file using PyInstaller, so it can be distributed and run without installing Python or the project dependencies on the target machine.

## Requirements

- **Python 3.x** — installed and available on your `PATH`
- **pip** — the package manager (bundled with modern Python installs)
- **PyInstaller** — installed in Step 1 below
- **Project dependencies** — `fastapi`, `uvicorn`, and `MetaTrader5` installed in the same Python environment you build from

## Step 1: Install PyInstaller

Run the following command in your terminal or command prompt:

```bash
pip install pyinstaller
```

## Step 2: Prepare Your Python Script

Make sure your script runs without errors before packaging it. The entry point for this build is `pine_demo2.0.py`:

```bash
python pine_demo2.0.py
```

If it starts cleanly, you're ready to build.

## Step 3: Convert to .exe

From the folder containing your script, run:

```bash
pyinstaller --onefile --console --name TradingBridge2.0 --hidden-import=uvicorn --hidden-import=uvicorn.logging --hidden-import=uvicorn.loops --hidden-import=uvicorn.loops.auto --hidden-import=uvicorn.protocols --hidden-import=uvicorn.protocols.http --hidden-import=uvicorn.protocols.http.auto --hidden-import=uvicorn.protocols.websockets --hidden-import=uvicorn.protocols.websockets.auto --hidden-import=uvicorn.lifespan --hidden-import=uvicorn.lifespan.on --hidden-import=MetaTrader5 --hidden-import=fastapi pine_demo2.0.py
```

### What the flags do

- `--onefile` — bundle everything into a single `.exe`.
- `--console` — keep a console window open so you can see logs and runtime errors.
- `--name TradingBridge2.0` — sets the name of the output executable.
- `--hidden-import=...` — force-includes modules PyInstaller can't detect on its own. Uvicorn and FastAPI load several submodules dynamically (loops, HTTP/WebSocket protocols, lifespan handlers), so each must be declared explicitly — otherwise the bundled app will crash at startup with a `ModuleNotFoundError`.

## Step 4: Locate the Executable

After the build finishes, find your executable in the **`dist`** folder:

```
dist/
└── TradingBridge2.0.exe
└── config.json
```
config.json contain
```
{
    "passphrase": "",
    "accounts": {
    "BROKER_A": {
        "login": mt5 login here,
        "password": "mt5 password",
        "server": "Pepperstone-Demo",
        "path": "C:/Program Files/MT5_BrokerA/terminal64.exe" 
    "BROKER_B": {
        "login": mt5 login,
        "password": "mt5 password",
        "server": "Pepperstone-Demo",
        "path": "C:/Program Files/MT5_BrokerA/terminal64.exe" 
    }
    }
}

Where login, password, server, path can be change
```

Double-click it, or run it from a terminal, to start the bridge.

## Notes & Troubleshooting

- PyInstaller also creates a `build/` folder and a `TradingBridge2.0.spec` file. The `.spec` file can be edited and reused for repeat builds: `pyinstaller TradingBridge2.0.spec`.
- If the `.exe` closes instantly or reports a `ModuleNotFoundError`, the missing module usually needs its own `--hidden-import` flag.
- Build on the same Windows version you intend to run on — PyInstaller does not cross-compile.
- Antivirus software occasionally flags fresh PyInstaller binaries as false positives. Whitelist the file if needed.
