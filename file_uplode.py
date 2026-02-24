from PyPDF2 import PdfReader
from docx import Document
from fastapi import UploadFile, File

def extract_text_pdf(file):
    reader = PdfReader(file.file)
    text =""
    for i in reader.pages:
        text += i.extract_text() or ""
    return text

def extract_text_doc(file):
    doc = Document(file.file)
    text = "\n".join([para.text for para in doc.paragraphs])
    return text
