"""V1C·20 — one map for every name a fee goes by, for the history checks.

A supplier writes the same charge in many ways: "Haulage", "Hualage chargers", "Transportation charges 10 ton lorry",
"Container haulage to Port Klang 40'HC", "Transport BSB to Soon Hoe Packing", "Delivery to site". The history checks
must see these as the same fee — and must NOT mix a different fee that happens to share a word ("THC rate increase" is
not THC, "Telex release" is not the B/L fee, "Haulage recovery" is a surcharge, "Soon Hoe Packing" is a place, not a
packing fee).

classify(text) → Fee(types, side, dg, containers, vehicle, origin, destination):
  · types       the fee type(s) of the text, most specific first ('TRANSPORT', 'OCEAN_FREIGHT', 'THC', …); a bundled
                line ("Haulage + unloading at site") has several
  · side        ORIGIN / DESTINATION when the text says so (export side, import side, POD, destination charges)
  · dg          dangerous goods version of the charge
  · containers  20GP / 40HC / 45 / FR / OT …   · vehicle  LOW_LOADER / TRAILER / LORRY … with tonnage and length
  · origin / destination  the route written inside the text ("from Northport to Boilermech, Subang", "BSB to …")
same_fee(a, b) → 'same' (one fee), 'related' (bundle or extra detail — show for review) or '' (different fees).
Only words decide; amounts never make two fees the same.
"""
import functools
import re

import fee_names

