import csv
import os
from datetime import datetime

import fitz  # PyMuPDF
from docx import Document


CV_FOLDER = r"C:\Users\HP\OneDrive\Desktop\CVs"

CAREER_LABELS = ["tech", "marketing", "creative", "business", "other"]

OUTPUT_COLUMNS = [
    "file_name",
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


def load_reviewed_files(output_file):
    """
    Load reviewed CVs so we can continue where we stopped.
    """
    if not os.path.exists(output_file):
        return set()

    reviewed = set()

    with open(output_file, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            file_name = row.get("file_name", "").strip()
            status = row.get("status", "").strip().lower()

            if file_name and status == "done":
                reviewed.add(file_name)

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


def save_review(output_file, row):
    with open(output_file, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
        writer.writerow(row)


def main():
    print("=== Manual PDF/DOCX CV Review Tool ===")

    reviewer = input("Enter reviewer name: ").strip()
    if not reviewer:
        reviewer = "Reviewer"

    output_file = "manual_gold_dataset.csv"

    if not os.path.exists(CV_FOLDER):
        print(f"ERROR: CV folder not found: {CV_FOLDER}")
        return

    create_output_file(output_file)
    reviewed_files = load_reviewed_files(output_file)

    print(f"Already reviewed CVs: {len(reviewed_files)}")

    files = [
        f for f in os.listdir(CV_FOLDER)
        if f.lower().endswith((".pdf", ".docx"))
    ]

    if not files:
        print("No PDF or DOCX files found.")
        return

    print(f"\nFound CV files: {len(files)}")
    print(f"Saving reviews to: {output_file}")
    print("Type Ctrl + C anytime to stop.\n")

    for file_name in files:

        # ✅ SKIP already reviewed files
        if file_name in reviewed_files:
            print(f"Skipping already reviewed: {file_name}")
            continue

        file_path = os.path.join(CV_FOLDER, file_name)

        print("\n" + "=" * 90)
        print(f"File: {file_name}")
        print("=" * 90)

        try:
            text = extract_text(file_path)
        except Exception as e:
            print(f"Could not read file: {e}")
            continue

        if len(text.strip()) < 50:
            print("Could not extract enough readable text from this CV.")
            continue

        print(text[:5000])
        print("\n" + "=" * 90)

        action = input("Review this CV? (y = yes, s = skip, q = quit): ").strip().lower()

        if action == "q":
            print("Stopped.")
            break

        if action == "s":
            continue

        career_label = ask_choice(
            "Career label (tech / marketing / creative / business / other): ",
            CAREER_LABELS
        )

        print("\nScore guide:")
        print("0 = weak")
        print("1 = average")
        print("2 = strong\n")

        ats_score = ask_score("ATS score (0/1/2): ")
        writing_score = ask_score("Writing score (0/1/2): ")
        achievement_score = ask_score("Achievement score (0/1/2): ")
        relevance_score = ask_score("Relevance score (0/1/2): ")

        suggested_quality = suggest_quality(
            ats_score,
            writing_score,
            achievement_score,
            relevance_score
        )

        print(f"\nSuggested final quality_label: {suggested_quality}")
        quality_label = input("Press Enter to accept, or type 0/1/2 manually: ").strip()

        if quality_label not in ["0", "1", "2"]:
            quality_label = suggested_quality

        notes = input("Short notes: ").strip()

        review_row = {
            "file_name": file_name,
            "career_label": career_label,
            "quality_label": quality_label,
            "ats_score": ats_score,
            "writing_score": writing_score,
            "achievement_score": achievement_score,
            "relevance_score": relevance_score,
            "reviewer": reviewer,
            "status": "done",
            "notes": notes,
            "reviewed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

        save_review(output_file, review_row)
        reviewed_files.add(file_name)

        print("\nSaved review successfully.")

    print("\nDone.")


if __name__ == "__main__":
    main()