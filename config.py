DB = dict(host="localhost", user="root", password="YOUR_MYSQL_PASSWORD", database="smartbite")
ADMIN_PASSWORD = "admin123"
SECRET_KEY = "change-this-key"
GST_RATE = "0.05"

# Put your real password in config_local.py (ignored by Git), not in this file.
try:
    from config_local import *
except ImportError:
    pass