# (type, label, pattern) — checked in this order on the standard spelling (fee_names.standard) of the fee words.
# More specific charges come before the general ones they contain ("THC rate increase" before "THC").
TYPES = (
    ('REMOTE_AREA', 'Outskirt / remote area surcharge', r'\bOUTSKIRT\b|\bREMOTE\s+AREA\b|\bOUT\s+OF\s+(?:TOWN|AREA)\b|\bOUTSTATION\b'),
    ('ADDITIONAL_JOB', 'Call-out / additional job', r'\bCALL\s*-?\s*OUT\b|\bADDITIONAL\s+(?:JOB|WORK)\b'),
    ('AIRPORT', 'Airport fee', r'\b(?:AIRPORT|KLIA)\s+(?:FEES?|CHARG\w*|TAX|HANDLING|TERMINAL|SURCHARGE)\b'),
    ('FREE_ZONE', 'Free zone (FCZ / FTZ) fee', r'\bFCZ\b|\bFTZ\b|\bFREE\s+(?:(?:COMMERCIAL|TRADE|INDUSTRIAL)\s+)?ZONE\b|\bZB\s*-?\s*[12]\b|\bZB\s+FORMS?\b'),
    ('BREAKBULK', 'Breakbulk handling', r'\bBREAK\s*-?\s*BULK\b'),
    ('TOLL', 'Toll / parking', r'\bTOLLS?\b|(?<!OVERNIGHT )\bPARKING\b'),
    ('THC_RATE_INCREASE', 'THC rate increase', r'\b(?:THC|TERMINAL\s+HANDLING(?:\s+CHARG\w*)?)\s+RATE\s+INCREASE\b'),
    ('RATE_RESTORATION', 'Rate restoration surcharge', r'\bRATE\s+RESTORATION\b|\bRRS?\b(?=.*SURCHARGE)|^\s*RRS?\b(?=\s*(?:$|[-(@]|\d|SURCHARGE|CHARGE|FEE))|(?<=[/+&,])\s*RR\b|\bRR\s*(?=[/+&,])'),
    ('FREIGHT_RATE_SURCHARGE', 'Freight rate surcharge', r'\bFREIGHT\s+(?:RATE\s+)?SURCHARGES?\b'),   # 1C67: "Freight surcharge" too (not the freight itself)
    ('HAULAGE_RECOVERY', 'Haulage recovery surcharge', r'\b(?:HAULAGE|HUALAGE|TRANSPORT)\s+RECOVERY\b'),
    ('AGENCY_RECOVERY', 'Agency recovery cost', r'\bAGENCY\s+RECOVERY\b'),
    ('EMERGENCY_SURCHARGE', 'Emergency bunker / cost recovery surcharge',
     r'\bEMERGENCY\s+(?:BUNKER|FUEL|COST\s+RECOVERY|RECOVERY)\b|\bEBS\b|\bBRS\b|\bECRS\b|\bEFS\b'),
    # 1C64d: one supplier bills "LSF" and "LSS" side by side (FM GLOBAL: RM 28 and RM 13 per CBM) — two charges, not one
    ('LOW_SULPHUR_FUEL', 'Low sulphur fuel (LSF)', r'\bLSF\b|\bLOW\s+SUL(?:PH|F)UR\s+FUEL\b'),
    ('LOW_SULPHUR', 'Low sulphur surcharge (LSS)', r'\bLSS\b'),
    # written out with neither "LSF" nor "LSS": either one (an invoice's "Low sulphur surcharge" for a quoted "LSF")
    ('LOW_SULPHUR_ANY', 'Low sulphur surcharge', r'\bLOW\s+SUL(?:PH|F)UR\b'),
    ('BAF', 'Bunker adjustment factor', r'\bBAF\b|\bBUNKER\b|\bBUC\b|\bNBF\b'),
    ('TAF', 'Transport adjustment factor', r'\bTRANSPORT\s+ADJUSTMENT\s+FACTOR\b|\bTAF\b'),
    ('FAF', 'Fuel adjustment factor', r'\bFAF\b|\bFUEL\s+(?:ADJUSTMENT|SURCHARGES?|LEVY)\b|\bDIESEL\s+(?:SURCHARGES?|ADJUSTMENT|LEVY)\b|\bFSC\b'),
    ('CAF', 'Currency adjustment factor', r'\bCAF\b|\bCURRENCY\s+ADJUSTMENT\b'),
    ('GRI', 'General rate increase', r'\bGRI\b|\bGENERAL\s+RATE\s+INCREASE\b'),
    ('PEAK_SEASON', 'Peak season surcharge', r'\bPSS\b|\bPEAK\s+SEASON\b'),
    ('WAR_RISK', 'War risk surcharge', r'\bWRS\b|\bWAR\s+RISK\b'),
    ('CONGESTION', 'Congestion surcharge', r'\bCONGESTION\b|\bPCS\s+(?:SURCHARGE|CHARG\w*|FEES?)\b|^\s*PCS\s*$'),
    ('ISPS', 'ISPS / security surcharge', r'\bISPS\b|(?<!IMPORTER )\bSECURITY\s+(?:SURCHARGE|FEES?|CHARG\w*)\b|\bCARRIER\s+SECURITY\b|\bPORT\s+(?:FACILITY\s+)?SECURITY\b|\bCSF\b'),
    ('IMBALANCE', 'Container imbalance surcharge', r'\bCIC\b|\bEIS\b|\bCIS\s+(?:SURCHARGE|CHARG\w*|FEES?)\b|^\s*CIS\s*$|\b(?:CONTAINER|EQUIPMENT)\s+IMBALANCE\b|^\s*EIC\s*(?:SURCHARGE|CHARG\w*|FEES?)?\s*$'),
    # 1D32: the carrier's canal and emission charges, the cargo filings of the arrival country, the certificate of origin …
    ('CANAL', 'Canal surcharge (Suez / Panama)', r'\b(?:SUEZ|PANAMA)\s+(?:CANAL|SURCHARGE)\b|\bCANAL\s+(?:SURCHARGE|TRANSIT|FEES?|CHARG\w*)\b|^\s*SCS\b\s*(?:SURCHARGES?|CHARGES?|FEES?)?(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))'),
    ('EMISSION', 'Emission surcharge (EU ETS / ECA)', r'\bETS\b|\bFUEL\s*EU\b|\bECA\b|\bEMISSIONS?\b|\bCARBON\s+(?:SURCHARGE|TAX|LEVY)\b'),
    ('SABAH_SURCHARGE', 'Sabah surcharge', r'\bSABAH\s+(?:PORT\s+)?SURCHARGE\b'),
    ('COST_RECOVERY', 'Operation cost recovery surcharge', r'\b(?:OP[AE]RATION(?:AL)?\s+)?COST\s+RECOVERY\b|^\s*OCRS?\b\s*(?:SURCHARGES?|CHARGES?|FEES?)?(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))'),   # 1C67: "OCR" alone
    ('OVERLENGTH', 'Overlength surcharge', r'\bOVER\s*LENG(?:TH|HT)\b|\bLONG\s+LENG(?:TH|HT)\b|\bEXTRA\s+LENGTH\b|\bLENGTHY\b'),
    ('OVERWEIGHT', 'Overweight surcharge', r'\bOVER\s*WEIGHT\b|\bHEAVY\s*(?:LIFT|WEIGHT|CARGO)\s+(?:SURCHARGE|CHARG\w*)\b|\bOWS\b|^\s*HEAVY\s*(?:LIFT|CARGO)\s*$'),
    # 1C64b: "INS charges for OOG", "OOG inspection / surveyor certificate": the inspection of the out-of-gauge cargo
    ('OOG_INSPECTION', 'OOG inspection / survey', r'\b(?:OOG|OUT\s+OF\s+GAUGE)\s+(?:INSPECTION|SURVEY\w*)\b|\bINSPECTION\b(?=.*\b(?:OOG|OUT\s+OF\s+GAUGE)\b)'),
    ('OOG', 'Out of gauge (OOG) surcharge', r'\bOOG\b|\bOUT\s+OF\s+GAUGE\b|\bODC\b|\bOVER\s*(?:WIDTH|HEIGHT|DIMENSION)\b'),
    ('DG_SUBMISSION', 'DG submission / port approval', r'\bDG\s+(?:SUBMISSION|APPROVAL|DECLARATION|PERMIT)\b|\bLPK\b(?!\s+(?:PORT|TARIFF))|\bLEMBAGA\s+PELABUHAN\b'),
    ('DG_SURVEY', 'DG survey / inspection', r'\bDG\s+(?:SURVEY\w*|CARGO\s+INSPECTION|INSPECTION)\b'),
    ('DG_SURCHARGE', 'DG surcharge', r'\bDG\s+(?:CARGO\s+)?(?:SURCHARGE|FEE|CHARG\w*|HANDLING)\b|\bDANGEROUS\s+(?:GOODS?|CARGO)\s+(?:SURCHARGE|FEES?|CHARG\w*|HANDLING)\b|\bIM(?:O|DG)\s+(?:SURCHARGE|FEES?|CHARG\w*)\b|\bHAZ(?:MAT|ARDOUS)\b'),
    ('CONTAINER_MAINTENANCE', 'Container maintenance (CMC)', r'\bCMC\b|\b(?:CONTAINER|EQUIPMENT)\s+MAINT[AE]N[AE]NCE\b|\bEMF\b|\bEQUIPMENT\s+MANAGEMENT\b'),
    ('CHANNEL_MAINTENANCE', 'Channel maintenance', r'\bCHANNEL\s+MAINT[AE]N[AE]NCE\b|\bDREDGING\b'),
    ('CONTAINER_CLEANING', 'Container cleaning / ARC', r'\bCLEANING\b|\bWASHING\b|\bARC\b|\bDIRTY\s+CONTAINERS?\b'),
    # 1C64b: the cargo tracking note West African ports ask for (Côte d'Ivoire "BSC", ECTN) — one per B/L
    ('CARGO_TRACKING_NOTE', 'Cargo tracking note (ECTN / BSC)', r'\bECTN\b|\bBE?SC\b|^\s*CTN\s+(?:FEES?|CHARG\w*|APPLICATION)|\bCARGO\s+TRACKING\s+NOTE\b|\bBORDEREAU\b'),
    ('SEAL', 'Container seal', r'\bSEAL(?:S|ING)?\b'),
    ('VGM', 'VGM / SOLAS weighing', r'\bVGM\b|\bSOLAS\b|\bSOLAR\s+(?:CHARG\w*|FEES?)\b|\bVERIFIED\s+GROSS\s+MASS\b|\bWEIGH(?:T|ING)?\s*BRIDGE\b|\bWEIGHING\b|\bWEIGHT\s+CERTIFICATE\b'),
    ('TELEX', 'Telex / surrender release', r'\bTELEX\b|\bSURRENDER\w*\b|\bEXPRESS\s+RELEASE\b|\bT\s*/\s*R\s+(?:FEES?|CHARG\w*)\b|^\s*T\s*/\s*R\s*$|\bTLX\b'),
    ('SMK', 'SMK (customs e-declaration)', r'\bSMK\b'),
    ('EDI', 'EDI / Dagang Net', r'\bEDI\b|\bELECTRONIC\s+DATA\b|\bDAGANG\s*NET\b|\bE\s*-\s*DECLARATION\b|\bU\s*-?\s*CUSTOMS\b'),
    ('AIR_WAYBILL', 'Air waybill (AWB)', r'\b[HM]?\s?AWB\b|\bAIR\s*-?\s*WAY\s*-?\s*BILL\b'),
    ('BILL_OF_LADING', 'Bill of lading (B/L)', r'\bB\s*[/-]\s*L\b|\bBL\b|\bBILL\s+OF\s+LADING\b|\bBOL\b|\bSEA\s*WAY\s*BILL\b|\bHOUSE\s+B/L\b|\bMASTER\s+B/L\b'),
    ('DELIVERY_ORDER', 'Delivery order (D/O)', r'\bD\s*/\s*O\b|\bDELIVERY\s+ORDER\b|\bOF\s+DO\b'),
    ('AMS', 'AMS cargo filing (USA)', r'\bAMS\b|\bA(?:FR|FS|CI)\b(?=\s*(?:$|FEES?|CHARG\w*|FILING|SURCHARGE|SUBMISSION))|\bADVANCED?\s+(?:FILING|CARGO\s+DECLARATION)\b'),
    ('ENS', 'ENS cargo filing (EU)', r'\bENS\b|\bENTRY\s+SUMMARY\b|\bICS2\b'),
    ('ISF', 'ISF cargo filing (USA)', r'\bISF\b|\bIMPORTER\s+SECURITY\b'),
    ('MANIFEST', 'Manifest', r'\bMANIFEST\b'),
    ('EFC', 'EFC', r'\bE\s*[/.-]?\s*F\s*[/.-]?\s*C\b'),
    ('GATE_PASS', 'Gate pass', r'\b(?:GATE|PORT|ENTRY)\s+PASS\b'),
    ('JETTY', 'Jetty charges', r'\bJETTY\b'),
    ('CUSTOMS_EXAMINATION', 'Customs examination / inspection', r'\bEXAMIN\w*\b|\bCUSTOMS?\s+(?:PHYSICAL\s+)?(?:INSPECTION|ATTENDANCE|CHECK\w*)\b|\bEXAM\b|\b(?:CUSTOMS?|CONTAINER|CARGO)\s+SCAN\w*\b|\bX\s*-?\s*RAY\b|\bSSR\b|\bATTENDANCE\b'),
    ('CUSTOMS_DECLARATION', 'Customs declaration (K1 / K2 / K8)', r'\bDECLARATION\b|\bK1A\b|\bK[12389]\b(?!\s+(?:[A-Z]+\s+){0,2}CLEARANCE)(?<!CLEARANCE K[12389])(?<!CLEARANCE FEE K[12389])(?<!CLEARANCE FEES K[12389])(?<!CLEARANCE CHARGES K[12389])(?<!CLEARANCE \(K[12389])|\bCUSTOMS?\s+FORMS?\b'),
    ('CUSTOMS_CLEARANCE', 'Customs clearance / brokerage', r'\bCUSTOMS?\s+(?:CLEARANCE|CLEARING|BROKER\w*|FORMALIT\w*|ENTRY|PROCESSING)\b|\bBROKERAGE\b|\bCLEARANCE\b'),
    ('IMPORT_DUTY', 'Import duty / tax', r'\bIMPORT\s+(?:DUTY|TAX(?:ES)?)\b|\bDUT(?:Y|IES)\b(?!\s+DRAW\s*-?\s*BACK)'),
    ('VAT', 'VAT / GST / sales tax', r'\bVAT\b|\bGST\b|\bSST\b|\b(?:SALES|SERVICES?)\s+TAX\b|\bPPN\b|^\s*TAX(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))|\bTAX\s+CODE\b'),
    ('INSURANCE', 'Insurance', r'\bINSURANCE\b|\b(?:MARINE|CARGO)\s+POLICY\b|\bINS\b|\bPREMIUM\b'),
    ('PHYTOSANITARY', 'Phytosanitary certificate', r'\bPHYTO\w*\b'),
    ('CERTIFICATE_OF_ORIGIN', 'Certificate of origin (C/O)', r'\bCERTIFICATE\s+OF\s+ORIGIN\b|\bCOO\b|\bC\s*/\s*O\s+(?:APPLICATION|FEES?|CHARG\w*|CERTIFICATE|ENDORSE\w*|FORM)\b|^\s*C\s*/\s*O\b(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))|(?<!CUSTOMS )\bFORM\s+(?:D|E|AI|AJ|AK|AANZ|AHK|RCEP|MJEPA|MPCEPA)\b'),
    ('CERTIFICATE_OF_CONFORMITY', 'Certificate of conformity (COC)', r'\bCERTIFICATE\s+OF\s+CONFORMITY\b|^\s*COC\b\s*(?:FEES?|CHARG\w*|APPLICATION|INSPECTION|CERTIFICATE)?\s*$'),   # 1D62
    ('EXTRA_DROP', 'Extra drop', r'\bEXTRA\s+DROP\b'),
    ('ISPM', 'ISPM-15 certificate', r'(?:\bISPM\b|\bHEAT\s+TREAT\w*\b)(?!.*\bFUMIGAT)'),
    ('FUMIGATION', 'Fumigation', r'\bFUMIGAT\w*\b'),
    ('SURVEY', 'Survey', r'\bSURVEY\w*\b'),
    ('DOCUMENTATION', 'Documentation', r'\bDOC(?:S|UMENT\w*)?\b'),
    ('FORWARDING', 'Forwarding', r'\bFORWARD\w*\b|\bFWDG\b|\bFWD\b'),
    ('AGENCY', 'Agency / shipping agent', r'\bAGENCY\b|\bSHIPPING\s+AGENT\b|\bAGENTS?\s+(?:FEES?|CHARG\w*)\b'),
    ('LIFT_ON_OFF', 'Lift on / lift off', r'\bLIFT\s*-?\s*(?:ON|OFF)\b|\bLOLO\b|\bL\s*/\s*[OF]\b|\bLIFTING\b(?!\s+PERMIT)'),
    ('DEPOT_GATE', 'Depot gate', r'\bDEPO[TH]?\s+GATE\b|\bGATE\s+(?:IN|OUT|CHARG\w*)\b|\bDEPOT\s+(?:CHARG\w*|FEES?|HANDLING)\b|^DEPOT$'),
    # 1D24: a lorry's detention is its waiting time; a container's is the shipping line's charge
    ('WAITING', 'Waiting / standby', r'\b(?:LORRY|TRUCK|TRAILER|VEHICLE)\s+(?:DETENTION|DEMURRAGE|OVERNIGHT|WAITING|STANDBY)\b|\b(?:DETENTION|DEMURRAGE|OVERNIGHT|WAITING|STANDBY)\s+(?:OF\s+)?(?:THE\s+)?(?:LORRY|TRUCK|TRAILER|VEHICLE)\b'),
    ('DETENTION', 'Detention', r'\bDETENTION\b'),
    ('DEMURRAGE', 'Demurrage', r'\bDEMURRAGE\b'),
    ('WAITING', 'Waiting / standby', r'\bWAITING\b|\bSTANDBY\b|\bSTAND\s+BY\b|\bOVERNIGHT\b|\bIDL(?:E|ING)\b'),
    ('STUFFING', 'Stuffing / unstuffing', r'\b(?:UN)?STUFF\w*\b|\bLOADING\s+INTO\s+CONTAINER\b|\bDEVANNING\b|\bVANNING\b'),
    ('LOADING_UNLOADING', 'Loading / unloading labour', r'\b(?:UN)?LOADING\b|\bLABOU?R\b|\bRIGGERS?\b|\bMANPOWER\b|\bWORKERS\b|\bSTEVEDOR\w*\b'),
    ('CRANE', 'Crane hire', r'\bCRANES?\b|\bCRAN(?:AGE|GE)\b|\bHIAB\b'),
    ('FORKLIFT', 'Forklift', r'\bFORK\s*LIFTS?\b|\bF\s*/\s*L\s+(?:CHARG\w*|FEES?|RENTAL|HIRE)\b|\bREACH\s*-?\s*STACKERS?\b'),
    ('LASHING', 'Lashing / securing', r'\bLASHING\b|\bSECURING\b|\bCHO(?:C)?KING\b|\bDUNNAGE\b|\bSTRAPPING\b'),
    ('PACKING', 'Packing / crating', r'\bPACKING\b|^\s*PACKAGING\b|\bPALLETI[SZ]\w*\b|\bCRATING\b|\bWOODEN\s+(?:CASE|CRATE|BOX)\w*\b|\bRE\s*-?\s*PACKING\b|\b(?:SHRINK\s*-?\s*)?WRAP(?:PING)?\b|^\s*PALLETS?\b\s*(?:CHARG\w*|FEES?|COSTS?)?(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))'),
    ('THC', 'Terminal handling (THC)', r'\bTHC\b|\bTERMINAL\s+HANDLING\b|\bTERMINAL\s+CHARG\w*\b'),
    # 1C64d: "Local container handling" (CLS RM 6 / CBM) sits beside "LCL handling" (RM 130 / CBM) in the same quotation
    ('LOCAL_CONTAINER_HANDLING', 'Local container handling (LCHC)', r'\bLOCAL\s+CONTAINER\s+HANDLING\b|\bLCHC\b'),
    ('LCL_HANDLING', 'LCL / CFS handling', r'\b(?:LOCAL\s+)?L\.?\s?C\.?\s?L\.?\s*(?:HANDLING|CHARG\w*)|\bCFS\b|\bCONTAINER\s+FREIGHT\s+STATION\b|\bCONSOLIDATION\b'),
    ('PORT_CHARGES', 'Port charges / port dues', r'\bPORT\s+(?:CHARG\w*|DUES?|FEES?|TARIFFS?|HANDLING)\b|\bWHARFAGE\b|\bWHARF\s+(?:CHARG\w*|FEES?|DUES?)\b'),
    ('LOCAL_CHARGES', 'Local charges', r'\bLOCAL\s+CHARG\w*\b|^\s*(?:ORIGIN|DEST(?:INATION)?|EXPORT|IMPORT|POL|POD)\s+CHARG\w*\s*$'),
    ('WAREHOUSE_HANDLING', 'Warehouse handling', r'\bWAREHOUSE\s+HANDLING\b'),
    ('HANDLING', 'Handling', r'\bHANDLING\b|\bHANDLE\b|^\s*H\s*/\s*C\s*(?:FEES?|CHARG\w*)?\s*$'),
    ('STORAGE', 'Storage / warehouse', r'\bST(?:OR|RO)AGE\b|\bSTORE\s+RENT\w*\b|\bWAREHOUS\w*\b(?!\s+(?:LIFT\w*|(?:UN)?LOADING|(?:UN)?STUFFING|LABOU?R|MANPOWER|CRANE|FORKLIFT)\b)'),
    ('ESCORT', 'Escort', r'\bESCORT\b|\bPILOT\s+(?:CARS?|VEHICLES?)\b'),
    ('PERMIT', 'Permit', r'\bPERMIT\b|\bJPJ\b|\bAPAD\b'),
    # 1D72: a second delivery is another charge than the delivery ("Re-delivery charges" was the quoted "Transport charges")
    ('REDELIVERY', 'Re-delivery', r'\bRE\s*-?\s*DELIVER\w*\b|\bSECOND\s+DELIVERY\b|\bFAILED\s+DELIVERY\b'),
    ('AIR_FREIGHT', 'Air freight', r'\bAIR\s*FREIGHT\b|\bAIR\s+CARGO\b'),
    ('OCEAN_FREIGHT', 'Ocean / sea freight',
     r'\b(?:OCEAN|SEA|DOMESTIC|COASTAL|BARGE|VESSEL|BASIC|MAIN|MARINE)\s+FREIGHT\b|\bSEAFREIGHT\b|\bTRANSPORT\w*\s*\(\s*SEA\s*\)'
     r'|(?<!ROAD )(?<!LAND )(?<!INLAND )(?<!AIR )\bFREIGHT\b(?!\s+(?:COLLECT|PREPAID|FORWARD|RATE\s+(?:SURCHARGE|INCREASE|RESTORATION)))|\bFAK\b|\bDIRECT\s+LOADING(?:\s+TO\s+VESSEL)?\b|\bSHIPPING\s+CHARG\w*\b'
     r'|\bPORT\s+TO\s+PORT\b|\bDOOR\s+TO\s+PORT\b|\bLINER\s+TERMS?\b|\bCY\s*/\s*CY\b|^\s*BARGE(?:\s+(?:CHARTER|HIRE|CHARG\w*|FEES?))?\s*$|\b(?:BARGE|VESSEL|LANDING\s+CRAFT|LCT)\b.*\b(?:CHARTER|HIRE)\b|^\s*BARGE\s+\d{2,3}\s*(?:FT|FEET|\')\s*$'),
    ('TRANSPORT', 'Land transport / haulage',
     r'\bTRANSPORT\w*\b|\bH(?:AU|UA)L(?:AGE|IER|ING)\b|\bTRUCK\w*\b|\bLORR(?:Y|IES)\b|\bTRAILERS?\b|\bLOW(?:ER)?\s*-?\s*(?:LOADER|BED(?:D?ER)?|BOY)S?\b|\bLO\s*-\s*(?:LOADER|BED)\b|\bL\s*/\s*LOADER\b'
     r'|\bPRIME\s+MOVER\b|\bFLAT\s*-?\s*BED\w*\b|\bSELF\s*-?\s*LOADERS?\b|\bTILT\s*-?\s*(?:TRAY|BED)S?\b|\bTIPPERS?\b|\bHIAB\s+\d+\s*-?\s*T(?:ON(?:NE)?S?)?\b|\b\d+\s*-?\s*T(?:ON(?:NE)?S?)?\s+HIAB\b|\bMULTI\s*-?\s*AXLES?\b|\b(?:STEP|DROP)\s*-?\s*DECKS?\b|\b\d+\s*-?\s*T(?:ON(?:NE)?S?)?\s+VANS?\b|\bVANS?\s+\d|\bSIDE\s*-?\s*(?:LOADER|LIFTER)\b|\bCURTAIN\s*-?\s*SIDERS?\b|\bLAST\s+MILE\b|\bDELIVER(?:Y|IES|ED)\b|\bPICK\s*-?\s*UP\b|\bCOLLECTION\b|\bCARTAGE\b|\bDRAYAGE\b|\bINLAND\b|\bDOUBLE\s+AXLE\b'
     r'|\bROAD\s+FREIGHT\b|\bINLAND\s+FREIGHT\b|\bLINE\s*-?\s*HAUL\b|\bLAND\s+(?:FREIGHT|TRANSPORT)\b'
     r'|\bLAND\s+TO\s+LAND\b|\bPORT\s+TO\s+(?:SITE|DOOR|FACTORY|WAREHOUSE)\b|\b(?:FACTORY|SITE|DOOR|WAREHOUSE)\s+TO\s+(?:PORT|JETTY|SITE|DOOR|WAREHOUSE)\b'),
    ('SHUNTING', 'Shunting / yard transfer', r'\bSHUNT\w*\b|\bTRANSFER\s+TO\s+(?:THE\s+)?YARD\b|\bYARD\s+TRANSFER\b|^\s*(?:CONTAINER\s+|YARD\s+)?SHIFTING\b'),
    ('COURIER', 'Courier', r'\bCOURIER\b|\bDHL\b|\bFEDEX\b|\bPOSTAGE\b'),
    ('DISBURSEMENT', 'Disbursement', r'\bDISBURSEMENTS?\b|\bADVANCE\s+PAYMENT\b'),
    ('CARGO_VALUE', 'Cargo value (not a fee)', r'^\s*CARGO\s+VALUE\s*$|\bVALUE\s+OF\s+(?:THE\s+)?(?:CARGO|GOODS)\b'),
    ('FOB_PACKAGE', 'FOB / port package', r'\bFOB\b'),
    ('ALL_IN', 'All-in / lump sum', r'\bALL\s*-?\s*IN\b|\bLUMP\s+SUM\b|\bPACKAGE\s+(?:PRICE|RATE)\b|\bALL\s*-?\s*INCLUSIVE\b|^\s*(?:\d[\d.]*\s*)?INCLUSIVE\s+(?:FEES?|CHARG\w*|RATES?|PRICES?)\b|^\s*PACKAGE\s*$'),
    ('ADMIN', 'Administration fee', r'^\s*PROCESSING\s*(?:FEES?|CHARG\w*)?\s*$|^\s*ADMIN\b\s*(?:FEES?|CHARG\w*|COSTS?)?(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))'),
    ('CANCELLATION', 'Cancellation', r'\bCANCEL(?:L?ATIONS?|LED)?\b|\bFUTILE\s+TRIP\b|\bDEAD\s*-?\s*FREIGHT\b'),   # 1D62
    ('OTHER', 'Other / service charges', r'^(?:OTHER|MISC\w*\.?|SUNDRY|SERVICE)\s+(?:CHARG\w*|FEES?|COSTS?|ITEMS?)(?=\s*(?:$|[-:;(@*]|,\s|/\s*\d|\d|X\s|PER\s|SUBJECT\s|FOR\s|AT\s|FROM\s))|^\s*(?:OTHERS|MISC\.?)\s*$|\bMISCELLANEOUS\b|\bSUNDRIES\b'),
)

