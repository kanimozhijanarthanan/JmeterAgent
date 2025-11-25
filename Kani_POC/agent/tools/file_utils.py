import os
from datetime import datetime

def get_today_filename():
    today = datetime.now().strftime("%Y-%m-%d")
    return f"./results/{today}.jtl"

def file_exists(path):
    return os.path.exists(path)
