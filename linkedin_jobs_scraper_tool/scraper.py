import json
import time
import csv
import urllib.parse
from datetime import datetime
from selenium.webdriver import Chrome, Edge, Firefox, Keys
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from datetime import date
from google.cloud import storage
from .config import *
from .utils import ensure_dir, safe_get_text, safe_get_attr, load_existing_job_ids
import  random


class JobScraper:
    def __init__(self, job_title: str, driver_name=DEFAULT_DRIVER, headless=HEADLESS, gcs_bucket_name=None):
        self.job_title = job_title
        self.driver_name = driver_name
        self.headless = headless
        self.driver = None
        self.all_jobs = []
        self.gcs_bucket_name = gcs_bucket_name
        if gcs_bucket_name:
            self.storage_client = storage.Client()
            self.bucket = self.storage_client.bucket(gcs_bucket_name)

    def get_driver(self):
        if self.driver_name.lower() == "chrome":
            options = ChromeOptions()
            options.add_argument("--disable-notifications")
            options.add_argument("--start-maximized")
            if self.headless:
                options.add_argument("--headless")
                options.add_argument("--disable-gpu")
            return Chrome(options=options)

        elif self.driver_name.lower() == "edge":
            options = EdgeOptions()
            options.add_argument("--disable-notifications")
            options.add_argument("--start-maximized")
            if self.headless:
                options.add_argument("--headless")
                options.add_argument("--disable-gpu")
            return Edge(options=options)

        elif self.driver_name.lower() == "firefox":
            options = FirefoxOptions()
            options.set_preference("dom.webnotifications.enabled", False)
            options.set_preference("dom.push.enabled", False)
            if self.headless:
                options.add_argument("--headless")
            return Firefox(options=options)
        else:
            raise ValueError("Unsupported driver name")

    def save_job_as_json(self, job_data, folder):
        ensure_dir(folder)
        job_id = job_data.get("job_id") or str(int(time.time() * 1000))
        filepath = os.path.join(folder, f"{job_id}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(job_data, f, ensure_ascii=False, indent=4)
        print(f"💾 Saved job: {filepath}")

    def export_summary_csv(self, folder):
        if not self.all_jobs:
            print("⚠️ No jobs to export.")
            return
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        safe_title = self.job_title.replace(" ", "_").lower()
        csv_path = os.path.join(folder, f"linkedin_jobs_{safe_title}_{timestamp}.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as cf:
            writer = csv.DictWriter(cf, fieldnames=self.all_jobs[0].keys())
            writer.writeheader()
            writer.writerows(self.all_jobs)
        print(f"📦 Summary CSV exported: {csv_path}")

    def scroll_until_end(self):
        last_count = 0
        idle_scrolls = 0
        while True:
            job_cards = self.driver.find_elements(By.CSS_SELECTOR, "li[data-occludable-job-id]")
            current_count = len(job_cards)
            if current_count > last_count:
                last_count = current_count
                idle_scrolls = 0
            else:
                idle_scrolls += 1
            if idle_scrolls >= MAX_IDLE_SCROLLS:
                break
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(SCROLL_PAUSE)
        return self.driver.find_elements(By.CSS_SELECTOR, "li[data-occludable-job-id]")

    def click_next_button(self):
        try:
            next_button = self.driver.find_element(By.CSS_SELECTOR, 'button[aria-label="View next page"]')
            if "disabled" in next_button.get_attribute("class") or not next_button.is_enabled():
                return False
            self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
            time.sleep(random.randint(1, 2))
            next_button.click()
            time.sleep(random.randint(1, 3))
            return True
        except:
            return False

    def scrape(self, filters=None):
        """
        Scrape LinkedIn jobs using dynamic filters.

        filters dict keys:
            - remote: bool
            - experience_level: str
            - location: str
            - max_pages: int
        """
        if filters is None:
            filters = {
                "remote": True,
                "experience_level": "2",
                "location": "Paris, France",
                "max_pages": 3
            }

        remote_only = filters.get("remote", DEFAULT_FILTERS["remote"])
        experience_level = filters.get("experience_level", DEFAULT_FILTERS["experience_level"])
        location_filter = filters.get("location", DEFAULT_FILTERS["location"])
        max_pages = filters.get("max_pages", DEFAULT_FILTERS["max_pages"])

        if not LINKEDIN_EMAIL or not LINKEDIN_PASSWORD:
            raise ValueError("Set LINKEDIN_EMAIL and LINKEDIN_PASSWORD in .env")

        self.driver = self.get_driver()
        wait = WebDriverWait(self.driver, WAIT_TIMEOUT)
        base_folder = os.path.join(OUTPUT_FOLDER, self.job_title.replace(" ", "_").lower())
        ensure_dir(base_folder)

        try:
            # --- Login ---
            self.driver.get("https://www.linkedin.com/login")
            self.driver.find_element(By.ID, "username").send_keys(LINKEDIN_EMAIL)
            self.driver.find_element(By.ID, "password").send_keys(LINKEDIN_PASSWORD + Keys.RETURN)
            wait.until(EC.presence_of_element_located((By.ID, "global-nav-search")))

            encoded = urllib.parse.quote(self.job_title)
            search_url = f"https://www.linkedin.com/jobs/search/?keywords={encoded}&f_E={experience_level}"
            if remote_only:
                search_url += "&f_WT=2"
            if location_filter:
                search_url += f"&location={urllib.parse.quote(location_filter)}"

            self.driver.get(search_url)
            wait.until(EC.presence_of_all_elements_located((By.CLASS_NAME, "scaffold-layout__list")))
            page_number = 1

            JOBS = "jobs"
            current_date = date.today().strftime("%d/%m/%y")
            path = os.path.join(base_folder, "jobs", current_date)
            existing_job_ids = load_existing_job_ids(JOBS)

            while True:
                job_cards = self.scroll_until_end()
                for card in job_cards:
                    try:
                        job_id = card.get_attribute("data-occludable-job-id")
                        if job_id in existing_job_ids:
                            print(f"⚠️ Job {job_id} already scraped. Skipping.")
                            continue

                        self.driver.execute_script("arguments[0].scrollIntoView(true);", card)
                        card.click()
                        time.sleep(SCROLL_PAUSE)
                        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".jobs-description__content")))


                        location_card = safe_get_text(card, ".job-card-container__metadata-wrapper li span")
                        location = location_card if location_card else location_filter

                        job = {
                            "job_id": job_id,
                            "title": safe_get_text(card, "a.job-card-container__link"),
                            "company": safe_get_text(card, ".artdeco-entity-lockup__subtitle"),
                            "location": location,
                            "logo": safe_get_attr(card, "img", "src"),
                            "job_link": safe_get_attr(card, "a.job-card-container__link", "href"),
                            "description": safe_get_text(self.driver, ".jobs-description__content"),
                            "page_number": page_number,
                            "scraped_at": datetime.now().isoformat(),
                        }


                        self.all_jobs.append(job)
                        #self.save_job_as_json_on_gcs(job, "jobs")
                        self.save_job_as_json(job, path)

                    except Exception as e:
                        print(f"❌ Error scraping job {job_id}: {e}")
                        continue

                # --- Pagination ---
                if max_pages and page_number >= max_pages:
                    break
                if not self.click_next_button():
                    break
                page_number += 1

        finally:
            self.driver.quit()

    def save_job_as_json_on_gcs(self, job_data, folder=None):
        job_id = job_data.get("job_id") or str(int(time.time() * 1000))
        json_data = json.dumps(job_data, ensure_ascii=False, indent=4)

        if self.gcs_bucket_name:

            blob_path = f"{self.job_title.replace(' ', '_').lower()}/jobs/{job_id}.json"
            blob = self.bucket.blob(blob_path)
            blob.upload_from_string(json_data, content_type="application/json")
            print(f"💾 Saved job to GCS: gs://{self.gcs_bucket_name}/{blob_path}")
        else:
            print("Please make sure your bucket are defined")