# 1D72: names that say none of the fees above: looked at only then, so that no name that was known becomes another fee. One charge under two names
# ("OT charges" = "Overtime", "Mob & demob" = "Mobilisation", "TT charges" = "Bank charges") was two
LATE = (
    ('OVERTIME', 'Overtime / after hours', r'\bOVER\s*-?\s*TIME\b|^\s*O\s*/?\s*T\s+(?:CHARG\w*|FEES?)\s*$|\bAFTER\s+(?:OFFICE|WORKING)\s+HOURS?\b|\b(?:SUNDAY|SATURDAY|HOLIDAY|NIGHT|WEEKEND)\s+(?:SURCHARGES?|CHARG\w*|FEES?|WORK\w*|RATES?)\b'),
    ('MOBILISATION', 'Mobilisation / demobilisation', r'\b(?:DE\s*-?\s*)?MOBILI[SZ]ATION\b|\bMOB\b|\bDE\s*-?\s*MOB\b'),
    ('EMPTY_RETURN', 'Empty return', r'\bEMPTY\s+(?:CONTAINERS?\s+)?RETURN\w*\b|\bRETURN\w*\s+(?:OF\s+)?(?:THE\s+)?EMPTY\b|\bEMPTY\s+(?:RUN|TRIP)\b'),
    ('BANK_CHARGE', 'Bank charges', r'\bBANK\s+CHARG\w*\b|\bT\s*/?\s*T\s+(?:CHARG\w*|FEES?)\b|\bTELEGRAPHIC\s+TRANSFER\b'),
    ('CONTAINER_DAMAGE', 'Container damage / repair', r'\bCONTAINERS?\s+(?:DAMAGE\w*|REPAIR\w*)\b|\b(?:DAMAGED?|REPAIR\w*)\s+(?:OF\s+)?CONTAINERS?\b'),
    ('CONTAINER_DEPOSIT', 'Container deposit', r'\bCONTAINERS?\s+DEPOSIT\b|\bDEPOSIT\s+(?:FOR|OF)\s+CONTAINERS?\b'),
    ('REEFER', 'Reefer plug-in / power', r'\bPLUG\w*\s*-?\s*IN\b|\bREEFER\b|\bELECTRICITY\b|\bGEN\s*-?\s*SET\b'),
    ('INSPECTION', 'Inspection', r'^\s*(?:CARGO\s+|CONTAINER\s+)?INSPECTIONS?\s*(?:FEES?|CHARG\w*)?\s*$'),
    ('RIGGING', 'Rigging / machinery moving', r'\bRIGGING\b|\bMACHINERY\s+MOVING\b|\bJACKING\b'),
    ('LABELLING', 'Labelling / marking', r'\b(?:RE\s*-?\s*)?LABELL?ING\b|\bMARKING\b'),
    ('SUPERVISION', 'Supervision', r'\bSUPERVIS\w*\b'),
    ('BOND', 'Customs bond / bank guarantee', r'\bCUSTOMS?\s+BOND\b|\bBOND\s+(?:FEES?|CHARG\w*)\b|\bBANK\s+GUARANTEE\b|\bBG\s+(?:FEES?|CHARG\w*)\b'),
    ('TALLY', 'Tally', r'\bTALLY(?:ING)?\b'),
    ('EIR', 'Equipment handover (EIR)', r'\bEIR\b|\bEQUIPMENT\s+HAND\s*-?\s*OVER\b|\bINTERCHANGE\s+RECEIPT\b'),
    ('FREE_TIME', 'Free time extension', r'\bFREE\s+(?:TIME|DAYS?)\b'),
    ('RETURN_TRIP', 'Return trip', r'\bRETURN\s+(?:TRIP|LOAD|JOURNEY)\b|\bBACK\s*-?\s*(?:HAUL|LOAD)\w*\b'),
    ('EXTRA_MOVE', 'Extra movement', r'\b(?:EXTRA|ADDITIONAL)\s+MOVEMENTS?\b'),
    ('MANIFEST', 'Manifest', r'\bE\s*-?\s*MANIFEST\b'),
    ('NO_SHOW', 'No show / roll over', r'\bNO\s*-?\s*SHOW\b|\bROLL\s*-?\s*OVER\b|\bSHUT\s*-?\s*OUT\b'),
)
LABEL = {k: label for k, label, _ in LATE + TYPES}
_ONLY_LATE = {k for k, _, _ in LATE} - {k for k, _, _ in TYPES}
LABELS = [(k, LABEL[k]) for k in dict.fromkeys(k for k, _, _ in TYPES + LATE)]
# 1C58: names a person mapped to a fee type in Master List → Fee name mapping (fee_aliases.py loads them)
_CUSTOM = []


