import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
ADMIN_IDS = [int(i) for i in os.getenv('ADMIN_IDS', '').split(',') if i]
STORAGE_CHAT_ID = int(os.getenv('STORAGE_CHAT_ID', '0'))
