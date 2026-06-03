import uvicorn.logging  # Force inclusion of uvicorn logging
import uvicorn.loops.auto  # Force inclusion of uvicorn loops
import multiprocessing
import MetaTrader5 as mt5
from fastapi import FastAPI, Request, HTTPException
import uvicorn
import logging
import os
import json
import sys

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("TradingServer")

app = FastAPI()


def load_config():
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        base_path = os.path.dirname(os.path.abspath(__file__))

    config_path = os.path.join(base_path, "config.json")
    if not os.path.exists(config_path):
        logger.error(f"ERROR: Configuration file not found at {config_path}")
        return None

    with open(config_path, "r") as f:
        return json.load(f)


config = load_config()
if config:
    WEBHOOK_PASSPHRASE = config["passphrase"]
    ACCOUNTS = config["accounts"]
else:
    logger.info("Please create config.json and restart.")
    sys.exit()


def switch_account(acc_key):
    acc = ACCOUNTS.get(acc_key)
    if not acc:
        logger.error(f"Account key '{acc_key}' not found!")
        return False

    mt5.shutdown()
    authorized = mt5.initialize(
        path=acc["path"],
        login=acc["login"],
        password=acc["password"],
        server=acc["server"]
    )

    if not authorized:
        logger.error(f"MT5 Auth Failed for {acc_key}: {mt5.last_error()}")
        return False
    return True


@app.post("/webhook")
async def handle_webhook(request: Request):
    try:
        data = await request.json()
        logger.info(f"SIGNAL RECEIVED: {data}")
    except Exception:
        return {"status": "error", "message": "Invalid JSON"}

    if data.get("passphrase") != WEBHOOK_PASSPHRASE:
        logger.warning("Unauthorized Passphrase!")
        raise HTTPException(status_code=401)

    # --- FLIP LOGIC ADDED HERE ---
    FLIP = {
        "buy": "sell",
        "sell": "buy",
        "closelong": "closeshort",
        "closeshort": "closelong",
    }

    # Check if the webhook JSON explicitly asks to reverse the trade
    if data.get("reverse") == True:
        original_action = str(data.get("action")).lower()
        flipped_action = FLIP.get(original_action, original_action)

        logger.info(f"REVERSE ACTIVATED: Changing {original_action} to {flipped_action}")
        data["action"] = flipped_action

        # Drop the original SL/TP since they would be backwards for the flipped trade
        data.pop("sl", None)
        data.pop("tp", None)
        # -----------------------------

    # --- DATA EXTRACTION ---
    acc_key = data.get("account")
    symbol = data.get("symbol")
    action = str(data.get("action")).lower()
    volume = float(data.get("volume", 0.01))
    magic = int(data.get("magic", 999999))

    sl_price = float(data.get("sl", 0.0))
    tp_price = float(data.get("tp", 0.0))

    if not switch_account(acc_key):
        return {"status": "error", "message": "MT5 Login Failed"}

    # Handle Reverse Hedging (Close opposite trades first)
    positions = mt5.positions_get(symbol=symbol)
    if positions:
        for pos in positions:
            if pos.magic == magic:
                if (action == "sell" and pos.type == mt5.POSITION_TYPE_BUY) or \
                        (action == "buy" and pos.type == mt5.POSITION_TYPE_SELL):
                    tick = mt5.symbol_info_tick(symbol)
                    close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
                    close_price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

                    close_req = {
                        "action": mt5.TRADE_ACTION_DEAL,
                        "symbol": symbol,
                        "volume": pos.volume,
                        "type": close_type,
                        "position": pos.ticket,
                        "price": close_price,
                        "magic": magic,
                        "type_filling": mt5.ORDER_FILLING_IOC,
                    }
                    mt5.order_send(close_req)
                    logger.info(f"Closed opposite position: {pos.ticket}")

    # Execute New Trade with SL/TP
    if action in ["buy", "sell"]:
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            logger.error(f"Symbol {symbol} not found in Market Watch!")
            return {"status": "error"}

        order_type = mt5.ORDER_TYPE_BUY if action == "buy" else mt5.ORDER_TYPE_SELL
        price = tick.ask if action == "buy" else tick.bid

        trade_request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": sl_price,
            "tp": tp_price,
            "deviation": 20,
            "magic": magic,
            "comment": "Renko Strategy",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(trade_request)

        if result.retcode == mt5.TRADE_RETCODE_DONE:
            logger.info(f"TRADE PLACED: {result.order} | SL: {sl_price} | TP: {tp_price}")
            return {"status": "success"}
        else:
            logger.error(f"TRADE FAILED: {result.comment} (Code: {result.retcode})")
            return {"status": "failed", "error": result.comment}

    # Handle Specific Exit Actions
    if action in ["closelong", "closeshort"]:
        positions = mt5.positions_get(symbol=symbol)
        if positions:
            for pos in positions:
                is_buy = pos.type == mt5.POSITION_TYPE_BUY
                if pos.magic == magic:
                    if (action == "closelong" and is_buy) or (action == "closeshort" and not is_buy):
                        tick = mt5.symbol_info_tick(symbol)
                        close_type = mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY
                        close_price = tick.bid if is_buy else tick.ask

                        close_req = {
                            "action": mt5.TRADE_ACTION_DEAL,
                            "symbol": symbol,
                            "volume": pos.volume,
                            "type": close_type,
                            "position": pos.ticket,
                            "price": close_price,
                            "magic": magic,
                            "type_filling": mt5.ORDER_FILLING_IOC,
                        }
                        mt5.order_send(close_req)
                        logger.info(f"EXIT SIGNAL: Closed {action} for {symbol} (Ticket: {pos.ticket})")
            return {"status": "success", "message": f"Executed {action}"}

    return {"status": "ok"}


if __name__ == "__main__":
    multiprocessing.freeze_support()
    logger.info("==========  Himanshu* And Anoop_  ===============")
    logger.info("--- STARTING TRADING SERVER VERSION 3.0 with flip version ---")
    uvicorn.run(app, host="0.0.0.0", port=80)