def set_custom(pairs):
    """[(alias, type)] — an alias found as whole words in a fee name makes that fee this type (before the rules)."""
    global _CUSTOM
    out = []
    for alias, kind in pairs or ():
        a = fee_names.standard(alias).strip()
        if a and kind in LABEL:
            out.append((re.compile(r'(?<![A-Z0-9])' + re.escape(a).replace(r'\ ', r'\s+') + r'(?![A-Z0-9])'), kind))
    out.sort(key=lambda x: -len(x[0].pattern))
    _CUSTOM = out
    classify.cache_clear()
_RX = [(k, re.compile(p)) for k, _, p in TYPES]
_LATE_RX = [(k, re.compile(p)) for k, _, p in LATE]
_TWICE = {'EMERGENCY_SURCHARGE', 'LOW_SULPHUR_FUEL', 'LOW_SULPHUR', 'BAF', 'FAF', 'CAF', 'TAF', 'GRI', 'PEAK_SEASON', 'WAR_RISK', 'IMBALANCE', 'ISPS', 'THC', 'CONTAINER_MAINTENANCE', 'VGM', 'EDI', 'AIR_WAYBILL', 'BILL_OF_LADING', 'DELIVERY_ORDER'}
# a fee type that only qualifies another one when both are written ("OOG surcharge for DG")
_SECONDARY = {'OOG', 'DG_SURCHARGE'}
# extra words of a fee that never make it another fee
_NOISE = {'FEE', 'FEES', 'CHARGE', 'CHARGES', 'CHARGER', 'CHARGERS', 'CHG', 'CHGS', 'COST', 'COSTS', 'SERVICE', 'SERVICES',
          'THE', 'OF', 'FOR', 'AND', 'PER', 'BY', 'RM', 'MYR', 'USD', 'AT', 'ON', 'IN', 'WITH', 'SUPPLY', 'PROVIDE', 'ADMIN',
          'SURCHARGE', 'SURCHARGES', 'ONE', 'WAY', 'TRIP', 'TRIPS', 'NOT', 'INCLUDED', 'ALL'}

