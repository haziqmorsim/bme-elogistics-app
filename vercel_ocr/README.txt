Tesseract OCR for the Vercel Python runtime (1C58)

Vercel's Python runtime has no system packages, so the OCR engine comes with the program:
  tesseract            the command the app calls (TESSERACT_CMD, set by ../index.py)
  bin/tesseract        Tesseract 5.3.4 (Ubuntu 24.04 package tesseract-ocr)
  lib/                 its libraries and its own loader (ld-linux), so it runs on any x86-64 Linux host
  tessdata/            English and orientation data (tesseract-ocr-eng, tesseract-ocr-osd)
Licences: Tesseract and its language data — Apache 2.0; Leptonica — BSD-2; the other libraries keep their own
licences (Ubuntu packages: glibc, libstdc++, libgomp — LGPL / GPL with runtime exception; ICU — Unicode licence;
OpenSSL — Apache 2.0; the image libraries — their BSD-style licences). Not used by the PC version (it has its own
Tesseract) and left out of the Docker image (.dockerignore).

1C82 · smaller: Tesseract links libcurl (to read an image from a web address) and libarchive (to read language data
packed in an archive). The app uses neither — it hands Tesseract image files and the language data is plain files — so
both are tiny stand-ins (stubs/curl.c, stubs/archive.c, built with gcc -shared), and the 33 libraries they pulled in
(ICU, OpenSSL, GnuTLS, Kerberos, LDAP, libxml2 …, about 50 MB) are gone. Checked page by page: the text, the word
boxes (tsv) and the page orientation (--psm 0) come out byte for byte the same as with the full libraries.
