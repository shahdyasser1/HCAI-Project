
from pathlib import Path
import fitz  # PyMuPDF

# Define folders
DATASETS_DIR = Path("dataset")
OUTPUT_DIR = Path("extracted_leaflets")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def extract_pdf_text(pdf_path: Path) -> str:
    """Extract text from a PDF file."""
    extracted_text = []

    with fitz.open(pdf_path) as pdf:
        for page_number, page in enumerate(pdf, start=1):
            text = page.get_text("text")

            if text.strip():
                extracted_text.append(
                    f"## Page {page_number}\n\n{text.strip()}"
                )

    return "\n\n".join(extracted_text)


def main():
    pdf_files = list(DATASETS_DIR.glob("*.pdf"))

    if not pdf_files:
        print("No PDF files found in datasets folder.")
        return

    converted = 0
    skipped = 0

    for pdf_path in pdf_files:

        # Expected Markdown filename
        md_path = OUTPUT_DIR / f"{pdf_path.stem}.md"

        # Skip if Markdown already exists
        if md_path.exists():
            print(f"Already extracted: {pdf_path.name}")
            skipped += 1
            continue

        try:
            print(f"Extracting: {pdf_path.name}")

            text = extract_pdf_text(pdf_path)

            if not text.strip():
                print(f"Warning: No text found in {pdf_path.name}")
                continue

            markdown_content = f"""# {pdf_path.stem}

{text}
"""

            md_path.write_text(
                markdown_content,
                encoding="utf-8"
            )

            print(f"Saved: {md_path.name}")
            converted += 1

        except Exception as e:
            print(f"Error processing {pdf_path.name}: {e}")

    print("\n========== SUMMARY ==========")
    print(f"New files converted: {converted}")
    print(f"Already extracted: {skipped}")
    print("Done!")


if __name__ == "__main__":
    main()
