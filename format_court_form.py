#!/usr/bin/env python3
"""
Court Form Title Formatter

Extracts and formats document titles from court form PDFs using:
- Amazon Textract for text extraction
- Amazon Bedrock (Claude) for intelligent title/form number identification

Outputs formatted titles to console and appends to a CSV file.

Usage:
    python format_court_form.py path/to/court_form.pdf
"""

import argparse
import base64
import csv
import json
import os
import re
import sys
from datetime import datetime
from io import BytesIO
from pathlib import Path

import boto3
from dotenv import load_dotenv
from pdf2image import convert_from_path

# Load environment variables from .env file
# #region agent log
_dotenv_result = load_dotenv()
_log_path = Path(__file__).parent / ".cursor" / "debug.log"
_log_path.parent.mkdir(parents=True, exist_ok=True)
import time as _time
def _debug_log(hyp, loc, msg, data):
    with open(_log_path, "a") as _f:
        _f.write(json.dumps({"hypothesisId": hyp, "location": loc, "message": msg, "data": data, "timestamp": int(_time.time()*1000), "sessionId": "debug-session"}) + "\n")
_debug_log("A", "line31", "load_dotenv result", {"dotenv_loaded": _dotenv_result, "env_file_exists": (Path(__file__).parent / ".env").exists()})
# #endregion

# Output configuration
OUTPUT_DIR = Path(__file__).parent / "output"
CSV_FILE = OUTPUT_DIR / "form_titles.csv"

# AWS configuration
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
# #region agent log
_access_key = os.getenv("AWS_ACCESS_KEY_ID")
_secret_key = os.getenv("AWS_SECRET_ACCESS_KEY")
_debug_log("B,C", "line42", "env vars after load", {"access_key_len": len(_access_key) if _access_key else 0, "secret_key_len": len(_secret_key) if _secret_key else 0, "access_key_has_quotes": (_access_key.startswith('"') or _access_key.startswith("'")) if _access_key else False, "secret_key_has_quotes": (_secret_key.startswith('"') or _secret_key.startswith("'")) if _secret_key else False, "region": AWS_REGION})
# #endregion


def get_aws_clients():
    """
    Initialize AWS clients for Textract and Bedrock.
    
    Returns:
        Tuple of (textract_client, bedrock_client)
    """
    # Create session with credentials from environment
    _ak = os.getenv("AWS_ACCESS_KEY_ID")
    _sk = os.getenv("AWS_SECRET_ACCESS_KEY")
    _st = os.getenv("AWS_SESSION_TOKEN")  # Required for temporary credentials (ASIA* keys)
    # #region agent log
    _debug_log("D", "get_aws_clients", "boto3 session params", {"access_key_len": len(_ak) if _ak else 0, "secret_key_len": len(_sk) if _sk else 0, "session_token_len": len(_st) if _st else 0, "access_key_prefix": _ak[:4] if _ak and len(_ak) > 4 else "N/A", "region": AWS_REGION})
    # #endregion
    session = boto3.Session(
        aws_access_key_id=_ak,
        aws_secret_access_key=_sk,
        aws_session_token=_st,  # Pass session token for temporary credentials
        region_name=AWS_REGION
    )
    # #region agent log
    _creds = session.get_credentials()
    _debug_log("D,E", "get_aws_clients", "session created", {"has_creds": _creds is not None, "creds_access_key_prefix": _creds.access_key[:4] if _creds and _creds.access_key else "N/A", "has_token": _creds.token is not None if _creds else False})
    # #endregion
    
    textract_client = session.client("textract")
    bedrock_client = session.client("bedrock-runtime")
    
    return textract_client, bedrock_client


def convert_pdf_to_image_bytes(pdf_path: str) -> bytes:
    """
    Convert the first page of a PDF to image bytes.
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        PNG image bytes
    """
    # Convert first page of PDF to image
    images = convert_from_path(pdf_path, first_page=1, last_page=1, dpi=150)
    
    if not images:
        raise ValueError("Could not convert PDF to image")
    
    # Get the first page
    image = images[0]
    
    # Convert to bytes
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    
    return buffer.read()


def extract_text_with_textract(textract_client, image_bytes: bytes) -> str:
    """
    Use Amazon Textract to extract text from the document image.
    
    Args:
        textract_client: Boto3 Textract client
        image_bytes: PNG image bytes
        
    Returns:
        Extracted text as a string
    """
    # #region agent log
    _debug_log("E", "extract_text_with_textract", "calling textract", {"image_bytes_len": len(image_bytes)})
    # #endregion
    response = textract_client.detect_document_text(
        Document={"Bytes": image_bytes}
    )
    
    # Extract all LINE blocks and join them
    lines = []
    for block in response.get("Blocks", []):
        if block["BlockType"] == "LINE":
            lines.append(block["Text"])
    
    return "\n".join(lines)