_SIDE = (('ORIGIN', r'\bORIGIN\b|\bEXPORT\b|\bPOL\b|\bLOADING\s+PORT\b'),
         ('DESTINATION', r'\bDEST(?:INATION)?\b|\bIMPORT\b|\bPOD\b|\bDISCHARGE\s+PORT\b'))


class Fee(tuple):
    __slots__ = ()
    _fields = ('types', 'side', 'dg', 'containers', 'vehicle', 'origin', 'destination', 'words', 'end')

    def __new__(cls, *values):
        return tuple.__new__(cls, values)

    types = property(lambda s: s[0])
    side = property(lambda s: s[1])
    dg = property(lambda s: s[2])
    containers = property(lambda s: s[3])
    vehicle = property(lambda s: s[4])
    origin = property(lambda s: s[5])
    destination = property(lambda s: s[6])
    words = property(lambda s: s[7])
    end = property(lambda s: s[8] if len(s) > 8 else '')

    @property
    def primary(self):
        return self.types[0] if self.types else ''

    @property
    def label(self):
        return ' + '.join(LABEL.get(t, t) for t in self.types) if self.types else ''


_ROUTE_END = re.compile(r"\s+(?:-\s*)?(?:\d{1,2}\s*['’′]?\s*(?:GP|HC|HQ|FT|FR|OT|DC)\b|\d{2}\s*['’′](?=\s|$)|\d+\s*(?:T|TON\w*|FT)\b|DATED\b|ON\s+\d|DO\s+\S+|D/O\b|INV\b|\(|\+|,\s*(?:INCLUDED|INCL)\b|-\s+(?=[^-]*\d{3,})"
                        # 1C64b: "… to POD, Abidjan INCLUDED EBS - Flat Rack": what follows the place is not the place
                        r"|,?\s*(?:INCL(?:UDED|UDING|USIVE)?|EXCL(?:UDED|UDING|USIVE)?)\.?\b|-\s*(?:OPEN\s*TOP|FLAT\s*RACK|HIGH\s*CUBE|DG\b|REEFER|DRY|GENERAL\s+PURPOSE|STANDARD)\b"
                        r"|-\s*(?:20|40|45)\b).*$")
# "POD, Abidjan", "Port of discharge: Abidjan": the word for the end of the route is not part of the place
_END_WORD = re.compile(r"^(?:POD|POL|PORT\s+OF\s+(?:DISCHARGE|LOADING|DESTINATION|ORIGIN)|DESTINATION|ORIGIN)\s*[,:\-]?\s+")
# words that go with a kind of fee and make it no other charge
_OWN_WORDS = {'VGM': {'CERTIFICATE', 'CERTIFICATES'}, 'ISPM': {'CERTIFICATE', 'CERTIFICATES'},
              'CERTIFICATE_OF_ORIGIN': {'APPLICATION', 'CERTIFICATE', 'CERTIFICATES'}, 'CERTIFICATE_OF_CONFORMITY': {'APPLICATION', 'CERTIFICATE'}, 'PERMIT': {'APPLICATION'}, 'ESCORT': {'ADDITIONAL'}}
_PLACE_TYPES = {'STORAGE', 'JETTY', 'LCL_HANDLING', 'PACKING', 'WAREHOUSE_HANDLING', 'AIRPORT', 'FREE_ZONE'}      # words that also end the name of a place
_INCLUDES = re.compile(r'\bINCL(?:UD(?:ED|ING|ES)|USIVE)?\b\.?\s+(?:OF\s+|FROM\s+)?')
_PURPOSE = re.compile(r'\bTO\s+(?:LOAD|UNLOAD|LIFT|CARRY|HOIST|HANDLE)\b[^+;,]*')
_NOT_A_PLACE = re.compile(r'^\s*(?:CARRY|LOAD|UNLOAD|DELIVER|PICK|COLLECT|MOVE|SHIFT|TRANSFER|LIFT|SUPPLY|PROVIDE|BE|THE\s+SITE\s+FOR)\b')


def _place(text):
    segs = []
    for seg in str(text or '').split('·'):
        if re.search(r'\b(?:CARGO|LL|LOW\s+LOADER|FLATBED\w*|PLATFORM|SELF\s+LOADER|LAND\s+TRANSPORT|\?\?)\s*/|^\s*(?:DO|\?\?)\b|\d+\s*T\s*/', seg):
            break
        segs.append(seg)
    t = re.sub(r'\s+', ' ', ' '.join(segs)).strip(" -·,.:;/")
    t = re.sub(r"^(?:(?:20|40|45)\s*['’′]?\s*(?:GP|HC|HQ|FT|FR|OT|DC)?\s+)+", '', t)   # "40HC Port Klang": the box, then the place
    t = _ROUTE_END.sub('', ' ' + t).strip(" -·,.:;/")
    t = _END_WORD.sub('', t).strip(" -·,.:;/")
    words = t.split()
    while words and (words[0] in _NOISE or words[0] in ('EX', 'FROM', '-', 'ONE', 'WAY')):   # "charges BSB", "ex Subang"
        words.pop(0)
    out = ' '.join(words)[:80]
    # 1C67: "POD", "POL", "port of discharge", "destination" stand for the quotation's own places, not a place —
    # left empty, the quotation's from / to is used ("Ocean Freight From Pklg to POD" found nothing before)
    if re.fullmatch(r'(?:THE\s+)?(?:POD|POL|POE|FPD|PORT\s+OF\s+(?:DISCHARGE|LOADING|DESTINATION|ENTRY)|(?:FINAL\s+)?DESTINATION|ORIGIN|DEST|SITE|JOB\s*SITE|CUSTOMER(?:\s+SITE)?|CONSIGNEE)(?:\s+PORT)?', out):
        return ''
    return out


def _route(text):
    """(fee part, origin, destination) — the route written inside a fee name."""
    s = ' ' + text + ' '
    m = re.search(r'\bFROM\s+(.+?)\s+(?:TO|→|->|=>)\s+(.+)$', s)
    if m:
        return s[:m.start()], _place(m.group(1)), _place(m.group(2))
    m = re.search(r'\s(?:→|->|=>)\s', s)
    if m:
        left, right = s[:m.start()], s[m.end():]
        fee_words = re.split(r'\s', left.strip())
        return ' '.join(fee_words[:1]), _place(' '.join(fee_words[1:])), _place(right)
    m = re.search(r'\sTO\s', s)
    if m and _NOT_A_PLACE.match(s[m.end():]):
        m = None                                    # "Supply lowbed to carry the laden OOG …" — not a route
    if m:
        left, right = s[:m.start()], s[m.end():]
        # "Transport BSB to Soon Hoe Packing": the fee name, then the start of the route
        hit = own = None
        for kind, rx in _RX:
            for h in rx.finditer(left):
                if hit is None or h.end() > hit:
                    hit = h.end()
                # 1D62: "Ocean freight, Port Klang Private Jetty to …", "Transportation - Example warehouse to …": the jetty and the warehouse are where it starts
                if (kind not in _PLACE_TYPES or re.match(r'\s*(?:CHARGES?|FEES?|HANDLING)\b', left[h.end():])) and (own is None or h.end() > own):
                    own = h.end()
        hit = own or hit
        # 1D62: "Transport ex Port Klang warehouse to the mill": what follows "ex" is where it starts, a warehouse there is no storage fee
        ex = re.search(r'\s(?:EX|FROM)\s', left)
        if ex and any(rx.search(left[:ex.start()]) for _, rx in _RX):
            return left[:ex.start()], _place(left[ex.end():]), _place(right)
        if hit is not None:
            return left[:hit], _place(re.sub(r'^\s*\([^)]*\)[\s,:;-]*', ' ', left[hit:])), _place(right)
        # 1C67: "Port Klang to Bintulu ocean freight" — the route first, the fee name at the end of it
        tail = None
        if '·' not in right:
            for key, rx in _RX:
                if key in ('PACKING', 'STORAGE', 'JETTY', 'CRANE', 'LIFT_ON_OFF', 'FORWARDING'):
                    continue   # words that also end a place or company name ("… Klang Warehouse", "… Soon Hoe Packing")
                for h in rx.finditer(right):
                    # only when the fee words close the line ("… Bintulu ocean freight", "… Kuching THC charges"),
                    # never a word inside a place or company name ("Soon Hoe Packing Sdn Bhd · Klang")
                    if h.start() > 0 and re.fullmatch(r'[\s,.]*(?:(?:CHARGES?|FEES?|SURCHARGES?|COST|RATE)\s*)*', right[h.end():]) \
                            and (tail is None or h.start() < tail):
                        tail = h.start()
        if tail is not None and _place(right[:tail]):
            return right[tail:], _place(left), _place(right[:tail])
        return left, _place(left), _place(right)     # "Boilermech · Subang to …": the whole left side is the start
    return text, '', ''


