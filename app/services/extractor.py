"""
Text extraction service for PDF, DOCX, and TXT files.

Handles empty/scanned PDFs with clear feedback.
"""
import os
import logging
from flask import current_app


logger = logging.getLogger(__name__)


class ExtractionResult:
    """Result of text extraction with success status and optional error message."""
    def __init__(self, text=None, error=None, warning=None):
        self.text = text
        self.error = error
        self.warning = warning

    @property
    def success(self):
        return self.error is None

    @property
    def has_text(self):
        return self.text is not None and len(self.text.strip()) > 0

    def __bool__(self):
        return self.success

    def __str__(self):
        return self.text or ''


def extract_text(blob_path, file_type):
    """
    Extract text from a document file.

    Args:
        blob_path: Relative path to file in storage
        file_type: File extension ('pdf', 'docx', 'txt')

    Returns:
        ExtractionResult with text, error, and/or warning
    """
    from app.services.storage import download_file

    try:
        # Download file from storage (works for both local and Azure)
        file_bytes = download_file(blob_path)

        if not file_bytes:
            return ExtractionResult(error='File is empty (0 bytes)')

        # Write to temporary file for extraction libraries
        import tempfile
        with tempfile.NamedTemporaryFile(delete=False, suffix=f'.{file_type}') as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        try:
            if file_type == 'pdf':
                return _extract_pdf(tmp_path)
            elif file_type == 'docx':
                return _extract_docx(tmp_path)
            elif file_type == 'txt':
                return _extract_txt(tmp_path)
            else:
                return ExtractionResult(error=f'Unsupported file type: {file_type}')
        finally:
            # Clean up temp file
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    except FileNotFoundError:
        return ExtractionResult(error='File not found in storage')
    except Exception as e:
        logger.error(f'Text extraction failed for {blob_path}: {e}', exc_info=True)
        return ExtractionResult(error=f'Extraction failed: {str(e)}')


def _extract_pdf(file_path):
    """Extract text from PDF using PyMuPDF. Detects scanned/empty PDFs."""
    import fitz  # PyMuPDF

    text_parts = []
    total_chars = 0
    pages_with_text = 0

    try:
        with fitz.open(file_path) as doc:
            page_count = len(doc)

            if page_count == 0:
                return ExtractionResult(error='PDF has no pages')

            for page_num, page in enumerate(doc):
                # Try text extraction first
                page_text = page.get_text()

                if page_text and page_text.strip():
                    text_parts.append(page_text)
                    total_chars += len(page_text.strip())
                    pages_with_text += 1
                else:
                    # Check if page has images (likely scanned)
                    images = page.get_images(full=True)
                    if images:
                        logger.info(f'Page {page_num + 1} has {len(images)} image(s) but no extractable text')

        full_text = '\n'.join(text_parts).strip()

        if not full_text:
            # No text extracted from any page
            if page_count == 1:
                return ExtractionResult(
                    error='No text could be extracted from this PDF. It may be scanned, image-based, or password-protected.'
                )
            else:
                return ExtractionResult(
                    error=f'No text could be extracted from this {page_count}-page PDF. It may be scanned or image-based.'
                )

        # Warn if very little text extracted (possible scanned PDF)
        warning = None
        if pages_with_text < page_count * 0.5:  # Less than 50% of pages have text
            warning = f'Only {pages_with_text} of {page_count} pages contained extractable text. The PDF may be partially scanned.'
        elif total_chars < 100:
            warning = f'Very little text extracted ({total_chars} chars). The PDF may be mostly images or scanned.'

        return ExtractionResult(text=full_text, warning=warning)

    except fitz.FileDataError:
        return ExtractionResult(error='Invalid or corrupted PDF file')
    except ValueError as e:
        if 'encrypted' in str(e).lower() or 'password' in str(e).lower():
            return ExtractionResult(error='PDF is password-protected. Please remove the password before uploading.')
        logger.error(f'PDF extraction error for {file_path}: {e}', exc_info=True)
        return ExtractionResult(error=f'PDF extraction failed: {str(e)}')
    except Exception as e:
        logger.error(f'PDF extraction error for {file_path}: {e}', exc_info=True)
        return ExtractionResult(error=f'PDF extraction failed: {str(e)}')


def _extract_docx(file_path):
    """Extract text from DOCX using python-docx."""
    from docx import Document as DocxDocument
    from docx.opc.exceptions import PackageNotFoundError

    try:
        doc = DocxDocument(file_path)

        # Extract from paragraphs
        text_parts = []
        for para in doc.paragraphs:
            if para.text and para.text.strip():
                text_parts.append(para.text)

        # Also extract from tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text and cell.text.strip():
                        text_parts.append(cell.text)

        full_text = '\n'.join(text_parts).strip()

        if not full_text:
            return ExtractionResult(error='No text found in DOCX file. It may be empty or contain only images.')

        return ExtractionResult(text=full_text)

    except PackageNotFoundError:
        return ExtractionResult(error='Invalid or corrupted DOCX file')
    except Exception as e:
        logger.error(f'DOCX extraction error for {file_path}: {e}', exc_info=True)
        return ExtractionResult(error=f'DOCX extraction failed: {str(e)}')


def _extract_txt(file_path):
    """Extract text from plain text file with encoding detection."""
    import chardet

    try:
        # Detect encoding
        with open(file_path, 'rb') as f:
            raw_data = f.read(10000)  # Sample for detection
            detected = chardet.detect(raw_data)
            encoding = detected.get('encoding') or 'utf-8'

        # Read with detected encoding
        with open(file_path, 'r', encoding=encoding, errors='replace') as f:
            full_text = f.read().strip()

        if not full_text:
            return ExtractionResult(error='Text file is empty')

        return ExtractionResult(text=full_text)

    except UnicodeDecodeError:
        # Fallback: try with errors='ignore'
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                full_text = f.read().strip()
            if not full_text:
                return ExtractionResult(error='Text file is empty or contains no readable text')
            return ExtractionResult(text=full_text, warning='Some characters could not be decoded and were replaced')
        except Exception as e:
            return ExtractionResult(error=f'Text file encoding error: {str(e)}')
    except Exception as e:
        logger.error(f'TXT extraction error for {file_path}: {e}', exc_info=True)
        return ExtractionResult(error=f'Text file extraction failed: {str(e)}')