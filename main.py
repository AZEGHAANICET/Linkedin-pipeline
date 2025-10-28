# run_combinations.py
import time
import csv
import itertools
from pathlib import Path

from linkedin_jobs_scraper_tool.config import DEFAULT_FILTERS
from linkedin_jobs_scraper_tool.scraper import JobScraper

# ---------- Configuration ----------
GCS_BUCKET = "outputs"                # ton bucket
OUTPUT_LOG = Path("runs_log.csv")
PAUSE_BETWEEN_RUNS = 20               # secondes -> augmenter si besoin
MAX_RUNS = 200                        # limite le nombre de scrapes pour éviter overload
HEADLESS = True
DRIVER_NAME = "chrome"

# ---------- Lists ----------
it_titles = [
    "Software Engineer","Software Developer","Backend Engineer","Frontend Engineer","Fullstack Engineer",
    "Site Reliability Engineer","DevOps Engineer","Platform Engineer","Cloud Engineer","Data Engineer",
    "Data Scientist","Machine Learning Engineer","MLOps Engineer","AI Engineer","NLP Engineer",
    "Computer Vision Engineer","Big Data Engineer","ETL Engineer","Data Architect","Solution Architect",
    "Security Engineer","Cybersecurity Analyst","Network Engineer","Database Administrator","Mobile Developer",
    "QA Engineer","Test Automation Engineer","Release Engineer","Technical Lead","Engineering Manager"
]



seniority = ["", "Junior", "Senior", "Lead", "Manager"]
types = ["Remote", "Hybrid", "Contract", "Internship"]

locations = ["Paris, France", "Remote", "Île-de-France", "France"]
remote_flags = [True, False]
experience_levels = ["1", "2", "3"]
max_pages = 2

# ---------- Build combinations ----------
def build_titles(base_list, seniority, types):
    titles = []
    for base in base_list:
        for s in seniority:
            for t in types:
                parts = []
                if s:
                    parts.append(s)
                parts.append(base)
                if t:
                    parts.append(t)
                title = " ".join(parts)
                titles.append(title)
    return titles

it_all_titles = build_titles(it_titles, seniority, types)


all_job_titles = list(dict.fromkeys(it_all_titles))

# ---------- Prepare CSV log ----------
if not OUTPUT_LOG.exists():
    with OUTPUT_LOG.open("w", newline="", encoding="utf-8") as cf:
        writer = csv.writer(cf)
        writer.writerow(["run_index","job_title","remote","experience_level","location","status","started_at","ended_at","note"])

run_count = 0
for idx, job_title in enumerate(all_job_titles):
    for remote_flag in remote_flags:
        for exp in experience_levels:
            for loc in locations:
                if run_count >= MAX_RUNS:
                    print(f"Reached MAX_RUNS ({MAX_RUNS}). Stopping.")
                    raise SystemExit

                run_count += 1
                print(f"\n=== RUN {run_count} / {MAX_RUNS} ===")
                print(f"title: {job_title} | remote: {remote_flag} | exp: {exp} | loc: {loc}")

                filters = {
                    "remote": remote_flag,
                    "experience_level": exp if exp is not None else DEFAULT_FILTERS["experience_level"],
                    "location": loc,
                    "max_pages": max_pages
                }

                started = time.strftime("%Y-%m-%d %H:%M:%S")
                status = "ok"
                note = ""
                try:
                    scraper = JobScraper(
                        job_title=job_title,
                        driver_name=DRIVER_NAME,
                        headless=HEADLESS,
                        gcs_bucket_name=GCS_BUCKET
                    )
                    scraper.scrape(filters=filters)
                except Exception as e:
                    status = "error"
                    note = str(e)[:400]
                    print(f"Error for {job_title}: {e}")

                ended = time.strftime("%Y-%m-%d %H:%M:%S")
                # append to log
                with OUTPUT_LOG.open("a", newline="", encoding="utf-8") as cf:
                    writer = csv.writer(cf)
                    writer.writerow([run_count, job_title, remote_flag, exp, loc, status, started, ended, note])

                print(f"Sleeping {PAUSE_BETWEEN_RUNS}s ...")
                time.sleep(PAUSE_BETWEEN_RUNS)
