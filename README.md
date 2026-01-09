# Court Form Title Formatter

A Python script that extracts and formats document titles from court form PDFs using AWS services:
- **Amazon Textract** - Extracts text from PDF documents
- **Amazon Bedrock (Claude)** - Intelligently identifies titles and form numbers

## Features

- Extracts document titles and form numbers from court form PDFs
- Formats titles: capitalizes every word, removes commas and symbols
- Outputs formatted title to console in format: `Title Text {FormNumber}`
- Saves results to CSV file for record-keeping

## Prerequisites

1. **Python 3.8+**

2. **Poppler** (required for PDF to image conversion):
   ```bash
   # macOS
   brew install poppler
   
   # Ubuntu/Debian
   sudo apt-get install poppler-utils
   
   # Windows
   # Download from: https://github.com/oschwartz10612/poppler-windows/releases
   ```

3. **AWS Account** with access to:
   - Amazon Textract
   - Amazon Bedrock (with Claude 3 Sonnet model enabled)

## Installation

1. Clone or download this repository

2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Set up AWS credentials (choose one method):
   
   **Option A: Create a `.env` file** (recommended)
   ```
   AWS_ACCESS_KEY_ID=your-access-key-id
   AWS_SECRET_ACCESS_KEY=your-secret-access-key
   AWS_REGION=us-east-1
   ```
   
   **Option B: Environment variables**
   ```bash
   export AWS_ACCESS_KEY_ID="your-access-key-id"
   export AWS_SECRET_ACCESS_KEY="your-secret-access-key"
   export AWS_REGION="us-east-1"
   ```

## AWS Setup

### Required IAM Permissions

Your AWS credentials need permissions for:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "textract:DetectDocumentText"
            ],
            "Resource": "*"
        },
        {
            "Effect": "Allow",
            "Action": [
                "bedrock:InvokeModel"
            ],
            "Resource": "arn:aws:bedrock:*::foundation-model/anthropic.claude-3-sonnet-20240229-v1:0"
        }
    ]
}
```

### Enable Bedrock Model Access

1. Go to the AWS Console → Amazon Bedrock
2. Navigate to "Model access" in the left sidebar
3. Request access to **Anthropic Claude 3 Sonnet**
4. Wait for access to be granted (usually immediate)

## Usage

```bash
python format_court_form.py path/to/court_form.pdf
```

### Example

```bash
python format_court_form.py ./forms/adr103.pdf
```

**Console Output:**
```
Processing: adr103.pdf...
  Converting PDF to image...
  Extracting text with Textract...
  Identifying title with Bedrock Claude...
Petition To Confirm Modify Or Correct Private Arbitration Award {ADR-103}
Saved to: output/form_titles.csv
```

**CSV Output** (saved to `output/form_titles.csv`):
| filename | original_title | form_number | formatted_title | timestamp |
|----------|----------------|-------------|-----------------|-----------|
| adr103.pdf | PETITION TO CONFIRM, MODIFY, OR CORRECT PRIVATE ARBITRATION AWARD | ADR-103 | Petition To Confirm Modify Or Correct Private Arbitration Award {ADR-103} | 2026-01-09T10:30:00 |

## Output

- **Console**: Prints the formatted title with form number in brackets
- **CSV File**: Appends results to `output/form_titles.csv` with:
  - Original filename
  - Original extracted title
  - Form number
  - Formatted title
  - Timestamp

## Troubleshooting

### "AccessDeniedException" for Bedrock
- Ensure you've enabled model access for Claude 3 Sonnet in the AWS Console
- Verify your IAM policy includes `bedrock:InvokeModel` permission

### "InvalidParameterException" for Textract
- Ensure the PDF is not corrupted
- Try reducing DPI if the image is too large (edit `dpi=150` in the script)

### Credentials not found
- Verify your `.env` file is in the same directory as the script
- Check that environment variables are exported in your shell
