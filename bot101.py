import discord
import json
import aiohttp
import asyncio
import traceback
from multiprocessing import Process

# Safely monkey-patch to handle pending_payments being None
if hasattr(discord.state.ConnectionState, "parse_ready"):
    original_parse_ready = discord.state.ConnectionState.parse_ready

    def new_parse_ready(self, data):
        if data.get('pending_payments') is None:
            data['pending_payments'] = []
        return original_parse_ready(self, data)

    discord.state.ConnectionState.parse_ready = new_parse_ready
else:
    print("⚠️ Warning: parse_ready method does not exist in this version of discord.py")

# Load configuration with error handling
def load_config():
    try:
        with open("config.json") as f:
            config = json.load(f)

        if not isinstance(config.get('accounts'), list) or len(config['accounts']) == 0:
            print("❌ No valid accounts found in config")
            config['accounts'] = []

        for i, account in enumerate(config['accounts']):
            required_fields = ['user_token', 'channel_to_send_to', 'telegram_bot_token', 'telegram_chat_id']
            missing = [field for field in required_fields if field not in account]
            if missing:
                print(f"❌ Account #{i+1} is missing required fields: {', '.join(missing)}")
    except Exception as e:
        print(f"❌ Error loading config: {e}")
        config = {'accounts': []}
    return config

config = load_config()

intents = discord.Intents.all() if hasattr(discord, 'Intents') else None

KEYWORDS = [
    "migrate", "phrase", "stake", "wallet", "unstake", "assets", "Hardware", "Tangem", "delegate", "undelegate",
    "error message", "fail", "claim", "help", "failed", "fix", "bug", "issue", "kyc", "hours", "reward", "pool",
    "invalid", "node", "support", "withdraw", "ledger", "keplr", "yield", "swap", "validate",
    "Crowdloan", "Congest", "Glitch", "delay",
    "Downtime"
]

async def fetch_data(url):
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            return await response.text()

class MyClient(discord.Client):
    def __init__(self, account_config, *args, **kwargs):
        super().__init__(intents=intents, *args, **kwargs)
        self.account_config = account_config
        self.account_config.setdefault('username', f"Account-{id(self)}")
        self.session = aiohttp.ClientSession()

    async def on_ready(self):
        print(f'✅ Logged in as {self.user} (Username: {self.account_config["username"]})')

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        if message.content.strip() == "!fetch":
            try:
                url = "https://jsonplaceholder.typicode.com/todos/1"
                data = await fetch_data(url)
                await message.channel.send(f"Fetched data: {data}")
            except Exception as e:
                await message.channel.send(f"Error fetching data: {e}")
            return

        if "@here" in message.content or "@everyone" in message.content:
            return

        if any(keyword.lower() in message.content.lower() for keyword in KEYWORDS):
            await self.send_notif(message)

    async def send_notif(self, message: discord.Message):
        notification = (
            f"# 🦊{message.content}🦊\n"
            f"> ```{message.author.name}```\n"
            f"> {message.author.display_name}\n"
            f"> {message.channel.name}\n"
            f"> {message.guild.name}\n"
            f"> ```{message.jump_url}```"
        )
        try:
            channel_id = self.account_config['channel_to_send_to']
            discord_channel = self.get_channel(channel_id)
            if discord_channel:
                await discord_channel.send(notification)
        except Exception as e:
            print(f"❌ {self.account_config['username']} error sending Discord notification: {e}")
            traceback.print_exc()

        await self.send_to_telegram(notification)

    async def send_to_telegram(self, message: str):
        """
        Sends a message to Telegram, supporting both chat IDs and channel IDs.
        """
        bot_token = self.account_config.get('telegram_bot_token')
        chat_id = self.account_config.get('telegram_chat_id')

        if not bot_token or not chat_id:
            print(f"❌ {self.account_config.get('username', 'Unknown')} missing bot token or chat ID")
            return

        telegram_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            'chat_id': chat_id,  # Accepts both group (-) and channel (-100...) IDs
            'text': message,
            'parse_mode': 'Markdown'
        }

        try:
            async with self.session.post(telegram_url, data=payload) as response:
                if response.status != 200:
                    resp_text = await response.text()
                    print(f"❌ {self.account_config.get('username', 'Unknown')} failed to send to Telegram. Status: {response.status}, Response: {resp_text}")
                else:
                    print(f"✅ {self.account_config.get('username', 'Unknown')} message sent to Telegram {chat_id}")
        except Exception as e:
            print(f"❌ {self.account_config.get('username', 'Unknown')} Telegram notification error: {e}")
            traceback.print_exc()

    async def close(self):
        await self.session.close()
        await super().close()

async def start_client(account, max_retries=5):
    token = account.get('user_token', '').strip()
    if not token:
        print("❌ Missing token for account")
        return False

    if token.startswith("Bot "):
        token = token[4:].strip()

    username = account.get('username', "Account")
    try:
        account['channel_to_send_to'] = int(account['channel_to_send_to'])
    except Exception as e:
        print(f"❌ {username} channel_to_send_to conversion error: {e}")
        return False

    for attempt in range(max_retries):
        client = MyClient(account)
        try:
            print(f"🚀 Logging in {username} (Attempt {attempt + 1}/{max_retries})")
            await client.start(token)
            return True
        except Exception as e:
            print(f"⚠️ {username} unexpected error logging in: {e}")
            traceback.print_exc()
        finally:
            await client.close()
        if attempt < max_retries - 1:
            await asyncio.sleep(2 * (attempt + 1))
    print(f"❌ {username} failed to log in after {max_retries} attempts")
    return False

def run_client(account):
    asyncio.run(start_client(account))

if __name__ == "__main__":
    if not isinstance(config.get('accounts'), list) or not config['accounts']:
        print("❌ No accounts found in configuration")
    else:
        processes = [Process(target=run_client, args=(account,)) for account in config['accounts']]
        for p in processes: p.start()
        for p in processes: p.join()