@functools.lru_cache(maxsize=50000)
def classify(text):
    raw = str(text or '')
    s = fee_names.standard(raw)
    s = s.replace('–', '-').replace('—', '-')
    s = re.sub(r'\bHUALAGE\b', 'HAULAGE', s)
    s = re.sub(r'\bMAINTANENCE\b', 'MAINTENANCE', s)
    s = re.sub(r'\bDEPOH\b', 'DEPOT', s)
    s = re.sub(r'\bCHARGERS?\b', 'CHARGES', s)
    s = re.sub(r'\bPKLG\b|\bPKL\b|\bP\.?\s*KLANG\b', 'PORT KLANG', s)
    s = re.sub(r'\bW\s*/\s*H\b', 'WAREHOUSE', s)
    s = re.sub(r'\bINS\b(?=.*\b(?:OOG|OUT\s+OF\s+GAUGE)\b)', 'INSPECTION', s)   # 1C64b: "INS charges for OOG" is the OOG inspection
    # 1C64c: "per B/L", "/ per BL" say what the price is per, not that it is the B/L fee ("Service fee per BSC per BL",
    # "Import custom clearance … / per B/L"); "DO + EDI fee" is the D/O fee with the EDI
    s = re.sub(r'(?:/\s*)?\b(?:PER|EACH|/)\s*(?:B\s*/\s*L|BL)\b(?!\s*(?:FEES?|CHARGES?)\b)', ' ', s)
    s = re.sub(r'\bDO\s*(?=[+&/]|\s+(?:FEES?|CHARGES?)\b)', 'D/O ', s)
    # 1D62: "Crane hire to load OOG cargo onto flat rack": what the crane is for is no other fee, nor its size
    work = _PURPOSE.search(s)
    if work and _types(s[:work.start()])[0]:
        s = s[:work.start()] + ' ' + s[work.end():]
    fee_part, origin, destination = _route(s)
    # equipment
    containers = set()
    # 1C64b: the kind may follow the length ("40FT FR", "40' FLAT RACK", "20FT DG" is a 20 ft DG box)
    for size, kind in re.findall(r"(?<![A-Z0-9.])(20|40|45)(?!\s*(?:T|TONS?|TONNES?|TONNERS?|MT|KGS?|CBM|M3)\b)\s*(?:['’′`]|\s*FT\b|\s*FEET\b)?\s*-?\s*(GP|HC|HQ|DC|DV|FR|OT|RF|FLAT\s*RACK|OPEN\s*TOP|HIGH\s*CUBE)?(?:\s*DG)?(?![A-Z0-9])", s):
        kind = kind.replace(' ', '')
        k = {'HQ': 'HC', 'DC': 'GP', 'DV': 'GP', 'FLATRACK': 'FR', 'OPENTOP': 'OT', 'HIGHCUBE': 'HC', '': ''}.get(kind, kind)
        containers.add(size + k)
    for rx, k in ((r'\bFLAT\s*RACK\b', 'FR'), (r'\bOPEN\s*TOP\b', 'OT'), (r'\bHIGH\s*CUBE\b', 'HC')):
        if re.search(rx, s) and not any(c.endswith(k) for c in containers):
            # a size without a kind and the kind written apart: "40FT … - Flat Rack" is one 40 ft flat rack
            sized = [c for c in containers if c.isdigit()]
            if len(sized) == 1:
                containers.discard(sized[0])
                containers.add(sized[0] + k)
            else:
                containers.add(k)
    vehicle = []
    for name, rx in (('LOW_LOADER', r'\bLOW(?:ER)?\s*-?\s*(?:LOADER|BED|BOY)|\bLO\s*-\s*(?:LOADER|BED)|\bL\s*/\s*LOADER|·\s*LL\s*/'), ('SELF_LOADER', r'\bSELF\s*-?\s*LOADER|\bTILT\s*-?\s*(?:TRAY|BED)'),
                     ('SIDE_LOADER', r'\bSIDE\s*-?\s*(?:LOADER|LIFTER)' if not containers else r'(?!)'), ('TIPPER', r'\bTIPPER|\bDUMP\s+TRUCK'), ('PLATFORM', r'\bPLATFORM\b'), ('FLATBED', r'\bFLAT\s*-?\s*BED'),
                     ('TRAILER', r'\bTRAILER'), ('PRIME_MOVER', r'\bPRIME\s+MOVER'),
                     ('DOUBLE_AXLE', r'\bDOUBLE\s+AXLE'), ('LORRY_CRANE', r'\bLORRY\s+CRANE'), ('LORRY', r'\bLORR(?:Y|IES)\b|\bTRUCK\b')):
        if re.search(rx, s):
            vehicle.append(name)
            break
    ton = re.search(r'(\d+(?:\.\d+)?)\s*(?:T|TONS?|TONNES?|TONNERS?|MT)\b(?!\s*(?:OF|WEIGHT))', s)
    if ton:
        vehicle.append(str(int(float(ton.group(1)))) + 'T' if float(ton.group(1)).is_integer() else ton.group(1) + 'T')
    ft = re.search(r'(\d{2})\s*(?:-\s*\d{2}\s*)?(?:FT|FEET)\b', s)
    if ft and ft.group(1) not in ('20', '40', '45'):
        vehicle.append(ft.group(1) + 'FT')
    dg = bool(re.search(r"\bDG\b|\bDANGEROUS\b|\bIMO\b|\bIMDG\b|\bHAZ(?:MAT|ARDOUS)\b|\d{2}\s*['’′`]?\s*[A-Z]{2}\s*DG\b", s))
    side = ''
    for name, rx in _SIDE:
        if re.search(rx, fee_part):
            side = name if not side else 'BOTH'
    # "… at agent warehouse", "… at site", "(jetty handling)" say where or about what — not another fee
    part = re.sub(r'\bTRANSPORT\w*\s*\(\s*SEA\s*\)', ' SEA FREIGHT ', fee_part)
    part = re.sub(r'\(\s*(LSS|LSF)\s*\)', r' \1 ', part)   # 1C64d: "Low sulphur surcharge (LSS)" names which one
    part = re.sub(r'\([^)]*\)', ' ', part)
    part = re.sub(r"\bAT\s+(?!RM\b|\d)[A-Z'’ .]+?(?=$|[-+,/;:]|\s+(?:AND|WITH)\s|\s+\d)", ' ', part)
    # "INS charges for OOG", "BAF surcharge for mobile crane": what comes after FOR only qualifies the fee
    head = re.split(r'\bFOR\b', part, maxsplit=1)[0]
    types, taken = _types(head if _types(head)[0] else part)
    # 1D62: "Ocean freight incl. local charges at POL": the freight first, then what is in it
    inside = _INCLUDES.search(part)
    if inside and not re.search(r'\b(?:NOT|EXCL\w*)\s+INCL', part) and _types(part[:inside.start()])[0]:
        types, taken = _types(part[:inside.start()])
        more, _ = _types(part[inside.end():])
        types += [t for t in more if t not in types and t not in ('HANDLING', 'OTHER')]
    if not types and part != s:
        # the fee word may sit behind the route split ("Direct loading to vessel") — but never inside a place name
        placed = set(re.findall(r'[A-Z]+', origin + ' ' + destination))
        rest = ' '.join(w for w in re.findall(r"[A-Z0-9/'’()]+", s) if w not in placed)
        types, taken = _types(rest)
    if not types:
        # 1D72: "PCS 20'", "EIC 40HC": a short name that is only known when it stands alone, and the size it is for
        bare = _SIZE_WORDS.sub(' ', part).strip()
        if bare and bare != part.strip():
            types, taken = _types(bare)
    if not types:
        # 1C58: a leg written as "A to B" names the fee itself ("Port to Port" = sea freight, "Land to Land" = haulage)
        if re.search(r'\bPORT\s+TO\s+PORT\b|\bDOOR\s+TO\s+PORT\b|\bLINER\s+TERMS?\b|\bCY\s*/\s*CY\b', s):
            types = ['OCEAN_FREIGHT']
        elif re.search(r'\bLAND\s+TO\s+LAND\b|\bPORT\s+TO\s+(?:SITE|DOOR|FACTORY|WAREHOUSE)\b'
                       r'|\b(?:FACTORY|SITE|DOOR|WAREHOUSE)\s+TO\s+(?:PORT|JETTY|SITE|DOOR|WAREHOUSE)\b'
                       r'|·\s*(?:LAND|ROAD)\s+(?:TRANSPORT\w*|FREIGHT)\b|·\s*(?:HAULAGE|TRUCKING|DELIVERY)\b'
                       r'|\bPICK\s*-?\s*UP\b|\bDROP\s*-?\s*OFF\b|\bLOW\s*LO[WA]DER\b'
                       r'|^\s*(?:20|40|45)\s*(?:FT|GP|HC|HQ)\b.*\bTO\b|\bTO\b.*·\s*DO\s', s):
            types = ['TRANSPORT']
    if not types:
        late = next(((k, m) for k, m in ((k, rx.search(s)) for k, rx in _LATE_RX) if m), None)
        if late:
            types, taken = [late[0]], s[:late[1].start()] + ' ' + s[late[1].end():]
    # "… + unloading at site": the part after a "+" is another fee of the same line (a bundle)
    if types:
        for extra in re.findall(r'\+\s*([^+]+)', re.sub(r'\([^)]*\)', ' ', s)):
            more, _ = _types(re.sub(r"\bAT\s+[A-Z'’ .]+$", ' ', extra))
            types += [t for t in more if t not in types]
    if not types and origin and destination and (vehicle or re.search(
            r'\b(?:CARGO|LL|LOW\s+LOADER|FLATBED\w*|PLATFORM|SELF\s+LOADER|LAND\s+TRANSPORT)\s*/|\b[A-Z]{1,3}\s?\d{3,4}\b|\(\d{2}\s*FT\)', s)):
        types = ['TRANSPORT']          # an Excel land-transport row: "A · place to B · place · CARGO / 20T/40FT · DO …"
    # 1D62: "Lump sum transportation, stuffing, lashing …": a price for a list of works is all of them, wherever a route is written
    if types and s.count(',') >= 1 and re.match(r'\s*LUMP\s+SUM\b', s):
        more, _ = _types(re.sub(r'\([^)]*\)', ' ', s))
        types += [t for t in more if t not in types and t not in ('HANDLING', 'OTHER', 'OOG', 'JETTY', 'STORAGE')]
    # 1C64b: "Ocean freight … INCLUDED EBS" is the freight with the EBS in it — a bundle, not the bare freight
    if types:
        for inc in re.findall(r'\bINCL(?:UDED|UDING|USIVE)?\.?\s+(?:OF\s+)?([A-Z/&, ]{2,40}?)(?=\s+-|\s+\d|$|\s*[(,;])', s):
            if re.search(r'\b(?:NOT|EXCL\w*)\s+INCL', s):
                break
            more, _ = _types(inc)
            types += [t for t in more if t not in types and t not in ('HANDLING', 'OTHER')]
    custom = [k for rx, k in _CUSTOM if rx.search(s)]
    if custom:
        types = list(dict.fromkeys(custom + list(types)))
    if types[:1] == ['IMPORT_DUTY']:
        side = ''                      # 1D46: a duty is always the import's: "Duty" and "Import duty" are one fee
    own = _OWN_WORDS.get(types[0], ()) if types else ()       # 1D62: "VGM certificate" is the VGM, "Form D application" the certificate of origin
    words = tuple(w for w in re.findall(r'[A-Z]{3,}', taken) if w not in _NOISE and w not in own)
    dg = dg or types[:1] == ['DG_SUBMISSION']      # 1D62: the port's approval is only asked for dangerous goods
    return Fee(tuple(types), side, dg, frozenset(containers), tuple(vehicle), origin, destination, words, _which_end(s) if set(types) & {'LOADING_UNLOADING', 'LIFT_ON_OFF', 'STUFFING'} else _mob_end(s) if types[:1] == ['MOBILISATION']
               else (re.findall(r'\bSUEZ\b|\bPANAMA\b', s) or [''])[0].lower() if types[:1] == ['CANAL'] else '')      # 1D62: two canals, two charges


