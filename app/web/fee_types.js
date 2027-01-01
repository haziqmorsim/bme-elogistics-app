/* BoilerMech 1D32 — what a fee is, by its name: the browser's copy of fee_map.py (the map the invoice check, the price
   history and Master List use). "Map supplier quote" asks it before it puts a supplier's price on a fee of the job:
   "Freight surcharge" is not the ocean freight, "B/L amendment" is not the B/L fee, "Surrender B/L" is the telex release.
   TYPES, LATE, SECONDARY, NOISE and SUB must stay identical to fee_map.py — tests/python/test_v1d32.py compares the two, and the
   answers for some hundred names. No DOM; sizes, vehicles and places are judged by quote_aligner.js itself. */
(function(root){'use strict';
const TYPES=[
 ["REMOTE_AREA","Outskirt / remote area surcharge","\\bOUTSKIRT\\b|\\bREMOTE\\s+AREA\\b|\\bOUT\\s+OF\\s+(?:TOWN|AREA)\\b|\\bOUTSTATION\\b"],
 ["ADDITIONAL_JOB","Call-out / additional job","\\bCALL\\s*-?\\s*OUT\\b|\\bADDITIONAL\\s+(?:JOB|WORK)\\b"],
 ["AIRPORT","Airport fee","\\b(?:AIRPORT|KLIA)\\s+(?:FEES?|CHARG\\w*|TAX|HANDLING|TERMINAL|SURCHARGE)\\b"],
 ["FREE_ZONE","Free zone (FCZ / FTZ) fee","\\bFCZ\\b|\\bFTZ\\b|\\bFREE\\s+(?:(?:COMMERCIAL|TRADE|INDUSTRIAL)\\s+)?ZONE\\b|\\bZB\\s*-?\\s*[12]\\b|\\bZB\\s+FORMS?\\b"],
 ["BREAKBULK","Breakbulk handling","\\bBREAK\\s*-?\\s*BULK\\b"],
 ["TOLL","Toll / parking","\\bTOLLS?\\b|(?<!OVERNIGHT )\\bPARKING\\b"],
 ["THC_RATE_INCREASE","THC rate increase","\\b(?:THC|TERMINAL\\s+HANDLING(?:\\s+CHARG\\w*)?)\\s+RATE\\s+INCREASE\\b"],
 ["RATE_RESTORATION","Rate restoration surcharge","\\bRATE\\s+RESTORATION\\b|\\bRRS?\\b(?=.*SURCHARGE)|^\\s*RRS?\\b(?=\\s*(?:$|[-(@]|\\d|SURCHARGE|CHARGE|FEE))|(?<=[/+&,])\\s*RR\\b|\\bRR\\s*(?=[/+&,])"],
 ["FREIGHT_RATE_SURCHARGE","Freight rate surcharge","\\bFREIGHT\\s+(?:RATE\\s+)?SURCHARGES?\\b"],
 ["HAULAGE_RECOVERY","Haulage recovery surcharge","\\b(?:HAULAGE|HUALAGE|TRANSPORT)\\s+RECOVERY\\b"],
 ["AGENCY_RECOVERY","Agency recovery cost","\\bAGENCY\\s+RECOVERY\\b"],
 ["EMERGENCY_SURCHARGE","Emergency bunker / cost recovery surcharge","\\bEMERGENCY\\s+(?:BUNKER|FUEL|COST\\s+RECOVERY|RECOVERY)\\b|\\bEBS\\b|\\bBRS\\b|\\bECRS\\b|\\bEFS\\b"],
 ["LOW_SULPHUR_FUEL","Low sulphur fuel (LSF)","\\bLSF\\b|\\bLOW\\s+SUL(?:PH|F)UR\\s+FUEL\\b"],
 ["LOW_SULPHUR","Low sulphur surcharge (LSS)","\\bLSS\\b"],
 ["LOW_SULPHUR_ANY","Low sulphur surcharge","\\bLOW\\s+SUL(?:PH|F)UR\\b"],
 ["BAF","Bunker adjustment factor","\\bBAF\\b|\\bBUNKER\\b|\\bBUC\\b|\\bNBF\\b"],
 ["TAF","Transport adjustment factor","\\bTRANSPORT\\s+ADJUSTMENT\\s+FACTOR\\b|\\bTAF\\b"],
 ["FAF","Fuel adjustment factor","\\bFAF\\b|\\bFUEL\\s+(?:ADJUSTMENT|SURCHARGES?|LEVY)\\b|\\bDIESEL\\s+(?:SURCHARGES?|ADJUSTMENT|LEVY)\\b|\\bFSC\\b"],
 ["CAF","Currency adjustment factor","\\bCAF\\b|\\bCURRENCY\\s+ADJUSTMENT\\b"],
 ["GRI","General rate increase","\\bGRI\\b|\\bGENERAL\\s+RATE\\s+INCREASE\\b"],
 ["PEAK_SEASON","Peak season surcharge","\\bPSS\\b|\\bPEAK\\s+SEASON\\b"],
 ["WAR_RISK","War risk surcharge","\\bWRS\\b|\\bWAR\\s+RISK\\b"],
 ["CONGESTION","Congestion surcharge","\\bCONGESTION\\b|\\bPCS\\s+(?:SURCHARGE|CHARG\\w*|FEES?)\\b|^\\s*PCS\\s*$"],
 ["ISPS","ISPS / security surcharge","\\bISPS\\b|(?<!IMPORTER )\\bSECURITY\\s+(?:SURCHARGE|FEES?|CHARG\\w*)\\b|\\bCARRIER\\s+SECURITY\\b|\\bPORT\\s+(?:FACILITY\\s+)?SECURITY\\b|\\bCSF\\b"],
 ["IMBALANCE","Container imbalance surcharge","\\bCIC\\b|\\bEIS\\b|\\bCIS\\s+(?:SURCHARGE|CHARG\\w*|FEES?)\\b|^\\s*CIS\\s*$|\\b(?:CONTAINER|EQUIPMENT)\\s+IMBALANCE\\b|^\\s*EIC\\s*(?:SURCHARGE|CHARG\\w*|FEES?)?\\s*$"],
 ["CANAL","Canal surcharge (Suez / Panama)","\\b(?:SUEZ|PANAMA)\\s+(?:CANAL|SURCHARGE)\\b|\\bCANAL\\s+(?:SURCHARGE|TRANSIT|FEES?|CHARG\\w*)\\b|^\\s*SCS\\b\\s*(?:SURCHARGES?|CHARGES?|FEES?)?(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))"],
 ["EMISSION","Emission surcharge (EU ETS / ECA)","\\bETS\\b|\\bFUEL\\s*EU\\b|\\bECA\\b|\\bEMISSIONS?\\b|\\bCARBON\\s+(?:SURCHARGE|TAX|LEVY)\\b"],
 ["SABAH_SURCHARGE","Sabah surcharge","\\bSABAH\\s+(?:PORT\\s+)?SURCHARGE\\b"],
 ["COST_RECOVERY","Operation cost recovery surcharge","\\b(?:OP[AE]RATION(?:AL)?\\s+)?COST\\s+RECOVERY\\b|^\\s*OCRS?\\b\\s*(?:SURCHARGES?|CHARGES?|FEES?)?(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))"],
 ["OVERLENGTH","Overlength surcharge","\\bOVER\\s*LENG(?:TH|HT)\\b|\\bLONG\\s+LENG(?:TH|HT)\\b|\\bEXTRA\\s+LENGTH\\b|\\bLENGTHY\\b"],
 ["OVERWEIGHT","Overweight surcharge","\\bOVER\\s*WEIGHT\\b|\\bHEAVY\\s*(?:LIFT|WEIGHT|CARGO)\\s+(?:SURCHARGE|CHARG\\w*)\\b|\\bOWS\\b|^\\s*HEAVY\\s*(?:LIFT|CARGO)\\s*$"],
 ["OOG_INSPECTION","OOG inspection / survey","\\b(?:OOG|OUT\\s+OF\\s+GAUGE)\\s+(?:INSPECTION|SURVEY\\w*)\\b|\\bINSPECTION\\b(?=.*\\b(?:OOG|OUT\\s+OF\\s+GAUGE)\\b)"],
 ["OOG","Out of gauge (OOG) surcharge","\\bOOG\\b|\\bOUT\\s+OF\\s+GAUGE\\b|\\bODC\\b|\\bOVER\\s*(?:WIDTH|HEIGHT|DIMENSION)\\b"],
 ["DG_SUBMISSION","DG submission / port approval","\\bDG\\s+(?:SUBMISSION|APPROVAL|DECLARATION|PERMIT)\\b|\\bLPK\\b(?!\\s+(?:PORT|TARIFF))|\\bLEMBAGA\\s+PELABUHAN\\b"],
 ["DG_SURVEY","DG survey / inspection","\\bDG\\s+(?:SURVEY\\w*|CARGO\\s+INSPECTION|INSPECTION)\\b"],
 ["DG_SURCHARGE","DG surcharge","\\bDG\\s+(?:CARGO\\s+)?(?:SURCHARGE|FEE|CHARG\\w*|HANDLING)\\b|\\bDANGEROUS\\s+(?:GOODS?|CARGO)\\s+(?:SURCHARGE|FEES?|CHARG\\w*|HANDLING)\\b|\\bIM(?:O|DG)\\s+(?:SURCHARGE|FEES?|CHARG\\w*)\\b|\\bHAZ(?:MAT|ARDOUS)\\b"],
 ["CONTAINER_MAINTENANCE","Container maintenance (CMC)","\\bCMC\\b|\\b(?:CONTAINER|EQUIPMENT)\\s+MAINT[AE]N[AE]NCE\\b|\\bEMF\\b|\\bEQUIPMENT\\s+MANAGEMENT\\b"],
 ["CHANNEL_MAINTENANCE","Channel maintenance","\\bCHANNEL\\s+MAINT[AE]N[AE]NCE\\b|\\bDREDGING\\b"],
 ["CONTAINER_CLEANING","Container cleaning / ARC","\\bCLEANING\\b|\\bWASHING\\b|\\bARC\\b|\\bDIRTY\\s+CONTAINERS?\\b"],
 ["CARGO_TRACKING_NOTE","Cargo tracking note (ECTN / BSC)","\\bECTN\\b|\\bBE?SC\\b|^\\s*CTN\\s+(?:FEES?|CHARG\\w*|APPLICATION)|\\bCARGO\\s+TRACKING\\s+NOTE\\b|\\bBORDEREAU\\b"],
 ["SEAL","Container seal","\\bSEAL(?:S|ING)?\\b"],
 ["VGM","VGM / SOLAS weighing","\\bVGM\\b|\\bSOLAS\\b|\\bSOLAR\\s+(?:CHARG\\w*|FEES?)\\b|\\bVERIFIED\\s+GROSS\\s+MASS\\b|\\bWEIGH(?:T|ING)?\\s*BRIDGE\\b|\\bWEIGHING\\b|\\bWEIGHT\\s+CERTIFICATE\\b"],
 ["TELEX","Telex / surrender release","\\bTELEX\\b|\\bSURRENDER\\w*\\b|\\bEXPRESS\\s+RELEASE\\b|\\bT\\s*/\\s*R\\s+(?:FEES?|CHARG\\w*)\\b|^\\s*T\\s*/\\s*R\\s*$|\\bTLX\\b"],
 ["SMK","SMK (customs e-declaration)","\\bSMK\\b"],
 ["EDI","EDI / Dagang Net","\\bEDI\\b|\\bELECTRONIC\\s+DATA\\b|\\bDAGANG\\s*NET\\b|\\bE\\s*-\\s*DECLARATION\\b|\\bU\\s*-?\\s*CUSTOMS\\b"],
 ["AIR_WAYBILL","Air waybill (AWB)","\\b[HM]?\\s?AWB\\b|\\bAIR\\s*-?\\s*WAY\\s*-?\\s*BILL\\b"],
 ["BILL_OF_LADING","Bill of lading (B/L)","\\bB\\s*[/-]\\s*L\\b|\\bBL\\b|\\bBILL\\s+OF\\s+LADING\\b|\\bBOL\\b|\\bSEA\\s*WAY\\s*BILL\\b|\\bHOUSE\\s+B/L\\b|\\bMASTER\\s+B/L\\b"],
 ["DELIVERY_ORDER","Delivery order (D/O)","\\bD\\s*/\\s*O\\b|\\bDELIVERY\\s+ORDER\\b|\\bOF\\s+DO\\b"],
 ["AMS","AMS cargo filing (USA)","\\bAMS\\b|\\bA(?:FR|FS|CI)\\b(?=\\s*(?:$|FEES?|CHARG\\w*|FILING|SURCHARGE|SUBMISSION))|\\bADVANCED?\\s+(?:FILING|CARGO\\s+DECLARATION)\\b"],
 ["ENS","ENS cargo filing (EU)","\\bENS\\b|\\bENTRY\\s+SUMMARY\\b|\\bICS2\\b"],
 ["ISF","ISF cargo filing (USA)","\\bISF\\b|\\bIMPORTER\\s+SECURITY\\b"],
 ["MANIFEST","Manifest","\\bMANIFEST\\b"],
 ["EFC","EFC","\\bE\\s*[/.-]?\\s*F\\s*[/.-]?\\s*C\\b"],
 ["GATE_PASS","Gate pass","\\b(?:GATE|PORT|ENTRY)\\s+PASS\\b"],
 ["JETTY","Jetty charges","\\bJETTY\\b"],
 ["CUSTOMS_EXAMINATION","Customs examination / inspection","\\bEXAMIN\\w*\\b|\\bCUSTOMS?\\s+(?:PHYSICAL\\s+)?(?:INSPECTION|ATTENDANCE|CHECK\\w*)\\b|\\bEXAM\\b|\\b(?:CUSTOMS?|CONTAINER|CARGO)\\s+SCAN\\w*\\b|\\bX\\s*-?\\s*RAY\\b|\\bSSR\\b|\\bATTENDANCE\\b"],
 ["CUSTOMS_DECLARATION","Customs declaration (K1 / K2 / K8)","\\bDECLARATION\\b|\\bK1A\\b|\\bK[12389]\\b(?!\\s+(?:[A-Z]+\\s+){0,2}CLEARANCE)(?<!CLEARANCE K[12389])(?<!CLEARANCE FEE K[12389])(?<!CLEARANCE FEES K[12389])(?<!CLEARANCE CHARGES K[12389])(?<!CLEARANCE \\(K[12389])|\\bCUSTOMS?\\s+FORMS?\\b"],
 ["CUSTOMS_CLEARANCE","Customs clearance / brokerage","\\bCUSTOMS?\\s+(?:CLEARANCE|CLEARING|BROKER\\w*|FORMALIT\\w*|ENTRY|PROCESSING)\\b|\\bBROKERAGE\\b|\\bCLEARANCE\\b"],
 ["IMPORT_DUTY","Import duty / tax","\\bIMPORT\\s+(?:DUTY|TAX(?:ES)?)\\b|\\bDUT(?:Y|IES)\\b(?!\\s+DRAW\\s*-?\\s*BACK)"],
 ["VAT","VAT / GST / sales tax","\\bVAT\\b|\\bGST\\b|\\bSST\\b|\\b(?:SALES|SERVICES?)\\s+TAX\\b|\\bPPN\\b|^\\s*TAX(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))|\\bTAX\\s+CODE\\b"],
 ["INSURANCE","Insurance","\\bINSURANCE\\b|\\b(?:MARINE|CARGO)\\s+POLICY\\b|\\bINS\\b|\\bPREMIUM\\b"],
 ["PHYTOSANITARY","Phytosanitary certificate","\\bPHYTO\\w*\\b"],
 ["CERTIFICATE_OF_ORIGIN","Certificate of origin (C/O)","\\bCERTIFICATE\\s+OF\\s+ORIGIN\\b|\\bCOO\\b|\\bC\\s*/\\s*O\\s+(?:APPLICATION|FEES?|CHARG\\w*|CERTIFICATE|ENDORSE\\w*|FORM)\\b|^\\s*C\\s*/\\s*O\\b(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))|(?<!CUSTOMS )\\bFORM\\s+(?:D|E|AI|AJ|AK|AANZ|AHK|RCEP|MJEPA|MPCEPA)\\b"],
 ["CERTIFICATE_OF_CONFORMITY","Certificate of conformity (COC)","\\bCERTIFICATE\\s+OF\\s+CONFORMITY\\b|^\\s*COC\\b\\s*(?:FEES?|CHARG\\w*|APPLICATION|INSPECTION|CERTIFICATE)?\\s*$"],
 ["EXTRA_DROP","Extra drop","\\bEXTRA\\s+DROP\\b"],
 ["ISPM","ISPM-15 certificate","(?:\\bISPM\\b|\\bHEAT\\s+TREAT\\w*\\b)(?!.*\\bFUMIGAT)"],
 ["FUMIGATION","Fumigation","\\bFUMIGAT\\w*\\b"],
 ["SURVEY","Survey","\\bSURVEY\\w*\\b"],
 ["DOCUMENTATION","Documentation","\\bDOC(?:S|UMENT\\w*)?\\b"],
 ["FORWARDING","Forwarding","\\bFORWARD\\w*\\b|\\bFWDG\\b|\\bFWD\\b"],
 ["AGENCY","Agency / shipping agent","\\bAGENCY\\b|\\bSHIPPING\\s+AGENT\\b|\\bAGENTS?\\s+(?:FEES?|CHARG\\w*)\\b"],
 ["LIFT_ON_OFF","Lift on / lift off","\\bLIFT\\s*-?\\s*(?:ON|OFF)\\b|\\bLOLO\\b|\\bL\\s*/\\s*[OF]\\b|\\bLIFTING\\b(?!\\s+PERMIT)"],
 ["DEPOT_GATE","Depot gate","\\bDEPO[TH]?\\s+GATE\\b|\\bGATE\\s+(?:IN|OUT|CHARG\\w*)\\b|\\bDEPOT\\s+(?:CHARG\\w*|FEES?|HANDLING)\\b|^DEPOT$"],
 ["WAITING","Waiting / standby","\\b(?:LORRY|TRUCK|TRAILER|VEHICLE)\\s+(?:DETENTION|DEMURRAGE|OVERNIGHT|WAITING|STANDBY)\\b|\\b(?:DETENTION|DEMURRAGE|OVERNIGHT|WAITING|STANDBY)\\s+(?:OF\\s+)?(?:THE\\s+)?(?:LORRY|TRUCK|TRAILER|VEHICLE)\\b"],
 ["DETENTION","Detention","\\bDETENTION\\b"],
 ["DEMURRAGE","Demurrage","\\bDEMURRAGE\\b"],
 ["WAITING","Waiting / standby","\\bWAITING\\b|\\bSTANDBY\\b|\\bSTAND\\s+BY\\b|\\bOVERNIGHT\\b|\\bIDL(?:E|ING)\\b"],
 ["STUFFING","Stuffing / unstuffing","\\b(?:UN)?STUFF\\w*\\b|\\bLOADING\\s+INTO\\s+CONTAINER\\b|\\bDEVANNING\\b|\\bVANNING\\b"],
 ["LOADING_UNLOADING","Loading / unloading labour","\\b(?:UN)?LOADING\\b|\\bLABOU?R\\b|\\bRIGGERS?\\b|\\bMANPOWER\\b|\\bWORKERS\\b|\\bSTEVEDOR\\w*\\b"],
 ["CRANE","Crane hire","\\bCRANES?\\b|\\bCRAN(?:AGE|GE)\\b|\\bHIAB\\b"],
 ["FORKLIFT","Forklift","\\bFORK\\s*LIFTS?\\b|\\bF\\s*/\\s*L\\s+(?:CHARG\\w*|FEES?|RENTAL|HIRE)\\b|\\bREACH\\s*-?\\s*STACKERS?\\b"],
 ["LASHING","Lashing / securing","\\bLASHING\\b|\\bSECURING\\b|\\bCHO(?:C)?KING\\b|\\bDUNNAGE\\b|\\bSTRAPPING\\b"],
 ["PACKING","Packing / crating","\\bPACKING\\b|^\\s*PACKAGING\\b|\\bPALLETI[SZ]\\w*\\b|\\bCRATING\\b|\\bWOODEN\\s+(?:CASE|CRATE|BOX)\\w*\\b|\\bRE\\s*-?\\s*PACKING\\b|\\b(?:SHRINK\\s*-?\\s*)?WRAP(?:PING)?\\b|^\\s*PALLETS?\\b\\s*(?:CHARG\\w*|FEES?|COSTS?)?(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))"],
 ["THC","Terminal handling (THC)","\\bTHC\\b|\\bTERMINAL\\s+HANDLING\\b|\\bTERMINAL\\s+CHARG\\w*\\b"],
 ["LOCAL_CONTAINER_HANDLING","Local container handling (LCHC)","\\bLOCAL\\s+CONTAINER\\s+HANDLING\\b|\\bLCHC\\b"],
 ["LCL_HANDLING","LCL / CFS handling","\\b(?:LOCAL\\s+)?L\\.?\\s?C\\.?\\s?L\\.?\\s*(?:HANDLING|CHARG\\w*)|\\bCFS\\b|\\bCONTAINER\\s+FREIGHT\\s+STATION\\b|\\bCONSOLIDATION\\b"],
 ["PORT_CHARGES","Port charges / port dues","\\bPORT\\s+(?:CHARG\\w*|DUES?|FEES?|TARIFFS?|HANDLING)\\b|\\bWHARFAGE\\b|\\bWHARF\\s+(?:CHARG\\w*|FEES?|DUES?)\\b"],
 ["LOCAL_CHARGES","Local charges","\\bLOCAL\\s+CHARG\\w*\\b|^\\s*(?:ORIGIN|DEST(?:INATION)?|EXPORT|IMPORT|POL|POD)\\s+CHARG\\w*\\s*$"],
 ["WAREHOUSE_HANDLING","Warehouse handling","\\bWAREHOUSE\\s+HANDLING\\b"],
 ["HANDLING","Handling","\\bHANDLING\\b|\\bHANDLE\\b|^\\s*H\\s*/\\s*C\\s*(?:FEES?|CHARG\\w*)?\\s*$"],
 ["STORAGE","Storage / warehouse","\\bST(?:OR|RO)AGE\\b|\\bSTORE\\s+RENT\\w*\\b|\\bWAREHOUS\\w*\\b(?!\\s+(?:LIFT\\w*|(?:UN)?LOADING|(?:UN)?STUFFING|LABOU?R|MANPOWER|CRANE|FORKLIFT)\\b)"],
 ["ESCORT","Escort","\\bESCORT\\b|\\bPILOT\\s+(?:CARS?|VEHICLES?)\\b"],
 ["PERMIT","Permit","\\bPERMIT\\b|\\bJPJ\\b|\\bAPAD\\b"],
 ["REDELIVERY","Re-delivery","\\bRE\\s*-?\\s*DELIVER\\w*\\b|\\bSECOND\\s+DELIVERY\\b|\\bFAILED\\s+DELIVERY\\b"],
 ["AIR_FREIGHT","Air freight","\\bAIR\\s*FREIGHT\\b|\\bAIR\\s+CARGO\\b"],
 ["OCEAN_FREIGHT","Ocean / sea freight","\\b(?:OCEAN|SEA|DOMESTIC|COASTAL|BARGE|VESSEL|BASIC|MAIN|MARINE)\\s+FREIGHT\\b|\\bSEAFREIGHT\\b|\\bTRANSPORT\\w*\\s*\\(\\s*SEA\\s*\\)|(?<!ROAD )(?<!LAND )(?<!INLAND )(?<!AIR )\\bFREIGHT\\b(?!\\s+(?:COLLECT|PREPAID|FORWARD|RATE\\s+(?:SURCHARGE|INCREASE|RESTORATION)))|\\bFAK\\b|\\bDIRECT\\s+LOADING(?:\\s+TO\\s+VESSEL)?\\b|\\bSHIPPING\\s+CHARG\\w*\\b|\\bPORT\\s+TO\\s+PORT\\b|\\bDOOR\\s+TO\\s+PORT\\b|\\bLINER\\s+TERMS?\\b|\\bCY\\s*/\\s*CY\\b|^\\s*BARGE(?:\\s+(?:CHARTER|HIRE|CHARG\\w*|FEES?))?\\s*$|\\b(?:BARGE|VESSEL|LANDING\\s+CRAFT|LCT)\\b.*\\b(?:CHARTER|HIRE)\\b|^\\s*BARGE\\s+\\d{2,3}\\s*(?:FT|FEET|\\')\\s*$"],
 ["TRANSPORT","Land transport / haulage","\\bTRANSPORT\\w*\\b|\\bH(?:AU|UA)L(?:AGE|IER|ING)\\b|\\bTRUCK\\w*\\b|\\bLORR(?:Y|IES)\\b|\\bTRAILERS?\\b|\\bLOW(?:ER)?\\s*-?\\s*(?:LOADER|BED(?:D?ER)?|BOY)S?\\b|\\bLO\\s*-\\s*(?:LOADER|BED)\\b|\\bL\\s*/\\s*LOADER\\b|\\bPRIME\\s+MOVER\\b|\\bFLAT\\s*-?\\s*BED\\w*\\b|\\bSELF\\s*-?\\s*LOADERS?\\b|\\bTILT\\s*-?\\s*(?:TRAY|BED)S?\\b|\\bTIPPERS?\\b|\\bHIAB\\s+\\d+\\s*-?\\s*T(?:ON(?:NE)?S?)?\\b|\\b\\d+\\s*-?\\s*T(?:ON(?:NE)?S?)?\\s+HIAB\\b|\\bMULTI\\s*-?\\s*AXLES?\\b|\\b(?:STEP|DROP)\\s*-?\\s*DECKS?\\b|\\b\\d+\\s*-?\\s*T(?:ON(?:NE)?S?)?\\s+VANS?\\b|\\bVANS?\\s+\\d|\\bSIDE\\s*-?\\s*(?:LOADER|LIFTER)\\b|\\bCURTAIN\\s*-?\\s*SIDERS?\\b|\\bLAST\\s+MILE\\b|\\bDELIVER(?:Y|IES|ED)\\b|\\bPICK\\s*-?\\s*UP\\b|\\bCOLLECTION\\b|\\bCARTAGE\\b|\\bDRAYAGE\\b|\\bINLAND\\b|\\bDOUBLE\\s+AXLE\\b|\\bROAD\\s+FREIGHT\\b|\\bINLAND\\s+FREIGHT\\b|\\bLINE\\s*-?\\s*HAUL\\b|\\bLAND\\s+(?:FREIGHT|TRANSPORT)\\b|\\bLAND\\s+TO\\s+LAND\\b|\\bPORT\\s+TO\\s+(?:SITE|DOOR|FACTORY|WAREHOUSE)\\b|\\b(?:FACTORY|SITE|DOOR|WAREHOUSE)\\s+TO\\s+(?:PORT|JETTY|SITE|DOOR|WAREHOUSE)\\b"],
 ["SHUNTING","Shunting / yard transfer","\\bSHUNT\\w*\\b|\\bTRANSFER\\s+TO\\s+(?:THE\\s+)?YARD\\b|\\bYARD\\s+TRANSFER\\b|^\\s*(?:CONTAINER\\s+|YARD\\s+)?SHIFTING\\b"],
 ["COURIER","Courier","\\bCOURIER\\b|\\bDHL\\b|\\bFEDEX\\b|\\bPOSTAGE\\b"],
 ["DISBURSEMENT","Disbursement","\\bDISBURSEMENTS?\\b|\\bADVANCE\\s+PAYMENT\\b"],
 ["CARGO_VALUE","Cargo value (not a fee)","^\\s*CARGO\\s+VALUE\\s*$|\\bVALUE\\s+OF\\s+(?:THE\\s+)?(?:CARGO|GOODS)\\b"],
 ["FOB_PACKAGE","FOB / port package","\\bFOB\\b"],
 ["ALL_IN","All-in / lump sum","\\bALL\\s*-?\\s*IN\\b|\\bLUMP\\s+SUM\\b|\\bPACKAGE\\s+(?:PRICE|RATE)\\b|\\bALL\\s*-?\\s*INCLUSIVE\\b|^\\s*(?:\\d[\\d.]*\\s*)?INCLUSIVE\\s+(?:FEES?|CHARG\\w*|RATES?|PRICES?)\\b|^\\s*PACKAGE\\s*$"],
 ["ADMIN","Administration fee","^\\s*PROCESSING\\s*(?:FEES?|CHARG\\w*)?\\s*$|^\\s*ADMIN\\b\\s*(?:FEES?|CHARG\\w*|COSTS?)?(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))"],
 ["CANCELLATION","Cancellation","\\bCANCEL(?:L?ATIONS?|LED)?\\b|\\bFUTILE\\s+TRIP\\b|\\bDEAD\\s*-?\\s*FREIGHT\\b"],
 ["OTHER","Other / service charges","^(?:OTHER|MISC\\w*\\.?|SUNDRY|SERVICE)\\s+(?:CHARG\\w*|FEES?|COSTS?|ITEMS?)(?=\\s*(?:$|[-:;(@*]|,\\s|/\\s*\\d|\\d|X\\s|PER\\s|SUBJECT\\s|FOR\\s|AT\\s|FROM\\s))|^\\s*(?:OTHERS|MISC\\.?)\\s*$|\\bMISCELLANEOUS\\b|\\bSUNDRIES\\b"]];
// 1D72: names that say none of the fees above, looked at only then (LATE of fee_map.py)
const LATE=[
 ["OVERTIME","Overtime / after hours","\\bOVER\\s*-?\\s*TIME\\b|^\\s*O\\s*/?\\s*T\\s+(?:CHARG\\w*|FEES?)\\s*$|\\bAFTER\\s+(?:OFFICE|WORKING)\\s+HOURS?\\b|\\b(?:SUNDAY|SATURDAY|HOLIDAY|NIGHT|WEEKEND)\\s+(?:SURCHARGES?|CHARG\\w*|FEES?|WORK\\w*|RATES?)\\b"],
 ["MOBILISATION","Mobilisation / demobilisation","\\b(?:DE\\s*-?\\s*)?MOBILI[SZ]ATION\\b|\\bMOB\\b|\\bDE\\s*-?\\s*MOB\\b"],
 ["EMPTY_RETURN","Empty return","\\bEMPTY\\s+(?:CONTAINERS?\\s+)?RETURN\\w*\\b|\\bRETURN\\w*\\s+(?:OF\\s+)?(?:THE\\s+)?EMPTY\\b|\\bEMPTY\\s+(?:RUN|TRIP)\\b"],
 ["BANK_CHARGE","Bank charges","\\bBANK\\s+CHARG\\w*\\b|\\bT\\s*/?\\s*T\\s+(?:CHARG\\w*|FEES?)\\b|\\bTELEGRAPHIC\\s+TRANSFER\\b"],
 ["CONTAINER_DAMAGE","Container damage / repair","\\bCONTAINERS?\\s+(?:DAMAGE\\w*|REPAIR\\w*)\\b|\\b(?:DAMAGED?|REPAIR\\w*)\\s+(?:OF\\s+)?CONTAINERS?\\b"],
 ["CONTAINER_DEPOSIT","Container deposit","\\bCONTAINERS?\\s+DEPOSIT\\b|\\bDEPOSIT\\s+(?:FOR|OF)\\s+CONTAINERS?\\b"],
 ["REEFER","Reefer plug-in / power","\\bPLUG\\w*\\s*-?\\s*IN\\b|\\bREEFER\\b|\\bELECTRICITY\\b|\\bGEN\\s*-?\\s*SET\\b"],
 ["INSPECTION","Inspection","^\\s*(?:CARGO\\s+|CONTAINER\\s+)?INSPECTIONS?\\s*(?:FEES?|CHARG\\w*)?\\s*$"],
 ["RIGGING","Rigging / machinery moving","\\bRIGGING\\b|\\bMACHINERY\\s+MOVING\\b|\\bJACKING\\b"],
 ["LABELLING","Labelling / marking","\\b(?:RE\\s*-?\\s*)?LABELL?ING\\b|\\bMARKING\\b"],
 ["SUPERVISION","Supervision","\\bSUPERVIS\\w*\\b"],
 ["BOND","Customs bond / bank guarantee","\\bCUSTOMS?\\s+BOND\\b|\\bBOND\\s+(?:FEES?|CHARG\\w*)\\b|\\bBANK\\s+GUARANTEE\\b|\\bBG\\s+(?:FEES?|CHARG\\w*)\\b"],
 ["TALLY","Tally","\\bTALLY(?:ING)?\\b"],
 ["EIR","Equipment handover (EIR)","\\bEIR\\b|\\bEQUIPMENT\\s+HAND\\s*-?\\s*OVER\\b|\\bINTERCHANGE\\s+RECEIPT\\b"],
 ["FREE_TIME","Free time extension","\\bFREE\\s+(?:TIME|DAYS?)\\b"],
 ["RETURN_TRIP","Return trip","\\bRETURN\\s+(?:TRIP|LOAD|JOURNEY)\\b|\\bBACK\\s*-?\\s*(?:HAUL|LOAD)\\w*\\b"],
 ["EXTRA_MOVE","Extra movement","\\b(?:EXTRA|ADDITIONAL)\\s+MOVEMENTS?\\b"],
 ["MANIFEST","Manifest","\\bE\\s*-?\\s*MANIFEST\\b"],
 ["NO_SHOW","No show / roll over","\\bNO\\s*-?\\s*SHOW\\b|\\bROLL\\s*-?\\s*OVER\\b|\\bSHUT\\s*-?\\s*OUT\\b"]];
const SECONDARY=new Set(["DG_SURCHARGE", "OOG"]),NOISE=new Set(["ADMIN", "ALL", "AND", "AT", "BY", "CHARGE", "CHARGER", "CHARGERS", "CHARGES", "CHG", "CHGS", "COST", "COSTS", "FEE", "FEES", "FOR", "IN", "INCLUDED", "MYR", "NOT", "OF", "ON", "ONE", "PER", "PROVIDE", "RM", "SERVICE", "SERVICES", "SUPPLY", "SURCHARGE", "SURCHARGES", "THE", "TRIP", "TRIPS", "USD", "WAY", "WITH"]),SUB=new Set(["ADDITIONAL", "AMEND", "AMENDMENT", "APPLICATION", "CANCELLATION", "CARPENTER", "CERTIFICATE", "CERTIFICATES", "CORRECTION", "COURIER", "DEMOBILIZATION", "EMPTY", "ENDORSEMENT", "EXPRESS", "EXTRA", "HOLIDAY", "MOBILISATION", "MOBILIZATION", "NIGHT", "OVERTIME", "PHARMACY", "REISSUE", "RETURN", "ROUND", "SPECIAL", "SUNDAY", "SURVEYOR", "SWITCH", "UNSTUFF", "UNSTUFFING", "URGENT", "WOODEN"]);
const TWICE=new Set('EMERGENCY_SURCHARGE LOW_SULPHUR_FUEL LOW_SULPHUR BAF FAF CAF TAF GRI PEAK_SEASON WAR_RISK IMBALANCE ISPS THC CONTAINER_MAINTENANCE VGM EDI AIR_WAYBILL BILL_OF_LADING DELIVERY_ORDER'.split(' '));   // a short name and the same name in full are said once
const RX=TYPES.map(([k,,p])=>[k,new RegExp(p)]),LATE_RX=LATE.map(([k,,p])=>[k,new RegExp(p)]),LABEL=Object.fromEntries([...LATE,...TYPES].map(([k,l])=>[k,l])),KNOWN=new Set(TYPES.map(t=>t[0])),KEEP_PLACE=new Set(['PACKING','STORAGE','JETTY','CRANE','LIFT_ON_OFF','FORWARDING']);
const SURCHARGE=new Set('OVERWEIGHT OVERLENGTH HAULAGE_RECOVERY COST_RECOVERY AGENCY_RECOVERY EMERGENCY_SURCHARGE LOW_SULPHUR LOW_SULPHUR_FUEL LOW_SULPHUR_ANY BAF FAF CAF TAF GRI PEAK_SEASON WAR_RISK CONGESTION ISPS IMBALANCE CANAL EMISSION REMOTE_AREA FREIGHT_RATE_SURCHARGE RATE_RESTORATION THC_RATE_INCREASE'.split(' '));
const strip=(t,set)=>t.replace(new RegExp('^['+set+']+|['+set+']+$','g'),'');
const ROUTE_END=/\s+(?:-\s*)?(?:\d{1,2}\s*['’′]?\s*(?:GP|HC|HQ|FT|FR|OT|DC)\b|\d{2}\s*['’′](?=\s|$)|\d+\s*(?:T|TON\w*|FT)\b|DATED\b|ON\s+\d|DO\s+\S+|D\/O\b|INV\b|\(|\+|,\s*(?:INCLUDED|INCL)\b|-\s+(?=[^-]*\d{3,})|,?\s*(?:INCL(?:UDED|UDING|USIVE)?|EXCL(?:UDED|UDING|USIVE)?)\.?\b|-\s*(?:OPEN\s*TOP|FLAT\s*RACK|HIGH\s*CUBE|DG\b|REEFER|DRY|GENERAL\s+PURPOSE|STANDARD)\b|-\s*(?:20|40|45)\b).*$/;
const PLACE_TYPES=new Set(['STORAGE','JETTY','LCL_HANDLING','PACKING','WAREHOUSE_HANDLING','AIRPORT','FREE_ZONE']);
const NOT_A_PLACE=/^\s*(?:CARRY|LOAD|UNLOAD|DELIVER|PICK|COLLECT|MOVE|SHIFT|TRANSFER|LIFT|SUPPLY|PROVIDE|BE|THE\s+SITE\s+FOR)\b/;
function place(text){const EDGE=' "\\-·,.:;/';
 let t=strip(String(text||'').replace(/\s+/g,' '),EDGE).replace(/^(?:(?:20|40|45)\s*['’′]?\s*(?:GP|HC|HQ|FT|FR|OT|DC)?\s+)+/,'');
 t=strip((' '+t).replace(ROUTE_END,''),EDGE);t=strip(t.replace(/^(?:POD|POL|PORT\s+OF\s+(?:DISCHARGE|LOADING|DESTINATION|ORIGIN)|DESTINATION|ORIGIN)\s*[,:\-]?\s+/,''),EDGE);
 const w=t.split(' ').filter(Boolean);while(w.length&&(NOISE.has(w[0])||['EX','FROM','-','ONE','WAY'].includes(w[0])))w.shift();
 return w.join(' ')}
/** the words about the fee itself: the route written behind or before them is taken off ("Transport BSB to Example Packing") */
function feePart(text){const two=(fee,a,b)=>[fee,a+' '+b,[a,b]];const s=' '+text+' ';
 let m=/\bFROM\s+(.+?)\s+(?:TO|→|->|=>)\s+(.+)$/.exec(s);if(m)return two(s.slice(0,m.index),place(m[1]),place(m[2]));
 m=/\s(?:→|->|=>)\s/.exec(s);if(m)return two(s.slice(0,m.index).trim().split(/\s/)[0]||'',place(s.slice(0,m.index).trim().split(/\s/).slice(1).join(' ')),place(s.slice(m.index+m[0].length)));
 m=/\sTO\s/.exec(s);if(m&&NOT_A_PLACE.test(s.slice(m.index+m[0].length)))m=null;
 if(m){const left=s.slice(0,m.index),right=s.slice(m.index+m[0].length);let hit=null,own=null;
  for(const [k,rx] of RX)for(const h of left.matchAll(new RegExp(rx.source,'g'))){const e=h.index+h[0].length;if(hit===null||e>hit)hit=e;
   if((!PLACE_TYPES.has(k)||/^\s*(?:CHARGES?|FEES?|HANDLING)\b/.test(left.slice(e)))&&(own===null||e>own))own=e}   // 1D62: the jetty and the warehouse before "to" are where it starts
  hit=own||hit;
  const ex=/\s(?:EX|FROM)\s/.exec(left);if(ex&&RX.some(([,rx])=>rx.test(left.slice(0,ex.index))))return two(left.slice(0,ex.index),place(left.slice(ex.index+ex[0].length)),place(right));   // 1D62: a warehouse after "ex" is where it starts
  if(hit!==null)return two(left.slice(0,hit),place(left.slice(hit).replace(/^\s*\([^)]*\)[\s,:;-]*/,' ')),place(right));
  let tail=null;
  for(const [k,rx] of RX){if(KEEP_PLACE.has(k))continue;for(const h of right.matchAll(new RegExp(rx.source,'g')))if(h.index>0&&/^[\s,.]*(?:(?:CHARGES?|FEES?|SURCHARGES?|COST|RATE)\s*)*$/.test(right.slice(h.index+h[0].length))&&(tail===null||h.index<tail))tail=h.index}
  if(tail!==null&&place(right.slice(0,tail)))return two(right.slice(tail),place(left),place(right.slice(0,tail)));
  return two(left,place(left),place(right))}
 return [text,'',['','']]}
function find(text){const types=[],has=k=>types.includes(k);let taken=text;
 for(const [k,rx] of RX){const m=rx.exec(taken);if(!m)continue;
  if(k==='OCEAN_FREIGHT'&&has('AIR_FREIGHT'))continue;
  if(k==='LOADING_UNLOADING'&&(has('STUFFING')||/\bDIRECT\s+LOADING\b/.test(taken)))continue;
  if(k==='HANDLING'&&['THC','LCL_HANDLING','LOCAL_CONTAINER_HANDLING','DOCUMENTATION','LOCAL_CHARGES','PORT_CHARGES'].some(has))continue;
  if(k==='TRANSPORT'&&['TAF','HAULAGE_RECOVERY','OCEAN_FREIGHT','AIR_FREIGHT'].some(has))continue;
  if(k==='BILL_OF_LADING'&&has('SMK')&&!/BILL\s+OF\s+LADING|B\s*\/\s*L/.test(taken))continue;
  if(k==='CUSTOMS_CLEARANCE'&&has('CUSTOMS_DECLARATION'))continue;
  if(k==='LOW_SULPHUR_ANY'&&(has('LOW_SULPHUR')||has('LOW_SULPHUR_FUEL')))continue;
  if(k==='LOCAL_CHARGES'&&types.length&&!/\bLOCAL\b/.test(m[0])||k==='AIR_WAYBILL'&&has('FAF'))continue;   // 1D48: "Destination Terminal Handling Charges" is the THC
  if(k==='DOCUMENTATION'&&/\bCOURIER\s+(?:OF\s+|FOR\s+)?(?:THE\s+)?(?:\w+\s+)?DOC|\bDOC\w*\s+COURIER\b/.test(taken)||k==='DOCUMENTATION'&&has('BILL_OF_LADING')&&/\b(?:B\s*[/-]?\s*L|BILL\s+OF\s+LADING)\s+DOC/.test(text))continue;
  if((k==='LASHING'||k==='PACKING')&&has('FUMIGATION')&&/\bFUMIGAT\w*\s+(?:(?:OF|FOR)\s+)?(?:THE\s+)?WOOD/.test(text))continue;   // 1D62: the wood is what is fumigated
  types.push(k);taken=TWICE.has(k)?taken.replace(new RegExp(rx.source,'g'),' '):taken.slice(0,m.index)+' '+taken.slice(m.index+m[0].length)}
 const drop=k=>{const i=types.indexOf(k);if(i>=0)types.splice(i,1)};
 if(has('TELEX')&&has('BILL_OF_LADING')&&!/[/+,&]\s*\S|\bAND\b/.test(text.replace(/\bB\s*\/\s*L\b/g,'BL')))drop('BILL_OF_LADING');
 if(has('OOG_INSPECTION')&&has('OOG'))drop('OOG');
 if(types.length>1&&has('HANDLING'))drop('HANDLING');
 if(types.length>1&&has('OTHER'))drop('OTHER');
 if(types.length>1&&has('ADMIN')&&!/\bADMIN/.test(text))drop('ADMIN');   // 1D62: "B/L processing fee" is the B/L fee
 const sec=types.filter(t=>SECONDARY.has(t));
 return [types.length>1&&sec.length&&sec.length<types.length?[...types.filter(t=>!SECONDARY.has(t)),...sec]:types,taken]}
// 1D62: words that go with a kind of fee and make it no other charge ("VGM certificate" is the VGM)
const OWN_WORDS=Object.fromEntries(Object.entries({VGM:'CERTIFICATE CERTIFICATES',ISPM:'CERTIFICATE CERTIFICATES',CERTIFICATE_OF_ORIGIN:'APPLICATION CERTIFICATE CERTIFICATES',
 CERTIFICATE_OF_CONFORMITY:'APPLICATION CERTIFICATE',PERMIT:'APPLICATION',ESCORT:'ADDITIONAL'}).map(([k,v])=>[k,v.split(' ')]));
let CUSTOM=[];const memo=new Map();
/** the names a person mapped in Master List › Fee name mapping: [[name, type]] */
function setNames(pairs){CUSTOM=(pairs||[]).map(([a,k])=>[std(a).trim(),k]).filter(x=>x[0]).sort((a,b)=>b[0].length-a[0].length)
  .map(([a,k])=>[new RegExp('(?<![A-Z0-9])'+a.replace(/[.*+?^${}()|[\]\\/-]/g,'\\$&').replace(/ /g,'\\s+')+'(?![A-Z0-9])'),k]);memo.clear()}
const SIZE_WORDS=/(?<![A-Z0-9.])(?:\d{1,2}\s*X\s*)?(?:20|40|45)\s*(?:['\u2019\u2032`]|FT\b|FEET\b)?\s*-?\s*(?:GP|HC|HQ|DC|DV|FR|OT|RF|STD)?(?:\s*(?:CONTAINERS?|CNTRS?|CTRS?))?(?![A-Z0-9])/g;
const std=t=>root.BMFeeNames?root.BMFeeNames.standard(t):String(t==null?'':t).toUpperCase();
/** {types, side, dg, words}: the kinds of fee a name says, most specific first; [] when it says none */
function classify(name){const key=String(name==null?'':name);let out=memo.get(key);if(out)return out;
 let s=std(key).replace(/[–—]/g,'-').replace(/\bHUALAGE\b/g,'HAULAGE').replace(/\bMAINTANENCE\b/g,'MAINTENANCE').replace(/\bDEPOH\b/g,'DEPOT').replace(/\bCHARGERS?\b/g,'CHARGES')
  .replace(/\bPKLG\b|\bPKL\b|\bP\.?\s*KLANG\b/g,'PORT KLANG').replace(/\bW\s*\/\s*H\b/g,'WAREHOUSE').replace(/\bINS\b(?=.*\b(?:OOG|OUT\s+OF\s+GAUGE)\b)/g,'INSPECTION')
  .replace(/(?:\/\s*)?\b(?:PER|EACH|\/)\s*(?:B\s*\/\s*L|BL)\b(?!\s*(?:FEES?|CHARGES?)\b)/g,' ').replace(/\bDO\s*(?=[+&/]|\s+(?:FEES?|CHARGES?)\b)/g,'D/O ');
 const work=/\bTO\s+(?:LOAD|UNLOAD|LIFT|CARRY|HOIST|HANDLE)\b[^+;,]*/.exec(s);if(work&&find(s.slice(0,work.index))[0].length)s=s.slice(0,work.index)+' '+s.slice(work.index+work[0].length);   // 1D62: what the crane is for is no other fee
 const [fee,places,ends]=feePart(s);let side='';
 for(const [n,rx] of [['ORIGIN',/\bORIGIN\b|\bEXPORT\b|\bPOL\b|\bLOADING\s+PORT\b/],['DESTINATION',/\bDEST(?:INATION)?\b|\bIMPORT\b|\bPOD\b|\bDISCHARGE\s+PORT\b/]])if(rx.test(fee))side=side?'BOTH':n;
 const part=fee.replace(/\bTRANSPORT\w*\s*\(\s*SEA\s*\)/g,' SEA FREIGHT ').replace(/\(\s*(LSS|LSF)\s*\)/g,' $1 ').replace(/\([^)]*\)/g,' ').replace(/\bAT\s+(?!RM\b|\d)[A-Z'’ .]+?(?=$|[-+,/;:]|\s+(?:AND|WITH)\s|\s+\d)/g,' ');
 const head=part.split(/\bFOR\b/)[0];let [types,taken]=find(find(head)[0].length?head:part);
 // 1D62: "Ocean freight incl. local charges at POL": the freight first, then what is in it
 const inside=/\bINCL(?:UD(?:ED|ING|ES)|USIVE)?\b\.?\s+(?:OF\s+|FROM\s+)?/.exec(part);if(inside&&!/\b(?:NOT|EXCL\w*)\s+INCL/.test(part)&&find(part.slice(0,inside.index))[0].length){[types,taken]=find(part.slice(0,inside.index));types=[...types];
  for(const k of find(part.slice(inside.index+inside[0].length))[0])if(!types.includes(k)&&k!=='HANDLING'&&k!=='OTHER')types.push(k)}
 if(!types.length&&part!==s){const gone=new Set(places.match(/[A-Z]+/g)||[]);[types,taken]=find((s.match(/[A-Z0-9/'’()]+/g)||[]).filter(w=>!gone.has(w)).join(' '))}
 if(!types.length){const bare=part.replace(SIZE_WORDS,' ').trim();if(bare&&bare!==part.trim())[types,taken]=find(bare)}   // 1D72: "PCS 20'", "EIC 40HC"
 if(!types.length){if(/\bPORT\s+TO\s+PORT\b|\bDOOR\s+TO\s+PORT\b|\bLINER\s+TERMS?\b|\bCY\s*\/\s*CY\b/.test(s))types=['OCEAN_FREIGHT'];
  else if(/\bLAND\s+TO\s+LAND\b|\bPORT\s+TO\s+(?:SITE|DOOR|FACTORY|WAREHOUSE)\b|\b(?:FACTORY|SITE|DOOR|WAREHOUSE)\s+TO\s+(?:PORT|JETTY|SITE|DOOR|WAREHOUSE)\b|\bPICK\s*-?\s*UP\b|\bDROP\s*-?\s*OFF\b|\bLOW\s*LO[WA]DER\b|^\s*(?:20|40|45)\s*(?:FT|GP|HC|HQ)\b.*\bTO\b/.test(s))types=['TRANSPORT']}
 if(!types.length){for(const [k,rx] of LATE_RX){const m=rx.exec(s);if(m){types=[k];taken=s.slice(0,m.index)+' '+s.slice(m.index+m[0].length);break}}}
 types=[...types];const more=(t,no=[])=>{for(const k of find(t)[0])if(!types.includes(k)&&!no.includes(k))types.push(k)};
 if(types.length)for(const m of s.replace(/\([^)]*\)/g,' ').matchAll(/\+\s*([^+]+)/g))more(m[1].replace(/\bAT\s+[A-Z'’ .]+$/,' '));
 if(types.length&&/^\s*LUMP\s+SUM\b/.test(s)&&s.includes(','))more(s.replace(/\([^)]*\)/g,' '),['HANDLING','OTHER','OOG','JETTY','STORAGE']);   // 1D62: a price for a list of works
 if(types.length&&!/\b(?:NOT|EXCL\w*)\s+INCL/.test(s))for(const m of s.matchAll(/\bINCL(?:UDED|UDING|USIVE)?\.?\s+(?:OF\s+)?([A-Z/&, ]{2,40}?)(?=\s+-|\s+\d|$|\s*[(,;])/g))more(m[1],['HANDLING','OTHER']);
 const own=CUSTOM.filter(([rx])=>rx.test(s)).map(x=>x[1]);if(own.length)types=[...new Set([...own,...types])];
 if(types[0]==='IMPORT_DUTY')side='';   // a duty is always the import's
 out={types,side,ends,dg:/\bDG\b|\bDANGEROUS\b|\bIMO\b|\bIMDG\b|\bHAZ(?:MAT|ARDOUS)\b/.test(s)||types[0]==='DG_SUBMISSION',words:(taken.match(/[A-Z]{3,}/g)||[]).filter(w=>!NOISE.has(w)&&!(OWN_WORDS[types[0]]||[]).includes(w))};
 if(memo.size>6000)memo.clear();memo.set(key,out);return out}
/** 'same' one fee · 'related' a part, a bundle or an extra of it · '' two different fees · null: one name says no kind of fee */
function sameFee(a,b){let A=classify(a).types,B=classify(b).types;const fa=classify(a),fb=classify(b);if(!A.length||!B.length||KNOWN.has(A[0])!==KNOWN.has(B[0]))return null;
 const low=['LOW_SULPHUR_ANY','LOW_SULPHUR','LOW_SULPHUR_FUEL'];
 if(A.length===1&&B.length===1&&low.includes(A[0])&&low.includes(B[0])&&(A[0]===low[0]||B[0]===low[0]))A=B=[low[1]];
 if(A.length===1&&B.length===1&&A[0]!==B[0]&&A[0].startsWith('CUSTOMS_')&&B[0].startsWith('CUSTOMS_')&&!/EXAM/.test(A[0]+B[0])&&!(fa.side&&fb.side&&fa.side!==fb.side))return 'related';   // "K2 declaration" · "Customs clearance"
 if(!A.some(k=>B.includes(k)))return '';
 // the two ends of one work are two charges: stuffing and unstuffing, loading and unloading, lift on and lift off
 const pa=std(a),pb=std(b);for(const [x,y] of [[/\bUNSTUFF|\bDEVANN/,/(?<!UN)STUFF|(?<!DE)VANNING|\bLOADING\s+INTO\b/],[/\bUN-?\s?LOADING\b|\bOFF\s*-?\s*LOAD/,/(?<!UN|UN-|OFF|OFF-|OFF )\bLOADING\b(?!\s+(?:PORT|POINT))/],[/\bLIFT\s*-?\s*OFF\b/,/\bLIFT\s*-?\s*ON\b/],[/\bSUEZ\b/,/\bPANAMA\b/],[/\bDE\s*-?\s*MOB/,/(?<!DE|DE-|DE )\bMOB/]])
  if(x.test(pa)!==x.test(pb)&&y.test(pa)!==y.test(pb)&&x.test(pa)!==y.test(pa))return '';
 if(fa.side&&fb.side&&fa.side!=='BOTH'&&fb.side!=='BOTH'&&fa.side!==fb.side)return '';
 if(fa.dg!==fb.dg&&(A[0]!=='TRANSPORT'||[...A,...B].includes('DG_SURCHARGE')))return 'related';
 const sub=x=>x.words.filter(w=>SUB.has(w)).sort().join();
 if(sub(fa)!==sub(fb))return 'extra';
 if(A[0]!==B[0]&&SURCHARGE.has(A[0])!==SURCHARGE.has(B[0]))return 'extra';   // "Haulage fuel surcharge" beside the haulage
 return A.length===B.length&&A.every(k=>B.includes(k))?'same':'related'}
/* 1D46 · the fees of several suppliers side by side: which line of one is which line of another. One family was too wide ("Telex release" stood in the row of the
   B/L fee, "EBS" in the row of BAF), and one unit too narrow (THC per set beside THC per container made two rows of one fee). */
const plain=t=>std(t).replace(/[^A-Z0-9]+/g,' ').trim(),bag=t=>new Set(plain(t).split(' ').filter(w=>w.length>1&&!/^\d/.test(w)&&!NOISE.has(w)));
function alike(a,b){const A=bag(a),B=bag(b);if(!A.size||!B.size)return 0;let n=0;for(const w of A)if(B.has(w))n++;return n/(A.size+B.size-n)}
const boxOf=t=>[...plain(t).matchAll(/(?:^|\s)(20|40|45)\s?(GP|HC|HQ|DC|DV|FT|FR|OT|RF)?(?=\s|$)(?!\s?(?:T|TON|TONS|KG|CBM)\b)/g)].map(m=>[m[1],{HQ:'HC',DC:'GP',DV:'GP',FT:''}[m[2]]??(m[2]||'')]);
// 40HC is a 40ft container; a lorry asks the same for a 40GP and a 40HC
const oneBox=(a,b,haul)=>!a.length||!b.length||a.some(x=>b.some(y=>x[0]===y[0]&&(haul||!x[1]||!y[1]||x[1]===y[1]))),LOOSE=/^(?:CBM|M3|W\/M|RT|KG|KGS|TON|TONS|MT)$/,BOX=/^(?:CONT|CNTR|CONTAINER|CTR|BOX)$/,oneUnit=(a,b)=>!(LOOSE.test(a)&&BOX.test(b)||BOX.test(a)&&LOOSE.test(b));
/* 1D52: "3 tonner", "20ft 40T": a lorry by its size and nothing else */
const BARE=/^(?:\d\s*x\s*)?\d{1,3}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tonners?|ft|feet|foot|footers?|['\u2019\u2032])(?:\s*[,\/(]?\s*\d{1,3}(?:\.\d)?\s*-?\s*(?:t|tons?|tonnes?|tonners?|ft|feet|foot|footers?)\)?)?(?:\s+(?:lorr(?:y|ies)|trucks?|trailers?))?$/i;
// "3 tonner to port", "20T 40ft to site": no word for the transport, only the lorry and where it goes
const justSize=t=>{const s=String(t||'').trim(),Q=root.BMQuoteCalc;return BARE.test(s)||!!(Q&&Q.lorryOf)&&!classify(s).types.length&&!!Q.lorryOf(s)},isRide=t=>justSize(t)||/^(?:TRANSPORT|CRANE,TRANSPORT|TRANSPORT,CRANE)$/.test(classify(t).types.join());
/** 0: not one fee; from 45: may stand in one row; 70 and more: one fee */
// 1D62: "Transport Rawang to a jetty here" and "Delivery from the port there to the site" are two hauls: both name both ends, and no end is the same
const VAGUE=/^(?:(?:THE|YOUR|OUR|A|AN)\s+)?(?:SHIPPER|CONSIGNEE|CUSTOMER|SUPPLIER|VENDOR|FACTORY|WAREHOUSE|SITE|JOB|PORT|YARD|DOOR|PREMISES|JETTY|DEPOT|CFS)\b(?:['\u2019]?S)?(?:\s+(?:PREMISES|WAREHOUSE|SITE|FACTORY|YARD|DOOR|PLACE|ONLY))*$/;
function otherHaul(a,b){const Q=root.BMQuoteCalc,x=classify(a).ends,y=classify(b).ends;if(!Q||!Q.sameEnd||![x[1],y[1]].every(e=>e&&!VAGUE.test(e))||Q.sameEnd(x[1],y[1],null,null,'',''))return false;
 const f=[x[0],y[0]].filter(e=>e&&!VAGUE.test(e));return f.length===2?!Q.sameEnd(f[0],f[1],null,null,'',''):f.length===1&&!!(x[0]&&y[0])&&!Q.sameEnd(f[0],'BOILERMECH SUBANG',null,null,'','')}   // "shipper's premises" is our end
// a normal lorry is never the low loader, the lorry with a crane or the side loader of another supplier
const plainTruck=t=>/\bNORMAL\s+(?:LORR(?:Y|IES)|TRUCKS?)\b/.test(std(t)),special=t=>{const Q=root.BMQuoteCalc;return !!(Q&&Q.hardOf&&Q.hardOf(t))};
function rank(a,b){if(plain(a)&&plain(a)===plain(b))return 100;if(classify(a).types[0]==='TRANSPORT'&&classify(b).types[0]==='TRANSPORT'&&(plainTruck(a)&&special(b)||plainTruck(b)&&special(a)||otherHaul(a,b)))return 0;const x=boxOf(a),y=boxOf(b),r=sameFee(a,b),s=alike(a,b)*9,haul=classify(a).types[0]==='TRANSPORT';if(!oneBox(x,y,haul)||/\bLCL\b/.test(plain(a))&&y.length||/\bLCL\b/.test(plain(b))&&x.length)return 0;
 const QC=root.BMQuoteCalc,only=justSize,ride=isRide,bare=only(a)||only(b),words=t=>only(t)&&!/lorr|truck|trailer/i.test(t)?t+' lorry':t;
 const L=QC&&QC.sameLorry&&(haul||bare)&&(!bare||ride(a)&&ride(b))?QC.sameLorry(words(a),words(b)):null;if(L===false)return 0;if(L&&QC.lorryOf(words(a))!==QC.lorryOf(words(b))&&(bare||r==='same'||r==='related'))return 82+s/9;if(L&&(bare||r==='same'||r==='related')){const Q=root.BMQuoteCalc,x1=Q.isBed&&Q.isBed({type:a}),y1=Q.isBed&&Q.isBed({type:b});return (x1!=null&&y1!=null&&x1!==y1?86:90)+s/9}
 if(r===null)return !classify(a).types.length&&!classify(b).types.length&&alike(a,b)>=.6?70:0;if(!r||r==='extra')return 0;const A=classify(a),B=classify(b);
 if((A.side==='DESTINATION')!==(B.side==='DESTINATION')&&!/^(CUSTOMS_|PERMIT|IMPORT_)/.test(A.types[0]))return 30+s/9;
 // 1D62: with an LSS and an LSF beside it, "Low sulphur surcharge" is the LSS
 if(r==='same'&&[A.types[0],B.types[0]].includes('LOW_SULPHUR_ANY')&&[A.types[0],B.types[0]].includes('LOW_SULPHUR_FUEL'))return 71;
 if(r==='same')return (A.side===B.side?80:72)+s;return A.types[0]===B.types[0]?50+s:0}
/** 1D52: "20ft 40T", "20ft" and "40T" of three suppliers are one lorry, by what the row says together */
const oneRide=(names,b,alike)=>{const Q=root.BMQuoteCalc;if(!Q||!Q.oneLorry||!names.every(isRide)||!isRide(b))return false;if(alike)return true;if(names.length<2)return false;
 const F=names.map(Q.factsOf),one=k=>{const S=[...new Set(F.map(x=>x[k]).filter(Boolean))];return S.length===1?S[0]:0},x={...F[0],f:one('f'),t:one('t')};return !!(x.f&&x.t)&&F.every(y=>Q.oneLorry(x,y))&&Q.oneLorry(x,Q.factsOf(b))};
/** two names for what is often one work: true when a job can hold them in one row (a person looks at it) */
const SOFT=[['CUSTOMS_CLEARANCE','CUSTOMS_DECLARATION','FORWARDING'],['HANDLING','AGENCY','ADMIN'],['DOCUMENTATION','BILL_OF_LADING'],['EDI','MANIFEST'],['FUMIGATION','ISPM'],['DEPOT_GATE','GATE_PASS'],['INSPECTION','SURVEY'],['INSPECTION','CUSTOMS_EXAMINATION'],['RIGGING','LOADING_UNLOADING']],PLAIN_SUB=new Set(['APPLICATION','CERTIFICATE','CERTIFICATES','SPECIAL']);
function soft(a,b){const A=classify(a),B=classify(b);if(!A.types.length||!B.types.length||A.dg!==B.dg||A.side&&B.side&&A.side!=='BOTH'&&B.side!=='BOTH'&&A.side!==B.side)return false;const r=sameFee(a,b);if((r==='same'||r==='related')&&rank(a,b)>=45)return true;
 const sa=A.words.filter(w=>SUB.has(w)),sb=B.words.filter(w=>SUB.has(w));if([...sa.filter(w=>!sb.includes(w)),...sb.filter(w=>!sa.includes(w))].some(w=>!PLAIN_SUB.has(w)))return false;
 const g=t=>SOFT.findIndex(G=>G.includes(t)),x=A.types.map(g);return r==='extra'&&A.types.join()===B.types.join()||x[0]>=0&&x.every(v=>v===x[0])&&B.types.every(t=>g(t)===x[0])}
/** lists: for each supplier its lines [{name, unit, size}] → {of: for each supplier the row of each line, rows: [{names, units}]}; a supplier has one line in a row */
function align(lists){const low=lists.some(L=>L.some(l=>classify(l.name).types[0]==='LOW_SULPHUR')),rows=[],of=[],F=root.BMQuoteCalc&&root.BMQuoteCalc.factsOf,full=L=>F?L.filter(l=>{const x=F(l.name);return x.f&&x.t}).length:0;
 // 1D52: first the supplier who writes its lorries in full ("20ft 40T"): the short names of the others find their row
 lists.map((L,i)=>[full(L),i]).sort((a,b)=>b[0]-a[0]||a[1]-b[1]).forEach(([,li])=>{const L=lists[li];of[li]=(()=>{const at=new Array(L.length).fill(-1),P=[],n0=rows.length;
  L.forEach((l,i)=>{for(let g=0;g<n0;g++){const G=rows[g];if((G.size||'')!==(l.size||'')||G.units.some(u=>!oneUnit(u,l.unit||'')))continue;let r=G.names.map(n=>rank(n,l.name));if(low&&r.includes(71))continue;if(r.some(v=>!v)){if(!oneRide(G.names,l.name,!!G.size&&G.size===l.size))continue;r=r.map(v=>v||82)}const v=Math.max(...r);if(v>=45)P.push([v+(G.units.includes(l.unit||'')?5:0),g,i])}});
  const took=new Set();for(const [,g,i] of P.sort((a,b)=>b[0]-a[0]||a[1]-b[1]||a[2]-b[2])){if(at[i]>=0||took.has(g))continue;at[i]=g;took.add(g)}
  L.forEach((l,i)=>{if(at[i]<0){at[i]=rows.length;rows.push({names:[l.name],units:[l.unit||''],size:l.size||''})}else{rows[at[i]].names.push(l.name);rows[at[i]].units.push(l.unit||'')}});return at})()});
 /* 1D52 (asked): what is left over. One supplier writes "Forwarding fee" and another "Customs clearance", "Documentation" and "B/L fee", "Permit" and "Permit application": one row, unless
    a supplier here charges both */
 const has=rows.map((_,g)=>new Set(of.flatMap((at,s)=>at.includes(g)?[s]:[]))),apart=(a,b)=>![...has[a]].some(s=>has[b].has(s)),fits=(a,b)=>a!==b&&(rows[a].size||'')===(rows[b].size||'')&&has[a].size&&has[b].size&&rows[a].units.every(u=>rows[b].units.every(v=>oneUnit(u,v)))&&rows[a].names.every(n=>rows[b].names.every(m=>soft(n,m)));
 for(let a=0;a<rows.length;a++)for(;;){const near=rows.map((_,b)=>b).filter(b=>fits(a,b)),b=near[0];if(!near.length||!near.every(c=>apart(a,c)&&near.every(d=>d===c||fits(c,d)&&apart(c,d))&&rows.every((_,d)=>d===a||d===c||near.includes(d)||!fits(c,d))))break;
  const [x,y]=a<b?[a,b]:[b,a];rows[x].names.push(...rows[y].names);rows[x].units.push(...rows[y].units);for(const at of of)at.forEach((g,i)=>{if(g===y)at[i]=x});for(const s of has[y])has[x].add(s);has[y].clear();if(a!==x)break}
 const keep=rows.map((_,g)=>g).filter(g=>has[g].size),to=new Map(keep.map((g,i)=>[g,i]));return {of:of.map(at=>at.map(g=>to.get(g))),rows:keep.map(g=>rows[g])}}
/** the clearest of the names the suppliers wrote: whole words before short forms and misspellings, then the one nearest to what the fee is */
function clearest(names){const u=[...new Set(names.map(n=>String(n||'').trim()).filter(Boolean))];if(u.length<2)return u[0]||'';const kindOf=n=>LABEL[classify(n).types[0]]||'',lead=(SOFT.find(G=>u.every(n=>G.includes(classify(n).types[0])))||[]).find(k=>u.some(n=>classify(n).types[0]===k)),first=(TYPES.find(t=>t[0]===lead)||[])[1]||TYPES.map(t=>t[1]).find(k=>u.some(n=>kindOf(n)===k))||'';   // 1D52: the same one in whatever order the suppliers stand
 const score=n=>(std(n)===n.toUpperCase().replace(/[ \t]{2,}/g,' ')?10:0)+alike(n,first)*5;return u.map((n,i)=>[score(n),i,n]).sort((a,b)=>b[0]-a[0]||a[1]-b[1])[0][2]}
root.BMFeeTypes={TYPES,LATE,soft,classify,sameFee,setNames,rank,align,clearest,label:n=>classify(n).types.map(k=>(LABEL[k]||k)).join(' + ')};
if(typeof module!=='undefined'&&module.exports)module.exports=root.BMFeeTypes;
})(typeof window!=='undefined'?window:globalThis);
