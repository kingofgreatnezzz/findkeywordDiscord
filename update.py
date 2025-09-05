import discord
import json
import aiohttp
import asyncio
from googletrans import Translator
import sys

# Ensure UTF-8 encoding is used
sys.stdout.reconfigure(encoding='utf-8') 

class MyClient(discord.Client):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.translator = Translator()

    async def on_ready(self):
        print(f'Logged in as {self.user}')

    async def on_message(self, message: discord.Message):
        # Exclude messages that mention @here or @everyone or are from bots
        if (not message.author.bot and 
            "@here" not in message.content and 
            "@everyone" not in message.content and 
            message.channel.id != 1332992061842128956):
            
            # Translate message to English if necessary
            translated_text = await self.translate_message(message.content)
            
            # Proceed only if translation was successful
            if translated_text and any(keyword.lower() in translated_text.lower() for keyword in keywords):
                await self.send_notif(message, translated_text)

    async def translate_message(self, text: str) -> str:
        try:
            translated = self.translator.translate(text, dest='en')
            if translated and translated.text:  # Ensure translation was successful and not empty
                if translated.src != 'en':
                    return translated.text
                return text
        except Exception as e:
            print(f"Translation error: {e}")
            return None  # Return None if translation fails
        return None

    async def send_notif(self, message: discord.Message, translated_text: str):
        # Generate the message link
        message_link = f"https://discord.com/channels/{message.guild.id}/{message.channel.id}/{message.id}"
        
        # Format the notification message to include message content, username, display name, channel name, server name, and message link
        notification = (
            f"# 🦊{translated_text}🦊\n"
            f"> **Username:** {message.author.name}\n"
            f"> **Display Name:** {message.author.display_name}\n"
            f"> **Channel Name:** {message.channel.name}\n"
            f"> **Server Name:** {message.guild.name}\n"
            f"> **Message Link:** [Click Here]({message_link})"
        )

        # Send notification to the specified Discord channel
        discord_channel = self.get_channel(d['channel_to_send_to'])
        if discord_channel:
            await discord_channel.send(notification)

        # Conditionally send notification to Telegram
        if d.get('enable_telegram'):
            await self.send_to_telegram(notification)

    async def send_to_telegram(self, message: str):
        telegram_url = f"https://api.telegram.org/bot{d['telegram_bot_token']}/sendMessage"
        payload = {
            'chat_id': d['telegram_chat_id'],
            'text': self.sanitize_message(message),
            'parse_mode': 'Markdown'  # To support Markdown formatting
        }
        retry_after = 1
        while True:
            async with aiohttp.ClientSession() as session:
                async with session.post(telegram_url, data=payload) as response:
                    if response.status == 200:
                        break
                    elif response.status == 429:
                        response_data = await response.json()
                        retry_after = int(response_data['parameters']['retry_after'])
                        print(f"Rate limited by Telegram. Retrying after {retry_after} seconds.")
                        await asyncio.sleep(retry_after)
                    else:
                        print(f"Failed to send message to Telegram. Status code: {response.status}, Response: {await response.text()}")
                        break

    def sanitize_message(self, message: str) -> str:
        return message.replace('_', '\\_').replace('*', '\\*').replace('[', '\\[').replace(']', '\\]').replace('(', '\\(').replace(')', '\\)').replace('~', '\\~').replace('`', '\\`').replace('>', '\\>').replace('#', '\\#').replace('+', '\\+').replace('-', '\\-').replace('=', '\\=').replace('|', '\\|').replace('{', '\\{').replace('}', '\\}').replace('.', '\\.').replace('!', '\\!')

# Load configuration from file
with open("config.json") as f:
    d = json.load(f)

# Define the list of keywords and phrases
keywords = [
    "stak", "wallet", "cant", "can't", "delegat", "undelegate", "error", "revert", "fail", "meta", "help", "execution", "fix", "bug", "issue", "load", "ledger", "keplr", "swap", "bridge"
    # Add more keywords and phrases as needed
]

# Create the client and run the bot
client = MyClient()
client.run(d['user_token'])
