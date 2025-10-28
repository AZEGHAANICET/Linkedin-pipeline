"""
config.py

Configuration file for linkedin_scraper package.
Centralizes credentials, driver settings, output folders, wait times, and search defaults.
"""
import os
from dotenv import load_dotenv
import random
load_dotenv()  # Load credentials from .env

# -------------------
# LinkedIn credentials
# -------------------
LINKEDIN_EMAIL = os.getenv("LINKEDIN_EMAIL", "")
LINKEDIN_PASSWORD = os.getenv("LINKEDIN_PASSWORD", "")

# -------------------
# Browser configuration
# -------------------
DEFAULT_DRIVER = "edge"        # "chrome", "edge", "firefox"
HEADLESS = False
WAIT_TIMEOUT = random.randint(5, 15)
SCROLL_PAUSE = 2
MAX_IDLE_SCROLLS = 5

# -------------------
# Output
# -------------------
OUTPUT_FOLDER = "output"

# -------------------
# Default filters
# -------------------
DEFAULT_FILTERS = {
    "remote": False,
    "experience_level": "2",  # 1=Internship, 2=Entry-level, 3=Associate
    "location": "",           # Optional
    "max_pages": None         # Scrape all pages by default
}

