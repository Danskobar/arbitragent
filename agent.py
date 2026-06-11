import os
import json
import time
import requests
from web3 import Web3
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Connect to Arbitrum Sepolia
w3 = Web3(Web3.HTTPProvider(os.getenv("RPC_URL")))
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

WALLET = os.getenv("WALLET_ADDRESS")
PRIVATE_KEY = os.getenv("PRIVATE_KEY")

def get_eth_price():
    try:
        response = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": "ethereum", "vs_currencies": "usd"},
            timeout=10
        )
        return response.json()["ethereum"]["usd"]
    except:
        return None

def get_wallet_balance():
    try:
        balance_wei = w3.eth.get_balance(WALLET)
        balance_eth = w3.from_wei(balance_wei, "ether")
        return float(balance_eth)
    except:
        return 0.0

def ai_decision(price, price_history, balance):
    history_str = ", ".join([f"${p}" for p in price_history[-10:]])
    
    prompt = f"""You are ArbiAgent, an AI trading agent operating on Arbitrum Sepolia testnet.

Current ETH price: ${price}
Price history (last 10 readings): {history_str}
Current wallet balance: {balance:.4f} ETH

Analyze the price trend and make a trading decision. Consider:
1. Is the price trending up or down?
2. Is this a good time to BUY, SELL, or HOLD?
3. What is your confidence level (low/medium/high)?

Respond in this exact JSON format:
{{
    "action": "BUY" or "SELL" or "HOLD",
    "confidence": "low" or "medium" or "high",
    "reasoning": "your reasoning in 2 sentences",
    "price_trend": "bullish" or "bearish" or "neutral"
}}

Only respond with the JSON, nothing else."""

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=200
    )
    
    try:
        decision = json.loads(response.choices[0].message.content)
        return decision
    except:
        return {"action": "HOLD", "confidence": "low", "reasoning": "Error parsing AI response", "price_trend": "neutral"}

def run_agent():
    print("ArbiAgent starting...")
    print(f"Connected to Arbitrum: {w3.is_connected()}")
    print(f"Wallet: {WALLET}")
    
    price_history = []
    trade_log = []
    
    while True:
        price = get_eth_price()
        balance = get_wallet_balance()
        
        if price:
            price_history.append(price)
            
            if len(price_history) >= 3:
                decision = ai_decision(price, price_history, balance)
                
                trade = {
                    "timestamp": time.strftime("%H:%M:%S"),
                    "price": price,
                    "balance": balance,
                    "action": decision["action"],
                    "confidence": decision["confidence"],
                    "reasoning": decision["reasoning"],
                    "trend": decision["price_trend"]
                }
                trade_log.append(trade)
                
                print(f"\n[{trade['timestamp']}] ETH: ${price} | Balance: {balance:.4f} ETH")
                print(f"Decision: {decision['action']} ({decision['confidence']} confidence)")
                print(f"Reasoning: {decision['reasoning']}")
                print(f"Trend: {decision['price_trend']}")
                
                # Save trade log
                with open("trade_log.json", "w") as f:
                    json.dump(trade_log, f, indent=2)
        
        time.sleep(30)

if __name__ == "__main__":
    run_agent()