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






# Pine Script setup
```
//@version=5
strategy(title = "[STRATEGY]Renko Emulator OCC v1 by Hmanshu", shorttitle = "[STRATEGY]REMOCC v1", overlay = true, precision=5,
     pyramiding = 0, default_qty_type = strategy.percent_of_equity, default_qty_value = 10, calc_on_every_tick=false)

//==================================================
// Custom Webhook Settings (Replacing PineConnector)
//==================================================
// Use a secure passphrase that matches your Python server's 'passphrase' variable
passphrase  = input.string("SUPER_SECRET_KEY", "Webhook Passphrase")
mtLotSize   = input.float(0.1, "MetaTrader Lot Size", step=0.01)

// === RENKO INPUTS ===
renkoMethod = input.string("ATR", title="Renko Box Assignment Method", options=["ATR", "Traditional"])
atrLen = input.int(defval=10, minval=1, maxval=100, step=1, title="ATR Length for ATR Renko Method")
boxSz = input.float(defval=0.001, minval=0.0, title="Box size for Traditional Renko Method")
sRchart = input.bool(false, title="Show Renko Emulated Bricks on Chart")

intRes2 = input.int(3, minval=1, title="Mutiplier of current Resolution for ATR Renko Method")

renRes = renkoMethod=="Traditional" ? timeframe.period : timeframe.ismonthly ? str.tostring(timeframe.multiplier * intRes2, "###M") : timeframe.isweekly ? str.tostring(timeframe.multiplier * intRes2, "###W") : timeframe.isdaily ? str.tostring(timeframe.multiplier * intRes2, "###D") : timeframe.isintraday ? str.tostring(timeframe.multiplier * intRes2, "####") : "1D"
renkoID = renkoMethod == "ATR" ? ticker.renko(syminfo.tickerid, "ATR", atrLen) : ticker.renko(syminfo.tickerid, "Traditional", boxSz)

renko_close = request.security(renkoID, renRes, close[1], lookahead = barmerge.lookahead_on)
renko_open = request.security(renkoID, renRes, open[1], lookahead = barmerge.lookahead_on)
col = renko_close < renko_open ? color.fuchsia : color.lime

p1=plot(sRchart?renko_close:na, style=plot.style_circles, linewidth=2, color=col)
p2=plot(sRchart?renko_open:na, style=plot.style_circles, linewidth=2, color=col)
fill(p1, p2, color=color.new(col, 80))

// === INVERTED LOGIC ===
// Conditions swapped: a down-brick now goes LONG (sends "buy"),
// an up-brick now goes SHORT (sends "sell").
longCond = renko_close < renko_open ? 1 : 0
shortCond = renko_close > renko_open ? 1 : 0

// === BACKTESTING & RISK ===
slPoints = input.float(defval = 0, title = "Initial Stop Loss Points", minval = 0)
tpPoints = input.float(defval = 0, title = "Initial Target Profit Points", minval = 0)

testPeriod = true // Simplified for brevity, but stays active based on your logic

// === JSON WEBHOOK GENERATOR ===
accountID = input.string("BROKER_A", "Account Name (Must match Python ACCOUNTS key)")
stratID   = input.int(111222, "Unique Strategy Magic Number")
mt5Symbol = input.string("SpotCrude", "Exact MT5 Symbol Name")

// FIXED JSON WEBHOOK GENERATOR
get_json(action_type, lot) =>
    '{"passphrase": "' + passphrase + '", "account": "' + accountID + '", "symbol": "' + mt5Symbol + '", "action": "' + action_type + '", "volume": ' + str.tostring(lot) + ', "magic": ' + str.tostring(stratID) + '}'
// === STRATEGY EXECUTION ===
if (testPeriod)
    // 1. Generate JSON payloads
    string longMsg      = get_json("buy", mtLotSize)
    string shortMsg     = get_json("sell", mtLotSize)
    string exitLongMsg  = get_json("closelong", 0) // Volume 0 for exits
    string exitShortMsg = get_json("closeshort", 0)
    
    // 2. Entries
    if (longCond >= 1)
        strategy.entry("long", strategy.long, alert_message=longMsg)
    
    if (shortCond >= 1)
        strategy.entry("short", strategy.short, alert_message=shortMsg)
        
    // 3. Exits (TP/SL or Opposite Signal)
    strategy.exit("XL", from_entry = "long", profit = tpPoints > 0 ? tpPoints : na, loss = slPoints > 0 ? slPoints : na, alert_message=exitLongMsg)
    strategy.exit("XS", from_entry = "short", profit = tpPoints > 0 ? tpPoints : na, loss = slPoints > 0 ? slPoints : na, alert_message=exitShortMsg)

    // Optional: Force close on opposite signal if your Python server handles it
    if (shortCond >= 1)
        strategy.close("long", comment="Exit Long", alert_message=exitLongMsg)
    if (longCond >= 1)
        strategy.close("short", comment="Exit Short", alert_message=exitShortMsg)
```