def identify_title_and_form_number(bedrock_client, extracted_text: str) -> dict:
    """
    Use Amazon Bedrock (Claude) to identify the document title and form number
    from the extracted text.
    
    Args:
        bedrock_client: Boto3 Bedrock Runtime client
        extracted_text: Text extracted from the document
        
    Returns:
        Dictionary with 'title' and 'form_number' keys
    """
    prompt = f"""You are a document analysis assistant. Given the following text extracted from a court form, identify:
1. The main document title (the primary heading, not subtitles or section headers)
2. The form number/code (usually in a format like "ADR-103", "F207-143-000", or similar alphanumeric codes)

Extracted text:
---
{extracted_text}
---

Return your response as a JSON object with exactly these keys:
- "title": The main title of the document
- "form_number": The form number/code (use empty string if not found)

Return ONLY the JSON object, no other text."""

    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 500,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    })
    
    response = bedrock_client.invoke_model(
        modelId="anthropic.claude-3-sonnet-20240229-v1:0",
        body=body,
        contentType="application/json",
        accept="application/json"
    )
    
    # Parse the response
    response_body = json.loads(response["body"].read())
    response_text = response_body["content"][0]["text"].strip()
    
    # Remove markdown code blocks if present
    if response_text.startswith("```"):
        response_text = re.sub(r"^```(?:json)?\n?", "", response_text)
        response_text = re.sub(r"\n?```$", "", response_text)
    
    try:
        result = json.loads(response_text)
    except json.JSONDecodeError:
        raise ValueError(f"Could not parse API response as JSON: {response_text}")
    
    return {
        "title": result.get("title", ""),
        "form_number": result.get("form_number", "")
    }


def format_title(title: str) -> str:
    """
    Format the title: capitalize every word and remove commas/symbols.
    
    Args:
        title: The original title string
        
    Returns:
        Formatted title string
    """
    # Remove commas and special symbols (keep letters, numbers, and spaces)
    cleaned = re.sub(r"[^\w\s]", "", title)
    
    # Remove extra whitespace
    cleaned = " ".join(cleaned.split())
    
    # Capitalize every word
    formatted = cleaned.title()
    
    return formatted


def format_output(title: str, form_number: str) -> str:
    """
    Combine formatted title with form number in brackets.
    
    Args:
        title: The formatted title
        form_number: The form number
        
    Returns:
        Final formatted string like "Title Text {F207-143-000}"
    """
    if form_number:
        return f"{title} {{{form_number}}}"
    else:
        return title


def save_to_csv(filename: str, original_title: str, form_number: str, formatted_title: str):
    """
    Append the result to the CSV file.
    
    Args:
        filename: Original PDF filename
        original_title: The extracted title before formatting
        form_number: The extracted form number
        formatted_title: The final formatted output
    """
    # Ensure output directory exists
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Check if file exists to determine if we need headers
    file_exists = CSV_FILE.exists()
    
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        
        # Write header if new file
        if not file_exists:
            writer.writerow(["filename", "original_title", "form_number", "formatted_title", "timestamp"])
        
        # Write data row
        timestamp = datetime.now().isoformat()
        writer.writerow([filename, original_title, form_number, formatted_title, timestamp])


def check_aws_credentials():
    """Check if AWS credentials are configured."""
    if not os.getenv("AWS_ACCESS_KEY_ID"):
        print("Error: AWS_ACCESS_KEY_ID environment variable not set.", file=sys.stderr)
        return False
    if not os.getenv("AWS_SECRET_ACCESS_KEY"):
        print("Error: AWS_SECRET_ACCESS_KEY environment variable not set.", file=sys.stderr)
        return False
    return True


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description="Extract and format court form titles from PDF documents using AWS Textract and Bedrock."
    )
    parser.add_argument(
        "pdf_path",
        type=str,
        help="Path to the court form PDF file"
    )
    
    args = parser.parse_args()
    pdf_path = Path(args.pdf_path)
    
    # Validate input file
    if not pdf_path.exists():
        print(f"Error: File not found: {pdf_path}", file=sys.stderr)
        sys.exit(1)
    
    if pdf_path.suffix.lower() != ".pdf":
        print(f"Error: File must be a PDF: {pdf_path}", file=sys.stderr)
        sys.exit(1)
    
    # Check for AWS credentials
    if not check_aws_credentials():
        print("\nSet credentials with:", file=sys.stderr)
        print("  export AWS_ACCESS_KEY_ID='your-key-id'", file=sys.stderr)
        print("  export AWS_SECRET_ACCESS_KEY='your-secret-key'", file=sys.stderr)
        print("\nOr create a .env file with:", file=sys.stderr)
        print("  AWS_ACCESS_KEY_ID=your-key-id", file=sys.stderr)
        print("  AWS_SECRET_ACCESS_KEY=your-secret-key", file=sys.stderr)
        print("  AWS_REGION=us-east-1", file=sys.stderr)
        sys.exit(1)
    
    try:
        # Initialize AWS clients
        print(f"Processing: {pdf_path.name}...", file=sys.stderr)
        textract_client, bedrock_client = get_aws_clients()
        
        # Step 1: Convert PDF to image
        print("  Converting PDF to image...", file=sys.stderr)
        image_bytes = convert_pdf_to_image_bytes(str(pdf_path))
        
        # Step 2: Extract text using Textract
        print("  Extracting text with Textract...", file=sys.stderr)
        extracted_text = extract_text_with_textract(textract_client, image_bytes)
        
        # Step 3: Identify title and form number using Bedrock (Claude)
        print("  Identifying title with Bedrock Claude...", file=sys.stderr)
        extracted = identify_title_and_form_number(bedrock_client, extracted_text)
        original_title = extracted["title"]
        form_number = extracted["form_number"]
        
        # Step 4: Format the title
        formatted_title_text = format_title(original_title)
        
        # Step 5: Create final output with form number
        final_output = format_output(formatted_title_text, form_number)
        
        # Step 6: Output to console
        print(final_output)
        
        # Step 7: Save to CSV
        save_to_csv(pdf_path.name, original_title, form_number, final_output)
        print(f"Saved to: {CSV_FILE}", file=sys.stderr)
        
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
