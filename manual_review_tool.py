import csv
import hashlib
import os
import time
from datetime import datetime

import fitz  # PyMuPDF
from docx import Document


CV_FOLDER = r"C:\Users\seif\OneDrive\Desktop\cvs\CV-Reviewer\cv-m"

CAREER_LABELS = ["tech", "marketing", "creative", "business", "other"]

OUTPUT_COLUMNS = [
    "cv_text",
    "career_label",
    "quality_label",
    "ats_score",
    "writing_score",
    "achievement_score",
    "relevance_score",
    "reviewer",
    "status",
    "notes",
    "reviewed_at",
]


def extract_pdf_text(file_path):
    text_parts = []
    with fitz.open(file_path) as doc:
        for page in doc:
            text_parts.append(page.get_text())
    return "\n".join(text_parts).strip()


def extract_docx_text(file_path):
    doc = Document(file_path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip()).strip()


def extract_text(file_path):
    lower = file_path.lower()
    if lower.endswith(".pdf"):
        return extract_pdf_text(file_path)
    if lower.endswith(".docx"):
        return extract_docx_text(file_path)
    return ""


def create_output_file(output_file):
    if not os.path.exists(output_file):
        with open(output_file, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
            writer.writeheader()


def make_fingerprint(text):
    """
    Stable fingerprint: normalize whitespace then MD5.
    Immune to encoding quirks, trailing spaces, or line-ending differences.
    """
    normalized = " ".join(text.split())
    return hashlib.md5(normalized.encode("utf-8")).hexdigest()


def load_reviewed_fingerprints(output_file):
    """
    Load fingerprints (first 200 chars of cv_text) for all CVs with status=done.
    Used to automatically skip already-reviewed CVs at startup.
    """
    if not os.path.exists(output_file):
        return set()

    reviewed = set()
    with open(output_file, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cv_text = row.get("cv_text", "").strip()
            status = row.get("status", "").strip().lower()
            if cv_text and status == "done":
                reviewed.add(make_fingerprint(cv_text))

    return reviewed


def ask_choice(prompt, valid_options):
    while True:
        value = input(prompt).strip().lower()
        if value in valid_options:
            return value
        print(f"Invalid input. Choose from: {', '.join(valid_options)}")


def ask_score(prompt):
    while True:
        value = input(prompt).strip()
        if value in ["0", "1", "2"]:
            return value
        print("Invalid score. Enter 0, 1, or 2.")


def suggest_quality(ats, writing, achievement, relevance):
    scores = [int(ats), int(writing), int(achievement), int(relevance)]
    avg = sum(scores) / len(scores)
    if avg >= 1.75 and achievement != "0":
        return "2"
    elif avg >= 0.9:
        return "1"
    else:
        return "0"


def save_review(output_file, row, retries=10, wait_seconds=3):
    """
    Save a review row to the CSV.
    Retries automatically if the file is locked (e.g. open in Excel).
    """
    for attempt in range(1, retries + 1):
        try:
            with open(output_file, "a", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
                writer.writerow(row)
            return  # success
        except PermissionError:
            if attempt == retries:
                print(f"\n❌ Could not save after {retries} attempts. "
                      f"Please close the CSV in Excel and restart.")
                raise
            print(f"\n⚠  File is locked (attempt {attempt}/{retries}). "
                  f"Close the CSV in Excel — retrying in {wait_seconds}s...")
            time.sleep(wait_seconds)


def main():
    print("=== Manual PDF/DOCX CV Review Tool ===")

    reviewer = input("Enter reviewer name: ").strip()
    if not reviewer:
        reviewer = "Reviewer"

    output_file = r"C:\Users\seif\OneDrive\Desktop\cvs\CV-Reviewer\manual_gold_dataset.csv"

    if not os.path.exists(CV_FOLDER):
        print(f"ERROR: CV folder not found: {CV_FOLDER}")
        return

    create_output_file(output_file)

    # Load fingerprints of all already-reviewed CVs ONCE at startup
    reviewed_fingerprints = load_reviewed_fingerprints(output_file)
    print(f"Already reviewed CVs in dataset: {len(reviewed_fingerprints)}")

    files = [
        f for f in os.listdir(CV_FOLDER)
        if f.lower().endswith((".pdf", ".docx"))
    ]

    if not files:
        print("No PDF or DOCX files found.")
        return

    # Count how many will actually need review before starting
    print(f"Total CV files found: {len(files)}")
    print(f"Saving reviews to: {output_file}")
    print("Type Ctrl+C anytime to stop.\n")

    skipped_count = 0

    for file_name in files:
        file_path = os.path.join(CV_FOLDER, file_name)

        try:
            text = extract_text(file_path)
        except Exception as e:
            print(f"\n⚠  Could not read '{file_name}': {e}")
            continue

        if len(text.strip()) < 50:
            print(f"\n⚠  Skipping '{file_name}' — not enough readable text.")
            continue

        # ── AUTO-SKIP: CV already in dataset ─────────────────────────────────
        fingerprint = make_fingerprint(text)
        if fingerprint in reviewed_fingerprints:
            skipped_count += 1
            print(f"⏭  [{skipped_count}] Already in dataset — auto-skipping: {file_name}")
            continue
        # ─────────────────────────────────────────────────────────────────────

        print("\n" + "=" * 90)
        print(f"File: {file_name}")
        print("=" * 90)
        print(text[:5000])
        print("\n" + "=" * 90)

        action = input("Review this CV? (y = yes, s = skip, q = quit): ").strip().lower()

        if action == "q":
            print("Stopped.")
            break

        if action == "s":
            continue

        # Re-check fingerprint in case dataset was updated externally between iterations
        if make_fingerprint(text) in reviewed_fingerprints:
            print("\n🔁 This CV is already in the dataset as reviewed.")
            print("   Skipping to avoid duplicate entry.\n")
            continue

        career_label = ask_choice(
            "Career label (tech / marketing / creative / business / other): ",
            CAREER_LABELS
        )

        print("\nScore guide:")
        print("  0 = weak")
        print("  1 = average")
        print("  2 = strong\n")

        ats_score         = ask_score("ATS score        (0/1/2): ")
        writing_score     = ask_score("Writing score    (0/1/2): ")
        achievement_score = ask_score("Achievement score(0/1/2): ")
        relevance_score   = ask_score("Relevance score  (0/1/2): ")

        suggested_quality = suggest_quality(
            ats_score, writing_score, achievement_score, relevance_score
        )

        print(f"\nSuggested final quality_label: {suggested_quality}")
        quality_label = input("Press Enter to accept, or type 0/1/2 manually: ").strip()

        if quality_label not in ["0", "1", "2"]:
            quality_label = suggested_quality

        notes = input("Short notes: ").strip()

        review_row = {
            "cv_text":           text,
            "career_label":      career_label,
            "quality_label":     quality_label,
            "ats_score":         ats_score,
            "writing_score":     writing_score,
            "achievement_score": achievement_score,
            "relevance_score":   relevance_score,
            "reviewer":          reviewer,
            "status":            "done",
            "notes":             notes,
            "reviewed_at":       datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        save_review(output_file, review_row)

        # Add to in-memory set so duplicates later in the same session are also skipped
        reviewed_fingerprints.add(make_fingerprint(text))

        print("\n✅ Saved review successfully.")

    print(f"\nDone. Auto-skipped {skipped_count} already-reviewed CVs.")


if __name__ == "__main__":
    main()