_SIZE_WORDS = re.compile(r"(?<![A-Z0-9.])(?:\d{1,2}\s*X\s*)?(?:20|40|45)\s*(?:['\u2019\u2032`]|FT\b|FEET\b)?\s*-?\s*(?:GP|HC|HQ|DC|DV|FR|OT|RF|STD)?(?:\s*(?:CONTAINERS?|CNTRS?|CTRS?))?(?![A-Z0-9])")


def _which_end(s):
    """'on' (loading, stuffing, lift on), 'off' (unloading, unstuffing, lift off), '' for both or neither"""
    off = bool(re.search(r'\bUN-?\s?(?:LOAD|STUFF)|\bOFF\s*-?\s*LOAD|\bDEVANN|\bLIFT\s*-?\s*OFF\b', s))
    on = bool(re.search(r'\bLOAD(?:ING)?\b(?!\s+(?:PORT|POINT))|\bSTUFF|\bVANNING|\bLIFT\s*-?\s*ON\b', re.sub(r'\bOFF\s*-?\s*LOAD\w*', ' ', s)))
    return '' if on == off else 'on' if on else 'off'


def _mob_end(s):
    """1D72: to bring the crane and to take it away again are two charges, "mob & demob" is both"""
    t = re.sub(r'\bDE\s*-?\s*MOB\w*', ' <off> ', s)
    off, on = '<off>' in t, bool(re.search(r'\bMOB', t))
    return '' if on == off else 'on' if on else 'off'


def _types(text):
    """The fee types in a text, most specific first; a "+", "/" or " AND " joins a bundle."""
    types = []
    taken = text
    for key, rx in _RX:
        m = rx.search(taken)
        if not m:
            continue
        if key == 'OCEAN_FREIGHT' and 'AIR_FREIGHT' in types:
            continue
        if key == 'LOADING_UNLOADING' and ('STUFFING' in types or re.search(r'\bDIRECT\s+LOADING\b', taken)):
            continue
        if key == 'HANDLING' and any(t in types for t in ('THC', 'LCL_HANDLING', 'LOCAL_CONTAINER_HANDLING', 'DOCUMENTATION', 'LOCAL_CHARGES', 'PORT_CHARGES')):
            continue
        if key == 'TRANSPORT' and any(t in types for t in ('TAF', 'HAULAGE_RECOVERY', 'OCEAN_FREIGHT', 'AIR_FREIGHT')):
            continue
        if key == 'BILL_OF_LADING' and 'SMK' in types and not re.search(r'BILL\s+OF\s+LADING|B\s*/\s*L', taken):
            continue
        if key == 'CUSTOMS_CLEARANCE' and 'CUSTOMS_DECLARATION' in types:
            continue
        if key == 'LOW_SULPHUR_ANY' and ('LOW_SULPHUR' in types or 'LOW_SULPHUR_FUEL' in types):
            continue
        # 1D48: "Destination Terminal Handling Charges" is the THC, "AWB fuel surcharge" the fuel, "Courier of documents" the courier
        if key == 'LOCAL_CHARGES' and types and not re.search(r'\bLOCAL\b', m.group()) or key == 'AIR_WAYBILL' and 'FAF' in types:
            continue
        if key == 'DOCUMENTATION' and re.search(r'\bCOURIER\s+(?:OF\s+|FOR\s+)?(?:THE\s+)?(?:\w+\s+)?DOC|\bDOC\w*\s+COURIER\b', taken) \
                or key == 'DOCUMENTATION' and 'BILL_OF_LADING' in types and re.search(r'\b(?:B\s*[/-]?\s*L|BILL\s+OF\s+LADING)\s+DOC', text):
            continue
        if key in ('LASHING', 'PACKING') and 'FUMIGATION' in types and re.search(r'\bFUMIGAT\w*\s+(?:(?:OF|FOR)\s+)?(?:THE\s+)?WOOD', text):
            continue                   # 1D62: "Fumigation wooden chocking": the wood is what is fumigated
        types.append(key)
        # a short name and the same name in full ("EBS / Emergency Bunker Surcharge") are said once
        taken = rx.sub(' ', taken) if key in _TWICE else taken[:m.start()] + ' ' + taken[m.end():]
    # "Surrender B/L", "B/L telex release": the release of the B/L is the telex fee ("B/L / SMK / Telex" stays a bundle)
    if 'TELEX' in types and 'BILL_OF_LADING' in types and not re.search(r'[/+,&]\s*\S|\bAND\b', re.sub(r'\bB\s*/\s*L\b', 'BL', text)):
        types.remove('BILL_OF_LADING')
    if 'OOG_INSPECTION' in types and 'OOG' in types:
        types.remove('OOG')            # the inspection of OOG cargo is not the OOG surcharge
    if len(types) > 1 and 'HANDLING' in types:
        types.remove('HANDLING')       # "VGM handling", "forklift handling" are that fee
    if len(types) > 1 and 'OTHER' in types:
        types.remove('OTHER')          # "Service fee per BSC" is that fee
    if len(types) > 1 and 'ADMIN' in types and not re.search(r'\bADMIN', text):
        types.remove('ADMIN')          # 1D62: "B/L processing fee" is the B/L fee
    if len(types) > 1:
        sec = [t for t in types if t in _SECONDARY]
        if sec and len(sec) < len(types):
            types = [t for t in types if t not in _SECONDARY] + sec
    return types, taken


