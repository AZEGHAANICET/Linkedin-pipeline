import os
from selenium.webdriver.common.by import By
import json


def ensure_dir(path: str):
    """Ensure folder exists."""
    os.makedirs(path, exist_ok=True)

def safe_get_text(element, selector: str) -> str:
    """Return element text safely."""
    try:
        return element.find_element(By.CSS_SELECTOR, selector).text.strip()
    except:
        return ""

def safe_get_attr(element, selector: str, attr: str) -> str:
    """Return element attribute safely."""
    try:
        return element.find_element(By.CSS_SELECTOR, selector).get_attribute(attr)
    except:
        return ""


def load_existing_job_ids(folder):
    """Return a set of all job_ids already saved in folder."""
    job_ids = set()
    if not os.path.exists(folder):
        return job_ids

    for filename in os.listdir(folder):
        if filename.endswith(".json"):
            filepath = os.path.join(folder, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    job = json.load(f)
                    job_ids.add(job.get("job_id"))
            except:
                continue
    return job_ids

