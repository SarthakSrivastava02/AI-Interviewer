import io
from pypdf import PdfReader

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extracts text content from PDF file bytes."""
    try:
        pdf_file = io.BytesIO(file_bytes)
        reader = PdfReader(pdf_file)
        text_content = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                text_content.append(page_text)
        return "\n".join(text_content).strip()
    except Exception as e:
        print(f"Error parsing PDF: {e}")
        return ""

def extract_text_from_txt(file_bytes: bytes) -> str:
    """Extracts text content from plain text file bytes."""
    try:
        return file_bytes.decode("utf-8", errors="ignore").strip()
    except Exception as e:
        print(f"Error parsing plain text: {e}")
        return ""

def parse_resume(filename: str, file_bytes: bytes) -> str:
    """Parses resume file content based on file extension."""
    lower_filename = filename.lower()
    if lower_filename.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    elif lower_filename.endswith((".txt", ".md", ".json")):
        return extract_text_from_txt(file_bytes)
    else:
        # Fallback to string decoding if it's text-like
        return extract_text_from_txt(file_bytes)
