"""BoilerMech V1C·9 — one spelling for every fee name.

Suppliers write the same charge in many ways: "O/F", "O.F.", "OFR", "Sea Frt", "Seafreight" are all ocean freight;
"T.H.C.", "Terminal Handing Charges", "Term. Hdlg" are all THC; "DO fee", "D.O." the delivery order. Before any part of the
system decides what a fee is (invoice against quotation, the quote aligner, the journey stage, the price history), the
name goes through standard(): abbreviations with dots or slashes, short forms and common misspellings are rewritten to
the standard spelling. Nothing is guessed about amounts — only the wording is put into one form.

RULES is data (pattern, replacement) in the regex subset Python and JavaScript share; fee_names.js carries the same
list for the browser, and tests/test_v1c9.py checks that the two files agree and give the same result.
"""
import functools
import re

RULES = [
    # ── abbreviations written with dots or slashes ──
    [r"\bT\s*[./]\s*H\s*[./]\s*C\b\.?", "THC"],
    [r"\bV\s*[./]\s*G\s*[./]\s*M\b\.?", "VGM"],
    [r"\b([A-Z])\.([A-Z])\.([A-Z])\b\.?", "$1$2$3"],                      # L.S.S. · B.A.F. · C.M.C. · E.D.I.
    [r"\bO\s*\.\s*F\b\.?", "OCEAN FREIGHT"],
    [r"\bO\s*/\s*F(?:RT|REIGHT)?\b\.?", "OCEAN FREIGHT"],
    [r"\bOFR\b|\bBOF\b", "OCEAN FREIGHT"],
    [r"\bB\s*\.\s*L\b\.?", "B/L"],
    [r"\bD\s*\.\s*O\b\.?", "D/O"],
    [r"\bDO\s+(?=FEE|CHARG|CHG|ISSU|RELEASE|COLLECT)", "D/O "],
    [r"\bOBL\b", "B/L"],
    [r"\bHBL\b", "HOUSE B/L"],
    [r"\bMBL\b", "MASTER B/L"],
    [r"\bBILLS\s+OF\s+LADING\b", "BILL OF LADING"],
    [r"\bSEA\s*WAY\s*-?\s*BILLS?\b|\bSWB\b", "SEAWAY BILL"],
    [r"\bO\s*-?\s*THC\b", "ORIGIN THC"],
    [r"\bD\s*-?\s*THC\b", "DESTINATION THC"],
    [r"\bL\s*/\s*O\b", "LIFT ON"],
    [r"\bL\s*/\s*F\b", "LIFT OFF"],
    [r"\bLO\s*/\s*LO\b|\bLOLO\b", "LIFT ON LIFT OFF"],
    [r"\bDGC\b", "DEPOT GATE CHARGE"],
    # ── 1D46: spellings and short forms met in quotations that no rule knew ──
    [r"^\s*(?:\(?\d{1,2}[.)]|\(?[A-Z]\))\s+(?=[A-Z])", ""],                     # "1. ", "(a) ": the number of the line
    [r"([A-Z0-9)])\s*[-,(*]*\s*\b(?:INCL(?:UD(?:ED|ING|ES)|USIVE)?|EXCL(?:UD(?:ED|ING|ES)|USIVE)?|SUBJECT\s+TO|BEFORE|WITHOUT)\b\.?\s*(?:OF\s+)?(?:\d{1,2}(?:\.\d+)?\s*%\s*)?(?:SST|GST|VAT|(?:SERVICE|SALES)\s+TAX)\b(?:\s*\d{1,2}(?:\.\d+)?\s*%)?\)?", "$1"],   # "Ocean freight incl. SST" is the freight, not the tax
    [r"\bFR(?:IE?GHT|EIGH|EIGT|EIGTH|EGHT|IEGTH|EIHGT|EIGHTS)\b", "FREIGHT"],
    [r"\bOC(?:EN|AEN|EAAN|EEAN|AN)\s+(?=FR)", "OCEAN "],
    [r"\bOCF\b", "OCEAN FREIGHT"],
    [r"^\s*OF\s+(?=(?:20|40|45)\s*'?\s*(?:GP|HC|HQ|FT|DC|DV|OT|FR)\b|LCL\b|USD\b)", "OCEAN FREIGHT "],
    [r"^\s*AF\s+(?=RATE|CHARG|FEE|PER\b|USD\b|\+)", "AIR FREIGHT "],
    [r"\bTAMBANG\s+LAUT\b", "OCEAN FREIGHT"],
    [r"\bTAMBANG\s+UDARA\b", "AIR FREIGHT"],
    [r"\bPENGANGKUTAN\b", "TRANSPORTATION"],
    [r"\bTRANSPR?OT\b|\bTRANSPROTATION\b", "TRANSPORTATION"],
    [r"\bLORI\b", "LORRY"],
    # ── 1D52: other words for the known fees, English and Malay ──
    [r"\bKASTAM\b", "CUSTOMS"],
    [r"\bBIL(?:L|LS|LING)?\s+(?:OF\s+)?(?:LOADING|LANDING|LANDIN|LADDING|LADEN|LADIN|MUATAN)\b", "BILL OF LADING"],
    [r"^\s*DOC(?:UMENT(?:ATION|S)?|S)?\s+(?:FEES?|CHARG\w*)\s*\(\s*(?:B\s*/?\s*L|BILL\s+OF\s+LADING)\s*\)\s*$", "B/L FEE"],
    [r"\bE\s*-?\s*RELEASE\b", "TELEX RELEASE"],
    [r"\bSEAWAY\s+BILL\s+RELEASE\b", "TELEX RELEASE"],
    [r"\bDOKUMEN(?:TASI)?\b|\bPAPER\s*WORKS?\b", "DOCUMENTATION"],
    [r"\bCAJ\s+TERMINAL\b|\bTERMINAL\s+FEES?\b", "TERMINAL CHARGES"],
    [r"\bCAJ\s+PELABUHAN\b|\bPORT\s+AUTHORITY\s+(?:CHARGES?|FEES?)\b", "PORT CHARGES"],
    [r"\bDNEX\b", "DAGANG NET"],
    [r"^\s*CUSTOMS?\s*(?:FEES?|CHARGES?|HANDLING|SERVICES?)?\s*$", "CUSTOMS CLEARANCE"],
    [r"\bYURAN\s+PENGENDALIAN\b|\bPENGENDALIAN\b|^\s*SERVICE\s+HANDLING\b", "HANDLING"],
    [r"\bHAULI?ERS?\s+GATE\s+(?:FEES?|CHARGES?)\b|^\s*GATE\s+FEES?\b", "GATE CHARGES"],
    [r"^\s*HAULI?ERS?\s*(?:FEES?|CHARGES?)?\s*$", "HAULAGE"],
    [r"\bHANTAR\b|\bPENGHANTARAN\b", "DELIVERY"],
    [r"\bCARRIAGE\s+BY\s+SEA\b|^\s*OF\s*$", "OCEAN FREIGHT"],
    [r"\bFUMIGASI\b", "FUMIGATION"],
    [r"\bINSURANS\b", "INSURANCE"],
    [r"^\s*CONTAINER\s+LIFT(?:ING)?\s*$", "LIFT ON LIFT OFF"],
    [r"^\s*C\.\s*O\.?\s+(?=FEE|CHARG)", "C/O "],
    [r"\bLESEN\b|\bLICEN[CS]E\b", "PERMIT"],
    [r"^\s*SIRIM\s*$", "SIRIM PERMIT"],
    [r"\bLASH\b", "LASHING"],
    [r"^\s*D[EI]SPATCH(?:\s+(?:FEES?|CHARGES?|RIDER))?\s*$", "COURIER"],
    [r"\bGENERAL\s+WORKERS?\b|\bPEKERJA\b", "MANPOWER"],
    [r"^\s*SCANNING\s*(?:FEES?|CHARGES?)?\s*$", "CONTAINER SCANNING"],
    [r"\bCUKAI\s+IMPORT\b|\bDUTI\s+IMPORT\b", "IMPORT DUTY"],
    [r"\bOFF\s*-?\s*LOAD\b", "UNLOADING"],
    [r"\bTLX\b", "TELEX"],
    [r"\bCONTAINER\s+FREIGHT\s+STATION\b", "CFS"],
    [r"\bHAZ(?:ARDOUS|MAT)?\b(?:\s+(?:CARGO|GOODS|MATERIALS?)\b)?", "DG"],
    [r"\bDETEN(?:SION|TON|TIN|TIONS)\b", "DETENTION"],
    [r"\bDE\s*-?\s*STUFFING\b", "UNSTUFFING"],
    [r"\bOFF\s*-?\s*LOADING\b", "UNLOADING"],
    [r"\bFORKLIF\b", "FORKLIFT"],
    [r"\bFUMIGRAT(?:ION|E)\b", "FUMIGATION"],
    [r"\bISPM\s*-?\s*15\b", "ISPM 15"],
    [r"\bLOW\s*-?\s*SUL(?:PH|F)(?:UR|ER)\b", "LOW SULPHUR"],
    [r"\bLSFS\b", "LSF"],
    [r"\bFREIGHT\s+FORWARD(?:ING|ERS?)\b|\bFORWARDING\s+AGENTS?\b", "FORWARDING"],
    [r"\bVGM\s+DECLARATION\b", "VGM"],
    [r"\bENTRY\s+SUMMARY(?:\s+DECLARATION)?\b", "ENS"],
    [r"\bPHYTO(?:SANITARY)?\s+CERT(?:IFICATES?)?\b\.?", "PHYTOSANITARY"],
    [r"\bCLEAR(?:EANCE|ACE|NCE|RANCE)\b", "CLEARANCE"],
    [r"\bDOC(?:UMENTS?|S)?\s+(?=COURIER)", ""],
    [r"^\s*CO\s+(?=APPLICATION|FEE|CHARG|CERT|FORM)", "C/O "],
    [r"\b(?:2ND|3RD|4TH|SECOND|THIRD|FOURTH|ANOTHER)\s+DROP\b", "EXTRA DROP"],
    # ── freight ──
    [r"\b(OCEAN|SEA|AIR)\s*-?\s*FR(?:EIGH)?T\b\.?", "$1 FREIGHT"],        # SEAFREIGHT · SEA-FREIGHT · OCEAN FRT · AIRFREIGHT
    [r"\bFRT\b\.?", "FREIGHT"],
    # ── short forms and common misspellings ──
    [r"\bTERM\.?\s+(?=HAND|HDL)", "TERMINAL "],
    [r"\bHAND(?:ING|LNG|LIG|LG|ELING)\b|\bHA(?:D|N)LING\b|\bHDLG?\b\.?", "HANDLING"],
    [r"\bTRA(?:NPORT|NSPOR|NSPOT|SNPORT|NDPORT|NSORT)(?:ATION)?\b", "TRANSPORTATION"],
    [r"\bCLEAR(?:ENCE|ANE)\b|\bCLERANCE\b", "CLEARANCE"],
    [r"\bFO(?:WARD|RWAD|RWRD)ING\b|\bFWDG?\b\.?", "FORWARDING"],
    [r"\bDOCU\b\.?", "DOCUMENTATION"],
    [r"\bDOC\.", "DOC "],
    [r"\bCNTRS?\b\.?|\bCTNRS?\b\.?", "CONTAINER"],
    [r"\bCHRGS?\b\.?|\bCHGS?\b\.?", "CHARGES"],
    [r"\bSURCH\b\.?|\bSCHG\b\.?", "SURCHARGE"],
    [r"\bHAUL(?:GE|AG)\b|\bHLG\b\.?", "HAULAGE"],
    [r"\bDEM(?:MURAGE|URAGE|MURRAGE)\b", "DEMURRAGE"],
    [r"\bW\s*/\s*HOUSE\b|\bWHSE\b\.?|\bWAREHSE\b", "WAREHOUSE"],
    [r"\bINSUR(?:ENCE|ANSE)\b", "INSURANCE"],
    [r"\bSTAND\s*-\s*BY\b", "STANDBY"],
    # ── 1C58: more ways people write the same fee ──
    [r"\bBILL(?:ING)?S?\s+OF\s+LA(?:N?DD?ING|DIN)\b|\bBILL\s+LADING\b", "BILL OF LADING"],   # billing of landing · bill of landing
    [r"\bB\s*-\s*L\b", "B/L"],
    [r"\bBL\s*(?=FEE|CHARG|CHG)", "B/L "],
    [r"\bD\s*-\s*O\b", "D/O"],
    [r"\bDELI?VE?RY\s+OR?DER\b|\bDELIVERY\s+ODER\b", "DELIVERY ORDER"],
    [r"\bTERMIN(?:ALL|EL|L)\b", "TERMINAL"],
    [r"\bDOCUM[AE]NTATION\b|\bDOCUMENTA?TION\b|\bDOCUMENTATON\b|\bDOCUMENTION\b", "DOCUMENTATION"],
    [r"\bCUSTOM\s+(?=CLEAR|FORM|DECL|INSP|EXAM|BROK|ATTEND|DUTY|SCAN|ENTRY|PROCESS)", "CUSTOMS "],
    [r"\bFUMIGAT(?:ON|IOM|TION)\b", "FUMIGATION"],
    [r"\bTRUKING\b|\bTRUCKIN\b", "TRUCKING"],
    [r"\bHAUL{1,2}I?AGE\b|\bHAULAGES\b", "HAULAGE"],
    [r"\bSTOR(?:GE|EAGE)\b", "STORAGE"],
    [r"\bFORK\s*[- ]\s*LIFTS?\b", "FORKLIFT"],
    [r"\bOUTSKI?R?TS?\b", "OUTSKIRT"],
    [r"\bLUMPSUM\b", "LUMP SUM"],
    [r"\bWHARFAGES\b", "WHARFAGE"],
    [r"\bLOW\s*-?\s*LOWDER\b", "LOW LOADER"],
    # ── 1D24: a quotation and its invoice name the same fee differently ──
    [r"\bW\s*['\u2019`]\s*H(?:OU)?SE\b", "WAREHOUSE"],
    [r"\bADMINISTRAT(?:IVE|ION)\b", "ADMIN"],
    [r"\bLIFT\s*-?\s*ON\s*(?:/|&|AND)\s*(?:LIFT\s*-?\s*)?OFF\b", "LIFT ON LIFT OFF"],
    [r"\bA\s*/\s*F\b", "AIR FREIGHT"],
    [r"\bCERT\b\.?", "CERTIFICATE"],
    [r"^\s*SSC\s*$", "SECURITY SURCHARGE"],
    [r"\bDE\s*-?\s*MOBILI[SZ](?:ATION|ING)\b|\bDEMOB\b", "DEMOBILIZATION"],
    [r"\bMOBILI[SZ](?:ATION|ING)\b|\bMOB\b", "MOBILIZATION"],
    [r"\b(?:ADVANCED?|AUTOMATED)\s+MANIFEST(?:\s+(?:SYSTEM|SURCHARGE|FILING))?\b(?:\s*\(\s*AMS\s*\))?", "AMS"],
    [r"\bC\s*[./]?\s*O\b\.?\s*-?\s*(?=CERTIFICATE\s+OF\s+ORIGIN)|\(\s*C\s*[./]?\s*O\.?\s*\)", " "],
    [r"\bAIR\s*-?\s*WAY\s*-?\s*BILL\b|\bA\s*/\s*W\s*/?\s*B\b", "AWB"],
    [r"\bDISCHARGING\b(?!\s+PORT)", "UNLOADING"],
    [r"\b(?:ADDITIONAL|ADD'?L|EXTRA|MULTI(?:PLE)?)\s*-?\s*DROPS?(?:\s*-?\s*(?:POINTS?|OFFS?))?\b", "EXTRA DROP"],
    [r"\(\s*(?:ONLY\s+)?(?:IF|WHEN)\s+(?:INCUR\w*|REQUIRE\w*|APPLICABLE|ANY|NEEDED|NECESSARY)\s*\)", " "],
]

_RX = [(re.compile(p), re.sub(r'\$(\d)', r'\\\1', r)) for p, r in RULES]


@functools.lru_cache(maxsize=40000)
def _standard(text):
    for rx, to in _RX:
        text = rx.sub(to, text)
    return re.sub(r'[ \t]{2,}', ' ', text)


def standard(text):
    """A fee name in capitals with every known abbreviation / short form / misspelling in its standard spelling."""
    return _standard(str(text or '').upper())
