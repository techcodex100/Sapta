import io
import re
import pdfplumber
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
from PyPDF2 import PdfReader

app = FastAPI(title="SAPTA Certificate Extractor")

FIELD_PATTERNS = {
    "exporter_name": r"Goods consigned from[\s\S]*?\n\s*([A-Za-z].+)",
    "exporter_address": r"Goods consigned from[\s\S]*?\n\s*[A-Za-z].+\n\s*(.+India)",
    "consignee_name": r"Goods consigned to[\s\S]*?\n\s*([A-Za-z].+)",
    "consignee_address": r"Goods consigned to[\s\S]*?\n\s*[A-Za-z].+\n\s*(.+Sri Lanka)",
    "reference_no": r"Reference No\.\s*([A-Z0-9/-]+)",
    "issued_in": r"Issued in\s*\.{0,}\s*([A-Za-z]+)",
    "transport_route": r"Means of Transport[\s\S]*?\n\s*([^\n]+)",
    "tariff_item": r"Tariff item\s*number\s*([0-9\.]+)",
    "package_marks": r"Marks and\s*numbers of\s*packages\s*([A-Z0-9/ -]+)",
    "package_description": r"description of goods\s*([0-9A-Za-z\s–,-]+?)(?=\s*8\.)",
    "origin_criterion": r"Origin\s*Criterion\s*([A-D])",
    "gross_weight": r"Gross weight[\s\S]*?([0-9]+\s*kg)",
    "invoice_no": r"(INV/[A-Z]+/\d{4}/\d+)",
    "invoice_date": r"Dated\s*([0-9]{2}\.[0-9]{2}\.[0-9]{4})",
    "place_date_exporter": r"([A-Za-z]+,\s*[0-9\.]+)\s*Place and date",
    "certificate_place_date": r"([A-Za-z]+,\s*[0-9\.]+)\s*Place and date, signature",
}

def extract_form_data(pdf_bytes: bytes):
    extracted_data = {}

    # 1. Extract AcroForm fields (digitally filled values)
    reader = PdfReader(io.BytesIO(pdf_bytes))
    fields = reader.get_fields()
    if fields:
        for key, val in fields.items():
            v = val.get("/V")
            if v:
                extracted_data[key.lower().replace(" ", "_")] = str(v)

    # 2. Extract text layer (for static printed data)
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)

    for field, pattern in FIELD_PATTERNS.items():
        if field not in extracted_data or not extracted_data[field]:
            match = re.search(pattern, full_text, re.IGNORECASE | re.MULTILINE)
            if match:
                extracted_data[field] = match.group(1).strip()
            else:
                extracted_data[field] = None

    return extracted_data

@app.post("/extract-form/")
async def extract_form(file: UploadFile = File(...)):
    pdf_bytes = await file.read()
    extracted_data = extract_form_data(pdf_bytes)
    return JSONResponse(content=extracted_data)