def label(text):
    return classify(text).label


def unlike(a, b):
    """1D72: only one of the two is a name of the second list (LATE): it is not known well enough to say that they are two different fees"""
    return bool(a.types and b.types) and (a.types[0] in _ONLY_LATE) != (b.types[0] in _ONLY_LATE)


def same_fee(a, b):
    """'same', 'related' or ''. Different fee types never match; a bundle or an extra detail is only related."""
    fa, fb = (a if isinstance(a, Fee) else classify(a)), (b if isinstance(b, Fee) else classify(b))
    if not fa.types or not fb.types:
        return ''
    # 1C64d: "Low sulphur surcharge" written out is whichever of LSF / LSS the other one names
    if ({fa.types, fb.types} & {('LOW_SULPHUR_ANY',)} and len(fa.types) == len(fb.types) == 1
            and {fa.types[0], fb.types[0]} <= {'LOW_SULPHUR_ANY', 'LOW_SULPHUR', 'LOW_SULPHUR_FUEL'}):
        fa, fb = Fee(('LOW_SULPHUR',), *fa[1:]), Fee(('LOW_SULPHUR',), *fb[1:])
    if fa.primary != fb.primary and not (set(fa.types) & set(fb.types)):
        return ''
    if fa.side in ('ORIGIN', 'DESTINATION') and fb.side in ('ORIGIN', 'DESTINATION') and fa.side != fb.side:
        return ''
    if fa.end and fb.end and fa.end != fb.end:
        return ''                      # 1D48: loading and unloading, lift on and lift off are two charges (sameFee of web/fee_types.js)
    # 1C64c: a charge written as the destination one ("THC - destination") is not the same as one with no side
    # written (on a quotation from the loading port that is the origin charge): related, never compared as the same
    if (fa.side == 'DESTINATION') != (fb.side == 'DESTINATION'):
        return 'related'
    if fa.dg != fb.dg and (fa.primary not in ('TRANSPORT',) or 'DG_SURCHARGE' in fa.types + fb.types):
        return 'related'
    # 1D51: a lorry goes by its class: "40ft trailer" and "Lorry 20T 40ft" are one, "Lorry 10T" and "Lorry 40ft" are two (sameLorry of web/quote_record_calc.js)
    ca, cb = _lorry_class(fa), _lorry_class(fb)
    if ca and cb:
        import quote_loads
        if ca != cb and not quote_loads.one_lorry(_lorry_said(fa), _lorry_said(fb)):          # 1D52: "20ft 40T" and "20ft" are one
            return ''
    elif re.fullmatch(r'(?:[1-9]|1[0-4])(?:\.\d)?T', ca or cb or '') and (fb if ca else fa).containers and not (fb if ca else fa).vehicle:
        return ''                      # a 10T lorry carries no 20ft or 40ft container
    elif fa.containers and fb.containers and not _containers_agree(fa.containers, fb.containers):
        return ''
    elif fa.vehicle and fb.vehicle and not _vehicle_agrees(fa.vehicle, fb.vehicle):
        return ''
    # a separately billed sub-service of the same fee: "B/L amendment", "B/L correction" are not the B/L fee
    if (set(fa.words) & _SUB) != (set(fb.words) & _SUB):
        return 'related'
    if set(fa.types) == set(fb.types):
        return 'same'
    return 'related'


_SUB = {'AMENDMENT', 'AMEND', 'CORRECTION', 'SWITCH', 'COURIER', 'REISSUE', 'CANCELLATION', 'ADDITIONAL', 'EXTRA', 'RETURN',
        'UNSTUFFING', 'UNSTUFF', 'ENDORSEMENT', 'PHARMACY', 'SPECIAL', 'CARPENTER',
        # 1C64d: billed beside the plain fee by the same supplier in one quotation — another charge
        'APPLICATION', 'MOBILIZATION', 'MOBILISATION', 'DEMOBILIZATION', 'WOODEN', 'CERTIFICATE', 'CERTIFICATES', 'SURVEYOR',
        'EMPTY', 'OVERTIME', 'HOLIDAY', 'SUNDAY', 'NIGHT', 'URGENT', 'EXPRESS', 'ROUND'}


def _containers_agree(a, b):
    def size(x):
        return {c[:2] for c in x if c[:2].isdigit()}

    def kind(x):
        return {c[2:] if c[:2].isdigit() else c for c in x} - {''}
    sa, sb, ka, kb = size(a), size(b), kind(a), kind(b)
    return (not sa or not sb or bool(sa & sb)) and (not ka or not kb or bool(ka & kb))


def _lorry_said(f):
    feet = [float(v[:-2]) for v in f.vehicle if v.endswith('FT')] + [float(c) for c in f.containers if c.isdigit()]
    tons = [float(v[:-1]) for v in f.vehicle if v.endswith('T') and not v.endswith('FT') and v[0].isdigit()]
    return feet[0] if feet else 0, tons[0] if tons else 0, '', 1


def _lorry_class(f):
    """'40ft', '10T' ... of a plain lorry whose size is written; '' for a low loader, a crane, a container, or no size"""
    if f.primary != 'TRANSPORT' or not f.vehicle:
        return ''
    kinds = [v for v in f.vehicle if not v[0].isdigit()]
    if any(k not in ('LORRY', 'TRAILER', 'FLATBED') for k in kinds) or any(not c.isdigit() for c in f.containers) or len(f.containers) > 1:
        return ''
    feet = [float(v[:-2]) for v in f.vehicle if v.endswith('FT')] + [float(c) for c in f.containers]
    tons = [float(v[:-1]) for v in f.vehicle if v.endswith('T') and not v.endswith('FT') and v[0].isdigit()]
    if len(feet) > 1 or len(tons) > 1 or not feet and not tons:
        return ''
    import trip_requests
    return trip_requests.lorry_class(feet[0] if feet else None, tons[0] if tons else None) or ''


def _vehicle_agrees(a, b):
    ta = [v for v in a if not v[0].isdigit()]
    tb = [v for v in b if not v[0].isdigit()]
    na = {v for v in a if v.endswith('T') and not v.endswith('FT') and v[0].isdigit()}      # 1D24: the 24FT of "10T 24ft" is no tonnage
    nb = {v for v in b if v.endswith('T') and not v.endswith('FT') and v[0].isdigit()}
    la = {v for v in a if v.endswith('FT')}
    lb = {v for v in b if v.endswith('FT')}
    if ta and tb and ta[0] != tb[0] and not {ta[0], tb[0]} <= {'LORRY', 'LORRY_CRANE'}:
        return False
    return (not na or not nb or na == nb) and (not la or not lb or la == lb)


def place_match(query, *values):
    """True when a place of the history row is the place asked for. Known places (Port Klang = Westport / Northport,
    Boilermech = BSB = Subang …) must agree; company names must share most of their words ("Soon Hoe Packing" is not
    "Soon Lien Fatt")."""
    from cost_history import _where, place_keys, same_place
    import place_same
    qs, qw, qst = place_keys(query)
    for value in values:
        if not value:
            continue
        # 1D45: one known place however it is written, two known places never one ("Shanghai, China" was "Ningbo, China": the country's name was the word they share)
        known = same_place(query, value)
        n, away = place_same.place(_where(query), _where(value))
        vs, vw, vst = place_keys(value)
        if known:
            return True
        if known is False or n == 0 and away or ('PORT KLANG' in qs) != ('PORT KLANG' in vs):      # Port Klang the port, Klang the town
            continue
        if place_same.one_town(_where(query), _where(value)):
            return True
        if away or not (qs or qw):
            continue
        if qs and vs:
            if qs & vs and (not qw or not vw or len(qw & vw) / len(qw) >= 0.5 or not (qw - vw)):
                return True
            continue
        if qw and vw and len(qw & vw) / len(qw) >= 0.6:
            return True
        if qs and not vs and qw and vw and len(qw & vw) / len(qw) >= 0.6:
            return True
    return False
