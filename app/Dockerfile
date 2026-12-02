# BoilerMech Logistics — container for Vercel (or any Docker host).
# Used when the Vercel "Root Directory" is app/ (the Dockerfile one folder up is used when it is the top folder); nothing secret is inside: the database URL, the storage keys
# and the e-mail settings come from the project's Environment Variables (see README.md → "Deploy on Vercel").
FROM python:3.12-slim

# Tesseract = the OCR engine that reads scanned invoices, quotations and pictures in e-mails
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./
# compiled once here, so every OCR page worker starts without compiling the code again
RUN python -m compileall -q . || true

ENV PYTHONUNBUFFERED=1 \
    BM_HOSTED=1 \
    BM_HOST=0.0.0.0 \
    PORT=80 \
    BM_TRUST_PROXY=1 \
    BM_SECURE_COOKIES=1 \
    BM_ACCOUNT_MAIL_SYNC=1

EXPOSE 80
CMD ["python", "-u", "pg_launcher.py", "serve"]
