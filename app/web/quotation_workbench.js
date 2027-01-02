/* V59 · Quotation records are separate from ACTUAL fee data. Full CRUD via PostgreSQL API. */
(()=>{'use strict';
if(window.parent!==window)document.body.classList.add('embedded');
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const uuid=()=>typeof crypto!=='undefined'&&crypto.randomUUID?crypto.randomUUID():'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g,c=>(Math.random()*16|0).toString(16));
const MAX_SUPPLIERS=6;
const CATS=['Land to Land (Port Klang)','Factory to Port / Jetty','Port to Port / Ocean Freight','Destination Port / Import','Port to Site / Delivery','Forwarding / Customs','Documentation / B/L / EDI','THC / Terminal / Handling','Crane / Heavy Lift','Storage / Demurrage','Fumigation / Insurance','Other charges'];
const SUGGEST={"Land to Land (Port Klang)":["Transportation charges","Trucking / Haulage","Transport from warehouse to jetty","Land transport to site","Factory to warehouse transport","Low loader transport","Flatbed trailer transport","Prime mover","Side loader","Multi-drop delivery","Fuel surcharge","Diesel adjustment surcharge","Toll charges","Driver allowance","Waiting time","Overtime / night delivery","Additional trip","Escort / pilot vehicle","Road permit","Cargo securing / lashing","Truck loading","Truck unloading","Forklift service","Lorry crane","Mobilisation / demobilisation","Empty container repositioning","Return trip charges","Outstation allowance"],"Factory to Port / Jetty":["Factory loading","Factory unloading","Cargo collection","Transportation to Port Klang","Inland haulage to port","Port haulage","Container stuffing","Container unstuffing","Container sealing","Container inspection","VGM weighing","Lorry crane","Forklift handling","Low loader / oversized cargo","Heavy lift mobilisation","Lashing and securing","Packing / crating","Palletisation","Export handling","Port gate pass","Port entry permit","Storage before vessel","Waiting / standby charges","Empty container collection","Empty container return","Special equipment handling","Factory site escort"],"Port to Port / Ocean Freight":["Ocean Freight","Ocean Freight 20GP","Ocean Freight 20DG","Ocean Freight 40HC","Ocean Freight 40FR","FCL freight","LCL freight per CBM","Barge freight","Breakbulk freight","Project cargo freight","Heavy lift sea freight","Feeder service","Transshipment charge","BAF / Marine fuel surcharge","CAF / Currency adjustment","Peak season surcharge","Port congestion surcharge","Low sulphur fuel surcharge","Emergency bunker surcharge","Freight rate restoration","War risk surcharge","Security surcharge","Out of gauge surcharge","Overweight surcharge","Reefer surcharge","Container repositioning","Shipping line amendment"],"Destination Port / Import":["Destination THC","Import local handling","Destination port charges","Wharfage","Delivery Order (D/O)","Import customs clearance","Port release","Terminal handling","Lift-on / lift-off","Container discharge","Import documentation","Customs examination","Import permit","Container cleaning","Empty container return","Container detention","Demurrage","Port storage","Port security / gate pass","Port handling for OOG","Port survey / tally","Reefer plug-in","Import EDI charges","Quarantine inspection"],"Port to Site / Delivery":["Destination trucking","Final delivery","Port to site haulage","Land to land transportation","Low loader final delivery","Lorry crane at site","Forklift at site","Site unloading","Site lifting / cranage","Crane mobilisation","Route survey","Escort vehicle","Police permit / road permit","Heavy / oversized delivery","Multi-location delivery","Driver standby / waiting","Night delivery","Offloading crew","Return empty container","Transport fuel surcharge","Toll / bridge fees","Site access pass","Temporary storage at site","Cargo positioning"],"Forwarding / Customs":["Forwarding Fee","Customs clearance","Export declaration K2","Import declaration K1","Transit declaration","Customs examination","Customs inspection attendance","Customs documentation","Permit application","Import permit","Export permit","Agency fee","Forwarder handling","Customs duty","Sales tax / SST","Tariff classification","HS Code advisory","Bonded movement","Transshipment clearance","Port release coordination","DO collection","Government inspection","Quarantine / phytosanitary","SIRIM / regulatory permit","Customs amendment","Customs runner charges","Special licence application"],"Documentation / B/L / EDI":["B/L Fee","Original Bill of Lading","Sea Waybill","Telex Release","Surrender B/L","Switch B/L","B/L amendment","EDI Fee","SMK / Document","VGM Fee","Certificate of Origin","Packing list preparation","Commercial invoice documentation","Shipping instructions","Draft B/L processing","Manifest filing","Documentation handling","Courier fee","DO documentation","Export declaration document","Import declaration document","Cargo certificate","Dangerous goods declaration","Certificate endorsement","Freight invoice processing"],"THC / Terminal / Handling":["THC","Origin THC","Destination THC","Terminal handling charges","Port local charges","Wharfage","Jetty charges","LCL handling charges","Container lift-on / lift-off","Quay handling","Container gate handling","Stevedoring","Vessel loading","Vessel discharge","Terminal storage","Port service charge","Stuffing at terminal","Unstuffing at terminal","Breakbulk handling","Dangerous cargo handling","Out of gauge handling","Heavy lift terminal handling","Forklift at terminal","Terminal weighbridge","Port handling labour"],"Crane / Heavy Lift":["Cranage","Crane rental","Crane mobilisation","Crane demobilisation","Heavy lift surcharge","Forklift","Rigging & lifting","Lifting gear rental","Spreader beam rental","Mobile crane operator","Rigger / signalman","Standby hours","Overtime lifting","Heavy equipment positioning","Special lifting plan","Site lifting permit","Transportation of crane","Crane mat / ground protection","Tandem lift charges","Forklift operator"],"Storage / Demurrage":["Storage","Warehouse storage","Open yard storage","Temporary storage","Free time extension","Demurrage","Detention","Combined demurrage / detention","Port storage","Warehouse handling","Container storage","Late collection penalty","Storage extension","Reefer storage","Cargo handling in storage","Bonded warehouse charges","Warehouse receiving","Warehouse release","Inventory handling","Pallet storage"],"Fumigation / Insurance":["Fumigation","Fumigation certificate","Heat treatment","Pest control","Marine cargo insurance","Insurance","Additional coverage premium","Cargo survey","Survey fee","Pre-shipment inspection","Damage survey","Loading survey","Packing inspection","Cargo tally","Third party inspection","Inspection certificate","COA / analysis certificate","Certification fee","Treatment handling"],"Other charges":["Administration Fee","Service Tax / SST","Bank charges","Currency conversion charge","Urgent handling surcharge","Weekend surcharge","Public holiday surcharge","Additional manpower","Miscellaneous handling","Permit fee","Government fee","Communication / documentation","Site attendance","Waiting time","Packing materials","Cargo insurance","Miscellaneous transport","Other Fee"]};
// Source-grounded fee suggestions extracted from MP0815, PB0942, PB0931 and PB0932; no quoted prices are copied.
const SOURCE_FEE_SUGGESTIONS={"Land to Land (Port Klang)":["Transport","Transport Double Axle"],"Port to Port / Ocean Freight":["Ocean Freight 20'GPDG","Ocean Freight 20'GP","Ocean Freight 40'HC","Ocean Freight 40'HCDG","LSF 20'GPDG","LSF 20'GP","LSF 40'HC","Rate Restoration Surcharge","EBS/ BRS 20'GP","EBS/ BRS 40'HC","THC 20'GPDG","THC 20'GP","THC 40'HC","THC 40'HCDG","Seal Surcharge","Bill of Lading/SMK/Telex","Depot Gate Chargers","Forwarding Chargers 20'GPDG","Forwarding Chargers 20'GP","Forwarding Chargers 40'HC","EDI","Documentation Fee","Examination","VGM","Container Haulage to Port Klang 20'GPDG","Container Haulage to Port Klang 20'GP","Container Haulage to Port Klang 40'HC","Supply labour and stuffing 20'GPDG","Supply labour and stuffing 40'HC","DG surveyor Fee","Lembaga Pelabuhan Klang/ DG Submission","DG Surcharge Fee","Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS","Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS - DG CLASS","Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS - High Cube","Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS - Open Top","Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS 45ft CTNR","Ocean Freight From Pklg to POD, ABIDJAN INCLUDED EBS - Flat Rack","EMERGENCY FUEL SURCHARGES / EBS CHARGES","CSF/ISPS/TC surcharges","Serenity Fee","INS Charges for OOG","Door to Port on Liner Term; with cargoes volume minimum 1417m3 per shipment. EX PKL TO BELAWAN PORT","FOB CHARGES - Include custom Jetty charges at Port Klang Jetty. - Include stevedore & loading charges for cargoes at Port Klang Jetty. ** Above quoted subject to 6% SST LUMP SUM INC AGENCY FEE, CRANAGE, CUSTOM JETTY CHARGES, DUNNAGE CHARGES, FOB CHARGES, LASHING CHARGES, TUG ASSIST","TRANSPORTATION CHARGES - KLANG VALLEY/SRITAMA JETTY Include trailer & Low Loader to pick up from Boilermech, Subang to Sritama Jetty. - Exclude loading and unloading at both ends. - Combine Min 5800 M3 per shipment.","2.2 Import custom clearance at Pulau Pisau Port (Optiona) RP40juta / per B/L","Customs Jetty Charges","Diesel Fuel Surcharge (Jetty Handling)","TRANSPORTATION CHARGES - KLANG VALLEY/ TO PRIVATE JETTY Include trailer & Low Loader to pick up from Boilermech, Subang to Sritama Jetty. - Exclude loading and unloading at both ends. - Combine Min 5800 M3 per shipment.","Port Charges","TRANSPORT charges"],"Port to Site / Delivery":["Custom clearance chargers","EDI+D/O","SMK/ Document Handling/ Pharmacy Endorsement","THC 20'GPDG","THC 20'GP","THC 40'HC","Crane hire chargers","Forwarding chargers 20'GPDG","Forwarding chargers 20'GP","Forwarding chargers 40'HC","Port chargers 20'GPDG","Port chargers/ Handling 20'GP","Port chargers 40'HC","Port chargers 40'HCDG","Local chargers/ shipping agent chargers","Sabah surcharge","Channel maintenance chargers 20'GPDG","Channel maintenance chargers 20'GP","Channel maintenance chargers 40'HC","Container cleaning + ARC+ depot survey 20'G","Container cleaning + ARC+ depot survey 40'H","LCHC - All Sabah Port","Hualage chargers from port to agent's warehouse 20'GPDG","Hualage chargers from port to agent's warehouse 20'GP","Hualage chargers from port to agent's warehouse 40'HC","Supply forklift rigger for unstuffing at agent warehouse - 20'GPDG","Supply forklift rigger for unstuffing at agent warehouse - 20'GP","Supply forklift rigger for unstuffing at agent warehouse - 40'HC","Delivery to site + Supply lorry crane for unloading","Unloading at site","Hualage chargers from port to agent's warehouse 20'GPDG + Unloading at site","Hualage chargers from port to agent's warehouse 20'GP + Unloading at site","Hualage chargers from port to agent's warehouse 40'HC + Unloading at site"],"Fumigation / Insurance":["Insurance","Fumigation"],"Documentation / B/L / EDI":["Bill of Lading/SMK","Container Seal","TELEX RELEASE","THC 20ft","THC 40ft","THC 20FT DG","THC 40FT FR","OOG Surcharges","ARC CHARGES","Forwarding Fees","EDI/Document","Customs Examination Fee","Depoh Gate Charges + Solar Weight Bridge + VGM","DG Cargo Inspection","DG Submission / LPK Approval","For Draw Back Container that need examine, SSR and Carpenter fee","1.1Inclusive of Forwarding fee, Custom Documentation fee, Custom Examination, Internal Haulage, Jetty dues and Transportation ex BM Subang (FOT) to Port Klang Private Jetty & B/L Fee and Ocean Freight Charges ex Port Klang to Belawan Port via Barge (Full Charter basis / Liner out). Min inducement 1417m3 Subject to vessel owner final acceptance.","BL FEE","1.1Inclusive of Forwarding fee, Custom Documentation fee, Custom Examination, Internal Haulage, Jetty dues and Transportation ex BM Subang (FOT) to Port Klang Jetty for loading + B/L Fee. Ocean Freight Charges + EBS ex Port Klang to Tawau Jetty via Barge (part Charter basis / Liner out). + heavy lift surcharge at both port. Max cargo 15ton each min inducement 1046m3","SMK + Document","EDI FEE","SMK Fee + Documentation Fee","DO + EDI Fee"],"Factory to Port / Jetty":["CONTAINER HAULAGE FOR OOG FR/OT ONE WAY PKL","CONTAINER HAULAGE TO REFRACON, Subang","CONTAINER HAULAGE TO PKL","STUFFING CHARGES","Supply of man powers and lashing, chocking equipment for lashing.","SPECIAL HANDLING FEE FOR 45 HC / 40FT FR","Fumigation Wooden Choking for securing and tier block","Extra lashing point for Heavy lift cargo and OOG","LIMPSUM TRANSPORTATION, LOWLOADER TO PORT (DIRECT LOADING) STUFFING, LASHING SURVEYOR REPORT CHARGES, DUTY DRAWBACK FOR 40FT FR OOG","TRANSPORT CHARGE FROM BM TO PKL","1 TON TRUCK","5 TON TRUCK","10 TON TRUCK","20 TON TRUCK 40FT TRAILER","40’ Lowbed (max load 18mt L12m xW2.5m xH3m)","40’ Lowbed (max load 18mt L9m x W3.5m x H3m)","40FT 'DOUBLE AXLE LOW LOADER","FLATBED LOADER","OOG INSPECTION / SURVEYOR CERTIFICATE","SUPPLY 2 x 20 TON CRANE AND RIGGER TO LOAD OOG CARGO ONTO FR","SUPPLY 20 TON CRANE AND RIGGER TO LOAD OOG CARGO ONTO FR","SUPPLY 35 TON CRANE AND RIGGER TO LOAD OOG CARGO ONTO FR","SUPPLY 45 TON CRANE AND RIGGER TO LOAD OOG CARGO ONTO FR","BAF SURCHARGE FOR MOBILE CRANE","SUPPLY LOWBED TO CARRY THE LADEN OOG FR/OT BACK TO CY","SUPPLY LOWBED FOR DIRECT LOADING TO VESSEL (IF CALL NORTH PORT OR WEST PORT) FOR CARGO OW 2.68M AND ol 13.1M"],"Storage / Demurrage":["FUMIGATION","HANDLING IN & OUT","STROAGE FEE"],"Other charges":["INSURANCE FEE","COC","BSC Application","SERVICE FEE PER BSC PER BL","Forwarding Charges","BAF for August 2026","ALL IN Charges inclusive from Freighting ,custom clearance at both side , Trucking in Tawau and Stevedoring in Tawau","CRANAGE","For New Consignee not register with Sufferance Wharf Permit","CUSTOM ATTENDANCE FEE","Forwading Charges"],"Crane / Heavy Lift":["FOB Port Klang charges at Rm 40.00 Per RT. ** Rates include Transportation, forwarding, documentation fee, EDI, custom examination, Boat Note, handling charges, jetty port charges, Foreshore charges, custom jetty charges, loading cost & crane at POL.","FOB Port Klang charges ** Rates include Transportation, forwarding, documentation fee, EDI, custom examination, Boat Note, handling charges, jetty port charges, Foreshore charges, custom jetty charges, loading cost & crane at POL.","Lumpsum price inclusive of Import D/O Fee, Forwarding fee, Custom Clearance, Documentation fee, Custom Examination, Port Charges and Transportation by Trailer ex Kilang Kelapa Sawit Seraya, Benta Wawasan Sdn Bhd., TB 9131 , 9132, Perdana Square, Mile 3 1/2 , Jalan Apas, 91000 Tawau Sabah + Supply crane to unload from truck to ground only. Max cargo 22ton each","CRANGE CHARGES AT SITE","CRANE MOBILIZATION"]};
const UNITS=['PER DO','PER RELEASE','PER DOCUMENT','PER PORT CALL','PER HANDLING','PER MILE','PER TON-KM','PER WORKING DAY','PER NIGHT','PER AXLE','PER CBM PER DAY','PER RT PER DAY','PER CRANE HOUR','PER TRAILER','TRIP','TRUCK','LORRY','SET','JOB','SHP','SHIPMENT','CONTAINER','CONT','CBM','M3','M³','RT','REVENUE TON','20GP','20FT','20GPDG','20DG','20HC','20OT','20FR','40GP','40FT','40HC','40HQ','40HCDG','40FT FR','40FT OT','40FT LL','40FR','40OT','45HC','KG','MT','TON','TONNE','UNIT','PCS','PC','PACKAGE','PKG','PALLET','LUMP SUM','B/L','BL','PER BL','PER B/L','PER BSC','PER ENTRY','PER DAY','PER SET','PER RT','PER FR','PER 40 FR','PER SEAL','DO','ENTRY','DOCUMENT','DOC','SEAL','DAY','WEEK','MONTH','HOUR','HR','SHIFT','KM','LOT','PER SET','per set','per B/L','per RT','per seal','%'];
// V79A: Additional general logistics suggestions supplement source-quoted terms; no rates are inferred.
const EXTRA_FEE_SUGGESTIONS={"Land to Land (Port Klang)":["Breakbulk cargo trucking","Cargo collection fee","Container positioning","Container repositioning","Delivery order transport","Detention waiting charge","Empty container return","Heavy haulage escort","Inland freight charge","Loading and unloading","Lowbed mobilization","Night delivery surcharge","Outstation transport","Permit and road survey","Prime mover transport","Site access surcharge","Special trailer arrangement","Standby lorry charge","Trailer detention","Transportation fee per CBM"],"Factory to Port / Jetty":["Cargo loading supervision","Cargo packing and securing","Container gate-in","Container lifting","Container loading","Crane standby","Dunnage and chocking","Empty container pickup","Factory loading fee","Forklift and operator","Heavy cargo lashing","Lashing certificate","Low loader arrangement","OOG cargo handling","Pre-carriage","Securing survey","Stuffing supervision","Stuffing survey","Warehouse collection"],"Port to Port / Ocean Freight":["BAF bunker adjustment factor","Barge charter hire","Breakbulk ocean freight","CAF currency adjustment factor","Cargo manifest fee","Carrier security fee","Container freight station charge","Dangerous goods ocean surcharge","Destination freight surcharge","Documentation release charge","Emergency bunker surcharge","Freight all kinds (FAK)","Heavy lift surcharge","High cube surcharge","International ship and port facility security fee","Low sulphur surcharge","Ocean freight per CBM","Ocean freight per container","OOG surcharge","Origin port charges","Peak season surcharge","Port congestion surcharge","Port security charge","Reefer monitoring surcharge","Terminal security charge","War risk surcharge"],"Destination Port / Import":["Arrival notice fee","Cargo release fee","Customs inspection and clearance","Customs permit processing","Delivery order collection","Destination agency fee","Destination handling charges","Discharge handling fee","Import customs brokerage","Import duty processing","Import terminal charges","Port storage charges","Port wharfage","Quarantine inspection","Stevedoring charges"],"Port to Site / Delivery":["Cargo unloading at site","Crane unloading at delivery","Delivery to job site","Forklift rental at site","Last mile delivery","Lorry crane per trip","Offloading supervision","Port to warehouse haulage","Site forklift services","Site manpower and rigger","Site mobilization","Transport from port to site","Truck waiting at site","Unstuffing at site"],"Forwarding / Customs":["Agency handling fee","Bill of entry processing","Bond application","Cargo clearance","Customs agent attendance","Customs declaration submission","Customs documentation","Customs examination charges","Customs processing fees","Customs tariff classification","Duty drawback documentation","Export customs clearance","Import customs clearance","Permit application charges","SMK declaration","Temporary import permit"],"Documentation / B/L / EDI":["Amendment fee for B/L","Bill of lading amendment","Bill of lading issuance","Cargo manifest amendment","Certificate of origin","Courier of original documents","Delivery order fee","Document processing fee","Electronic documentation (EDI)","Export declaration","Import documentation fee","Letter of indemnity","Original B/L fee","Sea waybill issuance","Shipping instruction amendment","Surrender B/L fee","Telex release amendment","VGM declaration fee"],"THC / Terminal / Handling":["Container lift-on/lift-off","Container terminal charges","Container weighing","CY handling fee","Depot gate handling","Jetty handling","Port terminal handling","Quay handling","Stevedoring at origin","Stevedoring at destination","Terminal lift charge","Terminal storage surcharge","Wharf handling charge"],"Crane / Heavy Lift":["Crane demobilisation","Crane mobilization","Crane rental per hour","Crane standby fee","Heavy lift rigging","Lifting equipment rental","Load test certificate","Mobile crane hire","Rigger and signalman","Special lifting spreader","Spreader beam rental","Tandem lifting","Transport of crane","Unloading crane hire"],"Storage / Demurrage":["Container detention","Container demurrage","Container storage per day","Depot storage","Free time extension","Port storage per day","Storage handling","Storage per CBM per day","Temporary warehouse storage","Warehouse handling","Warehouse receiving","Warehouse release"],"Fumigation / Insurance":["Cargo fumigation","Cargo inspection","Cargo survey report","Fumigation certificate","Fumigation treatment","Marine cargo insurance","Packing survey","Pre-loading cargo survey","Risk inspection","Surveyor attendance","Third party cargo survey","Transit insurance"],"Other charges":["Administrative charges","Additional service fee","Agency disbursement","Bank charges","Cargo security fee","Contingency charge","Equipment cleaning","Miscellaneous charges","Out of gauge documentation","Overtime handling","Special service fee","Standby fee","Survey and certification","Toll and parking reimbursement"]};
const FEE_ALPHA_COLLATOR=new Intl.Collator('en',{sensitivity:'base',numeric:true});
function alphabeticUnique(items){const seen=new Set();return items.map(x=>String(x||'').trim()).filter(x=>{const key=x.replace(/\s+/g,' ').toLocaleLowerCase('en');if(!key||seen.has(key))return false;seen.add(key);return true}).sort((a,b)=>FEE_ALPHA_COLLATOR.compare(a,b));}
// UOM selection remains an editable datalist; existing quotation UOM values are not normalized or replaced.
UNITS.push(...["PER CBM", "PER M3", "PER M³", "PER KG", "PER MT", "PER TON", "PER TONNE", "PER CONTAINER", "PER 20GP", "PER 20FT", "PER 20DG", "PER 20FR", "PER 20OT", "PER 40GP", "PER 40HC", "PER 40HQ", "PER 40FR", "PER 40OT", "PER 45HC", "PER SHIPMENT", "PER SHP", "PER TRIP", "PER TRUCK", "PER LORRY", "PER VEHICLE", "PER TRAILER", "PER LOW LOADER", "PER BARGE", "PER VESSEL", "PER BL", "PER DOCUMENT", "PER DO", "PER DECLARATION", "PER PERMIT", "PER SEAL", "PER PALLET", "PER PACKAGE", "PER PKG", "PER PIECE", "PER PC", "PER UNIT", "PER SET", "PER JOB", "PER LOT", "PER HOUR", "PER HR", "PER SHIFT", "PER DAY", "PER WEEK", "PER MONTH", "PER YEAR", "PER KM", "PER MILE", "PER RT", "PER REVENUE TON", "PER W/M", "PER LIFT", "PER CRANE", "PER RIGGER", "PER FORKLIFT", "PER STORAGE DAY", "PER CONTAINER PER DAY", "PER CBM PER DAY", "PER KG PER KM", "FLAT RATE", "LUMPSUM", "LS", "W/M", "FEU", "TEU", "BOX", "BAG", "CARTON", "CRATE", "ROLL", "DRUM", "BUNDLE", "MAN-DAY", "MAN-HOUR"]);
UNITS.splice(0,UNITS.length,...alphabeticUnique(UNITS));
const SECTION_LIBRARY = {
 'Factory / Packing': ['Export crating', 'Vacuum packing', 'Cargo skidding', 'Stuffing & lashing', 'Wooden saddle fabrication', 'Lashing inspection'],
 'Local Trucking / Multi-stop': ['Scheduled lorry trip', 'Multi-drop surcharge', 'Return load', 'Tail lift', 'Truck standby', 'Empty return', 'Overweight permit', 'Vehicle ferry', 'Detour mileage'],
 'Temporary Storage / Fumigation': ['Receiving into warehouse', 'Handling out', 'Pest treatment certificate', 'Storage per pallet day'],
 'Origin Port / Handling': ['Weighbridge fee', 'Depot gate charge', 'Container pre-trip inspection', 'Port security'],
 'Ocean Freight / Surcharges': ['Feeder surcharge', 'Heavy weight surcharge', 'Canal transit surcharge', 'Equipment imbalance'],
 'Destination Port / Handling': ['Delivery order release', 'Port community system fee', 'Terminal lift charge','Depot survey','Empty container gate-in'],
 'Port to Site / Heavy Haulage': ['Modular trailer', 'Hydraulic axle trailer', 'Bridge clearance survey', 'Overnight convoy', 'Police escort'],
 'Site / Unloading': ['Crane standby', 'Rigging crew', 'Lift plan', 'Site positioning', 'Jack and slide operation', 'Crane mat rental'],
};
SECTION_LIBRARY['Project Cargo / Breakbulk']=['Cargo survey','Stevedoring per RT','Dunnage and chocking','Heavy lift rigging','Barge hire'];
SECTION_LIBRARY['Permits / Route Survey']=['Route survey','Police escort','Over-dimension permit','Bridge clearance assessment'];
SECTION_LIBRARY['Truck Standby / Extra Stops']=['Waiting after free time','Second drop','Redelivery','Overnight standby'];
CATS.push(...Object.keys(SECTION_LIBRARY));
UNITS.push('1T','3T','5T','8T','10T','12T','15T','18T','20T','24T','25T','30T','35T','40T','45T','50T',
 '10FT','14FT','17FT','18FT','24FT','28FT','30FT','32FT','36FT','45FT','48FT','53FT',
 '1T 10FT','3T 14FT','3T 17FT','5T 17FT','5T 20FT','8T 20FT','10T 20FT','10T 24FT','10T 30FT',
 '12T 30FT','15T 30FT','15T 40FT','18T 40FT','20T 30FT','20T 40FT','24T 40FT','25T 40FT',
 '30T 40FT','35T 40FT','40T 40FT','40T 45FT','TRAILER','LOW BED','LOW LOADER','PLATFORM',
 'PER TRIP','PER DROP','PER PALLET DAY','PER CONTAINER DAY','PER TKM','MAN-HOUR','MAN-DAY','AXLE','AXLE DAY');
let personalPresets = {uoms: [], fees: [], sections: []};
function preferredChoices(items) {
 const seen = new Set();
 return items.filter(value => {
  const key = value.trim().replace(/\s+/g, ' ').toLowerCase();
  if (!key || seen.has(key)) return false;
  seen.add(key);
  return true;
 });
}
function refreshPresetLists(data) {
 if (data) personalPresets = data;
 const unitList = $('#allUoms');
 if (unitList) unitList.innerHTML = preferredChoices([...personalPresets.uoms, ...UNITS])
  .map(value => `<option value="${esc(value)}"></option>`).join('');
 $('#sectionSuggestions').innerHTML = preferredChoices([...personalPresets.sections, ...CATS])
  .map(value => `<option value="${esc(value)}"></option>`).join('');
}
function presetChips(host, input, recent, standard) {
 host.replaceChildren();
 for (const name of preferredChoices([...recent.slice(0, 5), ...standard]).slice(0, 12)) {
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = name;
  button.onclick = () => { input.value = name; input.focus(); };
  host.append(button);
 }
}
function showSectionChoices() {
 refreshPresetLists();
 presetChips($('#sectionPresetChips'), $('#sectionName'), personalPresets.sections, Object.keys(SECTION_LIBRARY));
}

const MONEY=x=>Number(x).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
const amount=v=>v===''||v===null||v===undefined?null:(Number.isFinite(Number(v))?Number(v):null);
const round=n=>Math.round((n+Number.EPSILON)*100)/100;
// Keep original supplier rate text. A foreign-currency rate is incomplete until a genuine FX is entered.
function rateAmount(raw){
 const text=String(raw??'').trim();
 if(!text)return null;
 const found=text.match(/^(?:(RM|MYR|US|USD|SGD|EUR)\s*)?(\d+(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(?:\/|per)\s*[A-Za-z][A-Za-z0-9 -]{0,20})?$/i);
 if(!found)return null;
 const value=Number(found[2].replace(/,/g,''));
 return Number.isFinite(value)?{value,currency:/^(US|USD)$/i.test(found[1]||'')?'USD':(found[1]||'MYR').toUpperCase()}:null;
}

const docFactory=()=>({id:uuid(),version:59,status:'Preparing',managementDecision:{status:'Preparing'},meta:{direction:'Export',project:'',customer:'',site:'',origin:'Boilermech, Subang',destination:'',term:'',requestedBy:'',date:'',cbm:'',weight:'',cargo:'',preparedBy:'',managerName:'',managerEmail:'',cooEmail:'',notes:'',showFx:false},approvals:{},suppliers:[1,2,3].map(i=>({id:uuid(),name:'',tax:'0',discount:'0',sstAmount:'0',equipmentPlan:[]})),sections:[]});
const sectionFactory=name=>({id:uuid(),name,rows:[]});
const rowFactory=name=>({id:uuid(),name,description:name||'',explanation:'',tonnage:'',lengthFt:'',container:'',measurement:'',evidence:'',extraDetails:{},images:[],bids:{}});
let reconciliationMarks=[];let reorderMode=false;
let pendingImages=[],doc=null,items=[],dirty=false,saveTimer=null,busy=false,activeFee=null,activeSection=null,feePickSection=null,online=false,revision=0;
// V164G: inside the hub the page is as tall as its content — put the message where the user is looking
const toastPlace=t=>{t.style.removeProperty('bottom');try{const f=window.frameElement;if(!f||window.parent===window)return;const P=window.parent,r=f.getBoundingClientRect();const top=Math.max(0,-r.top);const visible=Math.min(P.innerHeight-Math.max(0,r.top),r.height-top);
 // 1C91: above the hub's round buttons (back to top, Ollie) and its phone bar — they float over the bottom-right corner
 let clear=22;try{clear=parseFloat(P.getComputedStyle(P.document.documentElement).getPropertyValue('--bm-float-clear'))||22}catch(_){}
 const lift=Math.max(22,clear-Math.max(0,P.innerHeight-r.bottom));
 if(visible>0)t.style.bottom=Math.max(22,innerHeight-(top+visible)+lift)+'px';}catch(_){}};
const toast=msg=>{const t=$('#toast');t.textContent=msg;toastPlace(t);t.style.zIndex='2147483000';t.style.display='block';clearTimeout(t._hide);
 // 1C91: kept in the part of the page you can see while it shows (a job opened after it, a longer page) — it is not moved by the mouse
 clearInterval(t._keep);t._keep=setInterval(()=>toastPlace(t),250);
 t._hide=setTimeout(()=>{t.style.display='none';clearInterval(t._keep)},4000)};
function status(txt,good=false){const e=$('#saveStatus');e.textContent=txt;e.style.color=good?'#96e9dc':'#f2c59e'}
const deletedQuotationIds=new Set(), deletingQuotationIds=new Set();
async function api(path='',options={}){let r;try{
 const method=String(options.method||'GET').toUpperCase();
 if(method!=='GET'&&method!=='HEAD'){
  // Quote editor is embedded in an iframe and does not inherit the parent's fetch wrapper.
  // Obtain a valid authenticated CSRF token, never use a hard-coded token.
  if(window.BM_AUTH_READY)await window.BM_AUTH_READY;
  let csrf=window.BM_CSRF||'';
  try{if(!csrf&&window.parent!==window)csrf=window.parent.BM_CSRF||'';}catch(_){ }
  if(!csrf){const auth=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'});if(!auth.ok)throw Error('Session expired; please sign in again');csrf=(await auth.json()).csrf;}
  const headers=new Headers(options.headers||{});headers.set('X-BM-CSRF',csrf);
  options={...options,headers,credentials:'same-origin'};
 }
 r=await fetch('/api/quotation-board'+path,{cache:'no-store',...options});}catch(e){if(e&&e.status)throw e;const x=new Error('No connection to the server. Check your internet connection.');x.offline=true;throw x}let j;try{j=await r.json()}catch(e){throw new Error('Invalid server response')}if(!r.ok){const x=new Error(j.error||'Server error '+r.status);x.status=r.status;throw x}if(options.method&&!/^(GET|HEAD)$/i.test(options.method)){try{QT.prefetched=null;LIB_INFO_AT=0;}catch(_){}}return j;}

let linkedInvoiceRequest=null;
function renderLinkedInvoices(markup){
 const rows=$('#linkedInvoiceRows');
 if(rows.dataset.rendered===markup)return;
 rows.innerHTML=markup;
 rows.dataset.rendered=markup;
}
const linkedInvoiceMessage=message=>`<p class="qx-invoice-empty">${esc(message)}</p>`;
/** 1D79 · an approved job: what each supplier sent invoices for, against what was agreed with him (before SST, worked out by the server) */
function invoicedAgainst(list){
 const L=(list||[]).filter(x=>x&&x.agreed!==null&&x.agreed!==undefined);if(!L.length)return '';
 return `<ul class="qx-invoice-sum">${L.map(x=>{const over=x.more>.02,same=Math.abs(x.more)<=.02;
  return `<li class="${over?'over':same?'same':'less'}"><span>${L.length>1?esc(x.supplier)+': ':''}RM ${MONEY(x.invoiced)} invoiced${x.n>1?` on ${x.n} invoices`:''}, RM ${MONEY(x.agreed)} approved</span><b>${over?`RM ${MONEY(x.more)} more than approved`:same?'The same as approved':`RM ${MONEY(-x.more)} less than approved`}</b></li>`}).join('')}</ul>`}
async function refreshReconciliationMarks(){
 const id=doc?.id;
 if(!id||linkedInvoiceRequest?.id===id)return;
 const request={id};
 linkedInvoiceRequest=request;
 const isCurrent=()=>doc?.id===id&&linkedInvoiceRequest===request;
 try{
  const response=await fetch('/api/invoice-verification/quotation/'+encodeURIComponent(id)+'/summary',{cache:'no-store',credentials:'same-origin'});
  if(!isCurrent())return;
  if(response.status===403){
   reconciliationMarks=[];showReconciliationMarks();
   renderLinkedInvoices(linkedInvoiceMessage('Invoice review access is required.'));
   return;
  }
  if(!response.ok)throw Error('Linked invoice status unavailable');
  const result=await response.json();
  if(!isCurrent())return;
  reconciliationMarks=result.lines||[];
  const stages={USER_REVIEW:'Being prepared',MANAGER_REVIEW:'With the Manager',COO_REVIEW:'With the Manager',WITH_COO:'With the COO',
    RETURNED_USER:'Returned to User',RETURNED_MANAGER:'Returned to Manager',COO_APPROVED:'Approved'};
  const reviews=result.reviews||[];
  renderLinkedInvoices(reviews.length?reviews.map(r=>{
   const posted=Boolean(r.journeyPosting);
   const approved=r.stage==='COO_APPROVED';
   const label=posted?'In Journey':stages[r.stage]||'In review';
   const count=r.journeyPosting?.feeIds?.length;
   const detail=[Number(r.net)?`RM ${MONEY(r.net)} before SST`:'',posted?(count?`${count} fee${count===1?'':'s'} added`:''):approved?'Ready to add to Journey':''].filter(Boolean).join(' · ');   // 1D79: how much it is
   return `<div class="qx-invoice-row"><div class="qx-invoice-id"><strong>${esc(r.invoiceRef||'Invoice')}</strong><span>${esc(r.supplier||'')}</span></div>
    <div class="qx-invoice-progress"><span class="qx-invoice-chip ${approved?'qx-invoice-approved':''}">${esc(label)}</span>${detail?`<small>${esc(detail)}</small>`:''}</div>
    <a class="qx-invoice-link" href="invoice_verification.html?returnQuote=${encodeURIComponent(id)}#review=${encodeURIComponent(r.id)}" data-linked-review="${esc(r.id)}" aria-label="${esc((approved&&!posted?'Review and add':'Open review for')+' '+(r.invoiceRef||'invoice'))}">${approved&&!posted?'Review & add':'Open review'} ↗</a></div>`;
  }).join('')+invoicedAgainst(result.together):linkedInvoiceMessage('No linked invoices yet.'));
  showReconciliationMarks();
 }catch(e){
  if(!isCurrent())return;
  reconciliationMarks=[];showReconciliationMarks();
  renderLinkedInvoices(linkedInvoiceMessage('Linked invoice status unavailable.'));
 }finally{
  if(linkedInvoiceRequest===request)linkedInvoiceRequest=null;
 }
}
$('#linkedInvoiceRows').addEventListener('click',async event=>{
 const link=event.target.closest('[data-linked-review]');
 if(!link||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey||!doc)return;
 event.preventDefault();
 const quote=doc.id;
 if(dirty&&!(await save())){toast('Save the job before opening the review.');return;}
 if(doc?.id!==quote)return;
 if(window.parent!==window&&window.frameElement?.id==='quotationFrame'){
  window.parent.postMessage({type:'BM_WORKSPACE_NAV',view:'verification',linkedReview:link.dataset.linkedReview,quote},location.origin);
 }else{
  history.replaceState(history.state,'','#quote='+encodeURIComponent(quote));
  location.assign(link.href);
 }
});
// 1C42 · Work orders of this quotation: an approved quotation becomes a work order to its supplier in one click
// (Work Orders opens a draft with the supplier, lines, rates, discount and SST — checked and saved there)
let woRequest=0;
let QX_WO={id:'',list:[]};   // 1D05: the work orders of the open job
async function refreshWorkOrders(){
 const box=$('#linkedWorkOrders'),rows=$('#linkedWoRows');if(!box||!rows)return;
 const st=doc?.managementDecision?.status||doc?.status||'';const ok=doc&&['Finalized','Manager Approved','Approved'].includes(st);
 box.hidden=!ok;if(!ok){paintNextStep(null);return}
 const req=++woRequest,id=doc.id;
 try{const d=await askWorkOrders();
  if(req!==woRequest||doc?.id!==id)return;
  const mine=(d.orders||[]).filter(o=>o.source&&o.source.id===id);QX_WO={id,list:mine};
  // 1C68: the work order is made when the quotation is approved — the button opens it instead of making a second one
  const lives=mine.filter(o=>o.status!=='Cancelled'),live=lives[0],cb=$('#createWorkOrder');
  // 1C85: one work order for each supplier — several open the list of the job's suppliers (each made or opened there)
  const svcSups=[...new Set((doc.services||[]).map(x=>String(x.supplier||'').trim().toUpperCase()).filter(Boolean))].length;
  const many=lives.length>1||(svcSups>0&&lives.length<1+svcSups);
  if(cb){cb.dataset.openWo=live&&!many?live.id:'';cb.textContent=many?(lives.length?`Work orders (${lives.length})`:'Create work orders'):live?`Open work order ${live.woNo}`:'Create work order'}
  paintNextStep({live,lives,many,any:mine.length});
  rows.innerHTML=mine.length?mine.map(o=>`<div class="qx-invoice-row"><div class="qx-invoice-id"><strong>${esc(o.woNo)}${o.revision?' R'+o.revision:''}</strong><span>${esc(o.supplier||'')}</span></div>
   <div class="qx-invoice-progress"><span class="qx-invoice-chip ${o.status==='Issued'?'qx-invoice-approved':''}">${esc(o.status)}</span><small>${esc(!o.currency||o.currency==='MYR'?'RM':o.currency)} ${Number(o.total||0).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})}</small></div>
   <a class="qx-invoice-link" href="index.html#workorder/${esc(o.id)}" data-open-wo="${esc(o.id)}">Open</a></div>`).join('')
   :'<p class="qx-invoice-empty">No work order yet — “Create work order” makes it for the '+(doc.selectedSupplierId?'winning supplier':'supplier you choose')+'.</p>';   // 1C91: the box shows only once the job is approved
 }catch(_){if(req===woRequest){rows.innerHTML='<p class="qx-invoice-empty">Work orders are not available.</p>';paintNextStep(null)}}
}
/* 1C75 · after the approval the job's next step is its work order: a bar under the job's title (where it has got to,
   and the one button to it) and the fifth step of the job's workflow — the job → work order path in one place */
function paintNextStep(w){
 const bar=$('#qxNext'),step=$('#wfWorkOrder');
 if(step){const sm=step.querySelector('small');step.disabled=!w;step.classList.toggle('workflow-complete',!!(w&&w.live&&w.live.status==='Issued'&&w.live.signed));
  step.dataset.openWo=w&&w.live?w.live.id:'';
  if(sm)sm.textContent=!w?'':w.live?`${w.live.woNo} · ${w.live.status==='Issued'?(w.live.signed?'signed':'issued'):w.live.status.toLowerCase()}`:'not made yet';
  step.title=!w?'After the approval: the order to the chosen supplier':w.live?`Open work order ${w.live.woNo}`:'Make the work order'}
 if(!bar)return;
 if(!w){bar.hidden=true;bar.innerHTML='';return}
 const o=w.live;const can=!$('#createWorkOrder')||!$('#createWorkOrder').disabled;
 const [state,what]=!o?['not made yet',`No work order for this job yet${w.any?' (the last one was cancelled)':''} — make the order to ${esc(doc.suppliers.find(s=>s.id===doc.selectedSupplierId)?.name||'the chosen supplier')}.`]
  :o.status==='Draft'?['draft',`Made from this job when it was approved — check it, then issue it.`]
  :o.signed?['signed',`Issued and signed by the supplier — ready for the delivery.`]
  :['issued',`Issued — print it, have the supplier sign it, then attach the signed copy.`];
 bar.hidden=false;bar.dataset.state=o?(o.signed?'signed':o.status.toLowerCase()):'none';
 bar.innerHTML=`<span class="qx-next-ico" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4M9 11h7M9 15h7M9 19h4"/></svg></span>
  <div class="qx-next-txt"><small>Next step · work order${w.many?'s — one for each supplier':''}</small>${w.many&&(w.lives||[]).length?`<b>${w.lives.map(x=>`${esc(x.woNo)} <span>${esc(x.supplier||'')}</span> <em class="st-${esc(x.signed?'signed':String(x.status).toLowerCase())}">${esc(x.signed?'signed':String(x.status).toLowerCase())}</em>`).join(' · ')}</b><p>Each supplier has its own work order — check, issue and have each one signed.</p>`
   :`<b>${o?esc(o.woNo)+(o.revision?' R'+o.revision:''):'Work order'} <em class="st-${esc(bar.dataset.state)}">${esc(state)}</em>${o?` <span>${esc(o.supplier||'')} · ${esc(!o.currency||o.currency==='MYR'?'RM':o.currency)} ${Number(o.total||0).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2})}</span>`:''}</b><p>${what}</p>`}</div>
  ${can||o?`<button type="button" class="primary qx-next-go" data-next-wo="${o&&!w.many?esc(o.id):''}">${w.many?'Work orders — one per supplier':o?'Open work order':'Create work order'} <span aria-hidden="true">→</span></button>`:''}`}
$('#qxNext')?.addEventListener('click',e=>{const b=e.target.closest('[data-next-wo]');if(!b)return;const id=b.dataset.nextWo;
 if(id){if(!woNav({openWo:id}))location.assign('index.html#workorder/'+encodeURIComponent(id));return}
 $('#createWorkOrder')?.click()});
$('#wfWorkOrder')?.addEventListener('click',()=>{const id=$('#wfWorkOrder').dataset.openWo;
 if(id){if(!woNav({openWo:id}))location.assign('index.html#workorder/'+encodeURIComponent(id));return}
 const t=$('#linkedWorkOrders');if(t&&!t.hidden)t.scrollIntoView({behavior:'smooth',block:'center'})});
function woNav(msg){if(window.parent!==window&&window.frameElement?.id==='quotationFrame'){window.parent.postMessage({type:'BM_WORKORDER_NAV',...msg},location.origin);return true}return false}
$('#createWorkOrder')?.addEventListener('click',async()=>{if(!doc)return;
 const ex=$('#createWorkOrder').dataset.openWo;if(ex){if(!woNav({openWo:ex}))location.assign('index.html#workorder/'+encodeURIComponent(ex));return}
 if(dirty&&!(await save())){toast('Save the job first.');return}
 if(!woNav({fromQuote:doc.id}))location.assign('index.html#workorder-from='+encodeURIComponent(doc.id))});
$('#linkedWoRows')?.addEventListener('click',e=>{const a=e.target.closest('[data-open-wo]');if(!a)return;e.preventDefault();if(!woNav({openWo:a.dataset.openWo}))location.assign(a.href)});
/* what the invoice check says of a price in the job: one short chip a price; the status, the invoice amount and the reason of every invoice line in
   the tooltip. 1D34: a price for a kind of fee has several invoice lines — their chips ran over the next supplier's prices */
function showReconciliationMarks(){
 if(!doc)return;document.querySelectorAll('[data-verification-badge]').forEach(e=>e.remove());const at=new Map();
 for(const m of reconciliationMarks){if(!m.quoteRowId||!m.supplierId)continue;const k=String(m.quoteRowId).split('~')[0]+':'+m.supplierId;(at.get(k)||at.set(k,[]).get(k)).push(m)}
 for(const [k,M] of at){const cell=document.querySelector('[data-computed="'+CSS.escape(k)+'"]');if(!cell)continue;
  const say=m=>{const st=m.workflowStage||'USER_REVIEW',final=st==='COO_APPROVED'&&m.status==='VerifiedQuotation',stale=m.status==='STALE_REVIEW',back=st.startsWith('RETURNED'),coo=st==='WITH_COO',mgr=coo||st==='COO_REVIEW'||st==='MANAGER_REVIEW';
   const words=stale?'Re-review quote changes':final?'Invoice approved'+({CONFIRMED_WITH_VARIANCE:' · difference',CONFIRMED_WITH_NOTES:' · noted'}[m.reconciliationStatus]||''):coo?'Invoice with the COO':mgr?'Invoice with the Manager':st==='RETURNED_USER'?'Returned to User':st==='RETURNED_MANAGER'?'Returned to Manager':st==='COO_APPROVED'?'Invoice approved':'Invoice being checked';
   const net=m.netRM!==null&&m.netRM!==undefined&&m.netRM!==''&&Number.isFinite(Number(m.netRM))?' · Invoice RM '+MONEY(Number(m.netRM)):'';
   return {final,stale,back,mgr,chip:stale?'⚠ Re-check':final?'✓ Approved':coo?'◷ COO':mgr?'◷ Manager':back?'↩ Returned':'○ In review',text:words+net+' · '+(m.invoiceRef||'')+' · '+(m.invoiceFee||'')+(m.reason?' · Reason: '+m.reason:'')}};
  const S=M.map(say),n=S.length,fin=S.filter(x=>x.final).length,one=S.find(x=>x.stale)||S.find(x=>x.back)||S[0],all=fin===n;
  const badge=document.createElement('span');badge.dataset.verificationBadge='1';badge.className='bm-verify-badge '+(all?'final':S.some(x=>x.stale)?'stale':'progress');
  badge.textContent=n===1||one.stale||one.back?one.chip:all?`✓ ${n} approved`:`○ ${fin} of ${n} approved`;
  badge.title=S.map(x=>x.text).join('\n');cell.appendChild(badge)}
}
function showLibrary(){if(location.hash.startsWith('#quote='))history.replaceState(history.state,'',location.pathname+location.search);reorderMode=false;setWorksheetExpanded(false);if(saveTimer){clearTimeout(saveTimer);saveTimer=null}$('#quoteEditor').hidden=true;$('#quoteLibrary').hidden=false;doc=null;dirty=false;loadLibrary();}
window.bmReloadQuotationLibrary=()=>loadLibrary();window.bmQuoteToast=m=>toast(m);
// V163A: the list also shows each quotation's equipment and suppliers (from the template index, which
// is fetched once in the background and reused by "Create Quotation").
let LIB_INFO=new Map(),LIB_INFO_AT=0,LIB_INFO_LOADING=null;
function refreshLibraryInfo(){
 if(LIB_INFO_LOADING)return LIB_INFO_LOADING;
 LIB_INFO_LOADING=api('/templates').then(index=>{LIB_INFO=new Map((index.templates||[]).map(t=>[t.id,t]));LIB_INFO_AT=Date.now();QT.prefetched={index,at:LIB_INFO_AT};libAgain();}).catch(()=>{}).finally(()=>{LIB_INFO_LOADING=null;});
 return LIB_INFO_LOADING;
}
// 1C42: the work orders made from each quotation, for the library (one small list)
let LIB_WOS=new Map();
// 1D70: the suppliers, the work orders and the budgets come one after another; the rows were drawn again after each of them and the list jumped three times
let LIB_HOLD=false;const libAgain=()=>{if(!LIB_HOLD&&!$('#quoteLibrary').hidden)renderLibrary()};
/** every work order (one small list): who asks while it is on its way gets the same answer */
let WO_ASK=null;const askWorkOrders=()=>WO_ASK||(WO_ASK=fetch('/api/quotation-workorders',{cache:'no-store',credentials:'same-origin'}).then(r=>{if(!r.ok)throw Error('');return r.json()}).finally(()=>{WO_ASK=null}));
let BUDGET=null;   // 1D13: each job's budget and what is left of it (job_budget.js), installed below
async function loadLibraryWos(){try{const d=await askWorkOrders();
 const m=new Map();for(const o of d.orders||[]){const id=o.source&&o.source.id;if(id){if(!m.has(id))m.set(id,[]);m.get(id).push(o)}}LIB_WOS=m;libAgain()}catch(_){}}
async function loadLibrary(){try{const data=await api();online=true;items=(data.quotations||[]).filter(item=>!deletedQuotationIds.has(item.id));document.documentElement.classList.remove('lib-wait');renderLibrary();LIB_HOLD=true;const beside=Promise.allSettled([refreshLibraryInfo(),loadLibraryWos(),BUDGET?BUDGET.load():null]);Promise.race([beside,new Promise(r=>setTimeout(r,3000))]).then(()=>{LIB_HOLD=false;libAgain()});}catch(e){online=false;items=[];document.documentElement.classList.remove('lib-wait');renderLibrary();$('#libraryEmpty').textContent=e.message;$('#libraryEmpty').hidden=false;$('#createQuotation').disabled=true;}}
function normalizedQuotationSearch(value){return String(value??'').toLowerCase().replace(/[\s_-]+/g,'');}
// V1C·12: the page head carries the same figure ribbon as the other modules — quotations by status, one click filters
// 1C52: nobody reviewed it yet — one review is enough. 1D86: only once the manager approved it, before that nobody is asked to review
const notReviewed=x=>['Manager Approved','Finalized'].includes(x.status||'Preparing')&&!(window.BMReview?BMReview.list(x).length:x.cooReviewed);
// 1C66: rates that stop being valid within a week (or already did) — ask the suppliers again
function validityDays(x){const v=(LIB_INFO.get(x.id)||{}).validUntil;if(!v||x.status==='Finalized')return null;
 return Math.round((Date.parse(v+'T00:00:00')-Date.parse(todayIso()+'T00:00:00'))/864e5)}
/* 1D34 · the supplier's invoice of an approved job (x.invoice from the server: null none yet; left out for who may not see invoices) */
const approvedJob=x=>['Finalized','Manager Approved'].includes(x.status||'');
const noInvoice=x=>x.invoice===undefined?null:approvedJob(x)&&!x.invoice;
function invoiceChip(x){if(x.invoice===undefined||!approvedJob(x)&&!x.invoice)return '';const v=x.invoice;
 if(!v)return `<span role="button" tabindex="0" class="quotation-status status-inv none" data-inv-check="${esc(x.id)}:${esc(x.selectedSupplierId||'')}" title="No invoice of the supplier yet. Click to scan it for this job">No invoice yet</span>`;
 const w={checking:'being checked',approved:'approved',journey:'in Journey'}[v.state]||'';
 return `<span class="quotation-status status-inv ${esc(v.state)}" title="RM ${MONEY(v.net)} before SST on ${v.n} invoice${v.n===1?'':'s'}">${v.n===1?'Invoice':v.n+' invoices'} ${w}</span>`}
const ratesEnding=x=>{const d=validityDays(x);return d!=null&&d<=7};
function paintQuoteKpis(){}   // 1C69: the count boxes are gone — renderJobDash draws the operations dashboard instead
// 1C69 · the list's search understands routes, dates, status words and plain words (bm_smart_search.js)
const todayIso=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
const libDate=x=>{const info=LIB_INFO.get(x.id)||{};return localDay(info.date||x.createdAt)};
function libRecord(x){const info=LIB_INFO.get(x.id)||{};
 return {origin:x.origin||info.origin||'',destination:x.destination||info.destination||'',date:libDate(x),status:x.status||'Preparing',
  flags:[notReviewed(x)?'~toreview':'',ratesEnding(x)?'~ending':'',noInvoice(x)?'~noinvoice':'',x.returned?'~back':''].filter(Boolean),
  text:[x.quotationNumber,jobDir(x),...(x.formerNumbers||[]),x.project,x.destination,x.origin,x.customer,x.site,x.status==='Finalized'?'Approved & locked':x.status,info.tripNo,info.term,x.createdBy,
   ...(LIB_WOS.get(x.id)||[]).map(o=>o.woNo),(info.suppliers||[]).map(s=>s.name).join(' '),(info.equipment||[]).join(' ')]}}
let LIB_PLACES=null,LIB_PLACES_N=-1;
function libPlaces(){if(LIB_PLACES&&LIB_PLACES_N===items.length)return LIB_PLACES;const set=new Set();for(const x of items){if(x.origin)set.add(x.origin);if(x.destination)set.add(x.destination)}
 LIB_PLACES=[...set];LIB_PLACES_N=items.length;return LIB_PLACES}
/* 1D14 · a job is an Export (goods leave Boilermech — the default, and every job made before) or an Import (goods come in
   to Boilermech, Subang or another place). Of an Import the party is the shipper, not the customer. */
const HOME_PLACE='Boilermech, Subang';
/* 1D17 · or a Local job: a lorry inside Malaysia, from one place to another (Johor to Penang) — no port, no container, no
   term. Its details are those of a lorry trip: where it picks up, who it delivers to, the day, the lorry and the trips. */
const JOB_DIRS=['Export','Import','Local'];
const jobDir=m=>m&&JOB_DIRS.includes(m.direction)?m.direction:'Export';
const partyWord=dir=>({Import:'Shipper',Local:'Deliver to'})[dir]||'Customer';
const PARTY_PH={Import:'e.g. Example Machinery Co. Ltd',Export:'e.g. Example Palm Oil Sdn Bhd',Local:'e.g. Example Oil Mill'};
const DIR_HINT={Export:'Goods leave Boilermech for a site or a port',Import:'Goods come in to Boilermech or a site',Local:'A lorry inside Malaysia, e.g. Johor to Penang'};
/* the SST a new supplier starts with: hauliers charge 6% on a lorry trip (nearly every invoice of the lorry register) —
   worked out on its fees until an amount is typed; the other jobs start at nil as before */
const newSst=dir=>dir==='Local'?{tax:'6',taxBasis:'net',sstAmount:''}:{tax:'0',sstAmount:'0'};
const nfmt=v=>Number(v||0).toLocaleString('en-US');   // 12,345 jobs
let LIB_DIR='';try{const v=sessionStorage.getItem('bm.jobs.dir');if(JOB_DIRS.includes(v))LIB_DIR=v}catch(_){}
function setLibDir(d,quiet){LIB_DIR=JOB_DIRS.includes(d)?d:'';try{sessionStorage.setItem('bm.jobs.dir',LIB_DIR)}catch(_){}
 if(!quiet&&!$('#quoteLibrary').hidden)renderLibrary();tellDir()}
/* the menu on the left marks Export / Import / Local too */
function tellDir(){try{if(window.parent!==window)window.parent.postMessage({type:'BM_JOBS_DIR_IS',dir:$('#quoteLibrary').hidden&&doc?jobDir(doc.meta):LIB_DIR},location.origin)}catch(_){}}
window.addEventListener('message',e=>{if(e.origin!==location.origin||e.data?.type!=='BM_JOBS_DIR')return;
 const go=()=>{if(qtIsOpen())return;setLibDir(e.data.dir)};if($('#quoteLibrary').hidden)Promise.resolve(saveThenLeave()).then(go);else go()});
const qtIsOpen=()=>{const m=document.getElementById('qtDialog');return !!m&&!m.hidden};
function paintLibDir(base){let el=$('#libDir');if(!el)return;const n={'' :base.length,Export:0,Import:0,Local:0};for(const x of base)n[jobDir(x)]++;
 el.innerHTML=[['','All jobs'],...JOB_DIRS.map(k=>[k,k])].map(([k,l])=>`<button type="button" data-lib-dir="${k}" aria-pressed="${LIB_DIR===k}"${k?` title="${DIR_HINT[k]}"`:''}>${l}<small>${nfmt(n[k])}</small></button>`).join('');
 const th=$('#libPartyHead');if(th)th.textContent=(LIB_DIR?partyWord(LIB_DIR):'Customer / Shipper')+' · route'}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-lib-dir]');if(b)setLibDir(b.dataset.libDir)});
const LIB_SEARCH={q:null,both:false,fallback:false,reverse:0,raw:''};
function libChosen(x){const info=LIB_INFO.get(x.id),T=info&&info.totals&&info.totals.suppliers;const sel=x.selectedSupplierId&&T&&T.find(t=>t.id===x.selectedSupplierId);return sel||null}
function renderJobDash(list){const host=document.getElementById('jobDash');if(!host||!window.BMJobDash)return;
 const q=LIB_SEARCH.q;const caption=q?q.parts.filter(p=>p.kind!=='period').map(p=>p.label).join(' · '):'';
 // 1D34: "Where the jobs stand" counts every job of the search, whatever status is picked (all the other lines read 0 while one was picked)
 let whole=list;const st0=$('#libraryStatus');if(st0.value){const keep={...LIB_SEARCH},v=st0.value;st0.value='';whole=libraryResults();st0.value=v;Object.assign(LIB_SEARCH,keep)}
 const recOf=x=>{const sel=libChosen(x);return {id:x.id,no:x.quotationNumber,date:libDate(x),status:x.status||'Preparing',value:sel?Number(sel.gross)||0:0,supplier:sel?sel.name:'',
  origin:x.origin||'',destination:x.destination||'',reviewPending:notReviewed(x),ending:ratesEnding(x),noInvoice:noInvoice(x)}},recs=list.map(recOf);
 BMJobDash.render(host,recs,{stand:whole===list?null:whole.map(recOf),period:q&&q.period,caption,status:$('#libraryStatus').value,money:MONEY,today:todayIso(),redraw:()=>renderJobDash(libraryResults()),
  onStatus:k=>{const sel=$('#libraryStatus');sel.value=sel.value===k?'':k;renderLibrary()},
  onSearch:t=>{const i=$('#librarySearch');i.value=t;LIB_SEARCH.both=false;renderLibrary();i.focus()},
  onMonth:(key,long)=>{const i=$('#librarySearch');const pq=LIB_SEARCH.q&&LIB_SEARCH.q.parts.find(p=>p.kind==='period');let t=i.value;if(pq&&window.BMSmartSearch)t=BMSmartSearch.without(t,pq);i.value=(t+' '+long).trim();renderLibrary()}});
 if(!host.dataset.ro&&window.ResizeObserver){host.dataset.ro='1';let w=host.clientWidth,tm=0;new ResizeObserver(()=>{if(Math.abs(host.clientWidth-w)<24)return;w=host.clientWidth;clearTimeout(tm);tm=setTimeout(()=>{if(!$('#quoteLibrary').hidden)renderJobDash(libraryResults())},120)}).observe(host)}}
/* what the search understood, as chips — × takes that part out of the search */
function renderUnderstood(){let el=document.getElementById('libraryUnderstood');const q=LIB_SEARCH.q;
 if(!el){el=document.createElement('div');el.id='libraryUnderstood';el.className='lib-understood';el.setAttribute('aria-live','polite');$('.library-tools')?.after(el)
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const i=$('#librarySearch');
   if(b.dataset.part!==undefined){const p=LIB_SEARCH.q&&LIB_SEARCH.q.parts[+b.dataset.part];if(p&&window.BMSmartSearch){i.value=BMSmartSearch.without(i.value,p);if(p.kind==='route')LIB_SEARCH.both=false;renderLibrary()}}
   else if(b.dataset.both!==undefined){LIB_SEARCH.both=!LIB_SEARCH.both;renderLibrary()}})}
 if(!q||(!q.parts.length&&!(q.ignored||[]).length&&!(q.mended||[]).length)){el.hidden=true;el.innerHTML='';return}
 const KIND={route:'Route',period:'Date',status:'Status',words:'Words'};
 el.hidden=false;el.innerHTML=`<span class="lib-u-lead">${LIB_SEARCH.fallback?'Nothing matched that route or date — showing the jobs that contain these words:':'Searching'}</span>`+
  (LIB_SEARCH.fallback?'':q.parts.map((p,k)=>`<span class="lib-u-chip ${p.kind}"><em>${KIND[p.kind]}</em>${esc(p.label)}<button type="button" data-part="${k}" aria-label="Remove ${esc(KIND[p.kind])}: ${esc(p.label)}" title="Remove from the search">×</button></span>`).join(''))+
  (q.route&&q.route.from&&q.route.to&&(LIB_SEARCH.reverse||LIB_SEARCH.both)?`<button type="button" class="lib-u-both" data-both aria-pressed="${LIB_SEARCH.both}">${LIB_SEARCH.both?'✓ Both ways':`+ ${LIB_SEARCH.reverse} the other way (${esc((q.parts.find(x=>x.kind==='route')||{label:''}).label.split(' → ').reverse().join(' → '))})`}</button>`:'')+
  ((q.ignored||[]).length?`<span class="lib-u-ign" title="No job has these words, so they were left out">Left out: <b>${esc(q.ignored.join(', '))}</b></span>`:'')+((q.mended||[]).length&&window.BMSmartSearch.mendedWords?`<span class="lib-u-ign" title="No job has the word as it was typed">${window.BMSmartSearch.mendedWords(q)}</span>`:'')}   // 1C71, 1D29
// 1C61: the list can be sorted (remembered): last updated (as before), job number, project or customer
const LIB_SORTS=[['updated','Last updated'],['qno','Job no. (newest)'],['project','Project A–Z'],['customer','Customer A–Z']];
let LIB_SORT=(()=>{try{const v=localStorage.getItem('bm_q_sort');return LIB_SORTS.some(x=>x[0]===v)?v:'updated'}catch(_){return 'updated'}})();
function librarySorted(list){const num=x=>parseInt(String(x.quotationNumber||'').replace(/\D+/g,''),10)||0,txt=v=>String(v||'').toLowerCase();
 const by={updated:(a,b)=>String(b.updatedAt||'').localeCompare(String(a.updatedAt||''))||num(b)-num(a),qno:(a,b)=>num(b)-num(a),project:(a,b)=>txt(a.project).localeCompare(txt(b.project))||num(b)-num(a),customer:(a,b)=>txt(a.customer).localeCompare(txt(b.customer))||num(b)-num(a)}[LIB_SORT];
 return list.slice().sort(by)}
(function librarySortControl(){const st=document.getElementById('libraryStatus');if(!st||document.getElementById('librarySort'))return;
 const l=document.createElement('label');l.className='library-sort';l.innerHTML='Sort<select id="librarySort">'+LIB_SORTS.map(([k,t])=>`<option value="${k}"${k===LIB_SORT?' selected':''}>${t}</option>`).join('')+'</select>';
 st.closest('label').after(l);l.querySelector('select').addEventListener('change',e=>{LIB_SORT=e.target.value;try{localStorage.setItem('bm_q_sort',LIB_SORT)}catch(_){}LIB_LIMIT=40;renderLibrary()})})();
/* 1C65: the list shows the price without opening the quotation — the chosen supplier once approved, otherwise the
   lowest supplier that priced every fee — where it came from (the request) and when the rates stop being valid */
function libPrice(x){const info=LIB_INFO.get(x.id),T=info&&info.totals&&info.totals.suppliers;
 if(!T||!T.length)return '<span class="lib-price none">—</span>';
 const sel=x.selectedSupplierId&&T.find(t=>t.id===x.selectedSupplierId);
 if(sel)return `<span class="lib-price chosen" title="Approved with ${esc(sel.name)}"><b>RM ${MONEY(sel.gross)}</b><small>✓ ${esc(sel.name)}</small></span>`;
 const done=T.filter(t=>t.complete&&t.gross>0).sort((a,b)=>a.gross-b.gross);
 // a supplier that marked fees "not applicable" is complete with fewer fees — say so, the scope may differ
 const most=done.length?Math.max(...done.map(t=>t.priced||0)):0,thin=!!done.length&&done[0].priced<most;   // 1C67: no complete supplier yet broke the whole list
 if(done.length)return `<span class="lib-price low" title="${done.map(t=>esc(t.name)+' RM '+MONEY(t.gross)+' · '+t.priced+' fees priced').join(' · ')}"><b>RM ${MONEY(done[0].gross)}</b><small>${done.length<2&&T.some(t=>t!==done[0]&&t.priced>0)?'Only one with every fee':'Lowest'} · ${esc(done[0].name)}${done.length>1?` · ${done.length} of ${T.length} complete`:''}</small>${thin?`<small class="warn">prices ${done[0].priced} fees, others ${most} — check the scope</small>`:''}</span>`;
 const top=T.reduce((a,t)=>Math.max(a,t.priced||0),0),of=T[0].total||0;
 return `<span class="lib-price open"><b>${top} / ${of}</b><small>fees priced · not complete yet</small></span>`}
function libChips(x,info){const out=[];
 const tno=info&&info.tripNo;if(x.tripId||tno)out.push(`<span class="lib-chip trip" title="Made from request ${esc(tno||'')}">From request ${esc(tno||'')}</span>`);
 const v=info&&info.validUntil;if(v&&x.status!=='Finalized'){const d=Math.round((Date.parse(v+'T00:00:00')-Date.parse(todayIso()+'T00:00:00'))/864e5);
  if(d<0)out.push(`<span class="lib-chip bad" title="The rates were valid until ${esc(v)}">Validity ended ${esc(fmtDay(v))}</span>`);else if(d<=7)out.push(`<span class="lib-chip warn" title="The rates are valid until ${esc(v)}">Valid ${d===0?'today only':d===1?'1 more day':d+' more days'}</span>`)}
 const bud=BUDGET&&BUDGET.chip(x);if(bud)out.push(bud);   // 1D13
 return out.length?`<small class="lib-chips">${out.join('')}</small>`:''}
const fmtDay=v=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(v||'');return m?`${+m[3]} ${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+m[2]-1]} ${m[1]}`:v};
function libraryResults(any){const raw=$('#librarySearch').value.trim();const status=$('#libraryStatus').value;const dirOk=x=>any||!LIB_DIR||jobDir(x)===LIB_DIR;
 const byStatus=x=>!dirOk(x)?false:status==='~toreview'?notReviewed(x):status==='~ending'?ratesEnding(x):status==='~back'?!!x.returned:status==='~noinvoice'?!!noInvoice(x):status==='~checking'?!!(x.invoice&&x.invoice.state==='checking'):!status||(x.status||'Preparing')===status;
 const S=window.BMSmartSearch;LIB_SEARCH.raw=raw;LIB_SEARCH.fallback=false;LIB_SEARCH.reverse=0;
 if(S){const base=items.filter(byStatus);if(!raw){LIB_SEARCH.q=null;return librarySorted(base)}
  let q=S.parse(raw,{today:todayIso(),places:libPlaces(),own:'quotation'});LIB_SEARCH.q=q;
  let out=base.filter(x=>S.test(libRecord(x),q,{bothWays:LIB_SEARCH.both}));
  // 1C71: a whole sentence — a word no job has ("kindly", a typo) is left out, and said so
  if(!out.length&&S.relax){const R=S.relax(q,items.map(libRecord));if(R){q=R;LIB_SEARCH.q=R;out=base.filter(x=>S.test(libRecord(x),q,{bothWays:LIB_SEARCH.both}))}}
  if(q.route&&!LIB_SEARCH.both)LIB_SEARCH.reverse=base.filter(x=>S.reverse(libRecord(x),q)&&S.test(libRecord(x),{...q,route:null,routes:[]})).length;
  if(!out.length&&(q.route||q.period||q.status)){const words={terms:[...q.terms,...(q.route?[q.route.from,q.route.to].join(' ').split(/\s+/):[])].filter(Boolean)};const alt=words.terms.length?base.filter(x=>S.test(libRecord(x),words)):[];if(alt.length){out=alt;LIB_SEARCH.fallback=true}}
  return librarySorted(out)}
 const q=raw.toLowerCase();const normalizedQ=normalizedQuotationSearch(q);return librarySorted(items.filter(x=>{
 if(!byStatus(x))return false;
 const info=LIB_INFO.get(x.id);const fields=[x.quotationNumber,x.project,x.destination,x.customer,x.site,x.status,info&&info.tripNo,...(LIB_WOS.get(x.id)||[]).map(o=>o.woNo),...(info?[(info.suppliers||[]).map(s=>s.name).join(' '),(info.equipment||[]).join(' ')]:[])];
 return !q||fields.some(v=>String(v??'').toLowerCase().includes(q))||
  (normalizedQ&&fields.some(v=>normalizedQuotationSearch(v).includes(normalizedQ)));
}))}
// 1C44: the quotations in the list (its search and status) as a CSV for Excel — the top bar's export button on Quotation
function exportLibraryCsv(){const rows=libraryResults();if(!rows.length)return {count:0};
 const cell=v=>{v=String(v??'');if(/^[=+\-@\t\r]/.test(v)&&!/^[-+]?\d[\d,]*(\.\d+)?$/.test(v))v="'"+v;return '"'+v.replace(/"/g,'""')+'"'};
 const head=['Job No.','Type','Project No./PO No.','Customer / Shipper','Site','Destination','Origin','Distance km','Route','Suppliers','Supplier names','Equipment','Sections','Status','Reviewed by','Work orders','Created by','Created','Updated','Updated by'];
 const body=rows.map(x=>{const info=LIB_INFO.get(x.id)||{};return [x.quotationNumber||'',jobDir(x),x.project||'',x.customer||'',x.site||'',x.destination||'',x.origin||'',x.distanceKm?Number(x.distanceKm).toFixed(1):'',x.routeMode||'',
  Number(x.suppliers)||0,(info.suppliers||[]).map(s=>s.name).filter(Boolean).join('; '),(info.equipment||[]).join('; '),Number(x.sections)||0,x.status==='Finalized'?'Approved & locked':x.status||'Preparing',
  window.BMReview?BMReview.list(x).map(r=>(r.by||'')+(r.role?' ('+r.role+')':'')).join('; '):(x.cooReviewed?(x.cooReviewedBy||'COO'):''),(LIB_WOS.get(x.id)||[]).map(o=>o.woNo+' ('+o.status+')').join('; '),x.createdBy||'',localDay(x.createdAt),localDay(x.updatedAt),x.updatedBy||'']});
 const csv='\ufeff'+[head,...body].map(r=>r.map(cell).join(',')).join('\r\n');
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download='quotations_'+todayIso()+'.csv';
 document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1500);return {count:rows.length}}
window.BMQuotationLibrary={exportCsv:exportLibraryCsv,
 /* 1D34: the list with one status only, from the To do list (a job open is saved first, as Back does) */
 only:k=>{if(!online)return false;const go=()=>{const s=$('#libraryStatus'),i=$('#librarySearch');if(i)i.value='';s.value=k;setLibDir('',true);renderLibrary()};if($('#quoteEditor').hidden)go();else Promise.resolve(saveThenLeave()).then(()=>{if($('#quoteEditor').hidden)go()});return true},open:id=>openById(id),create:()=>document.getElementById('createQuotation')?.click(),   // 1C60: open is used by Search (Ctrl K)
 // 1C71: Search's "Show all … in Jobs" — the job list with that search (a job open is saved first, as Back does)
 list:async q=>{if(!$('#quoteEditor').hidden)await saveThenLeave();const i=$('#librarySearch');if(i){i.value=String(q||'');i.dispatchEvent(new Event('input',{bubbles:true}))}},
 // 1D19: Quote Data's "Start a job" — Start a job opens with the quotation's From, To and type filled in (a job open is saved first)
 start:async pre=>{if(window.BM_QUOTATION_CAN_EDIT===false){toast('Job edit access is required to start a job.');return false}
  if(!$('#quoteEditor').hidden){await saveThenLeave();if(!$('#quoteEditor').hidden)return false}QS.nextPre={o:String(pre?.origin||'').trim(),d:String(pre?.destination||'').trim(),dir:JOB_DIRS.includes(pre?.direction)?pre.direction:'',want:pre?.want||null,project:String(pre?.project||'').trim().slice(0,120)};await qtOpen();return true}};
// 1C61: Ctrl S / ⌘ S saves the open quotation (the same as Save quotation)
document.addEventListener('keydown',e=>{if(!(e.ctrlKey||e.metaKey)||e.altKey||e.shiftKey||String(e.key).toLowerCase()!=='s')return;
 if(!doc||$('#quoteEditor')?.hidden)return;e.preventDefault();const b=document.getElementById('saveQuotation');if(b&&!b.disabled)b.click();else save()},true);
// 1C49: what this page shows, for the chat (Ollie) in the hub — the open quotation (its suppliers, fees and totals),
// or the library as searched. Plain data; the chat sends it with the question.
window.BMPageContext=function(){
 const st=x=>x==='Finalized'?'Approved & locked':x||'Preparing';
 if(doc&&!$('#quoteEditor').hidden){
  const sup=doc.suppliers.filter(x=>String(x.name||'').trim());
  const totals=sup.map(x=>{const v=tot(x);return {supplier:x.name,currency:'MYR',feesSubtotal:v.priced?round(v.subtotal):null,discount:amount(x.discount)||0,sst:v.sst||0,
   grandTotal:v.priced?round(v.gross):null,linesPriced:v.priced,linesNotApplicable:v.na||0,linesMissing:v.missing||0,complete:!!v.complete}});
  const priced=totals.filter(t=>t.grandTotal!=null);const low=priced.length>1?priced.reduce((a,b)=>b.grandTotal<a.grandTotal?b:a):null;
  const lines=[];
  for(const sec of doc.sections||[])for(const r of sec.rows||[]){if(lines.length>=60)break;
   lines.push({section:sec.name,fee:r.name||r.description||'',description:String(r.description||'').replace(/\s+/g,' ').slice(0,140),
    container:r.container||'',tonnage:r.tonnage||'',
    bids:sup.map(x=>{const b=r.bids&&r.bids[x.id];if(!b)return {supplier:x.name,quoted:false};if(b.notApplicable)return {supplier:x.name,notApplicable:true};
     const p=price(b,excelSum());return {supplier:x.name,rate:b.rate,qty:b.qty,uom:b.uom||'',fx:b.fx&&b.fx!=='1'?b.fx:undefined,amount:p}})})}
  const m=doc.meta||{};
  return {label:'Job '+(doc.quotationNumber||'(new)')+(m.project?' · '+m.project:''),facts:{page:'Jobs',openQuotation:{
   number:doc.quotationNumber||null,ref:'quote:'+doc.id,status:st(doc.managementDecision&&doc.managementDecision.status||doc.status),project:m.project||'',customer:m.customer||'',site:m.site||'',
   from:m.origin||'',to:m.destination||'',term:m.term||'',
   route:m.route&&m.route.km!=null?{km:m.route.km,mode:m.route.mode||'road',roadKm:m.route.roadKm??null,seaKm:m.route.seaKm??null,portFrom:m.route.portFrom||'',portTo:m.route.portTo||'',estimated:!!m.route.estimated}:null,
   cargo:String(m.cargo||'').slice(0,300),cbm:m.cbm||'',weight:m.weight||'',
   requestedBy:m.requestedBy||'',preparedBy:m.preparedBy||'',notes:String(m.notes||'').slice(0,400),unsavedChanges:!!dirty,
   trips:m.trips||'',
   suppliers:totals,lowestGrandTotal:low?{supplier:low.supplier,grandTotal:low.grandTotal}:null,
   // 1C83: fumigation & insurance — other suppliers, not in the comparison — and every supplier's total with them
   servicesOutsideComparison:Array.isArray(doc.services)&&doc.services.length?{lines:doc.services.slice(0,20).map(x=>({kind:x.kind||'',description:x.name||'',supplier:x.supplier||'',rate:x.rate||'',qty:x.qty||'',uom:x.uom||'',amount:svcAmount(x)})),
    total:svcTotal(),grandTotals:totals.map(t=>({supplier:t.supplier,grandTotal:t.grandTotal==null?null:round(t.grandTotal+svcTotal())}))}:null,
   feeLines:lines,feeLinesTotal:flatRows().length,workOrders:(LIB_WOS.get(doc.id)||[]).map(o=>({woNo:o.woNo,status:o.status}))}}};
 }
 const rows=libraryResults();const by=k=>items.filter(x=>(x.status||'Preparing')===k).length;
 return {label:'Job list',facts:{page:'Job list',search:$('#librarySearch').value.trim(),statusFilter:$('#libraryStatus').value||'all',
  shown:rows.length,counts:{all:items.length,preparing:by('Preparing'),managerReview:by('Manager Review'),waitingForInvoice:by('Manager Approved'),cooReview:by('COO Review'),approvedLocked:by('Finalized')},
  quotations:rows.slice(0,25).map(x=>({number:x.quotationNumber,ref:'quote:'+x.id,project:x.project||'',customer:x.customer||'',site:x.site||'',to:x.destination||'',status:st(x.status),
   suppliers:Number(x.suppliers)||0,distanceKm:x.distanceKm||null,updated:localDay(x.updatedAt),workOrders:(LIB_WOS.get(x.id)||[]).map(o=>o.woNo)}))}};
};
// 1C50: Duplicate and Delete are compact icon buttons (the words stay for screen readers and as tooltips)
const QA_ICON={copy:'<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="12" height="12" rx="2.5"/><path d="M16 8V6.5A2.5 2.5 0 0 0 13.5 4h-7A2.5 2.5 0 0 0 4 6.5v7A2.5 2.5 0 0 0 6.5 16H8"/></svg>',
 del:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 12a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-12M9 7V4.5h6V7"/></svg>'};
// 1C60: the list draws 40 quotations, then more on request (186 cards made a phone page ~40,000 px tall);
// a new search or status starts at 40 again
let LIB_LIMIT=40,LIB_KEY='';
function libraryMore(total,shown){let m=document.getElementById('libraryMore');
 if(!m){m=document.createElement('div');m.id='libraryMore';m.className='library-more';$('.library-list-scroller')?.after(m);
  m.addEventListener('click',e=>{const b=e.target.closest('[data-more]');if(!b)return;LIB_LIMIT=b.dataset.more==='all'?1e9:LIB_LIMIT+40;renderLibrary()})}
 const left=total-shown;m.hidden=left<=0;
 if(left>0)m.innerHTML=`<span>Showing ${nfmt(shown)} of ${nfmt(total)}</span><button type="button" data-more="40">Show ${Math.min(40,left)} more</button>${left>40?`<button type="button" class="ghost" data-more="all">Show all ${nfmt(total)}</button>`:''}`;}
function renderLibrary(){try{if(!$('#quoteLibrary').hidden)paintLibDir(libraryResults(true))}catch(_){}
const all=libraryResults();
const key=$('#librarySearch').value.trim()+'|'+$('#libraryStatus').value+'|'+LIB_DIR;if(key!==LIB_KEY){LIB_KEY=key;LIB_LIMIT=40}
const results=all.slice(0,LIB_LIMIT);libraryMore(all.length,results.length);
$('#libraryCount').textContent=`${nfmt(all.length)} job${all.length===1?'':'s'}`;renderUnderstood();renderJobDash(all);
$('#quotationList').innerHTML=results.map(x=>{
 const d=x.updatedAt?new Date(x.updatedAt):null;
 const updated=d&&!Number.isNaN(d.getTime())?d.toLocaleDateString('en-GB'):'—';
 const suppliers=Number(x.suppliers)||0, sections=Number(x.sections)||0;
 return `<tr class="quotation-list-row">
 <td class="quotation-number"><strong>${esc(x.quotationNumber||'Pending')}</strong><span class="lib-dirtag ${jobDir(x).toLowerCase()}">${jobDir(x)}</span></td>
 <td class="quotation-project"><strong title="${esc(x.project||'Untitled job')}">${esc(x.project||'Untitled job')}</strong>${(()=>{const info=LIB_INFO.get(x.id);if(!info)return '<small>&nbsp;</small>'+libChips(x,null);const eq=(info.equipment||[]).filter((t,i,L)=>!L.some(o=>o!==t&&o.toLowerCase().endsWith(' '+t.toLowerCase()))).slice(0,4).map(t=>`<span class="lib-tag">${esc(t)}</span>`).join('');const sup=(info.suppliers||[]).map(s=>s.name).filter(Boolean).join(' · ');return `<small class="lib-meta">${eq}<span class="lib-sup" title="${esc(sup)}">${esc(sup||'No supplier names yet')}</span></small>`+libChips(x,info)})()}</td>
 <td class="quotation-customer"><span${x.customer?'':' class="q-none"'}>${esc(x.customer||({Import:'No shipper yet',Local:'No receiver yet'}[jobDir(x)]||'No customer yet'))}</span><small>${x.site?`<b class="q-site" title="Site">${esc(x.site)}</b> · `:''}${jobDir(x)!=='Export'?`${esc(x.origin||'No origin yet')} → `:''}${esc(x.destination||'No destination yet')}</small></td>
 <td class="quotation-numeric">${suppliers}</td>
 <td><div class="q-status-cell"><span class="quotation-status status-${esc(String(x.status||'Preparing').toLowerCase().replaceAll(' ','-'))}">${esc(x.status==='Finalized'?'Approved & locked':x.returned?'Sent back':['Manager Review','COO Review'].includes(x.status)?'With the manager':x.status||'Preparing')}</span>${window.BMReview?BMReview.badge(x,{pending:notReviewed(x)}):x.cooReviewed?`<span class="quotation-status status-coo-reviewed" title="Reviewed by ${esc(x.cooReviewedBy||'the COO')}">✓ Reviewed</span>`:''}${(LIB_WOS.get(x.id)||[]).map(o=>{const w=o.status==='Issued'?(o.signed?'signed':'issued'):String(o.status||'').toLowerCase();   // 1C75: where its work order has got to — a click opens it
  return `<span role="button" tabindex="0" class="quotation-status status-wo wo-${esc(w)}" data-wo-chip="${esc(o.id)}" title="Open work order ${esc(o.woNo)} · ${esc(o.status)}${o.signed?' · signed':''} · ${esc(o.supplier||'')}">${esc(o.woNo)}<small>${esc(w)}</small></span>`}).join('')}${invoiceChip(x)}</div></td>
 <td class="quotation-date"><strong>${esc(x.createdBy||'Legacy: not recorded')}</strong></td>
 <td class="quotation-date"><span>${esc(updated)}</span><small>by ${esc(x.updatedBy||'Legacy: not recorded')}</small></td>
 <td class="quotation-actions"><div class="quotation-row-actions"><button type="button" class="primary" data-open="${esc(x.id)}" aria-label="Open or edit ${esc(x.project||'Untitled job')}">Open</button><button type="button" class="qa-icon" data-copy="${esc(x.id)}" title="Duplicate" aria-label="Duplicate ${esc(x.project||'Untitled job')}">${QA_ICON.copy}<span class="qa-l">Duplicate</span></button><button type="button" class="danger qa-icon" data-del="${esc(x.id)}" title="Delete" aria-label="Delete ${esc(x.project||'Untitled job')}" hidden>${QA_ICON.del}<span class="qa-l">Delete</span></button></div></td>
 </tr>`;
 }).join('');

 $$('#quotationList [data-del]').forEach(button=>{
  const yes=mayDelete(items.find(x=>x.id===button.dataset.del));button.hidden=!yes;button.disabled=!yes;
  if(deletingQuotationIds.has(button.dataset.del)){
   const row=button.closest('tr');row.setAttribute('aria-busy','true');button.textContent='Deleting…';
   row.querySelectorAll('button').forEach(action=>action.disabled=true);
  }
 });
$('#libraryEmpty').hidden=all.length>0;$('#libraryEmpty').textContent=LIB_DIR&&items.length&&!items.some(x=>jobDir(x)===LIB_DIR)?`No ${LIB_DIR.toLowerCase()} job yet. Click Create Job to start one.`:items.length?'No matching jobs.':'No jobs yet. Click Create Job to start with a blank worksheet.';}
// V93A: show immediate feedback while the new record is committed to PostgreSQL.
/** 1D48 (asked): each person deletes only the jobs he created himself, an administrator any. The server checks the same (quotation_board.why_not_delete) */
function mayDelete(x){const me=window.BM_ME;if(!x||!me||window.BM_QUOTATION_CAN_DELETE!==true)return false;if(me.role==='admin')return true;
 const mine=x.createdById?String(x.createdById)===me.id:!!me.username&&String(x.createdBy||'').trim().toLowerCase()===me.username;return mine&&(x.status!=='Finalized'||me.role==='manager'||me.role==='coo')}
window.bmMayDelete=id=>mayDelete(items.find(x=>x.id===id));
let creatingQuotation=false;
async function create(){
 if(!online)return toast('No connection to the server yet — try again in a moment');
 if(creatingQuotation)return;
 creatingQuotation=true;
 const btn=$('#createQuotation'),originalText=btn.textContent;
 btn.disabled=true;btn.textContent='Creating…';btn.setAttribute('aria-busy','true');
 // Give the browser one paint before awaiting authentication/network/database work.
 await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
 const d=docFactory();
 try{
  const created=await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});
  d._dbRevision=created.updatedAt;d.quotationNumber=created.quotationNumber;openEditor(d);
 }catch(e){toast(e.message)}
 finally{creatingQuotation=false;btn.disabled=false;btn.textContent=originalText;btn.removeAttribute('aria-busy')}
}
async function openById(id){try{if(doc&&dirty&&doc.id!==id&&!$('#quoteEditor').hidden)await save();   // 1D21: what was typed in the job on screen is saved before another one takes its place (an Approvals notice, a link)
 const result=await api('/'+encodeURIComponent(id));openEditor(result.quotation)}catch(e){toast(e.message)}}
function toInputDate(value){const v=String(value||'').trim();const m=v.match(/^(\d{2})[\/.-](\d{2})[\/.-](\d{4})$/);return m?`${m[3]}-${m[2]}-${m[1]}`:v;}
const localDay=v=>{const s=String(v||'');if(!/T\d\d:/.test(s))return s.slice(0,10);const t=new Date(s);return isNaN(t)?s.slice(0,10):`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`};   // 1D21: the day here — the kept time is UTC, so before 8 am it said yesterday
function displayQuoteDate(value){const v=String(value||'').trim();const m=v.match(/^(\d{4})-(\d{2})-(\d{2})$/);return m?`${m[3]}/${m[2]}/${m[1]}`:v;}
const editableProjectText=new Set(['cargo','notes']);
function syncProjectInputs(meta){
 if(window.BMProject)BMProject.attach($('[data-meta="project"]'),{quotes:true});   // 1D44: part of a number lists the projects · 1D63 (asked): those with a quotation
 for(const input of $$('[data-meta]')){
  const field=input.dataset.meta;
  const value=editableProjectText.has(field)&&meta.enteredProjectText?.[field]!==true?'':meta[field]??'';
  input.value=input.type==='date'?toInputDate(value):value;
 }
}
function supplementMp0815Header(d){
 // Fill only independently documented blank header fields for the user's existing Q-02.
 // Never change any fee, supplier bid, workflow status, or nonblank user-entered field.
 if(!['Q-02','J-02'].includes(d?.quotationNumber)||String(d?.meta?.project||'').trim().toUpperCase()!=='MP0815'||['Finalized','Approved'].includes(d.managementDecision?.status))return false;
 let updated=false;
 const known={date:'2026-09-03',customer:'RETUS POM SIBU',destination:'RETUS POM SIBU',term:'DOOR TO DOOR',requestedBy:'DVEN',cbm:'407.630',weight:'163188',cargo:'Door-to-door shipment to RETUS POM SIBU. Equipment is supplier-specific; refer to the equipment plans below.',notes:'Original MP0815 source (03/09/2026), pages 1–3. Aftersales shipping budget: RM250,000.00. Proposed / Approved signature fields on source are blank; final approval must follow the application workflow.'};
 for(const [key,value] of Object.entries(known))if(d.meta.enteredProjectText?.[key]!==true&&!String(d.meta?.[key]??'').trim()){d.meta[key]=value;updated=true;}
 if(/^\d{2}[\/.-]\d{2}[\/.-]\d{4}$/.test(String(d.meta.date||''))){d.meta.date=toInputDate(d.meta.date);updated=true;}
 return updated;
}
// ── 1C64: one lorry, several jobs — and several drops (bm_jobs.js, the same as Request and Deliveries). Each supplier's
// total is shown shared between the jobs (projects), by weight, volume, weight × distance or the % typed.
let qxJobsEd=null,qxStopsEd=null,qxRouteTurn=0;
const qxNamed=()=>((doc&&doc.meta.stops)||[]).filter(x=>String(x.name||'').trim());
function initQxJobs(d){
 qxJobsEd=qxStopsEd=null;const J=window.BMJobs,jb=$('#qxJobs'),sb=$('#qxStops');if(!J||!jb||!sb||!d)return;
 const m=d.meta,locked=['Finalized','Approved'].includes(d.managementDecision?.status);m.jobs=m.jobs||[];m.stops=m.stops||[];
 // 1C67: a locked quotation with one job and no drops has nothing to show here — the empty box is hidden
 const jp=$('#qxJobsPanel');if(jp)jp.hidden=m.jobs.length<2&&!m.stops.length;   // 1C69: hidden unless the job already has them
 const sig=l=>(l||[]).map(x=>x.geo?x.geo.lat+','+x.geo.lon:'-').join('|');let last=sig(m.stops);
 qxStopsEd=J.stopsEditor(sb,{stops:m.stops,toName:m.destination||'',readOnly:locked,onChange:list=>{m.stops=list;qxJobsEd&&qxJobsEd.set({stops:qxNamed()});changed();const n=sig(list);if(n!==last){last=n;qxDropKm()}}});
 qxJobsEd=J.editor(jb,{jobs:m.jobs,stops:qxNamed(),split:m.split||'auto',totalKm:m.route&&m.route.km,toName:m.destination||'',readOnly:locked,title:'Jobs on this trip',
  hint:'Two projects on one lorry, or a lorry that unloads at more than one place: list each job — every supplier\'s total below is shared between them.',
  firstJob:()=>({project:m.project||'',customer:m.customer||'',cargo:m.cargo||'',weightKg:qxNum(m.weight),cbm:qxNum(m.cbm)}),
  onChange:({jobs,split})=>{m.jobs=jobs;m.split=split;changed();renderTotals()}});
 qxDropKm()}
const qxNum=v=>{const x=parseFloat(String(v??'').replace(/,/g,''));return isFinite(x)?x:null};
async function qxDropKm(){const P=window.BMPlaces,m=doc&&doc.meta;if(!P||!m||!window.BMJobs||!m.originGeo||!m.destinationGeo||!qxNamed().length)return;const turn=++qxRouteTurn;
 try{const r=await BMJobs.routeThrough(P,m.originGeo,m.stops,m.destinationGeo,{from:m.origin,to:m.destination});if(turn!==qxRouteTurn)return;
  qxStopsEd&&qxStopsEd.setKm(Object.fromEntries(m.stops.map(x=>[x.id,x.km])));qxJobsEd&&qxJobsEd.set({stops:qxNamed(),totalKm:r.km});m.tripKm=r.km;renderTotals()}catch(_){}}
/** the share of one supplier's total for each job — '' when there is one job */
function qxSplitHtml(gross){const m=doc&&doc.meta;if(!window.BMJobs||!m||!(m.jobs||[]).length||m.jobs.length<2||gross==null)return '';
 const sh=BMJobs.shares(m.jobs,qxNamed(),m.split,m.tripKm||(m.route&&m.route.km));if(!sh.ok)return `<br><span class="qx-split bad">Shares do not add up to 100 % — see Jobs on this trip</span>`;
 const rm=BMJobs.splitAmount(gross,sh.shares);
 return `<br><span class="qx-split" title="Shared ${esc(sh.label)}">${m.jobs.map(j=>`<span class="qx-sj"><em>${esc(j.project||j.wo||j.doNo||'Job')}</em> RM ${MONEY(rm[j.id])} <small>(${sh.shares[j.id]} %)</small></span>`).join(' · ')}</span>`}
// 1C53: a quotation made from a request (Request → Create quotation) links back to it
function fromTripLink(d){const el=document.getElementById('editorFromTrip');if(!el)return;const tid=d&&d.meta&&d.meta.tripId;
 const no=(String((d&&d.meta&&d.meta.notes)||'').match(/From trip (T-\d+)/)||[])[1]||'';
 let ok=false;try{ok=!!(window.parent&&window.parent!==window&&window.parent.BMRequestView&&window.parent.BMRequestView.openRequest)}catch(_){}
 el.hidden=!(tid&&ok);el.innerHTML=tid&&ok?`<button type="button" class="from-trip-link" data-trip-open="${esc(tid)}" title="Open the request this job was made from">FROM REQUEST ${esc(no)} ↗</button>`:'';}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-trip-open]');if(!b)return;
 try{const P=window.parent;P.BMRequestView.show();P.BMRequestView.openRequest(b.dataset.tripOpen)}catch(_){}});
// 1D31: the address follows the job on the page — after Duplicate, a refresh opened the old job again
function addressOf(d){try{if(d&&d.id&&/^#quote=/.test(location.hash)&&!location.hash.startsWith('#quote='+d.id))history.replaceState(history.state,'','#quote='+d.id)}catch(_){}}
/* 1D34 · a price in USD of its quotation that never came into this job (nobody had typed the exchange rate): said above the table, and one
   click opens Map supplier quote with that quotation and that supplier chosen */
let LEFT=[];
async function loadLeftOut(d,again){if(!again){LEFT=[];paintLeftOut()}const has=(d.sections||[]).some(s=>(s.rows||[]).some(r=>Object.values(r.bids||{}).some(b=>b&&b.quote&&b.quote.src==='qr')));if(!has||!d._dbRevision&&!d.updatedAt)return;
 try{const r=await fetch('/api/quotation-board/'+encodeURIComponent(d.id)+'/left-out',{credentials:'same-origin',cache:'no-store'});if(!r.ok)return;const j=await r.json();if(!doc||doc.id!==d.id)return;LEFT=j.leftOut||[];paintLeftOut()}catch(_){}}
function paintLeftOut(){const el=$('#qxLeftOut');if(!el)return;const L=LEFT.filter(x=>doc&&doc.suppliers.some(s=>s.id===x.supplierId));el.hidden=!L.length;if(!L.length){el.innerHTML='';return}
 const can=!cantEdit();
 el.innerHTML=L.map((x,i)=>`<div><p><b>${esc(x.supplier)}: ${x.fees.length===1?'a price is':x.fees.length+' prices are'} not in this job.</b> ${x.fees.slice(0,4).map(f=>`${esc(f.type)} ${esc(f.currency)} ${MONEY(Number(f.rate))}`).join(', ')}${x.fees.length>4?' …':''} of ${esc(x.ref)}. Nobody typed the exchange rate, so it was left out and the total is too low.</p>${can?`<button type="button" data-leftout="${i}">Put ${x.fees.length===1?'it':'them'} in</button>`:''}</div>`).join('')}
document.addEventListener('click',async e=>{const b=e.target.closest?.('[data-leftout]');if(!b)return;const x=LEFT.filter(x=>doc&&doc.suppliers.some(s=>s.id===x.supplierId))[+b.dataset.leftout];if(!x)return;b.disabled=true;
 try{await qaOpen();for(let n=0;n<60&&!QA.records;n++)await new Promise(r=>setTimeout(r,150));
  let rec=(QA.records||[]).find(r=>r.id===x.recordId);if(!rec){const j=await api('/../quote-records');rec=(j.records||[]).find(r=>r.id===x.recordId)}
  if(!rec){toast('That quotation is not in Quote Data any more. Type the price in the table.');return}
  qaUseRecord(rec,true);const keys=new Set(x.fees.map(f=>f.type+'|'+Number(f.rate)));QA.lines.forEach(l=>{l.docUse=keys.has(l.description+'|'+Number(l.rate))});
  QA.targetManual=true;$('#qaTarget').value=x.supplierId;$('#qaTarget').dispatchEvent(new Event('change',{bubbles:true}));QA.lines.forEach(l=>{l.docUse=keys.has(l.description+'|'+Number(l.rate))});qaBuildPlan(false);qaRender();
  setTimeout(()=>{const f=document.querySelector('#quoteAligner [data-qa-fx], [data-qa-fx]');if(f){f.scrollIntoView({block:'center'});f.focus();f.select?.()}},250)}
 catch(err){toast(err.message)}finally{b.disabled=false}});
/* 1D41 · the job page: quotations of this project number that are not in the job yet. 1D45: and those that go to the same place, one line until it is clicked */
const pjqOfDoc=d=>{const m=d&&d.meta||{},t=v=>String(v||'').trim();return {project:t(m.project).length>=3?t(m.project):'',origin:t(m.origin),destination:t(m.destination),customer:t(m.customer),site:t(m.site)}};
async function pjqPaint(fresh){const el=$('#qxPjq'),LP=window.BMJobLorryPick;if(!el)return;el.hidden=true;const d=doc,j=pjqOfDoc(d),k=JSON.stringify(j);if(!LP||!LP.jobRecs||!(j.project||j.destination||j.customer||j.site)||cantEdit())return;
 try{await LP.load(fresh===true||LP.age()>60000)}catch(_){return}if(doc!==d||JSON.stringify(pjqOfDoc(d))!==k||cantEdit())return;
 const has=new Set((d.sections||[]).flatMap(s=>(s.rows||[]).flatMap(r=>Object.values(r.bids||{}).map(b=>b&&b.quote&&b.quote.src==='qr'?b.quote.id:''))));
 const J=LP.jobRecs(j),dir=jobDir(d.meta),free=L=>L.filter(x=>x.st!=='expired'&&!has.has(x.r.paperId||x.r.id)),N={own:free(J.own),same:free(J.same).filter(x=>(LP.jobWay(x.r)||dir)===dir),near:[]};el.hidden=!pjqAll(N).length;if(pjqPaint.d!==d.id){pjqPaint.d=d.id;pjqPaint.more={}}
 // 1D47: a job by road: which lorry, which haulier, how much
 if(pjqAll(N).length&&jobDir(d.meta)==='Local'&&window.BMLorryBoard){const V=pjqAll(N).filter(x=>x.st==='valid'&&(x.r.mode==='Land'||!x.r.mode)).slice(0,12),B=BMLorryBoard.build(V.map(x=>({r:x.r,say:x.k==='project'?'':x.k!=='trip'&&x.say||(pjqNo(x.r)&&pjqNo(x.r)!==pjqNo({project:j.project})?`quoted for ${pjqNo(x.r)}`:'')})),{normSup:LP.normSup}),seen=B.sups.flatMap(s=>s.papers),mine=seen.filter(x=>N.own.some(o=>o.r===x.r)).length,shut=has.size>0&&!has.has('')||has.size>1;if(B.rows.length){const open=!shut||(pjqPaint.more||{}).lb,say=mine?`${pjqMany(mine)}${j.project?' for '+pjqNo({project:j.project}):''} not in this job${seen.length>mine?`, and ${seen.length-mine} more to the same place`:''}`:`${pjqMany(seen.length).replace('quotation','more quotation')} to the same place`;el.innerHTML=(shut?`<div class="qt-pjq-more"><button type="button" data-pjq-more="lb" aria-expanded="${!!open}">${esc(say)} <span aria-hidden="true">${open?'▾':'▸'}</span></button></div>`:'')+(!open?'':BMLorryBoard.html(B,{lorries:new Map(),off:new Set()},{pick:false,esc,money:MONEY,doc:lbDoc,when:lbWhen,open:true,max:LP.MAX,title:'Lorry prices not in this job yet',act:r=>`<button type="button" class="lb-a lb-put" data-pjq-map="${esc(LP.paperId(r.id))}">Put in this job</button>`}));return}}
 el.innerHTML=pjqAll(N).length?pjqPanel(j,N,{map:1,button:'',more:pjqPaint.more,shut:!N.own.length}):''}
// a quotation saved in Quote Data meanwhile comes up when the job is looked at again
if(window.IntersectionObserver)new IntersectionObserver(L=>{if(L.some(x=>x.isIntersecting)&&doc&&!$('#quoteEditor').hidden&&(window.BMJobLorryPick?.age?.()||0)>20000)pjqPaint(true)}).observe($('#projectPanel'));
document.addEventListener('click',e=>{const m=e.target.closest?.('#qxPjq [data-pjq-more]');if(!m)return;const k=m.dataset.pjqMore;pjqPaint.more={...(pjqPaint.more||{}),[k]:!(pjqPaint.more||{})[k]};pjqPaint().then(()=>$('#qxPjq')?.querySelector(`[data-pjq-more="${k}"]`)?.focus())});
document.addEventListener('click',async e=>{const b=e.target.closest?.('[data-pjq-map]');if(!b||!doc)return;b.disabled=true;
 try{await qaOpen();for(let n=0;n<60&&!QA.records;n++)await new Promise(r=>setTimeout(r,150));const rec=(QA.records||[]).find(r=>r.id===b.dataset.pjqMap);if(rec)qaUseRecord(rec)}catch(err){toast(err.message)}finally{b.disabled=false}});
function openEditor(d){setTimeout(()=>loadLeftOut(d),900);setTimeout(()=>pjqPaint(),700);addressOf(d);try{SV.base=svContent(d);SV.tries=[];SV.fails=0;clearTimeout(SV.retry)}catch(_){}try{$('#finalSupplierSelect').dataset.picked='';$('#finalPickSaid').dataset.open=''}catch(_){}reconciliationMarks=[];linkedInvoiceRequest=null;renderLinkedInvoices(linkedInvoiceMessage('Loading linked invoices…'));reorderMode=false;setWorksheetExpanded(false);const supplemented=supplementMp0815Header(d);doc=d;dirty=false;$('#quoteLibrary').hidden=true;$('#quoteEditor').hidden=false;$('#editorTitle').textContent=d.meta.project||'New Job';$('#editorQuoteNumber').textContent=d.quotationNumber||'NEW JOB';fromTripLink(d);syncProjectInputs(d.meta);initQxJobs(d);renderSupplierBar();$('#showFxColumn').checked=!!d.meta.showFx||d.sections.some(section=>section.rows.some(row=>Object.values(row.bids||{}).some(b=>b.fx&&Number(b.fx)!==1)));doc.meta.showFx=$('#showFxColumn').checked;renderSections();renderTotals();refreshManagementStatus();refreshHistoryChoices();refreshWorkflow();applyFeeSearch();refreshReconciliationMarks();try{HG.key='';setTimeout(renderHistoryGraph,0)}catch(_){}status('Saved in database',true);try{svOffer(d)}catch(_){}if(supplemented)changed();window.scrollTo({top:0,behavior:'instant'});}
function changed(){if(cantEdit())return;sstAlong();revision++;dirty=true;refreshWorkflow();status('Saving…');clearTimeout(SV.keep);SV.keep=setTimeout(svDraftKeep,300);clearTimeout(saveTimer);saveTimer=setTimeout(()=>save(),900)}
async function save(){if(!doc)return false;if(busy){if(!saveTimer)saveTimer=setTimeout(()=>{saveTimer=null;save()},400);return false;}clearTimeout(saveTimer);saveTimer=null;clearTimeout(SV.retry);busy=true;const at=revision;doc.totals=qxTotalsSummary();const snapshot=JSON.stringify(doc);try{const saved=await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:snapshot});refreshPresetLists(saved.presets);doc._dbRevision=saved.updatedAt;if(LEFT.length)setTimeout(()=>doc&&loadLeftOut(doc,true),200);if(saved.quotationNumber){doc.quotationNumber=saved.quotationNumber;$('#editorQuoteNumber').textContent=saved.quotationNumber;}if(saved.status&&doc.managementDecision?.status!==saved.status){doc.managementDecision={status:saved.status};doc.status=saved.status;refreshManagementStatus();}SV.base=svContent(JSON.parse(snapshot));SV.fails=0;SV.tries=[];if(at===revision){dirty=false;svDraftDrop(doc.id);status('Saved in database',true)}else{dirty=true;status('Saving newer changes…');saveTimer=setTimeout(()=>{saveTimer=null;save()},250)}return true;}catch(e){dirty=true;if(!e.status||e.status>=500)SV.tries=[...SV.tries.slice(-3),svContent(JSON.parse(snapshot))];svDraftKeep();return await svFailed(e,at);}finally{busy=false;}}
/* 1C65 · safe autosave. Every change is also kept on this computer until the database has it (a closed browser or a
   dropped connection loses nothing); a failed save is tried again by itself; when someone else saved the quotation in
   the meantime, a review or an approval is merged without asking, and only a real change by another person asks
   which version to keep (the other one is downloaded as a file). */
const SV={base:'',fails:0,retry:0,asking:false,tries:[]};   // tries: what was sent and got no answer — the server may have it all the same
const SV_SERVER=['_dbRevision','updatedAt','updatedBy','updatedByUserId','managementDecision','decisionHistory','reviews','cooReview','cooReviewed','cooReviewedAt','cooReviewedBy','cooReviewedRole','selectedSupplierId','finalizedAt','status','quotationNumber','createdAt','createdBy','createdByUserId','excelSource','totals','approvals','requestedQuotationNumber'];
function svContent(d){const o={};for(const k of Object.keys(d||{}).sort())if(!SV_SERVER.includes(k))o[k]=d[k];return JSON.stringify(o)}
const svKey=id=>'bm-qdraft-'+id;
function svDraftKeep(){if(!doc||!doc.id)return;try{localStorage.setItem(svKey(doc.id),JSON.stringify({at:new Date().toISOString(),rev:doc._dbRevision||'',number:doc.quotationNumber||'',doc}))}catch(_){try{const lite=structuredClone(doc);for(const sec of lite.sections||[])for(const r of sec.rows||[])r.images=[];localStorage.setItem(svKey(doc.id),JSON.stringify({at:new Date().toISOString(),rev:doc._dbRevision||'',number:doc.quotationNumber||'',doc:lite,noImages:true}))}catch(__){}}}
function svDraftDrop(id){try{localStorage.removeItem(svKey(id))}catch(_){}}
function svDraftOf(id){try{return JSON.parse(localStorage.getItem(svKey(id))||'null')}catch(_){return null}}
function svBackupFile(d,tag){try{const blob=new Blob([JSON.stringify(d,null,1)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=`${d.quotationNumber||'quotation'}_${tag}_${new Date().toISOString().slice(0,16).replace(/[:T]/g,'-')}.json`;document.body.append(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},2000)}catch(_){}}
async function svFailed(e,at){
 const id=doc&&doc.id;if(!id)return false;
 if(e.status===409&&/another session/i.test(e.message||''))return await svConflict(at);
 if(e.status===409&&/was deleted by/i.test(e.message||''))return await svDeleted(e.message);   // 1C99
 // 1D21: also when it went to the manager meanwhile, or the server refuses the person's role first (403): the page went on as if it could be changed
 if((e.status===409||e.status===403)&&/locked|Finalized|with the (?:manager|COO)|waits for the invoice/i.test(e.message||'')){
  try{const r=await api('/'+encodeURIComponent(id));if(doc&&doc.id===id){svBackupFile(doc,'my-unsaved-copy');svDraftDrop(id);openEditor(r.quotation);toast((/Final|Approved/.test(r.quotation.managementDecision?.status||'')?'This job was approved and locked meanwhile — it is shown as approved.':'This job went to the manager meanwhile, so it cannot be changed now.')+' Your unsaved changes were downloaded as a file.')}}catch(_){}
  return false}
 if(e.offline||!e.status||e.status>=500||e.status===429){
  SV.fails++;const wait=[3,8,20,45,60][Math.min(SV.fails-1,4)];
  status(`Not saved yet — trying again in ${wait} s · your changes are kept on this computer`);
  clearTimeout(SV.retry);SV.retry=setTimeout(()=>{if(doc&&doc.id===id&&dirty)save()},wait*1000);return false}
 status('Not saved: '+e.message);toast('Job not saved: '+e.message+' — your changes are kept on this computer.');return false}
async function svConflict(at){
 const id=doc.id;let latest;
 try{latest=(await api('/'+encodeURIComponent(id))).quotation}catch(e){status('Not saved — the newer version could not be read');return false}
 if(!doc||doc.id!==id)return false;
 // someone only reviewed / approved / sent it on — nothing of the content changed: take their workflow, keep my edits
 // 1D21: or it is what this page sent itself, and only the answer was lost ("Someone else changed this job" was said of the person's own save)
 if(svContent(latest)===SV.base||svContent(latest)===svContent(doc)||SV.tries.includes(svContent(latest))){
  for(const k of SV_SERVER)if(k!=='excelSource'&&k!=='totals'){if(k in latest)doc[k]=latest[k];else delete doc[k]}
  refreshManagementStatus();refreshWorkflow();
  if(String(latest.status||latest.managementDecision?.status||'')==='Finalized'){svDraftDrop(id);openEditor(latest);toast('Approved and locked meanwhile — shown as approved.');return false}
  busy=false;setTimeout(()=>save(),0);return true}
 if(SV.asking)return false;SV.asking=true;
 const who=latest.updatedBy||'Someone else',when=(()=>{const d=new Date(latest.updatedAt||'');return Number.isNaN(d.getTime())?'':d.toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})})();
 const choice=await svAsk(who,when);SV.asking=false;
 if(!doc||doc.id!==id)return false;
 if(choice==='mine'){doc._dbRevision=latest._dbRevision;for(const k of ['managementDecision','decisionHistory','reviews','cooReview','selectedSupplierId','finalizedAt','status'])if(k in latest)doc[k]=latest[k];svBackupFile(latest,'their-version');busy=false;setTimeout(()=>save(),0);toast('Your version is kept — theirs was downloaded as a file.');return true}
 svBackupFile(doc,'my-unsaved-copy');svDraftDrop(id);dirty=false;openEditor(latest);toast(`${who}'s version is shown — your copy was downloaded as a file.`);return false}
function svAsk(who,when){return new Promise(res=>{const d=document.createElement('dialog');d.className='qx-sv-ask';
 d.innerHTML=`<form method="dialog"><h3>Someone else changed this job</h3><p><b>${esc(who)}</b> saved it at ${esc(when)} while you were editing it. Which version should stay?</p>
  <div class="qx-sv-acts"><button value="mine" class="primary">Keep my version</button><button value="theirs">Show their version</button></div>
  <small>The version you do not keep is downloaded as a file, so nothing is lost.</small></form>`;
 document.body.append(d);d.addEventListener('close',()=>{const v=d.returnValue==='mine'?'mine':'theirs';d.remove();res(v)});try{d.showModal()}catch(_){d.setAttribute('open','')}})}
// 1C99: the job was deleted while it was open here — ask, never bring it back silently
async function svDeleted(why){
 if(SV.asking)return false;SV.asking=true;const id=doc.id;
 const keep=await new Promise(res=>{const d=document.createElement('dialog');d.className='qx-sv-ask';
  d.innerHTML=`<form method="dialog"><h3>This job was deleted</h3><p>${esc(why)} Your copy is still open here.</p><div class="qx-sv-acts"><button value="keep">Keep my copy as a new job</button><button value="close" class="primary">Close it</button></div>
  <small>Closing downloads your copy as a file, so nothing is lost.</small></form>`;
  document.body.append(d);d.addEventListener('close',()=>{const v=d.returnValue==='keep';d.remove();res(v)});try{d.showModal()}catch(_){d.setAttribute('open','')}});
 SV.asking=false;if(!doc||doc.id!==id)return false;
 if(!keep){svBackupFile(doc,'my-copy');svDraftDrop(id);dirty=false;showLibrary();toast('Closed — your copy was downloaded as a file.');return false}
 svDraftDrop(id);const copy=structuredClone(doc);copy.id=uuid();for(const k of SV_SERVER)delete copy[k];copy.status='Preparing';copy.managementDecision={status:'Preparing'};copy.decisionHistory=[];
 openEditor(copy);changed();busy=false;setTimeout(()=>save(),0);toast('Kept as a new job, with a new number.');return true}
/* when the quotation is opened: changes kept on this computer that never reached the database */
function svOffer(d){const id=d&&d.id;if(!id)return;const k=svDraftOf(id);const host=$('#qxDraftBanner');
 // 1C67: an approved (locked) quotation cannot take old unsaved edits any more — they are dropped, not offered
 const lockedNow=['Finalized','Approved','Manager Approved'].includes(d.managementDecision?.status)||!!d.finalizedAt;
 if(!k||!k.doc||lockedNow||svContent(k.doc)===svContent(d)){svDraftDrop(id);if(host)host.hidden=true;return}
 let el=host;if(!el){el=document.createElement('div');el.id='qxDraftBanner';el.className='qx-draft-banner';el.setAttribute('role','status');$('#quoteEditor').prepend(el)}
 el.hidden=false;el.innerHTML=`<span><b>Unsaved changes found on this computer</b> — from ${esc((()=>{const d=new Date(k.at||'');return Number.isNaN(d.getTime())?'':d.toLocaleString('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})})())}${k.noImages?' (without the photos)':''}. They never reached the database.</span>
  <button type="button" class="primary" data-sv="restore">Restore my changes</button><button type="button" data-sv="drop">Discard them</button>`}
document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-sv]');if(!b||!doc)return;const k=svDraftOf(doc.id);const el=$('#qxDraftBanner');
 if(b.dataset.sv==='restore'&&k&&k.doc){const keep={};for(const f of SV_SERVER)if(f in doc)keep[f]=doc[f];const next=Object.assign(structuredClone(k.doc),keep);
  if(k.noImages)for(const sec of next.sections||[])for(const r of sec.rows||[]){const old=(doc.sections||[]).flatMap(x=>x.rows||[]).find(x=>x.id===r.id);if(old)r.images=old.images||[]}
  openEditor(next);changed();toast('Your changes are back — saving them now.')}
 else if(b.dataset.sv==='drop'){svDraftDrop(doc.id);toast('Discarded.')}
 if(el)el.hidden=true});
window.addEventListener('online',()=>{if(doc&&dirty){clearTimeout(SV.retry);save()}});
// V157A: quotations imported from Excel add the unrounded line amounts like Excel does
// (meta.lineRounding==='excel'); every other quotation keeps rounding each line.
const excelSum=()=>doc?.meta?.lineRounding==='excel';
function price(b,exact){if(!b||b.notApplicable)return null;const parsed=rateAmount(b.rate),qty=amount(b.qty),fx=amount(b.fx||'1');if(!parsed||qty===null||fx===null||parsed.value<0||qty<=0||fx<=0||!String(b.uom||'').trim())return null;if(parsed.currency!=='MYR'&&parsed.currency!=='RM'&&!(fx>1))return null;return exact?parsed.value*qty*fx:round(parsed.value*qty*fx)}
// 1C99: a rate that does not count yet says what it is waiting for — it was only a dash, and the supplier stayed "Not quoted"
function waitsFor(b){if(!b||b.notApplicable||!String(b.rate??'').trim())return '';const r=rateAmount(b.rate);
 if(!r||r.value<0)return /[a-z]{3}/i.test(String(b.rate))?'':'check the rate';                      // "TBA", "at cost", "included" are answers, not mistakes
 const q=amount(b.qty);if(q===null||q<=0)return 'needs QTY';if(!String(b.uom||'').trim())return 'needs UOM';
 return r.currency!=='MYR'&&r.currency!=='RM'&&!(amount(b.fx||'1')>1)?'needs Ex Rate':''}
function pendingCell(b){if(b&&b.notApplicable)return '<span class="pending na" title="Not applicable: this supplier does not charge it, or it is in another price">N/A</span>';   // 1D32: it looked like a price still missing
 const w=waitsFor(b);return w?`<span class="pending waits" title="This rate is not in the total yet: it ${esc(w.replace(/^needs/,'still needs its').replace(/^check the rate/,'is not a number'))}">${esc(w)}</span>`:'<span class="pending">—</span>'}
function flatRows(){return doc.sections.flatMap(sec=>sec.rows.map(r=>({sec,r})))}
// V70A: tax applies to an explicit quotation or section base; do not
// silently assume every supplier line is subject to SST.
function taxBasis(s){
 const selected=String(s.taxBasis||'subtotal');
 if(selected.startsWith('section:')){
  const id=selected.slice(8), section=doc.sections.find(x=>x.id===id);
  if(!section)return {base:0,label:'Selected section missing',valid:false};
  const applicable=section.rows.filter(r=>!r.bids?.[s.id]?.notApplicable);
  const amounts=applicable.map(r=>price(r.bids[s.id],excelSum()));
  return {base:round(amounts.reduce((a,b)=>a+(b===null?0:b),0)),label:section.name+' subtotal',valid:amounts.every(v=>v!==null)};
 }
 return {base:null,label:selected==='net'?'Overall NET after discount':'All quoted charges before discount',valid:true};
}
function tot(s){
 let subtotal=0,priced=0,na=0,missing=0;
 for(const {r} of flatRows()){
  const bid=r.bids?.[s.id];if(bid?.notApplicable){na++;continue;}
  const p=price(bid,excelSum());if(p!==null){subtotal+=p;priced++;}else missing++;
 }
 // Excel-style quotations keep full precision until the grand total (like the source workbook).
 const exact=excelSum();if(!exact)subtotal=round(subtotal);
 const discount=amount(s.discount)||0,tax=amount(s.tax)||0;
 const netExact=Math.max(0,subtotal-discount),net=round(netExact);const basis=taxBasis(s);
 const taxableBase=basis.base===null?(String(s.taxBasis||'subtotal')==='net'?net:round(subtotal)):basis.base;
 // V71A: explicit per-supplier SST amount overrides legacy percentage calculation.
 // Existing quotation documents retain their previous calculated SST until the
 // user changes the SST Amount field. Never overwrite legacy data on load.
 const manualSst=s.sstAmount!==undefined&&s.sstAmount!==null&&String(s.sstAmount).trim()!=='';
 const sstExact=manualSst?Math.max(0,amount(s.sstAmount)||0):taxableBase*tax/100,sst=round(sstExact);
 const sstCalcBase=String(s.sstCalcBase??'').trim();
 const sstPercent=String(s.sstPercent??s.tax??'6').trim();
 return {priced,na,missing,total:flatRows().length,subtotal:round(subtotal),net,taxableBase,taxBasisLabel:basis.label,taxBasisValid:manualSst||basis.valid,sst,manualSst,sstCalcBase,sstPercent,gross:round(exact?netExact+sstExact:net+sst),complete:missing===0&&priced>0&&(manualSst||basis.valid)};
}
/* 1C65: what the list of quotations shows without opening one — each supplier's total, how many fees it priced */
function qxTotalsSummary(){try{if(!doc)return null;return {at:new Date().toISOString(),services:svcTotal(),suppliers:doc.suppliers.map((s,i)=>{const t=tot(s);return {id:s.id,name:String(s.name||'').trim()||'Supplier '+(i+1),gross:t.gross,net:t.net,priced:t.priced,na:t.na,total:t.total,complete:!!t.complete}})}}catch(_){return null}}
function renderSupplierBar(){const list=doc.suppliers.map((s,i)=>`<label>Supplier ${i+1}<input data-supplier="${s.id}" data-field="name" value="${esc(s.name)}" placeholder="Enter supplier name"></label>`).join('');$('#supplierBar').innerHTML='<span>Compare suppliers →</span>'+list;renderEquipmentPlans();$('#addSupplier').disabled=doc.suppliers.length>=MAX_SUPPLIERS;$('#removeSupplier').disabled=doc.suppliers.length<=2;}
const equipmentTypes=['20GP','20GPDG','20DG','20FT','20OT','20FR','20HC','40GP','40HC','40HQ','40HCDG','40FT FR','40FT OT','40FT LL','40FR','40OT','40FT','45HC','20FT DG','40FT HQ','40FT OT','20FT FR','40FT FR','FLAT RACK','OPEN TOP','CONVENTIONAL VESSEL','BARGE','LCL','BREAKBULK','LOW LOADER','FLATBED','LORRY CRANE','OTHER'];
let selectedEquipmentSupplierId='';
function equipmentSummary(s){return (Array.isArray(s?.equipmentPlan)?s.equipmentPlan:[]).filter(e=>Number(e.qty)>0&&String(e.type||'').trim()).map(e=>`${e.qty} × ${e.type}`).join(' · ')||'Not specified';}
function renderEquipmentPlans(){
 const area=$('#supplierEquipmentPlans');if(!area||!doc)return;
 const locked=cantEdit();
 const cards=doc.suppliers.map((supplier,i)=>{
  const plan=Array.isArray(supplier.equipmentPlan)?supplier.equipmentPlan:[];
  const visible=plan.length?plan:[{qty:'',type:''}];
  const rows=visible.map((item,k)=>`<div class="equipment-item">
   <label><span>QTY</span><input type="number" min="1" step="1" inputmode="numeric" value="${esc(item.qty??'')}" data-equip-sid="${esc(supplier.id)}" data-equip-index="${k}" data-equip-field="qty" placeholder="Qty" aria-label="Supplier ${i+1} equipment ${k+1} quantity" ${locked?'disabled':''}></label>
   <label><span>Equipment / container</span><input list="equipmentTypeOptions" value="${esc(item.type||'')}" data-equip-sid="${esc(supplier.id)}" data-equip-index="${k}" data-equip-field="type" placeholder="e.g. 40HC or 2 x 20GP" aria-label="Supplier ${i+1} equipment ${k+1} type" ${locked?'disabled':''}></label>
   <button type="button" class="equip-remove" data-remove-equip="${esc(supplier.id)}" data-equip-index="${k}" title="Remove this equipment" aria-label="Remove equipment ${k+1} for supplier ${i+1}" ${locked?'disabled':''}>×</button></div>`).join('');
  const summary=equipmentSummary(supplier);
  return `<div class="equipment-supplier-card" data-equip-card="${esc(supplier.id)}">
   <div class="equip-card-head"><div class="equip-card-identity"><span class="equip-card-index">${String(i+1).padStart(2,'0')}</span><div><span class="equip-card-caption">SUPPLIER ${i+1}</span><strong class="equip-card-name" title="${esc(supplier.name||'Unnamed')}">${esc(supplier.name||'Unnamed')}</strong></div></div><span class="equip-count">${plan.filter(x=>Number(x.qty)>0&&String(x.type||'').trim()).length} types</span></div>
   <div class="equipment-items"><div class="equip-worksheet-labels"><span>QTY</span><span>Equipment / Container</span></div>${rows}</div>
   <button type="button" class="equip-add" data-add-equip="${esc(supplier.id)}" ${locked?'disabled':''}>＋ Add equipment</button>
   <div class="equip-card-footer"><span>Container plan · as quoted</span><strong class="equip-card-summary" data-equip-summary="${esc(supplier.id)}">${esc(summary)}</strong></div>
  </div>`;
 }).join('');
 area.innerHTML=cards+`<datalist id="equipmentTypeOptions">${equipmentTypes.map(t=>`<option value="${esc(t)}">`).join('')}</datalist>`;
 try{renderSameQty();}catch(_){}
 // 1C67: most quotations have no container plan — the panel stays one line until it is needed (hidden when locked and empty)
 const panel=area.closest('.supplier-equipment-panel'),any=doc.suppliers.some(sp=>(sp.equipmentPlan||[]).some(e=>Number(e.qty)>0||String(e.type||'').trim()));
 if(panel){const shut=!any&&!EQ_OPEN.has(doc.id||'new');panel.hidden=locked&&!any;panel.classList.toggle('eq-shut',shut);
  let b=panel.querySelector('.eq-open');if(!b){b=document.createElement('button');b.type='button';b.className='eq-open';b.textContent='＋ Container plan per supplier (only when the suppliers quote different containers)';
   b.addEventListener('click',()=>{EQ_OPEN.add(doc.id||'new');renderEquipmentPlans()});panel.querySelector('.supplier-equipment-heading').after(b)}
  b.hidden=!shut}
}
const EQ_OPEN=new Set();
// 1C27: compare every supplier at the same quantity. Supplier A quotes 12 × 40HC, B 10, C 7 —
// the cheapest total is not the cheapest offer. "Same quantity" sets every per-container line to
// the chosen count from each supplier's own price per unit; lump sums (per BL / set / shipment)
// and cargo-based lines (per CBM / ton) are left alone. What each supplier really quoted is kept
// (bid.quotedQty, supplier.quotedEquipmentPlan) and comes back with "Restore as quoted".
function sqTag(text){
 const raw=String(text||'').replace(/^\s*(?:per|\/|@)\s*/i,'').trim();if(!raw)return '';
 const m=/^(20|40|45)(GP|HC|OT|FR|RF|TK|FT)( DG)?/.exec(equipNormalize(raw).toUpperCase());
 if(m)return m[1]+m[2]+(m[3]||'');
 // lorries / trucks / cranes by tonnage: "20T", "20 TON LORRY", "10T truck", "50T crane"
 const up=raw.toUpperCase().replace(/\s+/g,' ');
 const t=/^(\d{1,3}(?:\.\d)?)\s*(?:T|TON|TONS|TONNE|TONNES|MT)\b(.*)$/.exec(up);
 if(t)return t[1]+'T'+(/CRANE/.test(t[2])?' CRANE':/LOW\s*LOADER|LOWBED|LOW\s*BED/.test(t[2])?' LOW LOADER':'');
 const named=[[/LORRY\s*CRANE|CRANE\s*LORRY/,'LORRY CRANE'],[/LOW\s*LOADER|LOW\s*BED|LOWBED/,'LOW LOADER'],[/FLAT\s*BED|FLATBED/,'FLATBED'],[/PRIME\s*MOVER/,'PRIME MOVER'],[/\bBARGE\b/,'BARGE'],[/\bCRANE\b/,'CRANE'],[/\b(?:LORRY|TRUCK)\b/,'LORRY']];
 for(const [re,tag] of named)if(re.test(up)&&!/^(?:PER\s*)?(?:TRIP|TRIPS|LOAD|LOADS)$/.test(up))return tag;
 return '';
}
function sqSame(a,b){
 if(!a||!b)return false;if(a===b)return true;
 const dg=x=>/ DG$/.test(x),base=x=>x.replace(/ DG$/,'');
 if(dg(a)!==dg(b)||base(a).slice(0,2)!==base(b).slice(0,2))return false;
 const box=x=>/^(20|40|45)(GP|HC|OT|FR|RF|TK|FT)$/.test(x);if(!box(base(a))||!box(base(b)))return false;   // a 20T lorry is not a 20FT box
 return base(a).endsWith('FT')||base(b).endsWith('FT');   // "40FT" in a plan means any 40'
}
const SQ_LUMP=/^(?:per\s*)?(?:bl|b\/l|hbl|mbl|set|sets|shp|shpt|shipment|job|lump\s*sum|ls|lot|doc|docs|document|entry|declaration|k1|k2|k8|invoice|permit|vessel|voyage|month|day|days|hour|hours|hr|hrs|week|time|times|once|pkg|package)$/i;
const SQ_CARGO=/^(?:per\s*)?(?:cbm|m3|m³|rt|frt|w\/m|wm|ton|tons|tonne|tonnes|mt|kg|kgs|kilo|m3\/mt|cbm\/mt|frt\s*ton|revenue\s*ton|km)$/i;
const SQ_UNIT=/^(?:per\s*)?(?:cont|cntr|ctnr|ctr|container|containers|unit|units|box|boxes|teu|feu|equipment|eqpt|uni)$/i;
const SQ_TRIP=/^(?:per\s*)?(?:trip|trips|truck|trucks|lorry|lorries|load|loads|haulage|prime\s*mover|pm|trailer)$/i;
function sqQuotedPlan(s){const p=Array.isArray(s?.quotedEquipmentPlan)?s.quotedEquipmentPlan:(Array.isArray(s?.equipmentPlan)?s.equipmentPlan:[]);return p.filter(e=>Number(e.qty)>0&&String(e.type||'').trim());}
function sqPlanTags(s){const out=[];for(const e of sqQuotedPlan(s)){const tag=sqTag(e.type);if(!tag)continue;const hit=out.find(x=>x.tag===tag);if(hit)hit.qty+=Number(e.qty);else out.push({tag,qty:Number(e.qty)});}return out;}
// The container types in this quotation and a fair starting count: the middle of what the suppliers quoted
// (12, 10, 7 → 10). A count chosen before is kept.
function sqTargets(d){
 const types=[];
 for(const s of d.suppliers||[]){
  let tags=sqPlanTags(s);
  if(!tags.length){   // no plan typed in: read the container lines themselves
   const seen={};for(const sec of d.sections||[])for(const r of sec.rows||[]){const b=r.bids?.[s.id];if(!b||b.notApplicable)continue;const tag=sqTag(b.uom),q=Number(b.quotedQty??b.qty);if(tag&&q>0){seen[tag]=seen[tag]||{};seen[tag][q]=(seen[tag][q]||0)+1;}}
   tags=Object.entries(seen).map(([tag,c])=>({tag,qty:Number(Object.entries(c).sort((a,b)=>b[1]-a[1]||b[0]-a[0])[0][0])}));
  }
  for(const t of tags){let hit=types.find(x=>sqSame(x.tag,t.tag));if(!hit){hit={tag:t.tag,quoted:{}};types.push(hit);}hit.quoted[s.id]=(hit.quoted[s.id]||0)+t.qty;}
 }
 const saved=Array.isArray(d.meta?.sameQty?.plan)?d.meta.sameQty.plan:[];
 return types.map(t=>{const qs=Object.values(t.quoted).sort((a,b)=>a-b);const prev=saved.find(x=>sqSame(x.tag,t.tag));
  return {tag:t.tag,quoted:t.quoted,qty:prev&&Number(prev.qty)>0?Number(prev.qty):qs[Math.floor((qs.length-1)/2)]};});
}
// Which lines change, and to what. Never guesses: a line whose unit is not clearly per container is
// listed under "check" and left as quoted.
function sqChanges(d,targets){
 const changes=[],check=[];
 // A line whose quantity equals each supplier's own container count on two or more suppliers
 // (12 / 10 / 7 seals for 12 / 10 / 7 containers) is per container whatever its unit says.
 const follows={};
 for(const sec of d.sections||[])for(const r of sec.rows||[]){let n=0,other=0;
  for(const s of d.suppliers||[]){const b=r.bids?.[s.id];if(!b||b.notApplicable||!String(b.rate??'').trim())continue;const base=Number(b.quotedQty??b.qty),uom=String(b.uom||'').trim();
   if(!(base>0)||SQ_LUMP.test(uom)||SQ_CARGO.test(uom))continue;const plan=sqPlanTags(s);
   if(targets.filter(t=>{const q=plan.find(p=>sqSame(p.tag,t.tag))?.qty;return q&&q===base;}).length===1)n++;else other++;}
  follows[r.id]=n>=2?{n,other}:null;}
 for(const s of d.suppliers||[]){
  const plan=sqPlanTags(s);
  for(const sec of d.sections||[])for(const r of sec.rows||[]){
   const b=r.bids?.[s.id];if(!b||b.notApplicable||!String(b.rate??'').trim())continue;
   const base=Number(b.quotedQty??b.qty);if(!(base>0))continue;
   const uom=String(b.uom||'').trim();if(!uom)continue;
   let target=null,why='';
   const tag=SQ_TRIP.test(uom)?'':sqTag(uom);
   if(tag){target=targets.find(t=>sqSame(t.tag,tag));why='per '+tag;if(!target){check.push({rowId:r.id,sid:s.id,fee:r.name||'',uom,qty:base});continue;}}
   else if(SQ_LUMP.test(uom)||SQ_CARGO.test(uom))continue;
   else {
    const sameQty=targets.filter(t=>{const q=plan.find(p=>sqSame(p.tag,t.tag))?.qty;return q&&q===base;});
    if(SQ_UNIT.test(uom)){target=targets.length===1&&plan.length<=1?targets[0]:(sameQty.length===1?sameQty[0]:null);why='per container';}
    else if(SQ_TRIP.test(uom)&&sameQty.length===1&&base>1){target=sameQty[0];why='one '+uom.toLowerCase()+' per container';}
    if(!target&&follows[r.id]&&sameQty.length===1){target=sameQty[0];why='quantity follows each supplier\'s container count';}
    if(!target){if(SQ_UNIT.test(uom)||follows[r.id]||(base>1&&(SQ_TRIP.test(uom)||sameQty.length===1)))check.push({rowId:r.id,sid:s.id,fee:r.name||'',uom,qty:base});continue;}
   }
   if(!target)continue;
   const to=Number(target.qty);if(!(to>0))continue;
   changes.push({rowId:r.id,sid:s.id,fee:r.name||'',uom,from:base,to,tag:target.tag,why,b});
  }
 }
 return {changes,check};
}
function sqApply(d,targets){
 const {changes,check}=sqChanges(d,targets);
 for(const c of changes){if(c.b.quotedQty===undefined)c.b.quotedQty=String(c.b.qty);c.b.qty=String(c.to);}
 for(const s of d.suppliers||[]){
  const quoted=sqQuotedPlan(s);if(!quoted.length)continue;
  if(!Array.isArray(s.quotedEquipmentPlan))s.quotedEquipmentPlan=quoted.map(e=>({qty:String(e.qty),type:String(e.type)}));
  s.equipmentPlan=s.quotedEquipmentPlan.map(e=>{const t=targets.find(x=>sqSame(x.tag,sqTag(e.type)));return {qty:String(t&&Number(t.qty)>0?t.qty:e.qty),type:String(e.type)};});
  // two plan lines of one type (e.g. "5 × 40HC" + "7 × 40HC") become one line with the chosen count
  const seen=new Set();s.equipmentPlan=s.equipmentPlan.filter(e=>{const k=sqTag(e.type);if(!k||!targets.some(x=>sqSame(x.tag,k)))return true;if(seen.has(k))return false;seen.add(k);return true;});
 }
 d.meta=d.meta||{};d.meta.sameQty={plan:targets.map(t=>({tag:t.tag,qty:String(t.qty)})),changed:changes.length,check:check.length};
 return {changes,check};
}
function sqRestore(d){
 let n=0;
 for(const sec of d.sections||[])for(const r of sec.rows||[])for(const b of Object.values(r.bids||{})){if(b&&(b.quotedQty!==undefined||b.quotedUom!==undefined)){if(b.quotedQty!==undefined){b.qty=String(b.quotedQty);delete b.quotedQty;}if(b.quotedUom!==undefined){b.uom=String(b.quotedUom);delete b.quotedUom;}n++;}}
 for(const s of d.suppliers||[])if(Array.isArray(s.quotedEquipmentPlan)){s.equipmentPlan=s.quotedEquipmentPlan.map(e=>({...e}));delete s.quotedEquipmentPlan;}
 if(d.meta)delete d.meta.sameQty;
 return n;
}
function sqActive(d){return !!d?.meta?.sameQty;}
// 1C85: "Same QTY for all suppliers" — the fees priced at one quantity for every supplier (each supplier's own rate per
// unit stays). The quoted QTY is kept on the bid and comes back with "Restore as quoted".
const SQF_ONEOFF=/^(?:per\s*)?(?:bl|b\/l|hbl|mbl|bsc|set|sets|shp|shpt|shipment|job|lump\s*sum|ls|lot|doc|docs|document|entry|declaration|k1|k2|k8|invoice|permit|do|release)$/i;
function sqfPutBack(b){if(b.quotedQty!==undefined){b.qty=String(b.quotedQty);delete b.quotedQty;}if(b.quotedUom!==undefined){b.uom=String(b.quotedUom);delete b.quotedUom;}}
function sqfBids(r){return (doc.suppliers||[]).map((s,i)=>{const b=r.bids?.[s.id];return {s,i,b,na:!!b?.notApplicable,priced:!!(b&&!b.notApplicable&&String(b.rate??'').trim())};});}
const sqfQ=v=>{const n=amount(String(v??'').replace(/,/g,'').trim());return n===null?String(v??'').trim():qxFmt(n);};
const sqfU=v=>String(v||'').trim().toUpperCase().replace(/^PER\s+/,'');
function sqfChanged(r){return sqfBids(r).some(x=>x.b&&((x.b.quotedQty!==undefined&&sqfQ(x.b.quotedQty)!==sqfQ(x.b.qty))||(x.b.quotedUom!==undefined&&sqfU(x.b.quotedUom)!==sqfU(x.b.uom))));}
// 1C85 · every fee at once: the fees whose suppliers quoted different QTYs, each set to one QTY for every supplier — the
// QTY of the supplier chosen (column 1 unless another is picked), or the most common, the lowest or the highest; one fee
// can be given its own. A supplier's one-off charge (per B/L, per set, a lump sum) quoted once stays once. A fee whose
// suppliers use different units is listed but not ticked (a rate per LOT is not a rate per TRIP).
const SQF={by:'s0',own:new Map(),off:new Set(),touched:new Set()};
function sqfPriced(r){return sqfBids(r).filter(x=>x.priced&&amount(sqfQ(x.b.qty))>0);}
function sqfQtyDiffers(r){return new Set(sqfPriced(r).map(x=>sqfQ(x.b.qty))).size>1;}
function sqfUnitsDiffer(r){return new Set(sqfPriced(r).map(x=>sqfU(x.b.uom))).size>1;}
function sqfTarget(r){
 if(SQF.own.has(r.id))return SQF.own.get(r.id);
 const pr=sqfPriced(r),qs=pr.map(x=>amount(sqfQ(x.b.qty)));if(!qs.length)return '';
 if(SQF.by==='low')return qxFmt(Math.min(...qs));
 if(SQF.by==='high')return qxFmt(Math.max(...qs));
 if(SQF.by==='common'){const c=new Map();for(const q of qs)c.set(q,(c.get(q)||0)+1);return qxFmt([...c.entries()].sort((a,b)=>b[1]-a[1]||a[0]-b[0])[0][0]);}
 const i=Number(String(SQF.by).slice(1))||0,me=pr.find(x=>x.i===i);return qxFmt(me?amount(sqfQ(me.b.qty)):qs[0]);   // that supplier, else the first that priced it
}
function sqfSkips(x,t){return SQF_ONEOFF.test(String(x.b.uom||'').trim())&&amount(sqfQ(x.b.qty))===1&&amount(t)!==1;}
function sqfRows(){return flatRows().filter(({r})=>sqfQtyDiffers(r)||sqfChanged(r));}
function sqfRender(){
 const box=$('#sqfBody');if(!box||!doc)return;const rows=sqfRows(),sup=doc.suppliers||[];
 for(const {r} of rows)if(!SQF.touched.has(r.id)){if(sqfUnitsDiffer(r)||!sqfQtyDiffers(r))SQF.off.add(r.id);else SQF.off.delete(r.id);}
 const name=(s,i)=>esc(s.name||'Supplier '+(i+1));
 if(!rows.length){box.innerHTML='<p class="sqf-none">Every fee already has the same QTY for every supplier that priced it.</p>';$('#sqfApply').disabled=true;$('#sqfRestore').hidden=true;return;}
 const opts=[...sup.map((s,i)=>[`s${i}`,`${name(s,i)}'s QTY`]),['common','the QTY most suppliers used'],['low','the lowest QTY'],['high','the highest QTY']];
 const body=rows.map(({sec,r})=>{const on=!SQF.off.has(r.id),t=sqfTarget(r),ud=sqfUnitsDiffer(r);
  const cells=sqfBids(r).map(x=>{if(!x.b||x.na)return `<td class="n sqf-hide-sm">${x.na?'N/A':'—'}</td>`;
   const skip=on&&amount(t)>0&&sqfSkips(x,t),was=x.b.quotedQty!==undefined&&sqfQ(x.b.quotedQty)!==sqfQ(x.b.qty)?`<small>quoted ${esc(x.b.quotedQty)}</small>`:'';
   return `<td class="n sqf-hide-sm${skip?' sqf-skip':''}" title="${skip?'A one-off charge quoted once — it stays 1':''}">${esc(sqfQ(x.b.qty)||'—')} <small>${esc(String(x.b.uom||'').trim())}</small>${was}</td>`;}).join('');
  return `<tr class="${on?'':'sqf-offrow'}"><td><input type="checkbox" data-sqf-row="${esc(r.id)}" ${on?'checked':''} aria-label="Change ${esc(r.name||'this fee')}"></td>
   <td><b>${esc(r.name||'Unnamed fee')}</b><small>${esc(sec.name||'')}${ud?' · <span class="sqf-ud">units differ — check before ticking</span>':''}</small></td>${cells}
   <td class="n"><input class="sqf-q" data-sqf-own="${esc(r.id)}" inputmode="decimal" autocomplete="off" value="${esc(t)}" aria-label="Same QTY for ${esc(r.name||'this fee')}" ${on?'':'disabled'}></td></tr>`;}).join('');
 box.innerHTML=`<div class="sqf-set"><label>Every fee at the QTY of<select id="sqfBy">${opts.map(([v,l])=>`<option value="${v}" ${SQF.by===v?'selected':''}>${l}</option>`).join('')}</select></label>
  <p class="sqf-lead">${rows.length} fee${rows.length===1?'':'s'} where the suppliers quoted different QTYs. Each fee's QTY can be typed in its own box.</p></div>
  <div class="sqf-tablewrap"><table><thead><tr><th></th><th>Fee</th>${sup.map((s,i)=>`<th class="n sqf-hide-sm">${name(s,i)}</th>`).join('')}<th class="n">Same QTY</th></tr></thead><tbody>${body}</tbody></table></div>`;
 const any=flatRows().some(({r})=>sqfChanged(r)||sqfBids(r).some(x=>x.b&&x.b.quotedQty!==undefined));
 $('#sqfRestore').hidden=!any;
 $('#sqfApply').disabled=!rows.some(({r})=>!SQF.off.has(r.id)&&amount(sqfTarget(r))>0);
}
function qxOpenSameQty(){
 if(!doc)return;if(cantEdit())return toast(holdSay());
 if(!flatRows().some(({r})=>sqfPriced(r).length))return toast('Add a fee and a supplier rate first');
 SQF.own=new Map();SQF.off=new Set();SQF.touched=new Set();if(!/^s\d+$|^(common|low|high)$/.test(SQF.by)||Number(String(SQF.by).slice(1))>=(doc.suppliers||[]).length)SQF.by='s0';
 const dlg=$('#qxSameQty'),body=$('#sqfBody');
 const keep=(id,fn)=>{const el=$(id),pos=el?.selectionStart;fn();const n=$(id);if(n){n.focus();try{n.setSelectionRange(pos,pos);}catch(_){}}};
 body.oninput=e=>{const t=e.target;if(t.dataset.sqfOwn){const id=t.dataset.sqfOwn,v=t.value.trim();SQF.own.set(id,v);
   keep(`[data-sqf-own="${CSS.escape(id)}"]`,sqfRender);}};
 body.onchange=e=>{const t=e.target;
  if(t.id==='sqfBy'){SQF.by=t.value;SQF.own=new Map();sqfRender();}
  else if(t.dataset.sqfRow){SQF.touched.add(t.dataset.sqfRow);if(t.checked)SQF.off.delete(t.dataset.sqfRow);else SQF.off.add(t.dataset.sqfRow);sqfRender();}};
 body.onkeydown=e=>{if(e.key==='Enter'&&e.target.matches?.('.sqf-q')){e.preventDefault();const go=$('#sqfApply');if(!go.disabled)go.click();}};
 $('#sqfRestore').onclick=()=>{qxSnapshot('Restore quoted QTY');let n=0;
  for(const {r} of flatRows())for(const x of sqfBids(r))if(x.b&&(x.b.quotedQty!==undefined||x.b.quotedUom!==undefined)){sqfPutBack(x.b);n++;}
  if(doc.meta)delete doc.meta.sameQty;
  renderSections();try{renderEquipmentPlans();}catch(_){}renderTotals();changed();toast(`${n} QTY${n===1?'':'s'} back as quoted`);SQF.own=new Map();SQF.touched=new Set();SQF.off=new Set();sqfRender();};
 dlg.querySelector('form').onsubmit=e=>{if(e.submitter?.value!=='apply')return;
  const todo=sqfRows().filter(({r})=>!SQF.off.has(r.id));
  const bad=todo.find(({r})=>{const q=amount(String(sqfTarget(r)).replace(/,/g,''));return q===null||!(q>0)||q>100000;});
  if(bad){e.preventDefault();toast(`Enter a QTY above 0 for ${bad.r.name||'the fee'}`);$(`[data-sqf-own="${CSS.escape(bad.r.id)}"]`)?.focus();return;}
  qxSnapshot('Same QTY for every supplier');let n=0,fees=0,kept=0;
  for(const {r} of todo){const qs=qxFmt(amount(String(sqfTarget(r)).replace(/,/g,'')));let hit=false;
   for(const x of sqfBids(r)){if(!x.b||x.na)continue;if(sqfSkips(x,qs)){kept++;continue;}
    if(sqfQ(x.b.qty)!==qs){if(x.b.quotedQty===undefined)x.b.quotedQty=String(x.b.qty??'');x.b.qty=qs;n++;hit=true;}
    if(x.b.quotedQty!==undefined&&sqfQ(x.b.quotedQty)===sqfQ(x.b.qty))delete x.b.quotedQty;}
   if(hit)fees++;}
  if(!n){toast('Nothing to change — the ticked fees already have one QTY');return;}
  renderSections();renderTotals();changed();
  toast(`${fees} fee${fees===1?'':'s'} now at one QTY for every supplier (${n} cell${n===1?'':'s'})${kept?` · ${kept} one-off charge${kept===1?'':'s'} left at 1`:''} — Restore as quoted puts them back`);
 };
 dlg.onclose=()=>{const el=QX.cell?.isConnected?QX.cell:null;if(el)qxFocus(el);};
 sqfRender();dlg.showModal();
}
function renderSameQty(){
 const box=$('#sameQtyPanel');if(!box||!doc)return;
 const targets=sqTargets(doc),locked=cantEdit(),on=sqActive(doc);
 const name=id=>{const i=doc.suppliers.findIndex(s=>s.id===id);return doc.suppliers[i]?.name||('Supplier '+(i+1));};
 if(!targets.length){box.innerHTML=`<div class="sq-head"><strong>Compare at the same quantity</strong><span>Enter each supplier's container plan above (e.g. 12 × 40HC) to compare them at one count.</span></div>`;return;}
 const differ=targets.some(t=>new Set(Object.values(t.quoted)).size>1||Object.keys(t.quoted).length<doc.suppliers.filter(s=>sqQuotedPlan(s).length).length);
 const rows=targets.map((t,i)=>`<div class="sq-row"><label><span>Compare at</span><input type="number" min="1" step="1" inputmode="numeric" data-sq-qty="${i}" value="${esc(t.qty)}" ${locked?'disabled':''} aria-label="Same quantity for ${esc(t.tag)}"></label><b>× ${esc(t.tag)}</b><small>Quoted: ${Object.entries(t.quoted).map(([id,q])=>`${esc(name(id))} ${q}`).join(' · ')}</small></div>`).join('');
 const last=doc.meta.sameQty||{};
 box.innerHTML=`<div class="sq-head"><strong>Compare at the same quantity</strong><span>${on?`On — every per-container line is priced at the count below from each supplier's own price per unit. Lump sums (per BL / set / shipment) and per-CBM / ton lines stay as quoted.`:differ?`The suppliers quoted different quantities, so the totals are not comparable yet.`:`All suppliers quoted the same quantity.`}</span></div>${rows}
 <div class="sq-actions"><button type="button" class="primary" data-sq-apply ${locked?'disabled':''}>${on?'Update quantity':'Use the same quantity for all suppliers'}</button>${on?`<button type="button" data-sq-restore ${locked?'disabled':''}>Restore as quoted</button>`:''}${on?`<small>${Number(last.changed)||0} line(s) set to the same count${Number(last.check)?` · <b>${last.check} line(s) left as quoted — check them</b> (marked in the table)`:''}</small>`:''}</div>`;
}
function sqMarkTable(){
 const {check}=sqActive(doc)?sqChanges(doc,sqTargets(doc)):{check:[]};const chk=new Set(check.map(c=>c.rowId+'|'+c.sid));
 document.querySelectorAll('#sectionList input[data-key="qty"]').forEach(inp=>{
  const td=inp.closest('td');if(!td)return;td.querySelector('.sq-quoted')?.remove();td.classList.remove('sq-check');
  const r=findFee(inp.dataset.bid)?.row,b=r?.bids?.[inp.dataset.sid];if(!b)return;
  if(b.quotedQty!==undefined&&String(b.quotedQty)!==String(b.qty)){const m=document.createElement('small');m.className='sq-quoted';m.textContent='quoted '+b.quotedQty;m.title=`Supplier quoted ${b.quotedQty}; compared at ${b.qty} (same quantity for all suppliers)`;td.append(m);}
  else if(chk.has(inp.dataset.bid+'|'+inp.dataset.sid)){td.classList.add('sq-check');inp.title='Not changed: the unit "'+(b.uom||'')+'" is not clearly per container. Check this line.';}
 });
}
$('#sameQtyPanel')?.addEventListener('click',e=>{
 if(!doc||cantEdit())return;
 if(e.target.closest('[data-sq-apply]')){
  const targets=sqTargets(doc);$('#sameQtyPanel').querySelectorAll('[data-sq-qty]').forEach(inp=>{const t=targets[Number(inp.dataset.sqQty)];const q=Math.round(Number(inp.value));if(t&&q>0&&q<=10000)t.qty=q;});
  if(targets.some(t=>!(Number(t.qty)>0)))return toast('Enter a quantity of 1 or more');
  const {changes,check}=sqApply(doc,targets);
  renderSections();renderEquipmentPlans();renderTotals();changed();
  toast(`${changes.length} line(s) now compared at ${targets.map(t=>t.qty+' × '+t.tag).join(', ')}${check.length?` · ${check.length} line(s) to check`:''}`);
 }else if(e.target.closest('[data-sq-restore]')){
  const n=sqRestore(doc);renderSections();renderEquipmentPlans();renderTotals();changed();toast(`${n} line(s) restored to the quoted quantity`);
 }
});
$('#supplierEquipmentPlans').addEventListener('click',e=>{
 if(!doc||cantEdit())return;
 const add=e.target.closest('[data-add-equip]'),remove=e.target.closest('[data-remove-equip]');if(!add&&!remove)return;
 const sid=add?.dataset.addEquip||remove?.dataset.removeEquip;
 const supplier=doc.suppliers.find(s=>s.id===sid);if(!supplier)return;
 supplier.equipmentPlan=Array.isArray(supplier.equipmentPlan)?supplier.equipmentPlan:[];
 if(add){if(!supplier.equipmentPlan.length){supplier.equipmentPlan.push({qty:'',type:''});}else supplier.equipmentPlan.push({qty:'',type:''});}
 else supplier.equipmentPlan.splice(Number(remove.dataset.equipIndex),1);
 renderEquipmentPlans();renderTotals();changed();
 if(add){const card=[...$('#supplierEquipmentPlans').querySelectorAll('[data-equip-card]')].find(x=>x.dataset.equipCard===sid);const inputs=card?.querySelectorAll('[data-equip-field="qty"]');inputs?.[inputs.length-1]?.focus();}
});
$('#supplierEquipmentPlans').addEventListener('input',e=>{
 const t=e.target;if(!doc||!t.dataset.equipSid||cantEdit())return;
 const supplier=doc.suppliers.find(s=>s.id===t.dataset.equipSid);if(!supplier)return;
 supplier.equipmentPlan=Array.isArray(supplier.equipmentPlan)?supplier.equipmentPlan:[];
 const idx=Number(t.dataset.equipIndex);if(!supplier.equipmentPlan[idx])supplier.equipmentPlan[idx]={qty:'',type:''};
 const item=supplier.equipmentPlan[idx];
 if(t.dataset.equipField==='qty'){
  if(t.value!==''&&(!Number.isInteger(Number(t.value))||Number(t.value)<=0))t.setCustomValidity('Enter a positive whole number');else t.setCustomValidity('');
 }
 item[t.dataset.equipField]=t.value;
 const card=t.closest('[data-equip-card]');const summary=equipmentSummary(supplier);
 const summaryEl=card?.querySelector('.equip-card-summary');if(summaryEl)summaryEl.textContent=summary;
 const count=card?.querySelector('.equip-count');if(count)count.textContent=`${supplier.equipmentPlan.filter(x=>Number(x.qty)>0&&String(x.type||'').trim()).length} types`;
 renderTotals();changed();
});
// V157B: "2 x 20GP" (or "6 X 20FT GP, 1 x 20ft DG") typed in the equipment box -> QTY + type rows.
function equipNormalize(text){
 let t=String(text||'').replace(/\s+/g,' ').trim().replace(/^[ ,.;]+|[ ,.;]+$/g,'');const up=t.toUpperCase().replace(/\bFLAT\s*RACK\b/g,'FR').replace(/\bOPEN\s*TOP\b/g,'OT').replace(/\bHIGH\s*CUBE\b/g,'HC');
 const m=/(^|[^\dA-Z])(20|40|45)\s*(?:'|’|FT\.?|FEET|FOOT)?\s*(?:'|’)?\s*(GP|DV|DC|HC|HQ|OT|FR|RF|RH|TK|DG)?\s*(?:[-/ ]?\s*(DG|HAZ|IMO))?(?![A-Z])/.exec(up);
 if(!m)return t;const K={GP:'GP',DV:'GP',DC:'GP',HC:'HC',HQ:'HC',OT:'OT',FR:'FR',RF:'RF',RH:'RF',TK:'TK'};
 let kind=m[3]||'',rest=(up.slice(0,m.index+m[1].length)+' '+up.slice(m.index+m[0].length)).trim();
 if(!kind){const w=/\b(GP|HC|HQ|OT|FR|RF|TK)\b/.exec(rest);if(w){kind=w[1];rest=rest.replace(w[0],'').trim();}}
 if(!kind&&!/\d\s*(FT|'|’)/.test(up))return t;
 const dg=!!m[4]||/\bDG\b/.test(rest);rest=rest.replace(/\b(DG|CONTAINERS?|CONTR|CNTRS?|UNITS?)\b/g,'').replace(/^[ ,.;-]+|[ ,.;-]+$/g,'').trim();
 const out=kind==='DG'?m[2]+'GP DG':kind?m[2]+K[kind]+(dg?' DG':''):m[2]+'FT'+(dg?' DG':'');
 return (out+(rest?' '+rest:'')).slice(0,90);
}
function equipParse(text){const out=[];for(const m of String(text||'').matchAll(/(\d{1,5})\s*[xX×*]\s*([^,;+&\n]+)/g)){const type=equipNormalize(m[2]);if(!type)continue;const hit=out.find(x=>x.type===type);if(hit)hit.qty=String(Number(hit.qty)+Number(m[1]));else out.push({qty:String(Number(m[1])),type});}return out;}
$('#supplierEquipmentPlans').addEventListener('change',e=>{
 const t=e.target;if(!doc||t.dataset.equipField!=='type'||cantEdit())return;
 const supplier=doc.suppliers.find(s=>s.id===t.dataset.equipSid);if(!supplier)return;
 const idx=Number(t.dataset.equipIndex),items=equipParse(t.value);
 if(!items.length){const n=equipNormalize(t.value);if(n!==t.value.trim()&&/^(20|40|45)/.test(n)){supplier.equipmentPlan[idx].type=n;renderEquipmentPlans();renderTotals();changed();}return;}
 supplier.equipmentPlan.splice(idx,1,...items);renderEquipmentPlans();renderTotals();changed();
 toast(`Equipment split into ${items.map(x=>x.qty+' × '+x.type).join(', ')}`);
});
const feeChoices=cat=>{
 const name=String(cat||'').trim();
 if(SUGGEST[name]||SOURCE_FEE_SUGGESTIONS[name]||EXTRA_FEE_SUGGESTIONS[name])return alphabeticUnique([...(SOURCE_FEE_SUGGESTIONS[name]||[]),...(SUGGEST[name]||[]),...(EXTRA_FEE_SUGGESTIONS[name]||[])]);
 const lower=name.toLowerCase();
 const families=[
  [/custom|forward|clearance|declar|broker|permit/,'Forwarding / Customs'],
  [/terminal|\bthc\b|port handling|jetty handling|wharf/,'THC / Terminal / Handling'],
  [/ocean|sea freight|vessel|barge|port to port|shipping/,'Port to Port / Ocean Freight'],
  [/factory|packing|stuffing|origin port/,'Factory to Port / Jetty'],
  [/destination port|import port|port b/,'Destination Port / Import'],
  [/site|final deliver|last mile/,'Port to Site / Delivery'],
  [/truck|haulage|transport|land|lorry/,'Land to Land (Port Klang)'],
  [/documentation|bill of lading|\bb\/l\b|edi|telex/,'Documentation / B/L / EDI'],
  [/crane|lift|rigging|forklift/,'Crane / Heavy Lift'],
  [/storage|demurrage|detention|warehouse/,'Storage / Demurrage'],
  [/insurance|fumigat|survey/,'Fumigation / Insurance']
 ];
 const matched=families.find(([pattern])=>pattern.test(lower));
 const section=matched?matched[1]:'Other charges';return alphabeticUnique([...(SOURCE_FEE_SUGGESTIONS[name]||[]),...(EXTRA_FEE_SUGGESTIONS[name]||[]),...(SOURCE_FEE_SUGGESTIONS[section]||[]),...(SUGGEST[section]||[]),...(EXTRA_FEE_SUGGESTIONS[section]||[])]);
};
function updateSectionSubtotal(rowId){
 const found=findFee(rowId);if(!found)return;
 for(const sup of doc.suppliers){
  const target=$(`[data-section-sum="${found.sec.id}:${sup.id}"]`);if(!target)continue;
  const values=found.sec.rows.map(r=>price(r.bids[sup.id],excelSum())).filter(v=>v!==null);
  target.textContent=values.length?MONEY(values.reduce((a,b)=>a+b,0)):'—';
 }
}
// V94A: single scroll owner in both axes, native sticky supplier header.
function installFloatingSupplierHeader(target){
 const scroller=target.querySelector('.sheet-scroller');
 const first=scroller?.querySelector('thead tr:first-child');
 if(!first)return;
 const refresh=()=>{
  const h=first.getBoundingClientRect().height;
  if(h>0)scroller.style.setProperty('--supplier-header-height',h+'px');
 };
 refresh();requestAnimationFrame(refresh);
 if(window.ResizeObserver){
  if(window.bmSupplierHeadObserver)window.bmSupplierHeadObserver.disconnect();
  window.bmSupplierHeadObserver=new ResizeObserver(refresh);
  window.bmSupplierHeadObserver.observe(first);
 }
}
function renderSections(){
 const target=$('#sectionList');const oldScroller=target.querySelector('.sheet-scroller');const previousLeft=oldScroller?.scrollLeft||0;const previousTop=oldScroller?.scrollTop||0;
 if(!$('#allUoms')){const dl=document.createElement('datalist');dl.id='allUoms';document.body.append(dl);refreshPresetLists()}
 if(!doc.sections.length){target.innerHTML='<div class="grid-empty">No fees yet. Click <strong>+ Add fee</strong> to start entering charges directly, or use <strong>+ Add section</strong> to organize them.</div>';refreshHistoryChoices();refreshWorkflow();applyFeeSearch();return}
 target.classList.toggle('reorder-mode',reorderMode);
 const withFx=!!doc.meta.showFx,cols=withFx?5:4,supplierCount=doc.suppliers.length,full=2+supplierCount*cols;
 // V11A: deterministic four-supplier column grid, independent of asynchronous fitting.
 const fourCols=(supplierCount===4)?`<colgroup class="bm-four-columns"><col style="width:2.4%"><col style="width:14.4%">${Array.from({length:4},()=>withFx?'<col style="width:5%"><col style="width:2.7%"><col style="width:3%"><col style="width:2.5%"><col style="width:7.6%">':'<col style="width:6.2%"><col style="width:2.6%"><col style="width:3.3%"><col style="width:8.7%">').join('')}</colgroup>`:'';
 // V157A: 5–6 suppliers get fixed, readable column widths and the table scrolls sideways.
 const manyW=[48,280,...Array.from({length:supplierCount},()=>withFx?[92,58,80,62,100]:[96,60,84,104]).flat()];
 const manyCols=supplierCount>=5?`<colgroup class="bm-many-columns">${manyW.map(w=>`<col style="width:${w}px">`).join('')}</colgroup>`:'';
 const manyStyle=supplierCount>=5?` style="width:${manyW.reduce((a,b)=>a+b,0)}px;min-width:${manyW.reduce((a,b)=>a+b,0)}px"`:'';
 const compactCols=`<colgroup class="worksheet-compact-cols"><col class="worksheet-number-col"><col class="worksheet-fee-col">${doc.suppliers.map(()=>'<col><col class="worksheet-qty-col"><col class="worksheet-uom-col">'+(withFx?'<col class="worksheet-fx-col">':'')+'<col>').join('')}</colgroup>`;
 $('#worksheetPanel').dataset.supplierCount=String(supplierCount);
 target.style.setProperty('--worksheet-suppliers',String(supplierCount));
 const head=`<thead><tr><th class="first sticky-num" rowspan="2">#</th><th class="fee sticky-fee" rowspan="2">Fee Description</th>${doc.suppliers.map((s,i)=>`<th class="supplier-heading" colspan="${cols}"><label class="grid-supplier-name"><span>Supplier ${i+1}</span><input data-supplier="${s.id}" data-field="name" value="${esc(s.name)}" placeholder="Enter supplier name" aria-label="Supplier ${i+1} name"><button type="button" class="sup-x" data-remove-supplier="${esc(s.id)}" title="Remove this supplier" aria-label="Remove supplier ${i+1}">×</button></label></th>`).join('')}</tr><tr>${doc.suppliers.map(()=>'<th class="rate">Cost per UOM</th><th class="qty">QTY</th><th class="uom">UOM</th>'+(withFx?'<th class="fx">Ex Rate</th>':'')+'<th class="amount">Total<br>(MYR)</th>').join('')}</tr></thead>`;
 let body='';let seq=0;
 for(const sec of doc.sections){
 body+=`<tr class="sheet-section-row" data-section-id="${esc(sec.id)}"><td colspan="${full}"><div class="sheet-section-title"><strong class="section-rename-target" data-section-name="${esc(sec.id)}" title="Double-click to rename this section" tabindex="0" role="button" aria-label="Rename section ${esc(sec.name)}; double-click or press Enter">${esc(sec.name)}</strong><span class="section-inline-tools"><button type="button" class="primary" data-add-fee="${esc(sec.id)}">+ Add Fee</button><button type="button" class="section-delete-icon" data-delete-section="${esc(sec.id)}" title="Delete this section" aria-label="Delete section ${esc(sec.name)}">×</button></span></div></td></tr>`;
 for(const r of sec.rows){seq++;
 body+=`<tr data-fee-row="${r.id}" data-section-id="${esc(sec.id)}" ${reorderMode&&!cantEdit()?'draggable="true" tabindex="0" aria-label="Drag fee to reorder; Alt and Arrow keys to move within section"':''} title="${reorderMode?'Drag fee to reorder within or between sections':'Double-click the row number to open fee details'}"><td class="sticky-num row-num">${seq}</td><td class="sticky-fee fee-cell"><div class="fee-cell-inside"><div class="fee-editor" data-fee-text="${esc(r.name||'')}"><textarea class="fee-input" data-name="${r.id}" rows="1" title="${esc(r.name||'')}" placeholder="Fee description" aria-label="Fee description">${esc(r.name||'')}</textarea></div><button class="details" data-detail="${r.id}" title="Fee details" aria-label="Fee details">⋯</button><button class="remove-fee" data-remove-fee="${r.id}" title="Delete fee" aria-label="Delete fee">×</button></div></td>${doc.suppliers.map(s=>{const b=r.bids[s.id]||{};return `<td class="rate"><div class="bid-rate-wrap"><input type="text" inputmode="decimal" maxlength="48" autocomplete="off" data-bid="${r.id}" data-sid="${s.id}" data-key="rate" value="${esc(b.rate??'')}" ${b.prevRate?`data-prev="${esc(b.prevRate)}" class="qt-has-prev" placeholder="was ${esc(b.prevRate)}" title="Rate in the job it was copied from: ${esc(b.prevRate)} · type = to keep it"`:'placeholder="—" title="USD requires an explicit FX rate; no automatic currency conversion"'} aria-label="Rate ${esc(s.name)}" ></div></td><td class="qty"><input type="text" inputmode="decimal" maxlength="24" autocomplete="off" data-bid="${r.id}" data-sid="${s.id}" data-key="qty" value="${esc(b.qty??'')}" placeholder="${esc(b.qtyPlaceholder||'—')}" ${b.qtyPlaceholder&&!(b.qty??'')?'data-source-hint title="Quantity from Excel"':''} aria-label="Quantity ${esc(s.name)}"></td><td class="uom"><input list="allUoms" autocomplete="off" data-bid="${r.id}" data-sid="${s.id}" data-key="uom" value="${esc(b.uom??'')}" placeholder="${esc(b.uomPlaceholder||'UOM')}" ${b.uomPlaceholder&&!(b.uom??'')?'data-source-hint title="Billing unit from Excel"':''} aria-label="UOM ${esc(s.name)}"></td>${withFx?`<td class="fx"><input type="text" inputmode="decimal" maxlength="24" autocomplete="off" data-bid="${r.id}" data-sid="${s.id}" data-key="fx" value="${esc(b.fx??'1')}"  aria-label="Exchange rate ${esc(s.name)}"></td>`:''}<td class="value amount" data-computed="${r.id}:${s.id}">${price(b)===null?pendingCell(b):'<span class="currency-number">'+MONEY(price(b))+'</span>'}</td>`}).join('')}</tr>`;
 }
 const subtotals=doc.suppliers.map(s=>{let sum=0,count=0;for(const r of sec.rows){const v=price(r.bids[s.id],excelSum());if(v!==null){sum+=v;count++}}sum=round(sum);return `<td colspan="${cols}" class="section-subtotal" data-section-sum="${sec.id}:${s.id}">${count?MONEY(sum):'—'}</td>`}).join('');
 body+=`<tr class="sheet-subtotal-row"><td colspan="2" class="sticky-fee"><strong>${esc(sec.name)} · Subtotal</strong></td>${subtotals}</tr>`;
 }
 // V163A: Excel-style total lines under the table (kept live by renderTotals).
 const foot=`<tfoot class="xl-foot">${[['fees','Total charges (MYR)'],['discount','Less discount'],['sst','SST'],['gross','Total (MYR)'],['svc',svcWords()+' (other suppliers)'],['grand2','Grand total (MYR)']].map(([k,l])=>`<tr class="xl-total-${k}"${(k==='svc'||k==='grand2')&&!(doc.services||[]).length?' hidden':''}><td class="sticky-num"></td><td class="sticky-fee xl-total-label">${l}</td>${doc.suppliers.map(s=>`<td colspan="${cols}" class="xl-total" data-grand="${k}:${esc(s.id)}"></td>`).join('')}</tr>`).join('')}</tfoot>`;
 target.innerHTML=`<div class="continuous-sheet"><div class="sheet-scroller" tabindex="0" aria-label="Supplier quotation comparison table"><table class="quote-grid ${withFx?'has-fx':'no-fx'}"${manyStyle}>${compactCols}${fourCols}${manyCols}${head}<tbody>${body}</tbody>${foot}</table></div></div>`;
 updateGrandTotals();
 // V94A: native sticky two-row header inside one two-axis scrolling viewport.
 installFloatingSupplierHeader(target);showReconciliationMarks();try{sqMarkTable();}catch(_){}
 // V70A: one horizontal owner. The previous two scrollbars synchronized each
 // other's scrollLeft while ResizeObserver recalculated widths; trackpads could
 // visibly oscillate in the sticky fee column.
 const scroller=target.querySelector('.sheet-scroller');
 if(scroller){
   scroller.scrollLeft=Math.min(previousLeft,Math.max(0,scroller.scrollWidth-scroller.clientWidth));
   scroller.scrollTop=Math.min(previousTop,Math.max(0,scroller.scrollHeight-scroller.clientHeight));
   // Use native browser wheel behavior, including inside fee textareas.
   // Do not intercept deltaX/deltaY or programmatically scroll the table.
 }
 // Fit is performed on render, zoom and actual viewport resize only. No
 // ResizeObserver on the moving table or scrollport: changes to scrollbar
 // geometry must never trigger another table layout while panning.
 scheduleSupplierFit();
 requestAnimationFrame(()=>target.dispatchEvent(new Event('scroll')));

 refreshHistoryChoices();refreshWorkflow();applyFeeSearch();
 if(cantEdit())refreshManagementStatus();
 if(typeof qxPaintSuppliers==='function')qxPaintSuppliers();
}
function updateComputed(r,s){const el=$(`[data-computed="${r.id}:${s.id}"]`);if(el){const p=price(r.bids[s.id]);el.innerHTML=p===null?pendingCell(r.bids[s.id]):'<span class="currency-number">'+MONEY(p)+'</span>'}updateSectionSubtotal(r.id);renderTotals()}
/* 1D21: "Lowest" is for a supplier that priced every fee; a total with prices still missing says so — it only looks low */
function totLowest(){const all=doc.suppliers.map(tot).filter(v=>v.priced&&!v.missing);return doc.suppliers.length>1&&all.length?Math.min(...all.map(v=>v.gross)):null}
/** 1D26 · the only supplier that priced every fee is not "Lowest": nobody it can be compared with yet */
function totOnly(){const T=doc.suppliers.map(tot).filter(v=>v.priced);return T.length>1&&T.filter(v=>!v.missing).length===1}
function totMark(el,v,lowest){el.classList.toggle('xl-lowest',!!v.priced&&!v.missing&&v.gross===lowest);el.classList.toggle('xl-only',!!v.priced&&!v.missing&&totOnly());const part=!!v.priced&&v.missing>0&&doc.suppliers.length>1;el.classList.toggle('xl-part',part);
 if(part){el.dataset.part=`${v.missing} fee${v.missing===1?'':'s'} not priced · `;el.title=`This total leaves out ${v.missing} fee${v.missing===1?'':'s'} this supplier has not priced`}else{delete el.dataset.part;el.removeAttribute('title')}}
function updateGrandTotals(){
 if(!doc)return;
 const lowest=totLowest();
 for(const s of doc.suppliers){const v=tot(s);
  const set=(k,txt,empty)=>{const el=document.querySelector(`[data-grand="${k}:${CSS.escape(s.id)}"]`);if(el){el.textContent=txt;el.classList.toggle('xl-empty',!!empty);}};
  set('fees',v.priced?MONEY(v.subtotal):'–',!v.priced);
  const d=amount(s.discount)||0;set('discount',d?'– '+MONEY(d):'–',!d);
  set('sst',v.sst?MONEY(v.sst):'–',!v.sst);
  set('gross',v.priced?MONEY(v.gross):'Not quoted',!v.priced);
  const g=document.querySelector(`[data-grand="gross:${CSS.escape(s.id)}"]`);if(g)totMark(g,v,lowest);}
 const anyD=doc.suppliers.some(s=>amount(s.discount)),anyS=doc.suppliers.some(s=>tot(s).sst);
 document.querySelectorAll('#sectionList .xl-total-discount').forEach(r=>r.hidden=!anyD);
 document.querySelectorAll('#sectionList .xl-total-sst').forEach(r=>r.hidden=!anyS);
}
// 1D86: the total of each supplier first; its discount and SST are opened when one has to be typed (or is there)
const TAX_OPEN=new Set();$('#supplierTotals')?.addEventListener('toggle',e=>{const d=e.target&&e.target.dataset&&e.target.dataset.tax;if(d)e.target.open?TAX_OPEN.add(d):TAX_OPEN.delete(d)},true);
function renderTotals(){try{updateGrandTotals();}catch(_){}
 if(!doc)return;
 const t=doc.suppliers.map(s=>({s,v:tot(s)}));
 // A displayed subtotal is not a fully comparable offer if suppliers have different scopes.
 const filled=t.filter(x=>x.v.priced>0);
 const comparable=filled.length>1 && filled.every(x=>x.v.missing===0);
 const lowest=comparable?Math.min(...filled.map(x=>x.v.gross)):null;
 $('#supplierTotals').innerHTML=t.map(({s,v},i)=>`<div class="total-card">
 <span>${esc(s.name||'Supplier '+(i+1))}</span>
 <strong>${v.priced>0?'RM '+MONEY(v.gross):'Not quoted'}</strong>
 <small>${comparable&&v.gross===lowest?'<span class="eligible">Lowest</span><br>':''}Equipment: ${esc((s.equipmentPlan||[]).filter(e=>Number(e.qty)>0&&String(e.type||'').trim()).map(e=>e.qty+' × '+e.type).join(', ')||'Not specified')}${sqActive(doc)&&Array.isArray(s.quotedEquipmentPlan)?`<br><span class="sq-note">Same-quantity comparison · supplier quoted ${esc(s.quotedEquipmentPlan.filter(e=>Number(e.qty)>0).map(e=>e.qty+' × '+e.type).join(', '))}</span>`:''}
 <br>NET: RM ${MONEY(v.net)} · SST: RM ${MONEY(v.sst)}${v.priced>0?qxSplitHtml(v.gross):''}</small>
 <details class="tax-more" data-tax="${esc(s.id)}"${TAX_OPEN.has(s.id)||amount(s.discount)>0||Number(v.sstCalcBase)>0||Number(v.sstPercent)>0?' open':''}><summary>Discount and SST</summary><div class="bm-tax-entry">
 <label>Discount (RM)<input type="number" data-supplier="${s.id}" data-field="discount" min="0" step="0.01" value="${esc(s.discount??'0')}"></label>
 <label>SST Calculation Base (RM)<input type="number" data-supplier="${s.id}" data-field="sstCalcBase" min="0" step="0.01" placeholder="e.g. 50000" value="${esc(v.sstCalcBase)}"></label>
 <label>SST (%)<input type="number" data-supplier="${s.id}" data-field="sstPercent" min="0" max="100" step="0.01" placeholder="6" value="${esc(v.sstPercent)}"></label>
 <label>SST Amount (RM)<input type="number" data-supplier="${s.id}" data-field="sstAmount" min="0" step="0.01" value="${esc(v.sst)}" aria-label="SST amount in RM for ${esc(s.name||'supplier '+(i+1))}"></label>
 </div><small class="tax-basis-audit">SST amount = base × SST %. Or type the amount the supplier prints.</small></details>
 </div>`).join('');
 refreshWorkflow();
 qtyNoteRender();
 $('#comparisonWarning').textContent='The totals count the priced fees only. Before you choose, check that every supplier covers the same work.';
}
/** 1D26 · the same fee for 2 containers from one supplier and for 1 from another: "Lowest" was the one that quoted for less, and nothing said so */
function qtyNoteRender(){const list=$('#sectionList');if(!list||!doc)return;let el=$('#qtyNote');
 const L=cantEdit()?[]:flatRows().filter(({r})=>sqfQtyDiffers(r)&&!sqfUnitsDiffer(r)&&sqfPriced(r).some(x=>!SQF_ONEOFF.test(String(x.b.uom||'').trim())));
 if(!L.length){el?.remove();return}
 if(!el){el=document.createElement('p');el.id='qtyNote';el.className='qt-qtynote';list.after(el);el.addEventListener('click',e=>{if(e.target.closest('button'))qxOpenSameQty()})}
 const one=L[0].r,q=[...new Set(sqfPriced(one).map(x=>sqfQ(x.b.qty)))].join(' and '),say=`<b>QTY is not the same for every supplier</b> on ${L.length} fee${L.length===1?'':'s'}, e.g. ${esc(one.name||'a fee')}: ${esc(q)}. If they quoted for the same shipment, compare them at one QTY.`;
 if(el._t!==say){el._t=say;el.innerHTML=`<span>${say}</span><button type="button">Same QTY for all suppliers</button>`}}
function findFee(id){for(const sec of doc.sections){const row=sec.rows.find(r=>r.id===id);if(row)return {sec,row}}return null;}
// V5A: optional, fee-specific commercial scope. Persisted in quotation JSON per fee row.
// Specific descriptions have priority over broad section names (e.g. THC inside Port charges).
const FEE_CONTEXT={
 fuel:{title:'Fuel surcharge details',help:'Clarify how the surcharge is applied and when it can change.',fields:[['basis','Surcharge basis','select',['','Fixed per trip','Per container','Percentage of base freight','Per km','Per litre','Other']],['applies','Applies to','text','e.g. Port Klang → site / haulage only'],['adjustment','Adjustment / validity trigger','text','e.g. Monthly diesel index, fixed until 30/11']]},
 thc:{title:'THC / terminal handling details',help:'Specify where and what terminal handling the price covers.',fields:[['terminal','Port / terminal','text','e.g. Port Klang Westports'],['scope','Handling scope','select',['','Origin THC','Destination THC','Lift-on / lift-off','Terminal handling + documentation','Other']],['unit','Billing scope','select',['','Per 20ft container','Per 40ft container','Per container','Per BL','Per shipment','Per CBM','Other']]]},
 forwarding:{title:'Forwarding / customs details',help:'Distinguish customs paperwork from physical inspection and transport.',fields:[['direction','Declaration direction','select',['','Export','Import','Both','Transit','Not applicable']],['declaration','Declaration / service scope','text','e.g. K1 / K2, clearance, permit application'],['inspection','Examination / permit included?','select',['','Included','Excluded','Subject to extra charge','Not applicable','To confirm']]]},
 freight:{title:'Ocean / barge freight details',help:'Make freight inclusions and shipment basis explicit.',fields:[['service','Service / shipping scope','select',['','FCL','LCL','Barge','Breakbulk','Other']],['term','Freight coverage / term','text','e.g. POL → POD, CIF, port-to-port'],['surcharges','BAF / other surcharges','select',['','Included','Excluded','Quoted separately','To confirm']]]},
 trucking:{title:'Transport / haulage details',help:'Confirm the road movement and charging conditions.',fields:[['route','Loading → unloading points','text','e.g. Boilermech Subang → Port Klang'],['trips','Trips / stops covered','text','e.g. 1 round trip, 2 unloading points'],['extras','Toll / waiting / fuel included?','select',['','Included','Excluded','Partially included','To confirm']]]},
 documentation:{title:'Documentation details',help:'Record what document and processing service is quoted.',fields:[['document','Document type','select',['','Original B/L','Sea Waybill','Telex Release','EDI','VGM','Certificate of Origin','Other']],['copies','Number of sets / copies','text','e.g. 3 originals + 3 copies'],['processing','Processing / release method','text','e.g. Electronic, physical pickup']]},
 storage:{title:'Storage / demurrage details',help:'Define the period covered and free-time rules.',fields:[['days','Charged days / period','text','e.g. 5 days after free period'],['freeTime','Free time allowance','text','e.g. First 7 calendar days'],['start','Charge start / trigger','text','e.g. Vessel discharge date']]},
 crane:{title:'Crane / heavy-lift details',help:'State the lift scope, rated capacity and site conditions.',fields:[['capacity','Crane capacity / lift load','text','e.g. 80T crane, 20T actual lift'],['duration','Hours / shifts included','text','e.g. 8-hour shift'],['mobilisation','Mobilisation / rigging','select',['','Included','Excluded','Quoted separately','To confirm']]]},
 fumigation:{title:'Fumigation / insurance details',help:'Capture the coverage and certificate requirements.',fields:[['coverage','Treatment / cover scope','text','e.g. Fumigation per container / insured cargo value'],['certificate','Certificate included?','select',['','Included','Excluded','On request','To confirm']],['basis','Charging basis','text','e.g. per container, % cargo value']]},
 general:{title:'Additional fee details',help:'Use for custom fees; only fill information relevant to the job.',fields:[['scope','Service scope','text','What work is included?'],['basis','Charging condition','text','e.g. per trip / per BL / after free time'],['exclusion','Not included / extra charges','text','e.g. Waiting, SST, port charges']]}
};
function contextFamily(){
 const name=($('#detailFeeName').value||'').toLowerCase(),cat=($('#detailFeeType').value||'').toLowerCase();
 // Fee name first, category as a fallback only.
 const pick=t=>/fuel|\bbaf\b|diesel|bunker/.test(t)?'fuel':/\bthc\b|terminal handling|terminal charge|wharfage|lift.on|lift.off|port local charges/.test(t)?'thc':/forward|customs|clearance|declaration|broker|agency fee/.test(t)?'forwarding':/demurrage|detention|storage|warehouse rent/.test(t)?'storage':/crane|heavy lift|forklift|rigging/.test(t)?'crane':/fumigat|insurance|survey fee/.test(t)?'fumigation':/\bb\/l\b|bill of lading|telex|document|\bedi\b|certificate|\bvgm\b/.test(t)?'documentation':/ocean freight|barge|\bfcl\b|\blcl\b|sea freight|marine freight/.test(t)?'freight':/transport|haulage|trucking|delivery|low loader|lorry|inland|road freight/.test(t)?'trucking':null;
 return pick(name)||pick(cat)||'general';
}
let draftContext={};
function captureFeeContext(){const box=$('#feeContextFields');if(!box)return;for(const input of box.querySelectorAll('[data-fee-context]')){const family=input.dataset.family,key=input.dataset.feeContext;draftContext[family]=draftContext[family]||{};draftContext[family][key]=String(input.value||'').slice(0,300)}}
function renderFeeContext(){captureFeeContext();const family=contextFamily(),cfg=FEE_CONTEXT[family];$('#feeContextTitle').textContent=cfg.title;$('#feeContextHelp').textContent=cfg.help;const vals=draftContext[family]||{};$('#feeContextFields').innerHTML=cfg.fields.map(([key,label,type,options])=>{
 const val=String(vals[key]||'');return `<label>${esc(label)}${type==='select'?`<select data-fee-context="${key}" data-family="${family}">${options.map(x=>`<option value="${esc(x)}" ${x===val?'selected':''}>${esc(x||'Not specified')}</option>`).join('')}</select>`:`<input data-fee-context="${key}" data-family="${family}" maxlength="300" value="${esc(val)}" placeholder="${esc(options)}">`}</label>`;
 }).join('');}
function openFeeDetails(id){if(cantEdit())return toast(holdSay());const f=findFee(id);if(!f)return;activeFee=id;pendingImages=Array.isArray(f.row.images)?f.row.images.map(x=>({...x})):[];$('#feeModalTitle').textContent=f.row.name||'Fee details';$('#detailFeeName').value=f.row.name||'';$('#detailFeeType').innerHTML=CATS.map(x=>`<option value="${esc(x)}" ${x===f.sec.name?'selected':''}>${esc(x)}</option>`).join('');$('#detailFeeType').value=f.sec.name;if(!CATS.includes(f.sec.name))$('#detailFeeType').insertAdjacentHTML('afterbegin',`<option value="${esc(f.sec.name)}" selected>${esc(f.sec.name)}</option>`);
$('#detailExplanation').value=f.row.explanation||'';const withCur=(list,v)=>v&&!list.includes(v)?[...list,v]:list;$('#detailTonnage').innerHTML=withCur(['','1T','3T','5T','10T','13T','15T','20T','25T','30T','35T','40T','50T','60T','80T','100T'],f.row.tonnage).map(x=>`<option value="${x}" ${f.row.tonnage===x?'selected':''}>${x||'Not specified'}</option>`).join('');$('#detailLength').innerHTML=withCur(['','10FT','14FT','15FT','17FT','20FT','24FT','30FT','40FT','45FT','48FT'],f.row.lengthFt).map(x=>`<option value="${x}" ${f.row.lengthFt===x?'selected':''}>${x||'Not specified'}</option>`).join('');$('#detailContainer').innerHTML=withCur(['','20GP','20DG','40GP','40HC','40FR','40FT','LCL','BARGE','Low loader','Crane','Forklift','Lorry crane (HIAB)','OTHER'],f.row.container).map(x=>`<option value="${x}" ${f.row.container===x?'selected':''}>${x||'Not specified'}</option>`).join('');$('#detailMeasurement').value=f.row.measurement||'';$('#detailEvidence').value=f.row.evidence||'';draftContext=(f.row.extraDetails && typeof f.row.extraDetails==='object' && !Array.isArray(f.row.extraDetails))?JSON.parse(JSON.stringify(f.row.extraDetails)):{};renderEvidenceGallery(f.row);$('#feeContextFields').innerHTML='';setFields();prepareDialog('#feeModal');$('#detailFeeName').focus();}
function setFields(){const t=($('#detailFeeType').value+' '+$('#detailFeeName').value).toLowerCase();$('#vehicleDetails').hidden=!/transport|land to land|haulage|trucking|delivery|crane|low loader|lorry/i.test(t);$('#containerDetails').hidden=!/ocean|freight|container|port to port|thc|terminal|jetty/i.test(t);renderFeeContext();}
function closeFee(){pendingImages=[];draftContext={};activeFee=null;$('#feeModal').hidden=true;}
function renderEvidenceGallery(row){if(!row)return;const list=pendingImages;$('#detailImageGallery').innerHTML=list.map((x,i)=>`<div class="evidence-tile"><img src="${esc(x.data)}" alt="${esc(x.name||'Evidence image')}"><span title="${esc(x.name)}">${esc(x.name)}</span><button type="button" data-remove-image="${i}" aria-label="Remove evidence image">Remove</button></div>`).join('')||'<small>No evidence attached.</small>'}
function compressEvidence(file){return new Promise((resolve,reject)=>{if(!/^image\/(png|jpeg|webp)$/.test(file.type))return reject(Error('Images only: PNG, JPEG or WebP'));if(file.size>12*1024*1024)return reject(Error('Image exceeds 12MB'));const img=new Image,fr=new FileReader;fr.onerror=()=>reject(Error('Cannot read image'));fr.onload=()=>{img.onload=()=>{const scale=Math.min(1,1100/Math.max(img.width,img.height));const c=document.createElement('canvas');c.width=Math.round(img.width*scale);c.height=Math.round(img.height*scale);const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(img,0,0,c.width,c.height);let quality=.72,uri=c.toDataURL('image/jpeg',quality);while(uri.length>360000&&quality>.30){quality-=.12;uri=c.toDataURL('image/jpeg',quality)}if(uri.length>450000)return reject(Error('Image too large after compression'));resolve({name:file.name.slice(0,120),data:uri})};img.onerror=()=>reject(Error('Invalid image'));img.src=fr.result};fr.readAsDataURL(file)})}
$('#detailImages').addEventListener('change',async e=>{try{const files=[...e.target.files];if(files.length+pendingImages.length>3)throw Error('Maximum three evidence images per fee');const images=await Promise.all(files.map(compressEvidence));pendingImages.push(...images);renderEvidenceGallery({images:pendingImages})}catch(err){toast(err.message)}finally{e.target.value=''}});
$('#detailImageGallery').addEventListener('click',e=>{const b=e.target.closest('[data-remove-image]');if(!b)return;pendingImages.splice(Number(b.dataset.removeImage),1);renderEvidenceGallery({images:pendingImages})});
// V18A: no signatures or approve/reject workflow. Finalization is a protected
// server-side decision. All non-finalized documents remain editable.
/* 1C65: the lowest total among the suppliers that priced every fee (null when none did) */
function qxRecommended(){if(!doc)return null;const c=doc.suppliers.map((s,i)=>({id:s.id,name:String(s.name||'').trim(),t:tot(s)})).filter(x=>x.name&&x.t.complete&&x.t.gross>0).sort((a,b)=>a.t.gross-b.t.gross);
 return c.length?{id:c[0].id,name:c[0].name,gross:c[0].t.gross}:null}
/* 1D55 (asked) · a Local job: whoever prepares it chooses the supplier, the manager approves that choice (another one can still be taken), the COO reviews */
const pickedOf=d=>d&&jobDir(d.meta)==='Local'&&d.meta.pickedSupplierId&&d.suppliers.find(s=>s.id===d.meta.pickedSupplierId&&String(s.name||'').trim())||null;
const pickMore=(d,s,rec)=>{const t=tot(s);if(!t.priced)return `${s.name} has no price in this job yet.`;const m=`RM ${MONEY(t.gross)}`;if(!t.complete)return `${m}, ${t.total-t.priced} of ${t.total} fees not priced yet.`;if(!rec)return m+'.';const more=Math.round((t.gross-rec.gross)*100)/100;return rec.id===s.id||more<=0?`${m}, the lowest total.`:`${m}. ${rec.name} is RM ${MONEY(more)} lower.`};
function pickPaint(select,rec,stage,done,mine,why){const box=$('#pickSupplierBox'),el=$('#pickSupplier'),local=jobDir(doc.meta)==='Local';if(!box||!el)return;const prep=stage==='Preparing';box.hidden=!local;
 const lab=$('#finalPickSaid'),sl=select.closest('label');
 if(local){el.innerHTML=select.innerHTML.replace('Choose winning supplier','Choose the supplier').replace(/ selected(="")?/g,'');el.value=mine?.id||(prep&&rec?rec.id:'');const s=doc.suppliers.find(x=>x.id===el.value);$('#pickSupplierWhy').textContent=!s?'No supplier has priced every fee yet. Choose one, or fill in the prices.':(!mine&&prep?'Chosen for you. ':'')+pickMore(doc,s,rec)}
 // the manager sees the choice and approves it; the list comes with one click
 const show=local&&mine&&!done;if(lab){lab.hidden=!show;if(show){const by=String((doc.decisionHistory||[]).slice().reverse().find(h=>h.action==='to_manager')?.by||doc.meta.preparedBy||'').trim(),now=doc.suppliers.find(x=>x.id===select.value)||mine;lab.innerHTML=`<b>${esc(now.name)}</b><span>${now.id===mine.id?`Chosen${by?' by '+esc(by):' for this job'}. `:`Instead of ${esc(mine.name)}. `}${esc(pickMore(doc,now,rec))}</span><button type="button" class="pk-more" data-pick-other>${lab.dataset.open==='1'?`Back to ${esc(mine.name)}`:'Take another supplier'}</button>`}}
 const list=!show||lab.dataset.open==='1';if(sl)sl.hidden=!list;if(why)why.hidden=!!show}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-pick-other]');if(!b||b.disabled)return;const lab=$('#finalPickSaid');lab.dataset.open=lab.dataset.open==='1'?'':'1';if(!lab.dataset.open)delete $('#finalSupplierSelect').dataset.picked;refreshManagementStatus();if(lab.dataset.open==='1')$('#finalSupplierSelect')?.focus()});
document.addEventListener('change',e=>{if(e.target.id==='pickSupplier'&&doc&&!cantEdit()){doc.meta.pickedSupplierId=e.target.value;delete $('#finalSupplierSelect').dataset.picked;changed();refreshManagementStatus()}
 else if(e.target.id==='finalSupplierSelect'&&doc&&pickedOf(doc))refreshManagementStatus()});
const meName=()=>{try{const u=window.BM_CURRENT_USER||(window.parent!==window?window.parent.BM_CURRENT_USER:null)||{};return String(u.displayName||u.username||'').trim()}catch(_){return ''}};
function myRole(){try{return window.BM_CURRENT_ROLE||window.BM_CURRENT_USER?.role||''}catch(_){return ''}}
/* 1C91: the Approve right, as the server decides it — administrators; Manager accounts unless an administrator took it
   away; anyone an administrator gave it to */
function canApproveUser(u){u=u||{};if(u.role==='admin')return true;const p=u.permissions||{};return p.approve==null?u.role==='manager':p.approve==='edit'}
function amApprover(){try{return canApproveUser(window.BM_CURRENT_USER||{role:myRole()})}catch(_){return myRole()==='manager'}}
(window.BM_AUTH_READY||Promise.resolve()).then(()=>{try{if(doc)refreshManagementStatus()}catch(_){}}).catch(()=>{});
function refreshManagementStatus(){if(doc&&cantEdit()){const q=$('#qxPjq');if(q)q.hidden=true}
 if(!doc)return;
 try{refreshWorkOrders()}catch(_){}
 const stage=doc.finalizedAt||doc.managementDecision?.status==='Approved'?'Finalized':(doc.managementDecision?.status||'Preparing');
 // 1C36: two levels — the manager approves (finalize & lock); 'Manager Approved' / 'COO Review' are older stages that
 // the manager can still approve
 const waiting=stage==='Manager Approved',locked=stage==='Finalized'||waiting;
 const shut=locked||cantEdit();   // 1D21: also for an account that only reads Jobs, and while the job is with the manager
 const panel=$('#quoteEditor');
 panel.classList.toggle('management-locked',shut);holdPaint();
 panel.classList.toggle('qx-final',stage==='Finalized');   // 1C67: approve / send back / the reason box are hidden once it is final
 const reopen=stage==='Finalized'&&amApprover();panel.classList.toggle('qx-reopen',reopen);   // 1D05: … except for an approver, who can send an approved job back
 const lastReturn=(doc.decisionHistory||[]).slice().reverse().find(event=>event.action==='to_preparing'&&event.reason);
 $('#finalStatus').textContent=(locked&&!waiting)?`Finalized & locked · ${doc.quotationNumber||''} · Winning supplier: ${doc.suppliers.find(s=>s.id===doc.selectedSupplierId)?.name||'Previously finalized'}`:stage==='Manager Approved'?`Job approval: Manager Approved · waiting for the invoice — the manager's approval of the invoice in AI Verification approves and locks this job`:`Job approval: ${stage}${shut?'':' · Editable until the job is locked'}${lastReturn&&stage==='Preparing'?' · Sent back: what has to change stands at the top of the job':''}`;
 const select=$('#finalSupplierSelect'),last=select.dataset.picked||doc.selectedSupplierId||'';
 // 1C65: the supplier that priced every fee at the lowest total is chosen for the manager (who can still pick another)
 const rec=qxRecommended();
 select.innerHTML='<option value="">Choose winning supplier</option>'+doc.suppliers.map((s,i)=>{const t=tot(s);if(!String(s.name||'').trim()&&!t.priced)return '';return `<option value="${esc(s.id)}">${esc(s.name||'Supplier '+(i+1))}${t.priced?` · RM ${MONEY(t.gross)}${t.complete?'':' · '+t.priced+'/'+t.total+' priced'}`:''}${rec&&rec.id===s.id?' · lowest complete':''}</option>`}).join('');
 const mine=pickedOf(doc),chose=select.dataset.picked||mine?.id||'';   // 1D55: a Local job: the supplier the person who prepared it chose
 if(chose&&!locked&&doc.suppliers.some(s=>s.id===chose))select.value=chose;else if(doc.suppliers.some(s=>s.id===last))select.value=last;else if(rec&&!locked)select.value=rec.id;
 try{const nm=meName();if(nm){const mi=$('[data-meta="managerName"]'),pi=$('[data-meta="preparedBy"]');if(mi&&!mi.value)mi.placeholder=`${nm} — filled in when you approve`;if(pi&&!pi.value)pi.placeholder=`${nm} — filled in when you send it`}}catch(_){}
 const why=$('#finalSupplierWhy');if(why)why.textContent=locked&&!waiting?'':rec?(select.value===rec.id?`Chosen for you: ${rec.name} has the lowest total of the suppliers that priced every fee (RM ${MONEY(rec.gross)}). Pick another if the scope differs.`:`Lowest complete total: ${rec.name} · RM ${MONEY(rec.gross)}.`):'No supplier has priced every fee yet.';
 pickPaint(select,rec,stage,locked&&!waiting,mine,why);
 // 1C23: a locked quotation can still be compared with past prices (the History panel only reads)
 panel.querySelectorAll('input,textarea,select').forEach(el=>{el.disabled=shut&&!el.closest('#historyPricePanel,#jaPage')&&el.id!=='feeQuickSearch'&&!(reopen&&el.id==='cooReturnReason')});   // 1D75: a locked job is read: its fees can be searched   // 1C79: Analysis keeps its filters (it edits nothing on a locked job)
 panel.querySelectorAll('button').forEach(el=>{
  if(el.id==='quotationMoreActions'||el.id==='duplicateQuotation'||el.id==='backLibrary'||el.id==='worksheetExit'||el.id==='worksheetExpand'||el.id==='sheetMoveLeft'||el.id==='sheetMoveRight'||el.id==='sheetZoomOut'||el.id==='sheetZoomIn'||el.id==='exportJson'||el.id==='exportCsv'||el.id==='printQuotation'||el.id==='historyToggle'||el.id==='checkPriceHistory'||el.dataset.jump)return;
  // 1C67: reading, comparing and the next step stay open on a locked quotation — "Create work order" (the step after the
  // approval) was greyed out, and so were the price-change and fee-by-fee buttons that only read
  // 1C79: Analysis opens on an approved job (to read and compare); its "Edit prices" is not there (jaEditable)
  if(el.id==='createWorkOrder'||el.id==='exportExcel'||el.id==='qdJump'||el.id==='jaOpenBtn'||el.closest('#jaPage')||el.classList.contains('from-trip-link')||el.matches('.qi-in,.qi-chip,#qiDialog [data-q="close"],#qiDialog [data-q="ask"]')||el.closest('#qxPriceChange,.qx-pc,.qd,#linkedWorkOrders,#linkedInvoiceStatus,.quote-workflow,#qxNext,#qxGlance'))return;
  if(el.closest('#quoteEditor') && !el.closest('#historyPricePanel'))el.disabled=shut;
  if(el.id==='cooReviewQuotation'||el.id==='finalizeQuotation'&&waiting)el.disabled=false;   // 1C36: set below
 });
 const role=myRole();
 const canApprove=['Manager Review','COO Review','Manager Approved'].includes(stage)||(stage==='Preparing'&&['manager','admin'].includes(role));
 $('#finalizeQuotation').disabled=stage==='Finalized'||!canApprove;
 if(waiting)$('#finalSupplierSelect').disabled=false;
 $('#finalizeQuotation').title=stage==='Preparing'&&!['manager','admin'].includes(role)?'Send it to the manager first':'';
 $('#sendManager').disabled=shut;
 $('#sendCoo').disabled=shut;
 $('#returnPrepare').disabled=locked&&!waiting&&!reopen;$('#cooSendBack').disabled=locked;
 // 1C52: the Review right (User Management → Review records), not only the COO. Several reviewers can each review once;
 // everybody who opens the quotation sees who reviewed it, as what and when.
 const R=window.BMReview,reviews=R?R.list(doc):(doc.cooReview?.at?[doc.cooReview]:[]),cooBtn=$('#cooReviewQuotation'),cooState=$('#cooReviewState');
 const sent=['Manager Review','COO Review','Manager Approved','Finalized'].includes(stage),approved=['Manager Approved','Finalized'].includes(stage);
 const canRev=R?R.can():['coo','admin'].includes(role),mineDone=R?R.mine(doc):!!doc.cooReview?.at;
 const hist=(doc.decisionHistory||[]).slice().reverse();
 const prep=hist.find(h=>h.action==='to_manager'||h.action==='to_coo'),appr=hist.find(h=>['finalize','finalize_by_invoice'].includes(h.action));
 const when=x=>x?`${x.by||''}${x.by&&x.at?' · ':''}${displayQuoteDate(localDay(x.at))}`:'';
 const names=reviews.map(r=>`${r.by||'Someone'}${r.role?' ('+r.role+')':''}`);
 // 1C53: the stamp next to the title — "COO REVIEWED · name · date", or "WAITING FOR REVIEW" once the manager approved it (1D87: as in the list)
 const sealEl=$('#editorReviewSeal');if(sealEl)sealEl.innerHTML=R?R.seal(doc,{pending:approved,waitText:'Approved by the manager · not reviewed by the COO yet'}):'';
 if(cooBtn){cooBtn.hidden=mineDone||!canRev||!sent;cooBtn.disabled=!sent||mineDone||!canRev;cooBtn.textContent=reviews.length?'✓ Add my review':'✓ Mark as reviewed';cooBtn.title='';}
 if(cooState)cooState.textContent=reviews.length?(R?R.text(doc):'Reviewed by '+names.join(', '))+'.'+(canRev&&!mineDone&&sent?' Nothing more is needed — you can add your own review too.':'')
  :!sent?'Still being prepared. It can be reviewed as soon as it is sent to the manager.'
  :canRev?(approved?'The manager has approved it. Look through it and press “Mark as reviewed” when you are satisfied.':'It is with the manager. You do not have to wait for the approval — look through it and press “Mark as reviewed” when you are satisfied.')
  :'Not reviewed yet. Accounts with the Review right mark it as reviewed — everyone sees it here.';
 const steps=$('#cooReviewSteps');
 if(steps){
  const li=(state,mark,t,sub)=>`<li class="${state}"><i>${mark}</i><div>${t}${sub?`<small>${esc(sub)}</small>`:''}</div></li>`;
  const last=reviews[reviews.length-1];
  steps.innerHTML=li(sent?'done':'now',sent?'✓':'1','Sent to the manager',sent?when(prep):'Not yet — still being prepared')
   +li(approved?'done':sent?'wait':'',approved?'✓':'M','Manager approval',approved?when(appr):sent?'Waiting for the manager':'—')
   +li(reviews.length?'done':sent?'now':'',reviews.length?'✓':'R','Review',reviews.length?names.join(', ')+(last&&last.at?' · '+displayQuoteDate(localDay(last.at)):''):approved?'Waiting for a reviewer':sent?'Waiting for a reviewer — does not need the approval first':'—');}
 // 1C96: each plate says where its step stands (the review does not wait for the approval)
 for(const [step,id,st,word] of [['prep','#apChipPrep',sent?'done':'now',sent?'Sent':'Being prepared'],['appr','#apChipAppr',approved?'done':sent?'now':'',approved?'Approved':sent?'Waiting for approval':'Not sent yet'],
   ['rev','#apChipRev',reviews.length?'done':sent?'now':'',reviews.length?'Reviewed':sent?'Waiting for review':'Not sent yet']]){
  const card=document.querySelector(`#approvalPanel [data-step="${step}"]`),chip=$(id);if(card){card.dataset.st=st;const no=card.querySelector('.ap-h>i');if(no){no.dataset.no=no.dataset.no||no.textContent;no.textContent=st==='done'?'✓':no.dataset.no}}if(chip)chip.textContent=word}
 const hint=$('#apPrepHint');if(hint)hint.textContent=approved?'Approved and locked. If something has to change, ask the manager to send it back.':sent?'It is with the manager. If something has to change, ask for it to be sent back.':'Fill in the project, the suppliers and the rates, then send it. It can still be edited until it is approved.';
 const fs=$('#finalStatus');if(fs&&sent)fs.textContent+=reviews.length?` · ✓ Reviewed by ${names.join(', ')}`:' · Review: not yet';
 $('#returnPrepare').textContent=waiting?'Withdraw the approval':($('#returnPrepare').dataset.label||($('#returnPrepare').dataset.label=$('#returnPrepare').textContent));
}
/* 1D72 (asked) · sending a job back, and the answer to it: one box (bm_sendback.js). What has to change stands at the top of the job as a list */
let WF_SAID='';
const wfWhy=()=>{const t=$('#toast');return t&&t.style.display==='block'?String(t.textContent||''):''};
const movesOf=()=>(doc&&doc.decisionHistory||[]).filter(h=>/^(to_|finalize)/.test(String(h&&h.action||''))).reverse();
const meId=()=>{try{const u=window.BM_CURRENT_USER||(window.parent!==window?window.parent.BM_CURRENT_USER:null)||{};return String(u.id||'')}catch(_){return ''}};
/** the step that sent it back, when the job has not moved since */
const sentBackNow=()=>{const h=movesOf()[0];return h&&h.action==='to_preparing'&&(doc.managementDecision?.status||'Preparing')==='Preparing'&&String(h.reason||'').trim()?h:null};
const backTo=()=>{const h=movesOf().find(x=>x.action==='to_manager'||x.action==='to_coo'),n=String(h&&h.by||doc.createdBy||'').trim();return /^Legacy/.test(n)?'':n};
const jobSaid=()=>doc.quotationNumber||doc.meta&&doc.meta.project||'this job';
function askBack(){
 if(!doc||WF_BUSY)return;let warn='';
 if(doc.managementDecision?.status==='Finalized'||doc.finalizedAt){      // 1D05: the approval is taken back — say what goes with it
  const winner=doc.suppliers.find(s=>s.id===doc.selectedSupplierId)?.name||'',left=(doc.id===QX_WO.id?QX_WO.list:[]).filter(o=>o.status==='Issued').map(o=>`${o.woNo}${o.supplier?' ('+o.supplier+')':''}`);
  warn=`The approval${winner?' of '+winner:''} is taken back, and the job has to be approved again.${left.length?` Work order ${left.join(', ')} is already issued and stays. Cancel it if the supplier changes.`:''}`}
 BMSendBack.back({id:doc.id,name:jobSaid(),to:backTo(),warn,about:{label:'Which supplier?',items:[...new Set(doc.suppliers.map(s=>String(s.name||'').trim()).filter(Boolean))]},
  send:async text=>{$('#cooReturnReason').value=text;await workflowAction('to_preparing');if((doc.managementDecision?.status||'')!=='Preparing')throw new Error(wfWhy());return true}})}
function askAgain(){
 const b=sentBackNow();if(!doc||WF_BUSY||!b)return;
 BMSendBack.again({id:doc.id,name:jobSaid(),to:b.by||'',reason:b.reason,send:async text=>{WF_SAID=text;try{await workflowAction('to_manager')}finally{WF_SAID=''}if(doc.managementDecision?.status!=='Manager Review')throw new Error(wfWhy());return true}})}
// 1D31: one press, one step — a double click sent the job back (or on) twice, with two notices
let WF_BUSY=false;
async function workflowAction(action){if(WF_BUSY)return;WF_BUSY=true;try{return await workflowStep(action)}finally{WF_BUSY=false}}
/* 1D75 · the question before something that counts: a box of the system with what it is about (bm_ask.js) */
const askYes=o=>window.BMAsk?BMAsk.yes(o):Promise.resolve(confirm([o.title,o.warn,o.text].filter(Boolean).join('\n\n')));
async function workflowStep(action){
 if(!doc)return;const asked=doc.id,same=()=>!!doc&&doc.id===asked;   // … and the answer counts for the job it was asked about
 // 1C65: whoever sends it is the preparer, whoever approves it is the manager — when the names were not typed
 const nm=meName();
 if(nm&&action==='to_manager'&&!String(doc.meta.preparedBy||'').trim()){doc.meta.preparedBy=nm;syncProjectInputs(doc.meta);dirty=true}
 if(nm&&action==='finalize'&&!String(doc.meta.managerName||'').trim()){doc.meta.managerName=nm;syncProjectInputs(doc.meta);dirty=true}
 if(action==='finalize'&&!String(doc.meta.preparedBy||'').trim()){const by=String(doc.createdBy||'').trim();const pb=by&&!/^Legacy/.test(by)?by:nm;if(pb){doc.meta.preparedBy=pb;syncProjectInputs(doc.meta);dirty=true}}
 // 1D55: a Local job goes with the supplier chosen by the person who sends it
 if(action==='to_manager'&&jobDir(doc.meta)==='Local'){const id=$('#pickSupplier')?.value||'',s=doc.suppliers.find(x=>x.id===id);if(!s&&doc.suppliers.some(x=>String(x.name||'').trim()&&tot(x).priced>0)){$('#pickSupplierBox')?.scrollIntoView({block:'center'});$('#pickSupplier')?.focus({preventScroll:true});return toast('Choose the supplier first, then send it to the manager.')}
  if(s&&doc.meta.pickedSupplierId!==id){doc.meta.pickedSupplierId=id;dirty=true}}
 // 1C99: sent without one complete price the manager can only send it back — say so before it goes
 if(action==='to_manager'&&!doc.suppliers.some(s=>String(s.name||'').trim()&&tot(s).priced>0)&&(!(await askYes({title:'Send it without a complete price?',text:'No named supplier has a complete price yet (rate, QTY and UOM), so the manager cannot approve this job.',button:'Send it anyway',no:'Go back'}))||!same()))return;
 if(dirty&&action!=='coo_review'&&!(await save()))return;
 let credential='',supplier_id='',reason='';
 if(action==='to_preparing'){reason=String(document.getElementById('cooReturnReason')?.value||'').trim();if(reason.length<10)return askBack()}      // 1D72: the reason comes from the box (askBack), which says too what goes with an approval that is taken back
 if(action==='to_manager')reason=WF_SAID;      // … and what was changed from the box of whoever changed it (askAgain)
 if(action==='finalize'){
  supplier_id=$('#finalSupplierSelect').value;
  const selected=doc.suppliers.find(s=>s.id===supplier_id);
  if(!selected||!String(selected.name||'').trim())return toast('Select a named supplier first');
  // 1D21: what the total leaves out is said before the approval — fees the chosen supplier has not priced, and a fumigation / insurance line without a rate
  const gone=tot(selected).missing,L=svcList(),bare=[...new Map(L.filter(x=>String(x.name||x.kind||'').trim()).map(x=>[svcKind(x),x])).values()].filter(x=>!L.some(y=>svcKind(y)===svcKind(x)&&svcAmount(y)!==null)).map(x=>String(x.name||x.kind).trim());
  const out=[...(gone?[`${gone} fee${gone===1?'':'s'} ${selected.name} has not priced`]:[]),...(bare.length?[`${bare.slice(0,4).join(', ')} (no rate yet)`]:[])];
  const g=qxGrand(selected);
  if(!(await askYes({title:`Approve ${doc.quotationNumber||'this job'}?`,rows:[['Project',doc.meta.project],['Supplier',String(selected.name).trim()],[g.svc?'Comparison':'Total',`RM ${MONEY(g.gross)}${g.sst?' with SST':''}`],...(g.svc?[[svcWords(),`RM ${MONEY(g.svc)}`],['Total',`RM ${MONEY(g.grand)}`]]:[])],warn:out.length?`Not in the total: ${out.join(' and ')}.`:'',text:'The job is locked after this. To change it, send it back.',button:'Approve & lock'}))||!same())return;
  // V19A: no browser credential prompt; finalization remains an explicit confirm action.
 }
 try{
  const result=await api('/'+encodeURIComponent(doc.id)+'/management-decision',{
   method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({action,credential,supplier_id,reason})});
  doc=result.quotation;doc._dbRevision=result.updatedAt;dirty=false;if(action==='to_preparing'&&document.getElementById('cooReturnReason'))document.getElementById('cooReturnReason').value='';
  refreshManagementStatus();refreshWorkflow();status('Job '+result.status,true);toast(action==='to_preparing'?`Sent back${backTo()?' to '+backTo():''}.`:action==='to_manager'?'Sent to the manager.':action==='finalize'?'Approved and locked.':'Workflow: '+result.status);
  if(action==='to_preparing')try{$('#qxHold').scrollIntoView({block:'center',behavior:'smooth'})}catch(_){}
  try{BUDGET&&BUDGET.open(doc)}catch(_){}   // 1D13: approved — the quote is taken off the budget (sent back: it is free again)
  // V1C·16: the server tells the manager / COO itself (Approvals bell, and e-mail when it is set up)
  if(window.BMNotifySent)BMNotifySent(result.notified);
  // 1C68: approving made its work order (a Draft) — say so, with the way to it
  const stay=action==='to_preparing'&&result.workOrdersLeft||[];   // 1D05
  if(stay.length)setTimeout(()=>toast(`Work order ${stay.map(o=>`${o.woNo}${o.supplier?' '+o.supplier:''} (${o.status})`).join(' · ')} is still there. Cancel it if the supplier changes.`),1600);
  const wm=result.workOrder&&result.workOrder.made;
  if(wm){try{refreshWorkOrders()}catch(_){}
   const all=(result.workOrder.all||[wm]);   // 1C85: one work order for each supplier (the forwarder, fumigation, insurance …)
   setTimeout(()=>toast(all.length>1?`${all.length} work orders made from this job (Drafts), one for each supplier: ${all.map(w=>`${w.woNo}${w.supplier?' '+w.supplier:''}`).join(' · ')}.`:`Work order ${wm.woNo} made from this job (Draft) — “Open work order” at the top takes you to it.`),1600);
   setTimeout(()=>{try{const b=$('#qxNext');if(b&&!b.hidden){b.scrollIntoView({behavior:'smooth',block:'center'});b.classList.add('flash');setTimeout(()=>b.classList.remove('flash'),2400)}}catch(_){}},900)}
  const told=result.notified&&(result.notified.recipients||[]).length&&(result.notified.mail||result.notified.mailto);
  // When a reviewer address is present, request an Outlook draft after the internal handoff — only when the server
  // could not e-mail anyone itself. The user must still press Send in Outlook; do not mark an email as delivered.
  if(action==='to_coo'){
   // 1C23: nothing for the COO yet — the quotation waits for the supplier's invoice in AI Verification
   toast(result.status==='Finalized'?'Approved — the invoice was already approved by the COO, so the job is approved and locked':'Approved by the manager — waiting for the invoice. The COO\'s approval of the invoice in AI Verification finalizes and locks it.');
  }else if(action==='to_manager'&&!told){
   const role=action==='to_manager'?'manager':'coo';
   const email=String(doc.meta?.[role==='manager'?'managerEmail':'cooEmail']||'').trim();
   if(email)draftReviewEmail(role);
   else toast('Handoff recorded. Enter the '+(role==='manager'?'Manager':'COO')+' email to open an Outlook draft.');
  }
 }catch(e){toast(e.message);
  // 1D21: decided already (by a colleague, or by the first press whose answer was lost): the page shows where the job stands now, not where it stood
  if(e.status===409&&doc)try{const id=doc.id,r=(await api('/'+encodeURIComponent(id))).quotation;if(!doc||doc.id!==id||String(r.managementDecision?.status||r.status||'')===String(doc.managementDecision?.status||''))return;
   for(const k of SV_SERVER)if(k!=='excelSource'&&k!=='totals'&&(k!=='_dbRevision'||!dirty)){if(k in r)doc[k]=r[k];else if(k!=='_dbRevision')delete doc[k]}
   refreshManagementStatus();refreshWorkflow();try{BUDGET&&BUDGET.open(doc)}catch(_){}try{refreshWorkOrders()}catch(_){}}catch(_){}}
}
// V21A: optional reviewer contacts are saved per quotation; email is a manual draft only.
async function draftReviewEmail(role){
 if(!doc)return;
 const isManager=role==='manager';
 const address=String(doc.meta[isManager?'managerEmail':'cooEmail']||'').trim();
 if(!address)return toast('Enter the '+(isManager?'Manager':'COO')+' email address first.');
 if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(address))return toast('Please check the email address.');
 const number=doc.quotationNumber||'New job';
 const subject=`BoilerMech ${number} | ${doc.meta.project||'Project not assigned'} | ${isManager?'Manager review required':'COO final review required'}`;
 const rows=flatRows();
 const totals=doc.suppliers.map((supplier,i)=>({supplier,index:i+1,calculated:tot(supplier)}));
 const complete=totals.filter(x=>x.calculated.complete);
 const lowest=complete.length?Math.min(...complete.map(x=>x.calculated.gross)):null;
 const body=[
  `BOILERMECH LOGISTICS | JOB REVIEW REQUEST`,
  `Job No.: ${number}`,`Review requested from: ${isManager?'Manager':'Chief Operating Officer'}`,
  `Current workflow stage: ${doc.managementDecision?.status||'Preparing'}`,``,
  `1. PROJECT AND SHIPMENT`,
  `Job type: ${jobDir(doc.meta)}`,`Project No./PO No.: ${doc.meta.project||'Not entered'}`,`${partyWord(jobDir(doc.meta))}: ${doc.meta.customer||'Not entered'}`,...(doc.meta.site?[`Site: ${doc.meta.site}`]:[]),
  `Origin: ${doc.meta.origin||'Not entered'}`,`Destination: ${doc.meta.destination||'Not entered'}`,...(doc.meta.route&&doc.meta.route.km!=null?[doc.meta.route.mode&&doc.meta.route.mode!=='road'?`Distance: ${doc.meta.route.km} km — road ${doc.meta.route.roadKm} km + sea ${doc.meta.route.seaKm} km (${doc.meta.route.portFrom||''} → ${doc.meta.route.portTo||''})`:`Road distance: ${doc.meta.route.km} km · about ${Math.round((doc.meta.route.lorryMin||0)/6)/10} h by lorry${doc.meta.route.estimated?' (estimated)':''}`]:[]),
  ...(jobDir(doc.meta)==='Local'?[...(doc.meta.pickupCompany?[`Pick up from: ${doc.meta.pickupCompany}`]:[]),...(window.BMJobStops?BMJobStops.clean(doc.meta.via).map(x=>`${BMJobStops.ALSO[x.kind]}: ${x.place}`):[]),`Delivery date: ${displayQuoteDate(doc.meta.deliveryDate)||'Not entered'}`,`Lorry: ${doc.meta.lorry||'Not entered'}`,...(doc.meta.trips?[`No. of trips: ${doc.meta.trips}`]:[])]:[]),`Delivery terms: ${doc.meta.term||'Not specified'}`,
  `Requested by: ${doc.meta.requestedBy||'Not entered'}`,
  ...doc.suppliers.map((s,i)=>`Supplier ${i+1} equipment: ${(s.equipmentPlan||[]).filter(e=>e.qty&&e.type).map(e=>e.qty+' x '+e.type).join(', ')||'Not specified'}`),`Weight: ${doc.meta.weight||'Not entered'}`,`Volume: ${doc.meta.cbm||'Not entered'}`,
  `Prepared by: ${doc.meta.preparedBy||'Not entered'}`,`Manager: ${doc.meta.managerName||'Not entered'}`,
  ``, `2. SUPPLIER PRICING (MYR, QUOTED ONLY)`,
  ...totals.map(x=>`${x.index}. ${x.supplier.name||'Unnamed supplier'} | NET RM ${MONEY(x.calculated.net)} | Tax base RM ${MONEY(x.calculated.taxableBase)} (${x.calculated.taxBasisLabel}) | SST RM ${MONEY(x.calculated.sst)} | GROSS RM ${MONEY(x.calculated.gross)} | ${x.calculated.priced}/${x.calculated.total} fee lines priced | ${x.calculated.complete?'Complete':'INCOMPLETE'}`),
  `Lowest fully priced total: ${lowest===null?'Not available (insufficient complete quotes)':'RM '+MONEY(lowest)+' (verify matching fee scope)'}`,
  ``,`3. CHARGE BREAKDOWN (${rows.length} fee lines across ${doc.sections.length} sections)`,
  ...doc.sections.flatMap(section=>[section.name,...section.rows.map(r=>'  - '+r.name+': '+doc.suppliers.map((supplier,i)=>{const bid=r.bids?.[supplier.id]||{};const p=price(bid);return `${supplier.name||'Supplier '+(i+1)} ${bid.notApplicable?'N/A':p===null?'NOT PRICED':'RM '+MONEY(p)} (${bid.qty||'?'} ${bid.uom||'UOM'} × ${bid.rate||'?'}${Number(bid.fx||1)!==1?' × FX '+bid.fx:''})`}).join(' | '))]),
  ``,`4. ACTION REQUESTED`,
  isManager?'Verify project, route, fee coverage, quantities, rates, tax, and exclusions in the BoilerMech system, then approve the job or return it.':'Look through the job in the BoilerMech system and press Mark as reviewed.',
  `Check every incomplete fee before making a supplier decision. A quoted rate is not an ACTUAL invoice.`,
  ``,`ATTACHMENT: An Excel comparison will be downloaded automatically on draft creation. Attach the .xlsx file in Outlook before sending.`,
  `This message opens as a draft in classic Outlook; the sender must review and click Send.`
 ];
 try{
  // COM draft body has a finite limit; prioritize project and pricing when fees are numerous.
  const response=await fetch('/api/local/outlook-classic/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({to:address,subject,body:body.join('\n').slice(0,10500)})});
  const result=await response.json();
  if(!response.ok)throw Error(result.error||'Unable to open classic Outlook');
  toast('Detailed draft opened. Excel comparison download started. Attach it in Outlook; email NOT sent.');
  $('#exportExcel')?.click();
 }catch(error){toast(error.message+' No email was sent.');}
}
$('#draftManagerEmail').onclick=()=>draftReviewEmail('manager');
$('#draftCooEmail').onclick=()=>draftReviewEmail('coo');
$('#sendManager').onclick=()=>sentBackNow()?askAgain():workflowAction('to_manager');
$('#sendCoo').onclick=()=>workflowAction('to_coo');
$('#returnPrepare').onclick=askBack;
$('#cooSendBack').onclick=askBack;
$('#qxHold').addEventListener('click',e=>{if(e.target.closest('#qxAgain'))askAgain()});
$('#finalizeQuotation').onclick=()=>workflowAction('finalize');
$('#cooReviewQuotation').onclick=()=>workflowAction('coo_review');
$('#finalSupplierSelect').addEventListener('focus',()=>{if(doc)refreshManagementStatus()});
$('#finalSupplierSelect').addEventListener('change',e=>{e.target.dataset.picked=e.target.value;const rec=qxRecommended(),why=$('#finalSupplierWhy');if(why&&rec)why.textContent=e.target.value===rec.id?`${rec.name} has the lowest total of the suppliers that priced every fee (RM ${MONEY(rec.gross)}).`:`Lowest complete total: ${rec.name} · RM ${MONEY(rec.gross)}.`});
function addFee(sectionId,name=''){if(cantEdit())return;const s=doc.sections.find(x=>x.id===sectionId);if(!s)return;if(s.rows.length>=200)return toast('Maximum 200 fee rows per section');const fee=rowFactory(name);s.rows.push(fee);renderSections();renderTotals();changed();const inp=$(`[data-name="${fee.id}"]`);inp?.focus();}
// Direct Add fee: create a blank fee immediately, without asking for a section.
// The underlying schema still groups rows in sections; use the last existing section
// or create a neutral "Fees" section only when the quotation has none.
function addFeeDirectly(){
 if(!doc||cantEdit())return;
 let section=doc.sections[doc.sections.length-1];
 if(!section){section=sectionFactory('Fees');doc.sections.push(section);}
 // Preserve the normal 200-row limit by opening another neutral group if needed.
 if(section.rows.length>=200){
  section=doc.sections.find(s=>s.name==='Fees'&&s.rows.length<200);
  if(!section){section=sectionFactory('Fees');doc.sections.push(section);}
 }
 addFee(section.id);
}
function worksheetCommandStatus(text){const el=$('#worksheetCommandStatus');if(el)el.textContent=text;}
function ensureQuickTargetSection(name='Fees'){
 let section=doc.sections[doc.sections.length-1];
 if(name&&String(name).trim()){
  const wanted=String(name).trim().toLowerCase();
  const exact=doc.sections.find(s=>s.name.toLowerCase()===wanted);
  if(exact)return exact;
 }
 if(!section){section=sectionFactory(name||'Fees');doc.sections.push(section);renderSections();changed();}
 return section;
}
function addSectionQuick(name){
 if(!doc||cantEdit())return false;
 const clean=String(name||'').trim().slice(0,100);
 if(!clean){toast('Enter a section name');return false;}
 let found=doc.sections.find(s=>s.name.toLowerCase()===clean.toLowerCase());
 if(!found){found=sectionFactory(clean);doc.sections.push(found);renderSections();renderTotals();changed();}
 worksheetCommandStatus(`Section ready: ${found.name}. You can now type a fee and press Enter.`);
 $('#sectionQuickCommand')&&( $('#sectionQuickCommand').value='');
 $('#feeQuickCommand')?.focus();
 return found;
}
function addFeeQuickCommand(raw){
 if(!doc||cantEdit())return false;
 const text=String(raw||'').trim();
 if(!text){toast('Type a fee name first');return false;}
 let targetSection=doc.sections[doc.sections.length-1];
 let feeName=text;
 if(text.includes('>')){
  const parts=text.split('>');
  const left=(parts.shift()||'').trim();
  const right=parts.join('>').trim();
  if(left&&right){targetSection=addSectionQuick(left);feeName=right;}
 }
 if(!targetSection)targetSection=ensureQuickTargetSection('Fees');
 if(!targetSection)return false;
 if(targetSection.rows.length>=200){worksheetCommandStatus('This section already has 200 fee rows. Add another section first.');toast('Section limit reached: add another section');return false;}
 addFee(targetSection.id,feeName);
 worksheetCommandStatus(`Added fee "${feeName}" to section ${targetSection.name}. Continue typing and press Enter.`);
 // 1C73: a job sorted by kind stays sorted — the fee goes to the section of its kind (unless "Section > fee" said where)
 if(!text.includes('>')&&qxSortedByKind()){const rid=targetSection.rows.at(-1)?.id;if(rid)qxPlaceByKind(rid).then(to=>{if(to)worksheetCommandStatus(`Added fee "${feeName}" to ${to} — the section of its kind. Continue typing and press Enter.`)})}
 const input=$('#feeQuickCommand');if(input){input.value='';input.focus();}
 return true;
}
$('#addFeeQuick').onclick=()=>openFeePicker(doc?.sections.at(-1)?.id, true);
function refreshFeeChoices(sectionName) {
 const category = [...(SECTION_LIBRARY[sectionName] || []), ...feeChoices(sectionName)];
 const library = Object.values(SECTION_LIBRARY).flat().concat(...Object.values(SOURCE_FEE_SUGGESTIONS),
  ...Object.values(SUGGEST), ...Object.values(EXTRA_FEE_SUGGESTIONS));
 const combo = $('#feeSuggestions');
 combo.replaceChildren(new Option('Choose from fee library', ''));
 const used = new Set();
 for (const [label, entries] of [['Your recent fees',personalPresets.fees], ['For this section', category], ['All fees', alphabeticUnique(library)]]) {
  const group = document.createElement('optgroup');
  group.label = label;
  for (const value of preferredChoices(entries)) {
   if (used.has(value.toLowerCase())) continue;
   used.add(value.toLowerCase());
   group.append(new Option(value,value));
  }
  if (group.children.length) combo.append(group);
 }
 $('#feeSearchChoices').innerHTML = preferredChoices([...personalPresets.fees,...category,...library])
  .map(value=>`<option value="${esc(value)}"></option>`).join('');
 presetChips($('#feePresetChips'), $('#feeSearchInput'), personalPresets.fees, category.slice(0,8));
}

function openFeePicker(sectionId, chooseSection = false) {
 if (!doc || cantEdit()) return;
 const section = doc.sections.find(value => value.id === sectionId);
 feePickSection = sectionId || null;
 $('#feeQuickSectionWrap').hidden = !chooseSection;
 $('#feeQuickNewSection').value = section ? '' : 'Fees';
 const select = $('#feeQuickSection');
 const byKind = chooseSection && qxSortedByKind();   // 1C73
 select.replaceChildren(...(byKind ? [new Option('Sort by kind (automatic)','__kind__')] : []),...doc.sections.map(value => new Option(value.name,value.id)),new Option('Create a new section','__new__'));
 select.value = byKind ? '__kind__' : section?.id || '__new__';
 $('#feeQuickNewSectionWrap').hidden = Boolean(section);
 $('#feePickerTitle').textContent = chooseSection ? 'Add fee' : 'Add fee · '+section.name;
 $('#feeSearchInput').value = '';
 $('#customFeeName').value = '';
 refreshFeeChoices(section?.name || 'Local Trucking / Multi-stop');
 prepareDialog('#feePickerModal');
 $('#feeSearchInput').focus();
}
$('#feeQuickSection').onchange = event => {
 const id = event.target.value;
 $('#feeQuickNewSectionWrap').hidden = id !== '__new__';
 if (id === '__new__') showSectionChoices();
 refreshFeeChoices(doc.sections.find(value => value.id === id)?.name || 'Local Trucking / Multi-stop');
};
$('#feeQuickNewSection').onchange = event => refreshFeeChoices(event.target.value.trim());
// V82: presentation-only workflow guidance, fee search and next missing input.
// The worksheet remains complete; search only highlights, never changes quote totals.
function refreshWorkflow(){
 if(!doc)return;
 const rows=flatRows();
 const names=doc.suppliers.filter(s=>String(s.name||'').trim()).length;
 const fields=['project','origin','destination'];
 const header=fields.filter(k=>String(doc.meta[k]||'').trim()).length;
 let filled=0,possible=rows.length*doc.suppliers.length;
 for(const {r} of rows)for(const sup of doc.suppliers)if(r.bids[sup.id]?.notApplicable||price(r.bids[sup.id])!==null)filled++;
 const checks=[header===fields.length,names===doc.suppliers.length,rows.length>0,possible>0&&filled===possible];
 const stage=doc.managementDecision?.status||'Preparing';
 const compareReady=checks.every(Boolean)&&doc.suppliers.every(supplier=>tot(supplier).complete);
 const current=stage!=='Preparing'?'approvalPanel':!checks[0]?'projectPanel':!compareReady?'worksheetPanel':'comparisonPanel';
 const progress=$('#workflowProgress'),meter=$('#workflowMeterFill');
 if(progress)progress.textContent=stage+' · '+filled+'/'+possible+' supplier entries ready';
 if(meter)meter.style.width=stage==='Finalized'||stage==='Approved'?'100%':(checks.filter(Boolean).length*20)+'%';
 const complete={projectPanel:checks[0],worksheetPanel:checks[1]&&checks[2]&&checks[3],comparisonPanel:compareReady,approvalPanel:['Approved','Finalized'].includes(stage)};
 $$('.workflow-steps button').forEach(button=>{
  const section=button.dataset.jump;
  button.classList.toggle('workflow-complete',Boolean(complete[section]));
  if(section===current)button.setAttribute('aria-current','step');else button.removeAttribute('aria-current');
 });
}
/* 1C89: the searches of this page read a comma as the next thing looked for ("thc, 40hc") — the same as every list */
function qxTm(hay,q){q=String(q||'').trim();if(!q)return true;const S0=window.BMSmartSearch;if(S0&&S0.textMatch)return S0.textMatch(hay,q);const h=[].concat(hay).map(v=>String(v==null?'':v)).join(' ').toLowerCase();return q.toLowerCase().split(/[,\uff0c;\uff1b\u3001]+/).every(p=>p.trim().split(/\s+/).filter(Boolean).every(w=>h.includes(w)))}
function applyFeeSearch(){
 const value=($('#feeQuickSearch')?.value||'').trim().toLowerCase();
 const info=$('#feeSearchStatus');
 if(!doc||!info)return;
 let matches=0;
 const names=new Set();
 for(const sec of doc.sections){
  const sectionMatches=!!value&&qxTm(sec.name,value);
  for(const r of sec.rows){
   const hit=!value||sectionMatches||qxTm([r.name,sec.name],value);
   if(hit&&value){matches++;names.add(r.id)}
  }
 }
 $$('#sectionList [data-fee-row]').forEach(tr=>{
  const hit=names.has(tr.dataset.feeRow);
  tr.classList.toggle('fee-search-match',!!value&&hit);
  tr.classList.toggle('fee-search-dim',!!value&&!hit);
 });
 info.textContent=value?`${matches} matching fee row${matches===1?'':'s'} highlighted`:`${(n=>n+' fee row'+(n===1?'':'s'))(doc.sections.reduce((n,s)=>n+s.rows.length,0))} · all visible`;
}
function focusNextMissing(){
 if(!doc)return;
 const fields=['project','origin','destination'];
 for(const f of fields){if(!String(doc.meta[f]||'').trim()){
  if(worksheetPanel.classList.contains('worksheet-expanded'))setWorksheetExpanded(false);
  const el=$(`[data-meta="${f}"]`);el?.scrollIntoView({block:'center',behavior:'smooth'});el?.focus({preventScroll:true});toast('Complete '+({project:'Project No./PO No.',origin:'Origin',destination:'Destination'}[f])+' first');return;
 }}
 const emptySupplier=doc.suppliers.find(s=>!String(s.name||'').trim());
 if(emptySupplier){const el=$(`#sectionList [data-supplier="${emptySupplier.id}"]`);el?.scrollIntoView({block:'center',inline:'center',behavior:'smooth'});el?.focus({preventScroll:true});toast('Enter supplier name first');return;}
 for(const {r} of flatRows())for(const sup of doc.suppliers){
  if(r.bids[sup.id]?.notApplicable||price(r.bids[sup.id])!==null)continue;
  const b=r.bids[sup.id]||{};
  const parsed=rateAmount(b.rate);
  const needsFx=parsed&&!['RM','MYR'].includes(parsed.currency)&&!(amount(b.fx)>1);
  if(needsFx&&!$('#showFxColumn').checked){
   $('#showFxColumn').checked=true;
   $('#showFxColumn').dispatchEvent(new Event('change',{bubbles:true}));
  }
  const key=(!parsed||parsed.value<0)?'rate':(amount(b.qty)===null||amount(b.qty)<=0)?'qty':!String(b.uom||'').trim()?'uom':needsFx?'fx':'rate';
  const el=$(`#sectionList [data-bid="${r.id}"][data-sid="${sup.id}"][data-key="${key}"]`);
  if(!el)continue;
  el.scrollIntoView({block:'center',inline:'center',behavior:'smooth'});
  el.focus({preventScroll:true});el.classList.add('input-attention');setTimeout(()=>el.classList.remove('input-attention'),1700);
  toast('Missing '+key.toUpperCase()+' · '+(sup.name||'Supplier')+' · '+(r.name||'Fee row'));return;
 }
 if(!doc.sections.length)return toast('Add a cost section first');
 if(!flatRows().length)return toast('Add a fee row to your section first');
 toast('All supplier fee lines have valid Rate, QTY and UOM.');
}
$$('.workflow-steps button,#openQuoteApproval').forEach(b=>b.addEventListener('click',()=>{
 const target=$('#'+b.dataset.jump);if(!target)return;
 if(worksheetPanel.classList.contains('worksheet-expanded'))setWorksheetExpanded(false);
 if(target.id==='historyPricePanel'&&$('#historyBody').hidden)$('#historyToggle').click();
 target.scrollIntoView({behavior:'smooth',block:'start'});
}));
$('#feeQuickSearch')?.addEventListener('input',applyFeeSearch);
$('#goToMissing')?.addEventListener('click',focusNextMissing);
async function saveThenLeave(){if(dirty){const ok=await save();if(!ok){if(dirty)toast('Not saved yet, so the job stays open. Your changes are kept on this computer; it tries again by itself.');return}}showLibrary()}
function download(name,type,content){const u=URL.createObjectURL((content instanceof Blob?content:new Blob([content],{type}))),a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1200)}
function exportRows(){const out=[['Project No./PO No.',partyWord(jobDir(doc.meta)),'Origin','Destination','Term','Requested By','Section','Fee','Explanation','Tonnage','FT','Container','Supplier','Supplier Equipment Plan','Rate','Quantity','UOM','FX','NET MYR','Basis']];for(const sec of doc.sections)for(const r of sec.rows)for(const s of doc.suppliers){const b=r.bids[s.id]||{};out.push([doc.meta.project,doc.meta.customer,doc.meta.origin,doc.meta.destination,doc.meta.term||'',doc.meta.requestedBy||'',sec.name,r.name,r.explanation,r.tonnage,r.lengthFt,r.container,s.name,(s.equipmentPlan||[]).map(e=>e.qty+' x '+e.type).join(', '),b.rate||'',b.qty||'',b.uom||'',b.fx||'',b.notApplicable?(inclName(b)?'Incl. in '+inclName(b):'N/A'):(price(b)??''),b.notApplicable&&inclName(b)?'INCLUDED':(b.includes||[]).length?'INCL. '+b.includes.join(' / '):'QUOTED']);}return out;}
// 1C68: a line a supplier covers inside an inclusive price (bid.includedIn = that fee's row id) — the fee's name
/* 1C79: what a lump sum (an inclusive price) of one supplier covers: the contents written on the price (bid.includes)
   and the fees of this job marked "included in" it — the same rule as the work order and the Excel file */
function inclOf(r,sid){const out=[],add=n=>{n=String(n||'').replace(/\s+/g,' ').trim().slice(0,80);const l=n.toLowerCase();if(n&&!out.some(x=>x.toLowerCase().includes(l)||l.includes(x.toLowerCase())))out.push(n)};
 const b=r&&r.bids&&r.bids[sid];if(!b||b.notApplicable)return out;for(const x of b.includes||[])add(x);
 for(const sec of (doc&&doc.sections)||[])for(const q of sec.rows||[]){const c=q.bids&&q.bids[sid];if(c&&c.notApplicable&&c.includedIn===r.id)add(String(q.name||'').split('\n')[0])}
 return out}
function inclName(b){if(!b||!b.notApplicable||!b.includedIn||!doc)return '';for(const sec of doc.sections||[])for(const r of sec.rows||[])if(r.id===b.includedIn)return String(r.name||'').split('\n')[0].trim()||'inclusive price';return ''}
function csv(vals){return '\ufeff'+vals.map(row=>row.map(cell=>'"'+(v=>/^[=+\-@\t\r]/.test(v)&&!/^[-+]?(\d[\d,]*)?(\.\d+)?%?$/.test(v)?"'"+v:v)(String(cell??'')).replaceAll('"','""')+'"').join(',')).join('\r\n')}
function safeFile(){return String(doc?.meta.project||'Quotation').replace(/[^a-z0-9_-]/gi,'_')}
$('#createQuotation').onclick=create;$('#librarySearch').oninput=renderLibrary;$('#libraryStatus').onchange=renderLibrary;
// Source quotations already prepared in V75A. Normal Quotation CRUD remains available.
let oldSheets=null;try{const v=JSON.parse(localStorage.getItem('bm-quotation-sheets-v58')||'null');if(v?.version===58&&Array.isArray(v.sheets)&&v.sheets.length){oldSheets=v.sheets;$('#importLegacy').hidden=false;}}catch(e){}
$('#importLegacy').onclick=async()=>{if(!oldSheets||!online)return;if(!confirm(`Import ${oldSheets.length} old V58 sheet(s) as separate job records? The original browser drafts will remain unchanged.`))return;
 let imported=0;try{for(const sh of oldSheets){const fresh=docFactory();fresh.meta={...fresh.meta,...(sh.meta||{}),cargo:sh.meta?.equipment||sh.meta?.cargo||''};const originalSuppliers=Array.isArray(sh.suppliers)?sh.suppliers.slice(0,MAX_SUPPLIERS):[];if(originalSuppliers.length<2)continue;
 fresh.suppliers=originalSuppliers.map(s=>({id:uuid(),name:s.name||'',tax:String(s.tax||0),discount:String(s.discount||0)}));const sid=new Map(originalSuppliers.map((s,i)=>[s.id,fresh.suppliers[i].id]));const grouped=new Map();for(const r of sh.rows||[]){const name=String(r.group||'Other charges');if(!grouped.has(name))grouped.set(name,sectionFactory(name));const row=rowFactory(r.description||r.name||'');Object.assign(row,{explanation:r.explanation||'',tonnage:r.tonnage||'',lengthFt:r.lengthFt||'',container:r.spec||'',measurement:r.spec||''});for(const [oldId,bid] of Object.entries(r.bids||{}))if(sid.has(oldId))row.bids[sid.get(oldId)]={...bid};grouped.get(name).rows.push(row)}fresh.sections=[...grouped.values()];await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(fresh)});imported++;}toast(`${imported} old sheets imported. Original V58 drafts remain in browser.`);loadLibrary()}catch(e){toast(`Imported ${imported} before error: ${e.message}`);loadLibrary()}};

$('#quotationList').addEventListener('keydown',e=>{const wc=e.target.closest&&e.target.closest('[data-wo-chip],[data-inv-check]');if(wc&&(e.key==='Enter'||e.key===' ')){e.preventDefault();wc.click()}});
$('#quotationList').onclick=async e=>{const wc=e.target.closest('[data-wo-chip]');   // 1C75: a job's work order — opened from the list
 if(wc){e.stopPropagation();if(!woNav({openWo:wc.dataset.woChip}))location.assign('index.html#workorder/'+encodeURIComponent(wc.dataset.woChip));return}
 const ic=e.target.closest('[data-inv-check]');   // 1D34: "No invoice yet" opens AI Verification with this job and its supplier chosen
 if(ic){e.stopPropagation();const [q,sup]=ic.dataset.invCheck.split(':');let ok=false;try{ok=window.parent!==window&&window.parent.BMNotify&&window.parent.BMNotify.check(q,sup)}catch(_){}if(!ok)location.assign('invoice_verification.html#check='+q+':'+sup);return}
 const b=e.target.closest('button');
 if(!b){const row=e.target.closest('tr.quotation-list-row'),o=row&&row.querySelector('[data-open]');if(o&&!row.hasAttribute('aria-busy')&&!e.target.closest('a,input')&&!String(getSelection()||'').trim())openById(o.dataset.open);return}   // 1D86: a click anywhere on a job opens it, as in Quote Data; text that is being marked stays
 const id=b.dataset.open||b.dataset.copy||b.dataset.del;if(!id)return;
 if(b.dataset.open)return openById(id);
 if(b.dataset.copy){
  // V163A: copied on the server in one request, then opened for editing straight away.
  if(b.disabled)return;const lab=b.querySelector('.qa-l')||b;const label=lab.textContent;b.disabled=true;lab.textContent='Duplicating…';b.classList.add('busy');b.closest('tr')?.setAttribute('aria-busy','true');
  try{const r=await api('/'+encodeURIComponent(id)+'/duplicate',{method:'POST'});toast(`Duplicated as ${r.quotationNumber} — opened for editing`);loadLibrary();await openById(r.id);}
  catch(err){toast(err.message)}
  finally{b.disabled=false;lab.textContent=label;b.classList.remove('busy');b.closest('tr')?.removeAttribute('aria-busy');}
  return;}
 if(b.dataset.del){
  const item=items.find(x=>x.id===id);
  if(!mayDelete(item)){toast('You can delete only the jobs you created yourself');return;}
  if(deletingQuotationIds.has(id))return;
  const number=item?.quotationNumber||'this job';
  const finalized=item?.status==='Finalized';
  if(!(await askYes({title:`Delete ${number} for good?`,warn:finalized?'It is approved and locked.':'',text:'This cannot be undone. Its job number may be used again for a new job; saved or printed copies may still exist.',button:'Delete for good',no:'Keep it',bad:true}))||deletingQuotationIds.has(id))return;
  deletingQuotationIds.add(id);
  const row=b.closest('tr');
  row.setAttribute('aria-busy','true');b.textContent='Deleting…';
  row.querySelectorAll('button').forEach(button=>button.disabled=true);
  try{
   await api('/'+encodeURIComponent(id),{method:'DELETE'});
   deletingQuotationIds.delete(id);deletedQuotationIds.add(id);
   items=items.filter(item=>item.id!==id);
   renderLibrary();
   toast(`${number} deleted; number available for reuse`);
  }catch(err){
   toast(err.message);
   deletingQuotationIds.delete(id);
   renderLibrary();
  }
  return;
 }
};
$('#backLibrary').onclick=saveThenLeave;
/* 1C65: the CBM or weight in the header changed (e.g. a newer packing list): every line billed per CBM / per RT that
   still carries the quantity worked out from the old figures takes the new one — lines typed differently stay */
function qxQtyFollow(b){if(!doc||doc.managementDecision?.status==='Finalized'||!b)return 0;
 const oldC=String(b.cbm||'').trim(),newC=String(doc.meta.cbm||'').trim(),oldR=qxChargeable(b.cbm,b.weight,b.ft),newR=qxChargeable(doc.meta.cbm,doc.meta.weight,doc.meta.freightTons);
 const same=(a,x)=>{const A=amount(String(a).trim()),X=amount(String(x).trim());return A!==null&&X!==null&&Math.abs(A-X)<1e-9};
 let n=0;for(const {r} of flatRows())for(const bid of Object.values(r.bids||{})){if(!bid||bid.notApplicable)continue;const u=String(bid.uom||'').trim(),q=String(bid.qty||'').trim();
  if(QX_PER_CBM.test(u)&&oldC&&newC&&oldC!==newC&&same(q,oldC)){bid.qty=newC;n++}
  else if(QX_PER_RT.test(u)&&oldR&&newR&&oldR!==newR&&(same(q,oldR)||same(q,oldC))){bid.qty=newR;n++}}
 if(n){renderSections();renderTotals();toast(`QTY updated on ${n} line${n>1?'s':''} billed per CBM / RT — to ${newC||'—'} CBM${newR!==newC?' · '+newR+' RT':''}`)}
 return n}
/** 1D21 · a weight or a volume as people type or paste it — "45,000", "45 000 kg", "45 t", "120.5 m³" — as a plain number; '' when it is none */
function qsFigure(v,kg){const m=String(v??'').trim().toLowerCase().match(/^(\d{1,3}(?:[, ]\d{3})+(?:\.\d+)?|\d+\.?\d*|\.\d+)\s*(kgs?|kilos?|kilograms?|t|mt|tons?|tonnes?|cbm|m3|m³|cu\.? ?m)?\.?$/);if(!m)return '';
 const u=m[2]||'',ton=/^(t|mt|tons?|tonnes?)$/.test(u);if(u&&(kg?/^(cbm|m3|m³|cu)/.test(u):ton||/^k/.test(u)))return '';
 return String(Math.round(Number(m[1].replace(/[, ]/g,''))*(ton?1000:1)*1000)/1000)}
/** the field of the window shows what was understood when it is left; what is no figure is said under it */
function qsFigureField(el,kg){if(!el)return;const say=()=>{const v=el.value.trim(),n=qsFigure(v,kg),bad=!!v&&n==='';if(bad)el.setAttribute('aria-invalid','true');else el.removeAttribute('aria-invalid');let s=el.parentElement.querySelector('.qs-figbad');
  if(bad&&!s){s=document.createElement('small');s.className='qs-figbad';el.after(s)}if(s){s.hidden=!bad;s.textContent=kg?'Numbers only, in kg — e.g. 45000':'Numbers only — e.g. 120.5'}return n};
 el.addEventListener('change',()=>{const n=say();if(n!=='')el.value=n});el.addEventListener('input',()=>{if(el.getAttribute('aria-invalid')==='true')say()});if(el.value.trim())say()}
$$('[data-meta="cbm"],[data-meta="weight"]').forEach(el=>{el.addEventListener('paste',e=>{const t=(e.clipboardData?.getData('text')||'').trim(),n=qsFigure(t,el.dataset.meta==='weight');if(n!==''&&n!==t){e.preventDefault();el.value=n;el.dispatchEvent(new Event('input',{bubbles:true}))}});   // 1D21: "120.5 m3" pasted became 120.53
 el.addEventListener('input',()=>{if(doc&&doc.meta.freightTons){delete doc.meta.freightTons;delete doc.meta.packingList}});
 el.addEventListener('focus',()=>{if(doc)el.dataset.before=JSON.stringify({cbm:doc.meta.cbm||'',weight:doc.meta.weight||'',ft:doc.meta.freightTons||''})});
 el.addEventListener('change',()=>{let b;try{b=JSON.parse(el.dataset.before||'null')}catch(_){b=null}
  const n=qxQtyFollow(b);el.dataset.before=JSON.stringify({cbm:doc&&doc.meta.cbm||'',weight:doc&&doc.meta.weight||'',ft:doc&&doc.meta.freightTons||''});if(n)changed()})});
/* 1C65 · CBM and weight from a saved packing list (Packing List page): the totals, and the W/M freight tons package by
   package — the lines billed per CBM / per RT follow */
let QX_PL={at:0,lists:null};
async function qxPackingPick(btn){if(!doc)return;const box=$('#qxPlPick');if(box&&!box.hidden){box.hidden=true;return}
 let el=box;if(!el){el=document.createElement('div');el.id='qxPlPick';el.className='qx-pl-pick';el.setAttribute('role','dialog');el.setAttribute('aria-label','Saved packing lists');btn.closest('label').after(el)}
 el.hidden=false;el.innerHTML='<p class="qx-dim">Reading the saved packing lists…</p>';
 try{if(!QX_PL.lists||Date.now()-QX_PL.at>60000){const r=await fetch('/api/quotation-board/packing-list/totals',{cache:'no-store',credentials:'same-origin'});const d=await r.json();if(!r.ok)throw Error(d.error||'Not available');QX_PL={at:Date.now(),lists:d.lists||[]}}}
 catch(e){el.innerHTML=`<p class="qx-dim">${esc(e.message)}</p>`;return}
 const pj=window.BMProject?BMProject.key(doc.meta.project):String(doc.meta.project||'').toUpperCase().replace(/\s+/g,'');
 const hit=x=>pj.length>=3&&(String(x.project||'').toUpperCase().replace(/\s+/g,'').includes(pj)||String(x.label||'').toUpperCase().replace(/\s+/g,'').includes(pj)||String(x.file||'').toUpperCase().replace(/\s+/g,'').includes(pj));
 const L=QX_PL.lists.slice().sort((a,b)=>(hit(b)-hit(a))||String(b.savedAt||'').localeCompare(String(a.savedAt||''))).slice(0,14);
 const n=v=>v==null?'—':Number(v).toLocaleString('en-MY',{maximumFractionDigits:3});
 el.innerHTML=L.length?`<header><b>Saved packing lists</b><small>${pj?'This project’s first · ':''}CBM, weight and the W/M freight tons go into the header</small></header>${L.map(x=>`<button type="button" class="qx-pl-row ${hit(x)?'mine':''}" data-pl="${esc(x.id)}"><b>${esc(x.label||x.file||'Packing list')}</b><span>${n(x.packages)} packages · ${n(x.cbm)} CBM · ${n(x.kg)} kg${x.freightTons?' · '+n(x.freightTons)+' W/M':''}</span><small>${esc(displayQuoteDate(localDay(x.savedAt)))}${x.savedBy?' · '+esc(x.savedBy):''}${hit(x)?' · this project':''}</small></button>`).join('')}`
  :'<p class="qx-dim">No packing list saved yet — save one on the Packing List page first.</p>'}
document.addEventListener('click',e=>{const pb=e.target.closest&&e.target.closest('#qxPlBtn');if(pb){e.preventDefault();qxPackingPick(pb);return}
 const r=e.target.closest&&e.target.closest('[data-pl]');if(r&&doc){const x=(QX_PL.lists||[]).find(l=>l.id===r.dataset.pl);if(!x)return;
  const b={cbm:doc.meta.cbm||'',weight:doc.meta.weight||'',ft:doc.meta.freightTons||''};
  doc.meta.cbm=x.cbm!=null?String(Math.round(x.cbm*1000)/1000):doc.meta.cbm;doc.meta.weight=x.kg!=null?String(Math.round(x.kg)):doc.meta.weight;
  if(x.freightTons)doc.meta.freightTons=String(x.freightTons);else delete doc.meta.freightTons;doc.meta.packingList={id:x.id,label:x.label||x.file||''};
  syncProjectInputs(doc.meta);qxQtyFollow(b);changed();$('#qxPlPick').hidden=true;qxPlNote();toast(`From ${x.label||'the packing list'}: ${doc.meta.cbm} CBM · ${Number(doc.meta.weight).toLocaleString('en-MY')} kg`);return}
 const box=$('#qxPlPick');if(box&&!box.hidden&&!e.target.closest('#qxPlPick'))box.hidden=true});
// 1C69: "Valid from" must not be after "valid until" — both boxes are marked and the reason is said under them
function qxValidityCheck(){const f=$('[data-meta="validFrom"]'),u=$('[data-meta="validUntil"]');if(!f||!u)return;
 const bad=!!(f.value&&u.value&&f.value>u.value);[f,u].forEach(x=>x.toggleAttribute('aria-invalid',bad));
 const lab=f.closest('label');let n=lab&&lab.querySelector('.qx-vbad');
 if(bad&&lab&&!n){n=document.createElement('small');n.className='qx-vbad';n.setAttribute('role','alert');lab.append(n)}
 if(n){n.hidden=!bad;n.textContent=bad?'“From” is after “to” — check the dates.':''}}
function qxPlNote(){const lab=$('[data-meta="cbm"]')?.closest('label');if(!lab)return;let nb=lab.querySelector('.qx-pl-note');const pl=doc&&doc.meta.packingList;
 if(!pl){if(nb)nb.remove();return}if(!nb){nb=document.createElement('small');nb.className='qx-pl-note';lab.append(nb)}nb.textContent='From '+(pl.label||'a packing list')+(doc.meta.freightTons?' · '+doc.meta.freightTons+' W/M':'')}
// 1C78: the "From packing list" button beside CBM is gone (asked for) — CBM and weight are typed
// 1C78: "Lorry rates for this route" under Lorry / vehicle — opens Shipping › Lorry Quotes › Plan a trip with this job's
// origin and destination (and its date), so the hauliers' rates are one click from the job. Only inside the hub.
(function(){const b=document.getElementById('qxLorryRates');if(!b)return;
 const hub=()=>{try{const h=window.parent!==window&&window.parent;const t=h&&h.BMLorryView&&h.document.querySelector('.viewtab[data-view="lorry"]');return t&&!t.hidden&&!t.disabled?h:null}catch(_){return null}};
 const sync=()=>{b.hidden=!hub()};sync();setTimeout(sync,1500);setTimeout(sync,5000);   // the hub's menu may finish after this page
 b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();const h=hub();if(!h)return;const v=k=>(document.querySelector(`[data-meta="${k}"]`)||{}).value||'';
  try{h.BMRequestView.lorries(v('destination').split(',')[0].trim())}catch(_){}})})();   // 1D42: the lorry quotations of Quote records
$$('[data-meta]').forEach(el=>el.addEventListener('input',()=>{
 if(!doc)return;
 const field=el.dataset.meta;
 if(editableProjectText.has(field)){
  doc.meta.enteredProjectText={...doc.meta.enteredProjectText,[field]:true};
 }
 doc.meta[field]=el.value;
 if(field==='validFrom'||field==='validUntil')qxValidityCheck();   // 1C69: validity is a range — from … to
 if(field==='destination'){qxStopsEd&&qxStopsEd.set({toName:el.value});qxJobsEd&&qxJobsEd.set({toName:el.value})}
 if(field==='project')$('#editorTitle').textContent=el.value||'New Job';
 if(['project','origin','destination','customer','site'].includes(field)){clearTimeout(pjqPaint.t);pjqPaint.t=setTimeout(pjqPaint,400)}
 changed();
}));
$('#supplierBar').addEventListener('input',e=>{const t=e.target,s=doc.suppliers.find(x=>x.id===t.dataset.supplier);if(!s)return;s.name=t.value;renderEquipmentPlans();changed();renderTotals();refreshWorkflow()});
$('#supplierTotals').addEventListener('change',e=>{
 const t=e.target,s=doc.suppliers.find(x=>x.id===t.dataset.supplier);if(!s)return;
 const field=t.dataset.field;if(!['discount','sstCalcBase','sstPercent','sstAmount'].includes(field))return;
 const value=t.value.trim(),n=amount(value);
 if((value!==''&&(n===null||n<0))||(field==='sstPercent'&&n!==null&&n>100)){
  toast(field==='sstPercent'?'Enter a percentage between 0 and 100':'Enter a non-negative amount');renderTotals();return;
 }
 if(field==='sstCalcBase')s.sstCalcBase=value===''?'':String(round(n));
 else if(field==='sstPercent'){s.sstPercent=value===''?'':String(round(n));if(String(s.sstAmount??'').trim()==='')s.tax=s.sstPercent||'0'}   // 1D17: an SST still worked out follows the % typed
 else s[field]=String(round(n??0));
 if(field==='sstCalcBase'||field==='sstPercent'){
  const base=amount(s.sstCalcBase),percent=amount(s.sstPercent);
  if(base!==null&&percent!==null){s.sstAmount=String(round(base*percent/100));}
  else if(field==='sstPercent'&&percent>0&&String(s.sstAmount??'').trim()!=='')toast('Type the SST calculation base, too: the amount the SST is charged on');   // 1D82: a % without its base changed nothing and said nothing
 }
 changed();renderTotals();
});
$('#showFxColumn').addEventListener('change',async e=>{if(!doc)return;const D0=doc; if(!e.target.checked){const foreign=flatRows().some(({r})=>Object.values(r.bids||{}).some(b=>b.fx&&Number(b.fx)!==1));if(foreign){if(!(await askYes({title:'Hide the exchange rate?',text:'This job has prices in another currency. Without the column every exchange rate becomes 1, so those prices would count as RM.',button:'Hide it',no:'Keep it',bad:true}))||doc!==D0){e.target.checked=true;return;}for(const {r} of flatRows())for(const b of Object.values(r.bids||{}))b.fx='1';}}doc.meta.showFx=e.target.checked;renderSections();renderTotals();changed()});
$('#addSupplier').onclick=()=>{if(doc.suppliers.length>=MAX_SUPPLIERS)return toast(`Up to ${MAX_SUPPLIERS} suppliers per job`);doc.suppliers.push({id:uuid(),name:'',discount:'0',...newSst(jobDir(doc.meta)),equipmentPlan:[]});renderSupplierBar();renderSections();renderTotals();scheduleSupplierFit();changed()};
$('#removeSupplier').onclick=()=>{const s=doc&&doc.suppliers[doc.suppliers.length-1];if(s)dropSupplier(s.id)};
/** 1D21 · any supplier can be taken out (only the last one could). It asks when the supplier has a name or prices. A comparison
 *  keeps two columns: with only two, the column is emptied — its QTY and UOM stay for the next supplier */
async function dropSupplier(id){if(!doc||cantEdit())return;const D0=doc;const i=doc.suppliers.findIndex(s=>s.id===id);if(i<0)return;const s=doc.suppliers[i],named=String(s.name||'').trim(),name=named||`Supplier ${i+1}`;
 const n=flatRows().filter(({r})=>String(r.bids?.[id]?.rate??'').trim()).length;
 if((named||n)&&(!(await askYes({title:`Remove ${name}?`,text:n?`Its ${n} price${n===1?'':'s'} in this job ${n===1?'goes':'go'}, too.`:'It has no price in this job.',button:'Remove',no:'Keep it',bad:true}))||doc!==D0||doc.suppliers[i]!==s))return;
 const two=doc.suppliers.length<=2;
 if(two){const nu={id:uuid(),name:'',discount:'0',...newSst(jobDir(doc.meta)),equipmentPlan:[]};doc.suppliers[i]=nu;for(const {r} of flatRows()){const b=r.bids?.[id];if(b){r.bids[nu.id]={rate:'',qty:b.qty??'',uom:b.uom||'',fx:'1'};delete r.bids[id]}}}
 else{doc.suppliers.splice(i,1);for(const {r} of flatRows())if(r.bids)delete r.bids[id]}
 renderSupplierBar();renderSections();renderTotals();scheduleSupplierFit();changed();
 toast(named||n?(two?`${name} removed — the column is empty now (a comparison keeps two)`:`${name} removed`):two?'A comparison keeps two columns — an empty one is not counted':'Empty column removed')}
// V36A: The embedded iframe grows to the full document height. A fixed modal
// otherwise centers within that *huge iframe* rather than the outer viewport.
// Position the dialog overlay inside the currently visible part of the iframe.
const quoteDialogs=['#sectionModal','#feePickerModal','#feeModal','#qtDialog','#qxPasteDialog','#qxKeys','#qxRfqDialog','#qxArrange'];
function syncEmbeddedDialogPosition(){
 if(!document.body.classList.contains('embedded')||document.body.classList.contains('worksheet-focus'))return;
 try{
  const frame=window.frameElement;if(!frame||window.parent===window)return;
  const r=frame.getBoundingClientRect();
  const top=Math.max(0,-r.top);
  // V157A: the iframe may start below the workspace header (r.top>0) — use only the part on screen.
  const visible=Math.max(160,Math.min(window.parent.innerHeight-Math.max(0,r.top), r.height-top));
  for(const selector of quoteDialogs){
   const modal=$(selector);if(!modal)continue;
   if(modal.hidden){modal.classList.remove('embedded-visible-modal');modal.style.removeProperty('top');modal.style.removeProperty('height');continue;}
   modal.classList.add('embedded-visible-modal');
   modal.style.top=top+'px';modal.style.height=visible+'px';
  }
  // V157B: native <dialog> (UOM options) sits in the top layer of this tall iframe too.
  for(const dlg of document.querySelectorAll('dialog[open]')){
   dlg.style.position='fixed';dlg.style.top=(top+12)+'px';dlg.style.bottom='auto';dlg.style.marginTop='0';dlg.style.maxHeight=Math.max(140,visible-24)+'px';dlg.style.overflow='auto';
  }
 }catch(error){console.warn('Quotation dialog placement:',error);}
}
function prepareDialog(id){
 const el=$(id);if(!el)return;
 el.hidden=false;el.scrollTop=0;
 requestAnimationFrame(syncEmbeddedDialogPosition);
}
try{if(window.parent!==window)window.parent.addEventListener('scroll',syncEmbeddedDialogPosition,{passive:true});}catch(_){}
window.addEventListener('resize',syncEmbeddedDialogPosition);
new MutationObserver(()=>requestAnimationFrame(syncEmbeddedDialogPosition)).observe(document.body,{subtree:true,attributes:true,attributeFilter:['hidden','open']});

// V78: table-only expanded workspace. This is presentation state, never quotation data.
const worksheetPanel=$('#worksheetPanel');
const worksheetExpand=$('#worksheetExpand');
// 1D21: a sheet a little too wide for the screen (four suppliers on a laptop) is shown at 90 % by itself, so it is read
// up and down only — until the zoom is chosen by hand. The column widths themselves stay the ones of the style sheet.
let sheetZoom=100,zoomByHand=false;
function fitThreeSupplierColumns(){
 if(zoomByHand||(window.matchMedia&&matchMedia('(max-width:640px)').matches))return;
 const sc=$('#sectionList .sheet-scroller'),g=sc&&sc.querySelector('.quote-grid');if(!g||!sc.clientWidth)return;
 const at100=parseFloat(getComputedStyle(g).minWidth)/(sheetZoom/100);if(!(at100>0))return;
 const want=at100>sc.clientWidth+1&&at100*.9<=sc.clientWidth+1?90:100;if(want!==sheetZoom)setSheetZoom(want);
}
function setSheetZoom(z){sheetZoom=Math.max(80,Math.min(150,z));worksheetPanel.style.setProperty('--sheet-zoom',String(sheetZoom/100));$('#sheetZoomValue').textContent=sheetZoom+'%';$('#sheetZoomOut').disabled=sheetZoom<=80;$('#sheetZoomIn').disabled=sheetZoom>=150}
// Ensure the fourth supplier is re-fitted after iframe/layout resize or a fresh render.
let quoteFitFrame=0;
function scheduleSupplierFit(){cancelAnimationFrame(quoteFitFrame);quoteFitFrame=requestAnimationFrame(()=>requestAnimationFrame(fitThreeSupplierColumns));}

let hostScrollBeforeFull=null;
let lastWorksheetViewportWidth=window.innerWidth;
window.addEventListener('resize',()=>{const now=window.innerWidth;if(Math.abs(now-lastWorksheetViewportWidth)<8)return;lastWorksheetViewportWidth=now;scheduleSupplierFit();},{passive:true});
function setWorksheetExpanded(expanded){
 const next=!!expanded && !$('#quoteEditor').hidden;
 const was=worksheetPanel.classList.contains('worksheet-expanded');
 if(next===was)return;
 // V80: expand the HOST iframe as well. An iframe-local fixed panel cannot
 // exceed its original frame, which caused the cramped, non-scrolling V79 view.
 try{
  const host=window.parent!==window?window.parent.document:null;
  const frame=window.frameElement;
  if(host&&frame){
   // V1C·6: the page behind keeps its place. Full screen takes the frame out of the page, the page collapses to the
   // top, and "Back to editor" used to leave the reader there instead of at the sheet.
   if(next)hostScrollBeforeFull=window.parent.scrollY;
   host.documentElement.classList.toggle('bm-quote-fullscreen',next);
   host.body.classList.toggle('bm-quote-fullscreen',next);
   frame.classList.toggle('bm-quote-fullscreen-frame',next);
   if(!next&&hostScrollBeforeFull!=null){
    const y=hostScrollBeforeFull;hostScrollBeforeFull=null;let tries=0;
    const back=()=>{try{window.parent.scrollTo(0,y);if(Math.abs(window.parent.scrollY-y)>2&&tries++<20)setTimeout(back,50)}catch(_){}}; // the frame grows back over a few frames
    requestAnimationFrame(()=>requestAnimationFrame(back));
   }
  }
 }catch(error){console.warn('Quotation host fullscreen unavailable:',error);}
 worksheetPanel.classList.toggle('worksheet-expanded',next);
 zoomByHand=false;scheduleSupplierFit();
 document.body.classList.toggle('worksheet-focus',next);
 const powerBar=$('#qxPowerBar');
 if(powerBar){
  // V163A: the same compact tool row in the normal editor and in full screen.
  worksheetPanel.querySelector('.worksheet-utility')?.append(powerBar);
 }
 worksheetExpand.setAttribute('aria-expanded',String(next));
 $('#worksheetSave').hidden=!next;
 worksheetExpand.hidden=next;
 $('#worksheetExit').hidden=!next;
 worksheetExpand.title='Open full-screen table';
 if(next){
  if(matchMedia('(max-width: 650px)').matches)wsTools(false,true);
  $('#sectionList').scrollTop=0;
  // Start at readable 100% rather than retaining a previous 80% zoom.
  updateSheetZoom(100-sheetZoom);
  requestAnimationFrame(()=>$('#sectionList .sheet-scroller')?.focus({preventScroll:true}));
 }
}
window.addEventListener('pagehide',()=>{
 try{const host=window.parent!==window?window.parent.document:null;
  host?.documentElement.classList.remove('bm-quote-fullscreen');
  host?.body.classList.remove('bm-quote-fullscreen');
  window.frameElement?.classList.remove('bm-quote-fullscreen-frame');
 }catch(_){}
});
worksheetExpand.addEventListener('click',()=>setWorksheetExpanded(true));
// 1D86: what a job needs every time stands in the bar; quick add, search, last price, same QTY, paste Excel … come with "More tools". Opened once, they stay open for this person
function wsTools(open,quiet){worksheetPanel.classList.toggle('worksheet-tools-open',open);const b=$('#worksheetTools');b.setAttribute('aria-expanded',String(open));b.textContent=open?'Fewer tools':'More tools';if(!quiet)try{localStorage.setItem('bm_ws_tools',open?'1':'')}catch(_){}}
{let on=false;try{on=localStorage.getItem('bm_ws_tools')==='1'}catch(_){}wsTools(on,true)}
$('#worksheetTools').onclick=()=>wsTools(!worksheetPanel.classList.contains('worksheet-tools-open'));
$('#worksheetExit').addEventListener('click',()=>setWorksheetExpanded(false));
// Presentation-only zoom. No quote values or saved records are modified.
function updateSheetZoom(delta){setSheetZoom(sheetZoom+delta);requestAnimationFrame(fitThreeSupplierColumns);}
$('#sheetZoomOut').onclick=()=>{zoomByHand=true;updateSheetZoom(-10)};
$('#sheetZoomIn').onclick=()=>{zoomByHand=true;updateSheetZoom(10)};
updateSheetZoom(0);
$('#worksheetSave').onclick=()=>$('#saveQuotation').click();
document.addEventListener('keydown',e=>{
 if(e.key==='Escape' && worksheetPanel.classList.contains('worksheet-expanded') &&
    ['feeModal','sectionModal','feePickerModal'].every(id=>$("#"+id).hidden))setWorksheetExpanded(false);
});
$('#addSection').onclick=()=>{activeSection=null;$('#sectionSave').textContent='Add section';$('#sectionTitle').textContent='Add cost section';$('#sectionName').value='';showSectionChoices();prepareDialog('#sectionModal');$('#sectionName').focus()};
refreshPresetLists();
function moveFeeWithinSection(rowId,step){
 if(!doc||cantEdit())return false;
 const f=findFee(rowId);if(!f)return false;
 const rows=f.sec.rows,at=rows.findIndex(r=>r.id===rowId),to=at+step;
 if(at<0||to<0||to>=rows.length)return false;
 // Move the whole row object; supplier bids, evidence, detail fields and identities stay together.
 [rows[at],rows[to]]=[rows[to],rows[at]];
 renderSections();renderTotals();changed();
 const moved=[...document.querySelectorAll('[data-fee-row]')].find(el=>el.dataset.feeRow===rowId);
 if(reorderMode)moved?.focus({preventScroll:true});
 return true;
}
async function handleSectionClick(e){if(reorderMode)return;const b=e.target.closest('button');if(!b)return;
const secId=b.dataset.addFee||b.dataset.editSection||b.dataset.deleteSection;
 if(b.dataset.addFee)return openFeePicker(secId);
 if(b.dataset.editSection){renameSection(secId);return;}
 if(b.dataset.deleteSection){const s=doc.sections.find(x=>x.id===secId),D0=doc;if(!s.rows.length||await askYes({title:`Delete the section “${s.name}”?`,text:`Its ${s.rows.length} fee${s.rows.length===1?'':'s'} and their prices go, too.`,button:'Delete',no:'Keep it',bad:true})&&doc===D0){doc.sections=doc.sections.filter(x=>x.id!==secId);renderSections();renderTotals();changed()}return;}
 if(b.dataset.detail)return openFeeDetails(b.dataset.detail);
 if(b.dataset.removeSupplier)return dropSupplier(b.dataset.removeSupplier);
 if(b.dataset.removeFee){const f=findFee(b.dataset.removeFee);const D0=doc,nm=f?String(f.row.name||'').split('\n')[0].trim():'',has=f&&Object.values(f.row.bids||{}).some(b=>String(b?.rate??'').trim());if(f&&(!has&&!nm||await askYes({title:`Delete ${nm?`“${nm}”`:'this fee'}?`,text:has?'The prices of every supplier for it go, too.':'No supplier has a price for it.',button:'Delete',no:'Keep it',bad:true})&&doc===D0)){f.sec.rows=f.sec.rows.filter(r=>r.id!==f.row.id);renderSections();renderTotals();changed()}}}
for(const [button,step] of [['#sheetMoveLeft',-1],['#sheetMoveRight',1]])$(button).addEventListener('click',()=>{
 if(window.QXPhoneOne&&window.QXPhoneOne.on())return window.QXPhoneOne.step(step);   // 1C87: on a phone, one supplier at a time
 const scroller=$('#sectionList .sheet-scroller');if(!scroller)return;
 const supplierWidth=scroller.querySelector('th.supplier-heading')?.getBoundingClientRect().width||scroller.clientWidth;
 scroller.scrollLeft=Math.max(0,Math.min(scroller.scrollWidth-scroller.clientWidth,scroller.scrollLeft+step*supplierWidth));
});
// Keep worksheet reconciliation status visible while a quote is being reviewed.
// 1C36: every minute, and only while someone is working on it (an idle open quotation does not keep the cloud server busy)
let wbLastUse=Date.now();['pointerdown','keydown','wheel','touchstart'].forEach(ev=>addEventListener(ev,()=>{wbLastUse=Date.now()},{passive:true,capture:true}));
function refreshVisibleInvoiceStatus(e){
 let used=wbLastUse;try{if(window.parent!==window&&window.parent.BMLastUse)used=Math.max(used,window.parent.BMLastUse())}catch(_){}
 if(!e&&Date.now()-used>2*60000)return;   // 1C56
 if(doc&&document.visibilityState==='visible'&&!$('#quoteEditor').hidden)refreshReconciliationMarks();
}
setInterval(()=>refreshVisibleInvoiceStatus(),60000);
window.addEventListener('focus',refreshVisibleInvoiceStatus);
document.addEventListener('visibilitychange',refreshVisibleInvoiceStatus);
// V77A: move the entire fee object (including ALL supplier bids), never only the description.
// No DOM reflow occurs during drag. The section and its boundaries remain unchanged.
let draggingFee=null;
const feeList=$('#sectionList');
function isFinalLocked(){return ['Finalized','Approved'].includes(doc?.managementDecision?.status);}
/** 1D21 · why the person cannot change the job on screen: '' he can · 'final' approved and locked · 'view' the account only reads
 *  Jobs · 'sent' it is with the manager. The server refused the save; the page let people type a whole change first */
function holdWhy(){if(!doc)return '';const st=doc.managementDecision?.status||'';if(doc.finalizedAt||['Finalized','Approved','Manager Approved'].includes(st))return 'final';
 if(window.BM_QUOTATION_CAN_EDIT===false)return 'view';const role=myRole();
 return role&&!['admin','coo'].includes(role)&&(st==='COO Review'||st==='Manager Review'&&!amApprover())?'sent':''}
function cantEdit(){return !!holdWhy()}
function holdSay(){return {final:'This job is approved & locked — read-only. A manager can send it back for revision.',view:'View only — your account can look at jobs, not change them.',sent:'This job is with the manager. It can be changed again when it is sent back.'}[holdWhy()]||''}
function holdPaint(){const el=$('#qxHold');if(!el)return;const w=holdWhy(),H=(doc.decisionHistory||[]).slice().reverse(),st=doc.managementDecision?.status||'Preparing';
 const day=x=>{const d=x&&x.at?new Date(x.at):null;return d&&!Number.isNaN(d.getTime())?d.toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}):''};
 // sent back: the reason stands at the top until the job goes to the manager again (it was one line at the foot of the page)
 const back=sentBackNow(),M=movesOf(),again=!w&&st==='Manager Review'&&M[0]&&M[0].action==='to_manager'&&M[1]&&M[1].action==='to_preparing'&&String(M[1].reason||'').trim()?M:null,me=meId(),SB=window.BMSendBack;
 const said=w==='view'?'<b>View only.</b> Your account can look at jobs, not change them.':'';
 const sent=H.find(h=>h.action==='to_manager'||h.action==='to_coo');
 const why=w==='sent'?`<b>With the manager${day(sent)?' since '+esc(day(sent)):''}.</b> You can look at it, not change it. If something has to change, ask for it to be sent back.`:back?SB.note({title:me&&String(back.byId||'')===me?`You sent this back${backTo()?' to '+backTo():''}`:`Sent back${back.by?' by '+back.by:''}`,at:back.at,reason:back.reason})+(said||me&&String(back.byId||'')===me?'':`<button type="button" id="qxAgain" class="qx-again">Send it again</button>`)
  :again?SB.note({title:`Sent again${again[0].by?' by '+again[0].by:''}`,at:again[0].at,reason:again[0].reason,more:`<p class="bsb-h"><b>${me&&String(again[1].byId||'')===me?'You asked for':again[1].by?esc(again[1].by)+' asked for':'What was asked'}</b></p>`+SB.listHtml(again[1].reason)}):'';
 el.hidden=!(said||why);el.classList.toggle('back',!!back);el.classList.toggle('again',!!again);el.innerHTML=[said,why].filter(Boolean).join('<br>')}
window.bmQuoteHold=()=>{if(!doc)return;renderSections();try{qxServicesRender()}catch(_){}refreshManagementStatus()};
function setReorderMode(enabled){
 reorderMode=!!enabled && !!doc && !cantEdit();
 PMV.pick=null;PMV.undo=[];setTimeout(pmvMark,0);
 const toggle=$('#reorderFees'),guide=$('#reorderGuide');
 toggle.setAttribute('aria-pressed',String(reorderMode));
 toggle.textContent=reorderMode?'✓ Done arranging':'↕ Move fees';
 toggle.disabled=!doc||cantEdit();
 guide.hidden=!reorderMode;
 feeList.classList.toggle('reorder-mode',reorderMode);
 renderSections();
}
$('#reorderFees').addEventListener('click',()=>setReorderMode(!reorderMode));
$('#reorderDone').addEventListener('click',()=>setReorderMode(false));
/* 1D60 (asked) · one fee on two rows: in this mode the price of a supplier is clicked, then the row it belongs to. A price that stands there already changes places with it; a row
   left without any price goes */
const PMV={pick:null,undo:[]};
const pmvMark=()=>{feeList.querySelectorAll('.pmv-p').forEach(x=>x.classList.remove('pmv-p'));$('#mvUndo').disabled=!PMV.undo.length;if(PMV.pick)feeList.querySelectorAll(`[data-fee-row="${CSS.escape(PMV.pick.row)}"] td`).forEach(td=>{if(pmvSid(td)===PMV.pick.sid)td.classList.add('pmv-p')})};
const pmvSid=td=>td&&(td.querySelector('[data-sid]')?.dataset.sid||(td.querySelector('[data-computed]')?.dataset.computed||'').split(':')[1])||'';
const pmvHas=b=>!!b&&!b.notApplicable&&String(b.rate??'').trim()!=='';
function pmvClick(e){if(!reorderMode||!doc||cantEdit())return;const tr=e.target.closest?.('[data-fee-row]');if(!tr)return;const f=findFee(tr.dataset.feeRow);if(!f)return;const P=PMV.pick;
 if(!P){const sid=pmvSid(e.target.closest('td'));if(!sid||!pmvHas(f.row.bids?.[sid]))return;PMV.pick={row:f.row.id,sid};pmvMark();toast('Now click the row it belongs to');return}
 PMV.pick=null;const a=findFee(P.row);if(!a||a.row===f.row){pmvMark();return}
 PMV.undo.push(JSON.stringify(doc.sections));if(PMV.undo.length>20)PMV.undo.shift();const x=a.row.bids[P.sid],y=f.row.bids?.[P.sid],swap=pmvHas(y);f.row.bids[P.sid]=x;a.row.bids[P.sid]=swap?y:{rate:'',qty:'',uom:'',fx:'1',notApplicable:true};
 const gone=!Object.values(a.row.bids).some(pmvHas);if(gone)a.sec.rows=a.sec.rows.filter(r=>r!==a.row);if(window.BMJobStops)pickTidy(doc);
 renderSections();renderTotals();changed();pmvMark();toast(swap?'The two prices changed places':gone?`Moved. The empty row \u201c${String(a.row.name||'').split('\n')[0]}\u201d is gone`:'Moved')}
feeList.addEventListener('click',pmvClick);
$('#mvUndo').addEventListener('click',()=>{const s=PMV.undo.pop();if(!s||!doc||cantEdit())return;doc.sections=JSON.parse(s);PMV.pick=null;renderSections();renderTotals();changed();pmvMark()});
function moveFeeToTarget(sourceRowId,sectionId,targetRowId,before=true){
 if(!reorderMode||!doc||cantEdit())return false;
 const found=findFee(sourceRowId),destination=doc.sections.find(sec=>sec.id===sectionId);
 if(!found||!destination||targetRowId===sourceRowId)return false;
 const beforeIndex=destination.rows.findIndex(r=>r.id===targetRowId);
 if(targetRowId&&beforeIndex<0)return false;
 const originalSection=found.sec,sourceIndex=originalSection.rows.findIndex(r=>r.id===sourceRowId);
 if(sourceIndex<0)return false;
 const [row]=originalSection.rows.splice(sourceIndex,1);
 const targetIndex=targetRowId?destination.rows.findIndex(r=>r.id===targetRowId):-1;
 const newIndex=targetIndex<0?destination.rows.length:Math.min(destination.rows.length,targetIndex+(before?0:1));
 destination.rows.splice(newIndex,0,row);
 renderSections();renderTotals();changed();
 const moved=[...feeList.querySelectorAll('[data-fee-row]')].find(el=>el.dataset.feeRow===sourceRowId);
 moved?.focus({preventScroll:true});
 toast(originalSection.id===destination.id?'Fee order updated':'Fee moved to '+destination.name);
 return true;
}
feeList.addEventListener('dragstart',event=>{
 const row=event.target.closest?.('[data-fee-row]');
 if(!reorderMode||!row||cantEdit()){event.preventDefault();return;}
 const found=findFee(row.dataset.feeRow);if(!found){event.preventDefault();return;}
 draggingFee={rowId:found.row.id,sectionId:found.sec.id};
 event.dataTransfer.effectAllowed='move';event.dataTransfer.setData('text/plain',found.row.id);
 row.classList.add('fee-dragging');
});
function clearDropMarkers(){feeList.querySelectorAll('.fee-drop-before,.fee-drop-after,.fee-drop-section').forEach(el=>el.classList.remove('fee-drop-before','fee-drop-after','fee-drop-section'));}
feeList.addEventListener('dragover',event=>{
 if(!reorderMode||!draggingFee)return;
 const row=event.target.closest?.('[data-fee-row]');
 const heading=event.target.closest?.('.sheet-section-row');
 if(!row&&!heading)return;
 event.preventDefault();event.dataTransfer.dropEffect='move';clearDropMarkers();
 if(row){const before=event.clientY<row.getBoundingClientRect().top+row.getBoundingClientRect().height/2;row.classList.add(before?'fee-drop-before':'fee-drop-after');}
 else heading.classList.add('fee-drop-section');
});
feeList.addEventListener('drop',event=>{
 if(!reorderMode||!draggingFee)return;
 const row=event.target.closest?.('[data-fee-row]');
 const heading=event.target.closest?.('.sheet-section-row');
 if(!row&&!heading)return;
 event.preventDefault();const from=draggingFee.rowId;
 const sectionId=row?.dataset.sectionId||heading?.dataset.sectionId;
 const before=row?event.clientY<row.getBoundingClientRect().top+row.getBoundingClientRect().height/2:true;
 draggingFee=null;clearDropMarkers();
 moveFeeToTarget(from,sectionId,row?.dataset.feeRow||null,before);
});
feeList.addEventListener('dragend',()=>{draggingFee=null;clearDropMarkers();});
feeList.addEventListener('keydown',event=>{
 const row=event.target.closest?.('[data-fee-row]');
 if(!reorderMode||!row||!event.altKey||!['ArrowUp','ArrowDown'].includes(event.key))return;
 event.preventDefault();moveFeeWithinSection(row.dataset.feeRow,event.key==='ArrowUp'?-1:1);
});
$('#sectionList').addEventListener('click',handleSectionClick);

function renameSection(sectionId){
 if(cantEdit())return;
 const section=doc?.sections.find(x=>x.id===sectionId);if(!section)return;
 activeSection=sectionId;$('#sectionTitle').textContent='Rename section';$('#sectionSave').textContent='Save name';$('#sectionName').value=section.name;showSectionChoices();
 prepareDialog('#sectionModal');$('#sectionName').focus();$('#sectionName').select();
}
$('#sectionList').ondblclick=e=>{if(reorderMode)return;
 const name=e.target.closest('[data-section-name]');if(name)return renameSection(name.dataset.sectionName);
 if(e.target.closest('select,button,input,textarea'))return;
 const tr=e.target.closest('[data-fee-row]');if(tr)openFeeDetails(tr.dataset.feeRow)
};
$('#sectionList').addEventListener('keydown',e=>{const name=e.target.closest('[data-section-name]');if(name&&(e.key==='Enter'||e.key===' ')){e.preventDefault();renameSection(name.dataset.sectionName)}});
$('#sectionList').addEventListener('input',e=>{if(cantEdit())return;const t=e.target;if(t.dataset.supplier){const supplier=doc.suppliers.find(s=>s.id===t.dataset.supplier);if(supplier){supplier.name=t.value;renderEquipmentPlans();changed();renderTotals()}return;}if(t.dataset.name){const f=findFee(t.dataset.name);if(f){f.row.name=t.value;t.parentElement.dataset.feeText=t.value;t.title=t.value;changed()}return;}
 if(t.dataset.bid){const f=findFee(t.dataset.bid);if(!f)return;const bid=f.row.bids[t.dataset.sid]||(f.row.bids[t.dataset.sid]={rate:'',qty:'',uom:'',fx:'1'});bid[t.dataset.key]=t.value;if(String(t.value).trim())bid.notApplicable=false;const supplier=doc.suppliers.find(s=>s.id===t.dataset.sid);if(supplier)updateComputed(f.row,supplier);changed();}});
$('#sectionSave').onclick=()=>{if(!doc||cantEdit())return;const name=$('#sectionName').value.trim().slice(0,100);if(!name)return toast('Enter a section name');if(doc.sections.some(sec=>sec.id!==activeSection && sec.name.toLowerCase()===name.toLowerCase()))return toast('That section already exists');if(!activeSection&&doc.sections.length>=40)return toast('Maximum 40 sections per job');if(activeSection){const s=doc.sections.find(x=>x.id===activeSection);s.name=name}else doc.sections.push(sectionFactory(name));$('#sectionModal').hidden=true;renderSections();renderTotals();changed();requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')))};
$('#sectionClose').onclick=$('#sectionCancel').onclick=()=>{$('#sectionModal').hidden=true};
$('#feePickerClose').onclick=$('#feePickerCancel').onclick=()=>{$('#feePickerModal').hidden=true};
$('#feeSuggestions').addEventListener('change',e=>{if(e.target.value)$('#feeSearchInput').value=e.target.value;});
$('#feeSearchInput').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('#feePickerAdd').click();}});
$('#sectionName').addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('#sectionSave').click();}});
// V130A keyboard-first command palette: type → ↑/↓ → Enter. No dropdown menus, no mouse.
function rankChoices(query,choices,limit=8){
 const q=String(query||'').trim().toLowerCase().replace(/\s+/g,' ');
 const list=alphabeticUnique(choices);
 if(!q)return list.slice(0,limit);
 const words=q.split(' ');
 const scored=[];
 for(const item of list){
  const t=item.toLowerCase();let score=0;const tc=t.replace(/[^a-z0-9]/g,''),qc=q.replace(/[^a-z0-9]/g,'');
  if(t===q)score=1000;else if(t.startsWith(q))score=800-t.length;
  else if(qc&&tc.startsWith(qc))score=760-t.length;
  else if(words.every(w=>t.split(/[^a-z0-9']+/).some(part=>part.startsWith(w))))score=600-t.length*1.5;
  else if(t.includes(q))score=400-t.indexOf(q);
  else if(qc.length>=3&&tc.includes(qc))score=520-t.length;
  else{let i=0;for(const ch of q.replace(/ /g,'')){i=t.indexOf(ch,i);if(i<0)break;i++;}if(i>0)score=100-t.length/10;}
  if(score>0)scored.push([score,item]);
 }
 return scored.sort((a,b)=>b[0]-a[0]).slice(0,limit).map(x=>x[1]);
}
function feePaletteChoices(){
 // V132C: long multi-paragraph fee texts are offered by their first line only (short and readable).
 const own=doc?doc.sections.flatMap(s=>s.rows.map(r=>String(r.name||'').split(/\n/)[0].trim().slice(0,70))).filter(Boolean):[];
 return [...personalPresets.fees,...Object.values(SECTION_LIBRARY).flat(),...Object.values(SOURCE_FEE_SUGGESTIONS).flat(),...Object.values(SUGGEST).flat(),...Object.values(EXTRA_FEE_SUGGESTIONS).flat(),...own];
}
function sectionPaletteChoices(){return [...personalPresets.sections,...(doc?doc.sections.map(s=>s.name):[]),...CATS];}
// 1C99: does Enter take this suggestion for what was typed? Yes for a short search ("thc", "docu", "ocean fre") and for the
// same name with "fee / charges" added. No when its letters only happen to be in that order ("Seal fee" became "Special
// service fee"), and no when whole words were typed and the suggestion is a different, longer fee ("Lashing" became
// "Lashing inspection") — then the typed name is added; the suggestion stays in the list, one ↓ away.
function paletteTakes(typed,label){
 const words=s=>String(s||'').toLowerCase().split(/[^a-z0-9']+/).filter(Boolean),t=words(typed),l=words(label);if(!t.length)return true;
 const squash=s=>words(s).join('');
 if(!t.every(w=>l.some(x=>x.startsWith(w)))&&!squash(label).includes(squash(typed)))return false;
 if(t.every(w=>l.includes(w))&&t.join('').length>=5){const plain=/^(fees?|charges?|charge|cost|costs|the|of|and|for|per|set|bl|rm|\d+)$/;return l.filter(x=>!t.includes(x)).every(x=>plain.test(x))}
 return true}
function installCommandPalette(input,source,commit){
 if(!input||input.dataset.palette)return;input.dataset.palette='1';input.removeAttribute('list');
 input.setAttribute('role','combobox');input.setAttribute('aria-autocomplete','list');input.setAttribute('aria-expanded','false');
 const box=document.createElement('ul');box.className='bm-palette';box.id=input.id+'Palette';box.setAttribute('role','listbox');box.hidden=true;
 input.setAttribute('aria-controls',box.id);input.insertAdjacentElement('afterend',box);
 let items=[],active=-1,auto=false;
 const draw=()=>{
  const raw=input.value;let prefix='',term=raw;
  if(input.id==='feeQuickCommand'&&raw.includes('>')){const i=raw.lastIndexOf('>');prefix=raw.slice(0,i+1)+' ';term=raw.slice(i+1);}
  const recent=input.id==='feeQuickCommand'?personalPresets.fees:personalPresets.sections;
  const choices=term.trim()?rankChoices(term,source()):preferredChoices([...recent,...rankChoices('',source())]).slice(0,8);
  items=choices.map(x=>({label:x,value:prefix+x}));
  const typed=term.trim();
  if(typed&&!items.some(x=>x.label.toLowerCase()===typed.toLowerCase()))items.push({label:typed,value:raw.trim(),custom:true});
  // V1C·6: what Enter will add. A short search ("thc", "ocean fre") takes the best suggestion, as before. A typed NAME
  // (three words or a dozen letters) that no suggestion contains is a new fee: Enter adds what was typed, never a
  // look-alike from the list ("Transport run 1" used to become a long freight clause that merely contained "transport").
  if(auto){auto=false;const top=items[0],ci=items.findIndex(x=>x.custom),ph=typed.toLowerCase(),name=ph.length>=12||ph.split(/\s+/).length>=3;
   active=!typed?-1:(top&&!top.custom&&(top.label.toLowerCase().includes(ph)||!name||ci<0))?0:ci;
   if(active===0&&ci>=0&&!paletteTakes(typed,top.label))active=ci;}
  if(active>=items.length)active=items.length-1;
  box.innerHTML=items.map((x,i)=>`<li role="option" id="${box.id}-${i}" aria-selected="${i===active}" data-i="${i}" class="${x.custom?'custom':''}">${x.custom?'<span class="bm-palette-new">New</span>':''}${esc(x.label)}${i===active?'<kbd>Enter</kbd>':''}</li>`).join('');
  box.hidden=!items.length||document.activeElement!==input;input.setAttribute('aria-expanded',String(!box.hidden));
  if(active>=0)input.setAttribute('aria-activedescendant',box.id+'-'+active);else input.removeAttribute('aria-activedescendant');
 };
 input.addEventListener('input',()=>{auto=true;draw();});
 input.addEventListener('focus',()=>{auto=true;draw();});
 input.addEventListener('blur',()=>setTimeout(()=>{box.hidden=true;input.setAttribute('aria-expanded','false');},120));
 box.addEventListener('mousedown',e=>{const li=e.target.closest('li[data-i]');if(!li)return;e.preventDefault();input.value=items[Number(li.dataset.i)].value;commit(input.value,false);active=-1;draw();});
 input.addEventListener('keydown',e=>{
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){if(!items.length)return;e.preventDefault();active=(active+(e.key==='ArrowDown'?1:-1)+items.length)%items.length;draw();return;}
  if(e.key==='Tab'&&!e.shiftKey&&active>=0&&items[active]&&input.value.trim()){e.preventDefault();input.value=items[active].value;draw();return;}
  if(e.key==='Escape'){e.preventDefault();if(!box.hidden){box.hidden=true;}else input.value='';active=-1;return;}
  if(e.key==='Enter'){
   e.preventDefault();
   const chosen=active>=0&&items[active]?items[active].value:input.value;
   if(!String(chosen||'').trim()){toast('Type a name first');return;}
   commit(chosen,e.shiftKey||e.ctrlKey||e.metaKey);active=-1;draw();
  }
 });
}
// Shift+Enter (or Ctrl+Enter) adds the fee and jumps straight to the first supplier rate cell.
function focusNewestFeeRate(){
 const section=doc?.sections?.[doc.sections.length-1];
 const id=[...(doc?.sections||[])].reverse().map(s=>s.rows[s.rows.length-1]?.id).find(Boolean);
 if(!section||!id)return;
 const cell=$(`[data-bid="${CSS.escape(id)}"][data-key="rate"]`);if(cell){cell.focus();cell.select?.();worksheetCommandStatus('Type the rate → Enter moves to QTY, UOM, next supplier. Esc returns to Quick add fee.');}
}
installCommandPalette($('#sectionQuickCommand'),sectionPaletteChoices,(value)=>{addSectionQuick(value);});
installCommandPalette($('#feeQuickCommand'),feePaletteChoices,(value,jump)=>{const lastFeeId=()=>[...(doc?.sections||[])].flatMap(s=>s.rows).length;const before=lastFeeId();if(addFeeQuickCommand(value)&&jump&&lastFeeId()>before)setTimeout(focusNewestFeeRate,0);});
// Job number: any number of digits (J-7, J-1234, J-1000000 — 1C75: J- on screen, Q- in the database). Unique, saved by the server.
// 1C85: a new job is numbered by its month, J2612-01 (kept as Q-261201); one can be typed like that too.
(function quoteNumberEditor(){
 const input=$('#quoteNumberInput'),label=$('#editorQuoteNumber');if(!input||!label)return;
 const sync=()=>{if(document.activeElement!==input)input.value=/^([JQ]-\d+|J(\d{4}|\d{6})-\d{2,3})$/.test(label.textContent.trim())?label.textContent.trim():'';};
 new MutationObserver(sync).observe(label,{childList:true,characterData:true,subtree:true});sync();
 const apply=async()=>{
  if(!doc)return;
  let v=input.value.replace(/\s+/g,'').toUpperCase();const dv=/^J?-?(\d{4}|\d{6})-(\d{2,3})$/.exec(v);if(dv)v='J'+dv[1]+'-'+dv[2];else if(/^\d+$/.test(v))v='J-'+v;else if(/^[JQ]-?\d+$/.test(v))v='J-'+v.replace(/^[JQ]-?/,'');
  if(v===(doc.quotationNumber||'')){input.value=v;return;}
  if(!(/^J-\d{1,15}$/.test(v)||/^J(\d{4}|\d{6})-\d{2,3}$/.test(v))||/^J-0+$/.test(v)){toast('The job number is like J2612-01 (the year and month, and a count), or J- followed by 1–15 digits, e.g. J-1234');input.focus();return;}
  if(cantEdit()){toast(holdSay());sync();return;}
  doc.requestedQuotationNumber=v;changed();const ok=await save();delete doc.requestedQuotationNumber;
  if(ok){toast('Job number set to '+(doc.quotationNumber||v));sync();}
  else{const why=($('#saveStatus')?.textContent||'').replace(/^Not saved:\s*/,'');toast(why?`${v} not applied: ${why}`:`${v} not applied`);sync();input.focus();input.select();}
 };
 input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();apply();}if(e.key==='Escape'){e.preventDefault();sync();input.blur();}});
 input.addEventListener('blur',()=>{if(input.value.trim()&&input.value.trim().toUpperCase()!==(doc?.quotationNumber||''))apply();});
})();
$('#sectionQuickCommand')?.addEventListener('focus',()=>worksheetCommandStatus('Type a section name and press Enter. Existing section names are reused.'));
$('#feeQuickCommand')?.addEventListener('focus',()=>worksheetCommandStatus('Type a fee and press Enter. Tip: use Section Name > Fee Name to route it directly.'));
// Keyboard quick entry while focused in worksheet (not while typing in ordinary fields).
document.addEventListener('keydown',e=>{if(!(e.altKey&&!e.ctrlKey&&!e.metaKey)||!doc)return;if(!['f','s'].includes(e.key.toLowerCase()))return;if(!$('#feePickerModal').hidden||!$('#sectionModal').hidden||!$('#feeModal').hidden)return;e.preventDefault();if(e.key.toLowerCase()==='f')$('#addFeeQuick').click();else $('#addSection').click();});
$('#feePickerAdd').onclick=()=>{
 const selected=($('#feeSearchInput').value||$('#customFeeName').value).trim();if(!selected)return toast('Type a fee name first');
 let section=feePickSection;
 if(!$('#feeQuickSectionWrap').hidden){
  const pick=$('#feeQuickSection').value;
  if(pick==='__kind__')section=(doc.sections.at(-1)||(doc.sections.push(sectionFactory('Fees')),doc.sections.at(-1))).id;
  else if(pick==='__new__'){
   const name=$('#feeQuickNewSection').value.trim();
   if(!name)return toast('Enter a section name first');
   if(name.length>100)return toast('Section name is too long');
   let found=doc.sections.find(s=>s.name.toLowerCase()===name.toLowerCase());
   if(!found){found=sectionFactory(name);doc.sections.push(found)}
   section=found.id;
  }else section=pick;
 }
 if(!doc.sections.some(s=>s.id===section))return toast('Choose a valid section');
 const target=doc.sections.find(s=>s.id===section);
 if(target.rows.length>=200)return toast('Maximum 200 fee rows per section');
 const byKind=!$('#feeQuickSectionWrap').hidden&&$('#feeQuickSection').value==='__kind__';
 $('#feePickerModal').hidden=true;$('#feeQuickSectionWrap').hidden=true;feePickSection=null;
 addFee(section,selected);
 if(byKind){const rid=target.rows.at(-1)?.id;if(rid)qxPlaceByKind(rid).then(to=>{if(to)toast(`Added to ${to} — the section of its kind`)})}
};
$('#detailFeeType').onchange=setFields;$('#detailFeeName').oninput=setFields;
$('#feeModalClose').onclick=$('#feeModalCancel').onclick=closeFee;
$('#feeModalSave').onclick=()=>{const f=findFee(activeFee);if(!f)return closeFee();f.row.name=$('#detailFeeName').value.trim();f.row.explanation=$('#detailExplanation').value;f.row.tonnage=$('#detailTonnage').value;f.row.lengthFt=$('#detailLength').value;f.row.container=$('#detailContainer').value;f.row.measurement=$('#detailMeasurement').value;f.row.evidence=$('#detailEvidence').value;captureFeeContext();f.row.extraDetails=Object.fromEntries(Object.entries(draftContext).map(([family,vals])=>[family,Object.fromEntries(Object.entries(vals).filter(([,v])=>String(v).trim()))]).filter(([,vals])=>Object.keys(vals).length));f.row.images=pendingImages;
 const group=$('#detailFeeType').value;if(group!==f.sec.name){let target=doc.sections.find(x=>x.name===group);if(!target){target=sectionFactory(group);doc.sections.push(target)}f.sec.rows=f.sec.rows.filter(r=>r.id!==f.row.id);target.rows.push(f.row)}closeFee();renderSections();renderTotals();changed();};
document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('#feeModal').hidden=true;$('#sectionModal').hidden=true;$('#feePickerModal').hidden=true}});
$('#saveQuotation').onclick=save;
{
 const trigger=$('#quotationMoreActions');
 const menu=$('#quotationMoreMenu');
 const frame=window.frameElement;
 const host=frame?.ownerDocument.defaultView;
 const edge=8, gap=6;
 const isOpen=()=>menu.matches(':popover-open');
 function placeMoreActions(){
  if(!isOpen())return;
  const anchor=trigger.getBoundingClientRect();
  const frameBox=frame?.getBoundingClientRect();
  const left=Math.max(0,frameBox?-frameBox.left:0)+edge;
  const right=Math.min(document.documentElement.clientWidth,frameBox?host.document.documentElement.clientWidth-frameBox.left:Infinity)-edge;
  const top=Math.max(0,frameBox?-frameBox.top:0)+edge;
  const bottom=Math.min(window.innerHeight,frameBox?host.innerHeight-frameBox.top:Infinity)-edge;
  if(!anchor.width||anchor.bottom<=top||anchor.top>=bottom||right<=left){
   menu.hidePopover();
   return;
  }
  menu.style.maxWidth=(right-left)+'px';
  const below=bottom-anchor.bottom-gap;
  const above=anchor.top-top-gap;
  const openBelow=below>=menu.scrollHeight+2||below>=above;
  menu.style.maxHeight=Math.max(0,openBelow?below:above)+'px';
  const box=menu.getBoundingClientRect();
  menu.style.left=Math.max(left,Math.min(anchor.right-box.width,right-box.width))+'px';
  menu.style.top=(openBelow?anchor.bottom+gap:anchor.top-gap-box.height)+'px';
 }
 trigger.addEventListener('click',()=>queueMicrotask(placeMoreActions));
 menu.addEventListener('toggle',placeMoreActions);
 window.addEventListener('resize',placeMoreActions);
 window.addEventListener('scroll',placeMoreActions,{capture:true,passive:true});
 host?.addEventListener('resize',placeMoreActions);
 host?.addEventListener('scroll',placeMoreActions,{capture:true,passive:true});
 host?.document.addEventListener('pointerdown',()=>{if(isOpen())menu.hidePopover()});
 menu.addEventListener('click',event=>{
  if(!event.target.closest('button'))return;
  menu.hidePopover();
  trigger.focus({preventScroll:true});
 });
}
$('#duplicateQuotation').onclick=async()=>{const btn=$('#duplicateQuotation');if(btn.disabled)return;btn.disabled=true;const label=btn.textContent;btn.textContent='Duplicating…';try{await duplicateCurrent();}finally{btn.disabled=false;btn.textContent=label;}};
async function duplicateCurrent(){if(dirty&&!(await save()))return;const copy=structuredClone(doc);copy.id=uuid();delete copy.excelSource;delete copy.meta.sourceImportKey;delete copy.meta.enteredProjectText;copy.meta.project=(copy.meta.project||'Untitled')+' - Copy';delete copy.quotationNumber;delete copy.finalizedAt;delete copy.selectedSupplierId;copy.status='Preparing';copy.managementDecision={status:'Preparing'};copy.approvals={};copy.decisionHistory=[];for(const k of ['reviews','cooReview','cooReviewed','cooReviewedAt','cooReviewedBy','cooReviewedRole','totals'])delete copy[k];try{const saved=await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(copy)});copy._dbRevision=saved.updatedAt;copy.quotationNumber=saved.quotationNumber;openEditor(copy);toast(`Duplicated as ${saved.quotationNumber}`)}catch(e){toast(e.message)}}
$('#exportJson').onclick=()=>download('BoilerMech_Job_'+safeFile()+'.json','application/json',JSON.stringify(doc,null,2));
$('#exportCsv').onclick=()=>download('BoilerMech_Job_'+safeFile()+'.csv','text/csv;charset=utf-8',csv(exportRows()));
$('#exportExcel').onclick=async()=>{
 if(!doc)return;
 const button=$('#exportExcel');button.disabled=true;
 try{
  const response=await fetch('/api/quotation-board/export-excel',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(doc)});
  if(!response.ok){let error={};try{error=await response.json()}catch(_){}throw Error(error.error||'Excel export failed')}
  const blob=await response.blob();download('BoilerMech_Job_'+(doc.quotationNumber||safeFile())+'.xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',blob);
 }catch(e){toast(e.message)}finally{button.disabled=false}
};
// V74A: print a semantic, read-only comparison rather than printing form controls.
/* 1D51 (asked) · the printed job is a paper of its own: A4 on its side, white, no buttons, no ticks, nothing of the page around it. It is the same paper from the Print
   button, from Ctrl P in the job and from Ctrl P in the workspace. Up to three suppliers have their quantity and unit in columns; with more it stands under the rate. */
const PRINT_CSS=`@page{size:A4 landscape;margin:9mm 8mm 11mm;@bottom-right{content:"Page " counter(page) " of " counter(pages);font:7pt Arial,sans-serif;color:#5b6472}}
@media print{html.bm-job-printing:not(#a#b#c#d#e#f),html.bm-job-printing:not(#a#b#c#d#e#f) body{color-scheme:light!important;background:#fff!important;background-image:none!important;color:#1d2430!important;height:auto!important;min-height:0!important;overflow:visible!important;margin:0!important;padding:0!important}
html.bm-job-printing:not(#a#b#c) body>*:not(#bmPrintComparison){display:none!important}html.bm-job-printing body::before,html.bm-job-printing body::after{display:none!important}
html.bm-job-printing:not(#a#b#c) body>#bmPrintComparison{display:block!important;background:#fff!important}}
#bmPrintComparison{display:none;padding:0 .3mm;color:#1d2430;background:#fff;font:8pt/1.35 Arial,Helvetica,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}
#bmPrintComparison *{box-sizing:border-box}
#bmPrintComparison .bm-print-brand{display:flex;align-items:center;gap:5mm;margin:0 0 3mm;padding:0 0 2.2mm;border-bottom:.35mm solid #1d2430}
#bmPrintComparison .bm-print-logo{display:block;width:auto;height:12mm}
#bmPrintComparison .bm-print-caption{font-size:12pt;font-weight:700}
#bmPrintComparison .bm-print-caption small{display:block;margin-top:.4mm;font-size:8pt;font-weight:400}
#bmPrintComparison .bm-print-no{margin-left:auto;text-align:right;font-size:11pt;font-weight:700}
#bmPrintComparison .bm-print-no small{display:block;margin-top:.4mm;font-size:8pt;font-weight:400}
#bmPrintComparison .bm-print-meta{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1.1mm 5mm;margin:0 0 3mm;overflow-wrap:anywhere}
#bmPrintComparison table{width:100%;margin:0;border-collapse:collapse!important;table-layout:fixed;background:#fff}
#bmPrintComparison :is(th,td){position:static;height:auto;padding:1.05mm 1.3mm;border:.2mm solid #9aa3b0!important;background:#fff!important;color:#1d2430!important;font-family:inherit;font-size:1em!important;font-weight:400;line-height:inherit;letter-spacing:0;text-transform:none;text-align:left;vertical-align:top;overflow-wrap:anywhere}
#bmPrintComparison thead{display:table-header-group}
#bmPrintComparison thead th{font-weight:700;vertical-align:middle}
#bmPrintComparison thead tr:last-child th{border-bottom:.45mm solid #1d2430!important}
#bmPrintComparison .bm-print-supplier{text-align:center}
#bmPrintComparison .bm-print-supplier small{display:block;font-size:7pt;font-weight:400}
#bmPrintComparison .bm-print-money{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;overflow-wrap:normal}
#bmPrintComparison .bm-print-money small{display:block;font-size:.86em;color:#4a5362;white-space:normal}
#bmPrintComparison .bm-print-mid{text-align:center}
#bmPrintComparison .bm-print-newline{display:block}
#bmPrintComparison tr{break-inside:avoid;page-break-inside:avoid}
#bmPrintComparison .bm-print-section{break-after:avoid;page-break-after:avoid}
#bmPrintComparison .bm-print-section td{padding-top:1.9mm;font-weight:700}
#bmPrintComparison .bm-print-inc td{border-top:0!important;font-size:.88em!important;font-style:italic;color:#4a5362!important}
#bmPrintComparison :is(.bm-print-subtotal,.bm-print-total) td{font-weight:700}
#bmPrintComparison .bm-print-subtotal td:first-child,#bmPrintComparison .bm-print-sum td:first-child{text-align:right}
#bmPrintComparison .bm-print-first td{border-top:.45mm solid #1d2430!important}
#bmPrintComparison .bm-print-total td{font-size:1.1em!important}
#bmPrintComparison .bm-print-svc{margin-top:4mm}
#bmPrintComparison .bm-print-note{margin:1.5mm 0 0;font-size:7.5pt;color:#4a5362}
#bmPrintComparison .bm-print-signoff{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));margin:4mm 0 0;border:.2mm solid #9aa3b0;break-inside:avoid;page-break-inside:avoid}
#bmPrintComparison .bm-print-signoff>div{padding:1.6mm 2mm;border-left:.2mm solid #9aa3b0}#bmPrintComparison .bm-print-signoff>div:first-child{border-left:0}
#bmPrintComparison .bm-print-signoff b{display:block;margin-bottom:.4mm}
#bmPrintComparison.n4 table.bm-print-grid{font-size:7.6pt}#bmPrintComparison.n5 table.bm-print-grid{font-size:7.2pt}#bmPrintComparison.n6 table.bm-print-grid{font-size:6.9pt}
#bmPrintComparison:is(.n5,.n6) table.bm-print-grid :is(th,td){padding:.9mm .9mm}`;
function printableHtml(){
 const suppliers=doc.suppliers||[],N=suppliers.length,wide=N<4,span=wide?4:2,meta=doc.meta||{},dir=jobDir(meta);
 const fmt=v=>v===null||v===undefined||v===''?'—':MONEY(v),field=(label,value)=>String(value??'').trim()?'<div><b>'+esc(label)+':</b> '+esc(value)+'</div>':'';
 // 1D21: figures with their thousands, the rate as money (its exchange rate beside it), the dates the prices are valid
 const figure=v=>{const n=amount(String(v??'').replace(/,/g,'').trim());return n===null?v:n?n.toLocaleString('en-MY',{maximumFractionDigits:3}):''};
 const rateText=b=>{const raw=String(b.rate??'').trim(),n=amount(raw.replace(/,/g,'')),fx=amount(b.fx||'1');return (raw===''?'—':n===null?esc(raw):MONEY(n))+(raw!==''&&fx&&fx!==1?'<small>× '+esc(b.fx)+'</small>':'')};
 const valid=[meta.validFrom&&displayQuoteDate(meta.validFrom),meta.validUntil&&displayQuoteDate(meta.validUntil)],validity=valid[0]&&valid[1]?valid.join(' – '):valid[1]?'until '+valid[1]:valid[0]?'from '+valid[0]:'';
 const hist=(doc.decisionHistory||[]).slice().reverse(),now=doc.finalizedAt?'Finalized':(doc.managementDecision?.status||'Preparing'),state={'Finalized':'Approved & locked','Manager Approved':'Approved','Manager Review':'With the manager','COO Review':'With the manager'}[now]||now;
 // 1C87: the BoilerMech Energy logo on the printed comparison (and its PDF)
 const logo=window.BM_LOGO||(location.origin+'/boilermech_energy_logo.png');
 let html='<div class="bm-print-brand"><img class="bm-print-logo" data-bm-own-logo src="'+logo+'" alt="BoilerMech Energy"><div class="bm-print-caption">Supplier cost comparison<small>Totals in RM (MYR)</small></div><div class="bm-print-no">'+esc(doc.quotationNumber||'New job')+'<small>'+esc(state)+', printed '+esc(displayQuoteDate(qtToday()))+'</small></div></div><div class="bm-print-meta">'
 +field('Project No./PO No.',meta.project)+field('Job type',dir)+field(partyWord(dir),meta.customer)+field('Site',meta.site)+(dir==='Local'?field('Pick up from',meta.pickupCompany)+(window.BMJobStops?BMJobStops.clean(meta.via).map(x=>field(BMJobStops.ALSO[x.kind],x.place)).join(''):''):'')+field('Origin',meta.origin)+field('Destination',meta.destination)
 +(dir==='Local'?(meta.deliveryDate?field('Delivery date',displayQuoteDate(meta.deliveryDate)):'')+field('Lorry',meta.lorry):'')+field('Term',meta.term)+field('Requested by',meta.requestedBy)+(meta.date?field('Date',displayQuoteDate(meta.date)):'')+field('Prices valid',validity)
 +field('CBM',figure(meta.cbm))+field('Weight (kg)',figure(meta.weight))+field('No. of trips',meta.trips)
 +(meta.route&&meta.route.km!=null&&window.BMPlaces?(meta.route.mode&&meta.route.mode!=='road'?field('Distance',window.BMPlaces.fmtKm(meta.route.km)):field('Road distance',window.BMPlaces.fmtKm(meta.route.km)+(meta.route.estimated?' (estimated)':''))):'')+'</div>';
 const plans=suppliers.map(sp=>[sp,(sp.equipmentPlan||[]).filter(e=>e.type&&e.qty).map(e=>e.qty+' x '+e.type).join(', ')]).filter(p=>p[1]);
 if(plans.length)html+='<div class="bm-print-meta">'+(new Set(plans.map(p=>p[1])).size===1&&plans.length===N?field('Equipment',plans[0][1]):plans.map(([sp,v])=>field((sp.name||'Supplier')+', equipment',v)).join(''))+'</div>';
 const T=suppliers.map(sp=>tot(sp)),low=totLowest(),svc=Array.isArray(doc.services)?doc.services:[],svcSum=svcTotal(),W0=N>4?44:N>3?52:N>2?62:78;
 html+='<table class="bm-print-grid"><colgroup><col style="width:7mm"><col style="width:'+W0+'mm">'+suppliers.map(()=>wide?'<col style="width:27%"><col style="width:16%"><col style="width:20%"><col style="width:37%">'.replace(/(\d+)%/g,(m,v)=>((280.4-7-W0)/N*v/100).toFixed(2)+'mm'):'<col><col>').join('')+'</colgroup><thead><tr><th rowspan="2" class="bm-print-mid">#</th><th rowspan="2">Fee</th>'
  +suppliers.map((sp,i)=>'<th colspan="'+span+'" class="bm-print-supplier">'+esc(sp.name||'Supplier '+(i+1))+(doc.finalizedAt&&doc.selectedSupplierId===sp.id?'<small>Chosen supplier</small>':'')+'</th>').join('')
  +'</tr><tr>'+suppliers.map(()=>wide?'<th class="bm-print-money">Rate</th><th class="bm-print-mid">QTY</th><th class="bm-print-mid">UOM</th><th class="bm-print-money">Total</th>':'<th class="bm-print-money">Rate</th><th class="bm-print-money">Total</th>').join('')+'</tr></thead><tbody>';
 let n=0;const many=(doc.sections||[]).filter(sec=>(sec.rows||[]).length).length>1;
 (doc.sections||[]).forEach(sec=>{if(!(sec.rows||[]).length)return;
  html+='<tr class="bm-print-section"><td colspan="'+(2+N*span)+'">'+esc(sec.name||'Other charges')+'</td></tr>';
  sec.rows.forEach(r=>{
   html+='<tr class="bm-print-fee"><td class="bm-print-mid">'+(++n)+'</td><td>'+esc(r.name||'').replace(/\n/g,'<span class="bm-print-newline"></span>')+'</td>'+suppliers.map(sp=>{const b=(r.bids||{})[sp.id]||{},v=price(b),q=String(b.qty??'').trim(),u=String(b.uom||'').trim(),priced=String(b.rate??'').trim()!=='';
    if(inclName(b))return '<td colspan="'+(span-1)+'" class="bm-print-incl">Incl. in '+esc(inclName(b))+'</td><td class="bm-print-money">—</td>';if(b.notApplicable)return '<td colspan="'+(span-1)+'">Not applicable</td><td class="bm-print-money">—</td>';
    return wide?'<td class="bm-print-money">'+rateText(b)+'</td><td class="bm-print-mid">'+(priced?esc(q||'—'):'—')+'</td><td class="bm-print-mid">'+(priced?esc(u||'—'):'—')+'</td><td class="bm-print-money">'+(v===null?'—':fmt(v))+'</td>'
     :'<td class="bm-print-money">'+rateText(b)+(priced&&(q||u)?'<small>'+esc([q&&'x '+q,u].filter(Boolean).join(' '))+'</small>':'')+'</td><td class="bm-print-money">'+(v===null?'—':fmt(v))+'</td>'}).join('')+'</tr>';
   // 1C79: under a lump sum (an inclusive price), what it covers — supplier by supplier
   const inc=suppliers.map(sp=>inclOf(r,sp.id));
   if(inc.some(l=>l.length))html+='<tr class="bm-print-inc"><td></td><td>Includes</td>'+inc.map(l=>'<td colspan="'+span+'">'+esc(l.join(', '))+'</td>').join('')+'</tr>'});
  if(many)html+='<tr class="bm-print-subtotal"><td colspan="2">'+esc(sec.name||'Other charges')+' subtotal</td>'+suppliers.map(sp=>{const values=sec.rows.map(r=>price((r.bids||{})[sp.id],excelSum())).filter(v=>v!==null);return '<td colspan="'+span+'" class="bm-print-money">'+(values.length?fmt(values.reduce((a,b)=>a+b,0)):'—')+'</td>'}).join('')+'</tr>'});
 // what it comes to, under each supplier
 const sum=(label,f,cls)=>'<tr class="bm-print-sum '+(cls||'')+'"><td colspan="2">'+esc(label)+'</td>'+suppliers.map((sp,i)=>'<td colspan="'+span+'" class="bm-print-money">'+f(sp,T[i])+'</td>').join('')+'</tr>',anyD=suppliers.some(s=>amount(s.discount)),anyS=T.some(v=>v.sst);
 const mark=v=>(v.priced&&!v.missing&&low!==null&&v.gross===low&&!totOnly()?'<small>Lowest</small>':'')+(v.priced&&v.missing&&N>1?'<small>'+v.missing+' fee'+(v.missing===1?'':'s')+' not priced</small>':'');
 if(anyD||anyS){html+=sum('Total charges',(s,v)=>v.priced?fmt(v.subtotal):'—','bm-print-first');if(anyD)html+=sum('Less discount',s=>amount(s.discount)?'- '+fmt(amount(s.discount)):'—');if(anyS)html+=sum('SST',(s,v)=>v.sst?fmt(v.sst):'—')}
 html+=sum('Total',(s,v)=>v.priced?fmt(v.gross)+mark(v):'Not quoted','bm-print-total'+(anyD||anyS?'':' bm-print-first'));
 if(svc.length)html+=sum(svcWords(svc)+' (other suppliers)',()=>fmt(svcSum))+sum('Grand total',(s,v)=>v.priced?fmt(round((v.gross||0)+svcSum)):'—','bm-print-total');
 html+='</tbody></table>';
 // 1C83: fumigation & insurance — their own suppliers, outside the comparison
 if(svc.length){html+='<table class="bm-print-svc"><colgroup><col style="width:30mm"><col><col style="width:62mm"><col style="width:28mm"><col style="width:16mm"><col style="width:20mm"><col style="width:32mm"></colgroup><thead><tr><th colspan="7">'+esc(svcWords(svc))+', from other suppliers</th></tr><tr><th>Service</th><th>Description</th><th>Supplier</th><th class="bm-print-money">Rate</th><th class="bm-print-mid">QTY</th><th class="bm-print-mid">UOM</th><th class="bm-print-money">Total</th></tr></thead><tbody>'
  +svc.map(x=>{const a=svcAmount(x);return '<tr><td>'+esc(x.kind||'')+'</td><td>'+esc(x.name||'')+'</td><td>'+esc(x.supplier||'—')+(svcCounted(x)?'':' (not counted)')+'</td><td class="bm-print-money">'+rateText(x)+'</td><td class="bm-print-mid">'+esc(x.qty||'—')+'</td><td class="bm-print-mid">'+esc(x.uom||'—')+'</td><td class="bm-print-money">'+(a===null?'—':fmt(a))+'</td></tr>'}).join('')
  +'<tr class="bm-print-subtotal"><td colspan="6">Total</td><td class="bm-print-money">'+fmt(svcSum)+'</td></tr></tbody></table>'}
 // 1C53: who prepared, approved and reviewed it — printed under the totals
 const prep=hist.find(h=>h.action==='to_manager'||h.action==='to_coo'),appr=hist.find(h=>['finalize','finalize_by_invoice'].includes(h.action));
 const when=h=>h?esc(h.by||'')+(h.at?', '+esc(displayQuoteDate(localDay(h.at))):''):'';
 // 1D21: only what still stands — a job that was sent back was printed with its old approval
 const okNow=['Finalized','Approved','Manager Approved'].includes(now),sentNow=okNow||['Manager Review','COO Review'].includes(now);
 const again=!sentNow&&hist.find(h=>/^(to_|finalize)/.test(String(h.action||'')))?.action==='to_preparing'?hist.find(h=>h.action==='to_preparing'):null;
 const revs=window.BMReview?BMReview.list(doc):[];
 return html+'<div class="bm-print-signoff"><div><b>Prepared and sent</b>'+(sentNow&&prep?when(prep):again?'Sent back, '+when(again):'Not sent yet')+'</div><div><b>Approved</b>'+(okNow&&appr?when(appr):'Not approved yet')+'</div>'
  +'<div><b>Reviewed</b>'+(revs.length?revs.map(r=>esc(r.by||'Someone')+(r.role?' ('+esc(r.role)+')':'')+(r.at?', '+esc(displayQuoteDate(localDay(r.at))):'')).join('<br>'):'Not reviewed yet')+'</div></div>';
}
/** the paper put on a page (this one, or the workspace around it) while it is printed, and taken off again */
function buildPrintableComparison(D){D=D&&D.body?D:document;if(!doc||$('#quoteEditor').hidden)return false;let st=D.getElementById('bmJobPrintCss'),host=D.getElementById('bmPrintComparison');
 if(!st){st=D.createElement('style');st.id='bmJobPrintCss';st.textContent=PRINT_CSS;D.head.append(st)}if(!host){host=D.createElement('div');host.id='bmPrintComparison';D.body.append(host)}
 host.className='n'+Math.min(6,(doc.suppliers||[]).length);host.innerHTML=printableHtml();D.documentElement.classList.add('bm-job-printing');return true}
function dropPrintable(D){D=D&&D.body?D:document;D.documentElement.classList.remove('bm-job-printing');D.getElementById('bmPrintComparison')?.remove();D.getElementById('bmJobPrintCss')?.remove()}
window.addEventListener('beforeprint',()=>buildPrintableComparison());window.addEventListener('afterprint',()=>dropPrintable());
try{if(window.parent!==window){const P=window.parent,seen=()=>{const f=window.frameElement;return !!f&&f.getClientRects().length>0};P.addEventListener('beforeprint',()=>{try{if(seen())buildPrintableComparison(P.document)}catch(_){}});P.addEventListener('afterprint',()=>{try{dropPrintable(P.document)}catch(_){}})}}catch(_){}
$('#printQuotation').onclick=()=>window.print();
// 1D31: kept at once — a refresh within a third of a second after typing lost what was typed last
window.addEventListener('beforeunload',e=>{if(dirty){clearTimeout(SV.keep);svDraftKeep();e.preventDefault();e.returnValue=''}});
// V68: Explicit price history lookup. Avoid silent assumptions when route or UOM are missing.
function refreshHistoryChoices(){
 const f=$('#historyFee'),supplier=$('#historySupplier');if(!f||!supplier||!doc)return;
 const oldF=f.value,oldS=supplier.value;
 f.innerHTML='<option value="">Choose a fee</option>'+flatRows().map(({sec,r})=>`<option value="${esc(r.id)}">${esc(sec.name)} · ${esc(r.name)}</option>`).join('');
 supplier.innerHTML='<option value="">Choose a supplier</option>'+doc.suppliers.map((s,i)=>`<option value="${esc(s.id)}">${esc(s.name||'Supplier '+(i+1))}</option>`).join('');
 if([...f.options].some(x=>x.value===oldF))f.value=oldF;
 if([...supplier.options].some(x=>x.value===oldS))supplier.value=oldS;
}
// 1C26: one "Details" button per row — source, route, why it is (not) comparable, equipment, project, evidence
const historyDetails=r=>{const kv=(k,v)=>v!=null&&v!==''?`<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`:'';
 const eq=[r.container,r.tonnage,r.lengthFt].filter(Boolean).join(' · ');
 return `<details class="history-details" data-fee-record="${esc(r.id||'')}"><summary>Details</summary><dl>${kv('Source document',r.source)}${kv('Route',(r.origin||r.destination)?(r.origin||'Not recorded')+' → '+(r.destination||'Not recorded'):'Not recorded on this line')}${kv('Assessment',r.reason||'Requires manual review')}${kv('Recognised as',r.mappedAs)}${kv('Quantity / UOM',[r.quantity,r.uom].filter(x=>x!=null&&x!=='').join(' ')||'Not stated')}${kv('Equipment',eq)}${kv('Project',r.project)}${kv('Verification',r.auditEvidence)}${r.indicativeRate!=null?kv('Guide rate','RM '+MONEY(r.indicativeRate)+(r.indicativeUom?' / '+r.indicativeUom:'')):''}</dl></details>`;};
// 1C40: every history line with its km (the same km as the fee's details and Insights) and its lorry size / cargo tonnes
const KMF=v=>Number(v).toLocaleString('en-MY',{maximumFractionDigits:1});
const historyKmCell=r=>{const km=Number(r.km)>0?`<b>${KMF(r.km)} km</b>${Number(r.trips)>1?` × ${esc(r.trips)} trips`:''}`:`<small class="history-row-reason" title="${esc(r.kmLabel||'')}">km not known</small>`;
 const t=Number(r.lorryT)>0?`<br><small>${esc(r.lorryLabel||KMF(r.lorryT)+' t lorry')}</small>`:Number(r.cargoT)>0?`<br><small title="${esc(r.cargoSrc||'')}">cargo ${KMF(r.cargoT)} t${r.cargoScope&&r.cargoScope!=='line'?' (shipment)':''}</small>`:'';
 return `<span title="${esc(r.kmLabel||'')}">${km}</span>${t}`};
const historyPerCell=r=>[r.perKm!=null?`RM ${MONEY(r.perKm)} / km`:'',r.perTkm!=null?`RM ${Number(r.perTkm).toFixed(3)} / t·km`:'',r.perCargoT!=null?`RM ${MONEY(r.perCargoT)} / t`:''].filter(Boolean).map(x=>`<small class="history-per">${x}</small>`).join('<br>');
const historyTable=rows=>`<div class="history-table-wrap"><table><thead><tr><th>Date / invoice or quotation</th><th>Supplier</th><th>Fee / unit</th><th>NET / QTY</th><th>km · size</th><th>Unit rate</th><th>Details</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(r.date||'Not stated')}<br><strong>${esc(r.invoice)}</strong><br><span class="history-kind ${r.kind==='quote'?'q':'i'}">${r.kind==='quote'?'Quotation'+(r.quoteStatus?' · '+esc(r.quoteStatus):''):'Invoice'}</span>${r.sameRoute===false?' <span class="history-kind o">another route</span>':''}</td><td>${esc(r.supplier||'Not stated')}</td><td>${esc(r.fee)}${r.mappedAs?`<br><span class="history-mapped" title="How this fee name was recognised">≙ ${esc(r.mappedAs)}</span>`:''}<br>${esc(r.uom||'Unknown UOM')}</td><td>${Number.isFinite(Number(r.net))?'RM '+MONEY(r.net):'Unknown'}<br>${esc(r.quantity??'Unknown qty')} ${esc(r.uom||'')}</td><td>${historyKmCell(r)}</td><td>${r.unitRate!=null?'RM '+MONEY(r.unitRate)+(r._guide?'<br><small class="history-row-reason">guide only</small>':''):'Not comparable'}${historyPerCell(r)?'<br>'+historyPerCell(r):''}</td><td>${historyDetails(r)}</td></tr>`).join('')}</tbody></table></div>`;
/* 1C40: the quotation's own km for a fee — the route worked out for its Origin → Destination (the same engine as Trips);
   a lorry fee on a sea shipment drives the road leg (to the port of loading; from the port for a delivery), as in
   Journey and Insights — and its lorry size */
function quoteMeasures(f,b,known){
 // the route picked on the map (Origin / Destination); else the route survey's km for the places as written (server)
 const picked=doc?.meta?.route&&Number(doc.meta.route.km)>0?doc.meta.route:null;
 const r=picked||(known&&Number(known.km)>0?known:null),name=[f.sec?.name,f.row.name].filter(Boolean).join(' ');
 const transport=/transport|lorry|truck|haulage|trailer|low\s*-?\s*(?:loader|bed|boy)|tipper|(?:side|self)\s*-?\s*loader|curtain\s*-?\s*sid|flat\s*-?\s*bed|step\s*-?\s*deck|multi\s*-?\s*axle|\bhiab\b|\bvans?\b|prime\s*mover|trucking|delivery/i.test(name);
 let km=null,label='';const own=transport&&known&&known.own&&Number(known.own.km)>0?known.own:null;
 if(own&&!(r&&(r.legs||[]).length&&(r.legs||[]).every(l=>l.mode==='road'))){km=Number(own.km);label=`${own.from} to ${own.to}, the trip the fee names`}
 else if(r&&Number(r.km)>0){
  const legs=Array.isArray(r.legs)?r.legs:[];const si=legs.findIndex(l=>l.mode==='sea');
  if(transport&&si>=0){let last=si;legs.forEach((l,i)=>{if(l.mode==='sea')last=i});const dest=/destination|delivery|\bpod\b|unload|import/i.test(name);
   const after=legs.slice(last+1).filter(l=>l.mode==='road').pop(),before=legs.slice(0,si).filter(l=>l.mode==='road')[0],leg=dest?after:before||(si===0?after:null),end=leg===after;   // 1D32: an import: the lorry drives after the sea
   if(leg&&Number(leg.km)>0){km=Number(leg.km);label='the road leg '+(end?'from the port':'to the port')+' (the lorry does not sail)'}}
  else{km=Number(r.km);label=r.mode&&r.mode!=='road'?'the whole route, road + sea':'road distance'}
  if(km&&!picked){const kl=String(known&&known.label||'');label+=' · '+(/typed by a person/i.test(kl)?'typed by a person':/openstreetmap/i.test(kl)?'OpenStreetMap estimate':'route survey (Google Maps between the companies)')}}   // 1C69: where the km came from, as it is
 const L=window.BMLorry;const sp=transport&&L?L.parse([f.row.tonnage,f.row.lengthFt,f.row.name].filter(Boolean).join(' ')):null;
 const t=sp&&Number(sp.tonnes)>0&&sp.tonnes<=60?Number(sp.tonnes):null;
 const net=price(b,true),qty=Number(b.qty)>0?Number(b.qty):1;
 const trips=transport&&/^(?:per\s*)?(?:trips?|trucks?|lorr(?:y|ies)|units?|trailers?|nos?)$/i.test(String(b.uom||'').trim())&&qty<=50?qty:1;
 return {km,label,t,trips,net,transport,perKm:net!=null&&km>0?net/(km*trips):null,perTkm:net!=null&&km>0&&t?net/(t*km*trips):null}}
function historyPerKm(cur,same,others){
 const med=a=>{const v=a.filter(x=>Number.isFinite(x)&&x>0).sort((x,y)=>x-y);if(!v.length)return null;const m=v.length>>1;return v.length%2?v[m]:(v[m-1]+v[m])/2};
 const sk=med(same.map(r=>r.perKm)),ok=med(others.map(r=>r.perKm)),ot=med(others.map(r=>r.perTkm));
 const card=(label,value,note='')=>`<div class="history-stat"><span>${label}</span><strong>${value}</strong>${note?`<small>${note}</small>`:''}</div>`;
 const vs=(a,b)=>a!=null&&b?` · this quote ${a>b?'+':''}${((a/b-1)*100).toFixed(1)}%`:'';
 const kmNote=cur.km?`${KMF(cur.km)} km${cur.trips>1?' × '+cur.trips+' trips':''} — ${esc(cur.label)}${cur.t?' · '+KMF(cur.t)+' t lorry':''}`:'Pick Origin and Destination from the suggestions to get the km';
 let h=`<div class="history-perkm"><div class="history-chart-head"><strong>Per km — the price measured by distance</strong><span>Same km as Journey and Insights · NET ÷ km${cur.trips>1?' ÷ trips':''}</span></div><div class="history-stats">`
  +card('This quote',cur.perKm!=null?'RM '+MONEY(cur.perKm)+' / km':'—',kmNote)
  +card('This route before',sk!=null?'RM '+MONEY(sk)+' / km':'—',same.filter(r=>r.perKm!=null).length?`median of ${same.filter(r=>r.perKm!=null).length} line(s)${vs(cur.perKm,sk)}`:'no line with a km')
  +card('Other routes · same fee'+(cur.t?' & lorry size':''),ok!=null?'RM '+MONEY(ok)+' / km':'—',others.length?`median of ${others.length} line(s)${vs(cur.perKm,ok)}`:'none recorded')
  +card('At the other routes’ median',ok!=null&&cur.km?'≈ RM '+MONEY(ok*cur.km*(cur.trips||1)):'—',ok!=null&&cur.km?`${MONEY(ok)} × ${KMF(cur.km)} km${cur.trips>1?' × '+cur.trips+' trips':''} — a guide, not a price`:'needs this quote’s km')
  +'</div>';
 if(cur.t||ot!=null)h+=`<p class="history-note">Per tonne-km (lorry size × km): this quote ${cur.perTkm!=null?'RM '+cur.perTkm.toFixed(3):'—'} · other routes median ${ot!=null?'RM '+ot.toFixed(3):'—'} — compares lorries of different sizes.</p>`;
 return h+'</div>'}
// Chart is intentionally based ONLY on comparable ACTUAL, positive unit rates.
// Group by invoice month; each point is the mean of supported fee-line unit rates,
// not an automatically certified identical shipment price.
function historyMonthly(rows){
 const groups=new Map();for(const r of rows){const value=Number(r.unitRate);if(!/^\d{4}-\d{2}-\d{2}$/.test(r.date)||!Number.isFinite(value)||value<=0)continue;
 const key=r.date.slice(0,7);if(!groups.has(key))groups.set(key,{month:key,total:0,count:0,invoices:new Set()});
 const g=groups.get(key);g.total+=value;g.count++;g.invoices.add(r.invoice);}
 return [...groups.values()].sort((a,b)=>a.month.localeCompare(b.month)).map(g=>({month:g.month,rate:g.total/g.count,count:g.count,invoices:g.invoices.size}));
}
function historyChart(rows,current){
 const data=historyMonthly(rows);
 if(!data.length)return '<p class="history-chart-empty">No verified comparable monthly unit-price history to chart. Related records are listed separately for review.</p>';
 const width=840,height=330,left=82,right=25,top=26,bottom=64,plotW=width-left-right,plotH=height-top-bottom;
 const values=data.map(x=>x.rate);if(Number.isFinite(current)&&current>=0)values.push(current);
 const ceiling=Math.max(1,...values)*1.14;
 const x=i=>left+(data.length===1?plotW/2:i*plotW/(data.length-1));
 const y=v=>top+plotH-v/ceiling*plotH;
 const ticks=[0,.25,.5,.75,1].map(t=>{const yy=y(t*ceiling);return `<line x1="${left}" x2="${width-right}" y1="${yy}" y2="${yy}" class="history-gridline"/><text x="${left-12}" y="${yy+5}" text-anchor="end" class="history-axis">${Math.round(t*ceiling).toLocaleString('en-MY')}</text>`}).join('');
 const path=data.map((v,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(v.rate).toFixed(1)).join(' ');
 const points=data.map((v,i)=>`<g><circle class="history-dot" cx="${x(i)}" cy="${y(v.rate)}" r="6"/><title>${esc(v.month)} · RM ${MONEY(v.rate)} / UOM · ${v.count} fee lines, ${v.invoices} invoice(s)</title><text x="${x(i)}" y="${height-25}" text-anchor="middle" class="history-axis history-month">${esc(v.month.slice(2))}</text></g>`).join('');
 const currentLine=Number.isFinite(current)&&current>=0?`<line x1="${left}" x2="${width-right}" y1="${y(current)}" y2="${y(current)}" class="history-current-line"/><text x="${width-right-5}" y="${Math.max(16,y(current)-9)}" class="history-current-label" text-anchor="end">Current quote RM ${MONEY(current)}</text>`:'';
 return `<div class="history-chart-head"><strong>Comparable historical unit-price trend</strong><span>Monthly average per fee line · invoice month</span></div><div class="history-chart-scroll"><svg class="history-svg" role="img" aria-label="Historical ACTUAL unit price by invoice month" viewBox="0 0 ${width} ${height}" xmlns="http://www.w3.org/2000/svg">${ticks}${currentLine}${data.length>1?`<path d="${path}" class="history-path"/>`:''}${points}</svg></div><div class="history-legend"><span><i class="history-swatch actual"></i>Comparable ACTUAL</span>${Number.isFinite(current)?'<span><i class="history-swatch quote"></i>Current QUOTED reference</span>':''}</div><p class="history-chart-foot">Only ${data.reduce((n,r)=>n+r.count,0)} returned comparable fee lines from ${data.length} dated month(s). Missing months are not zero; source completeness and duplicate invoices must be verified.</p>`;
}
function historySummary(strict,current,uom){
 const amounts=strict.map(r=>Number(r.unitRate)).filter(v=>Number.isFinite(v)&&v>0);
 if(!amounts.length)return '';
 const latest=Number(strict[0].unitRate), avg=amounts.reduce((a,b)=>a+b,0)/amounts.length;
 const min=Math.min(...amounts),max=Math.max(...amounts);
 const onLatestDate=strict.filter(record=>record.date===strict[0].date);
 const multipleRates=new Set(onLatestDate.map(record=>Number(record.unitRate))).size>1;
 const diff=!multipleRates&&Number.isFinite(current)&&latest>0?(current-latest)/latest*100:null;
 const card=(label,value,note='')=>`<div class="history-stat"><span>${label}</span><strong>${value}</strong>${note?`<small>${note}</small>`:''}</div>`;
 return `<div class="history-stats">${multipleRates
  ? card('Latest comparable','Multiple rates',esc(displayQuoteDate(strict[0].date))+' · see source fee lines')
  : card('Latest comparable','RM '+MONEY(latest)+' / '+esc(strict[0].uom),
      esc(strict[0].supplier)+' · '+esc(displayQuoteDate(strict[0].date))+' · '+esc(strict[0].invoice))}${card('Historical avg','RM '+MONEY(avg),'Unweighted average per fee line')}${card('Range','RM '+MONEY(min)+' – '+MONEY(max),strict.length+' matching lines')}${card('Current quoted / '+esc(uom||'UOM'),Number.isFinite(current)?'RM '+MONEY(current):'Incomplete','Unit rate after FX, excluding invoice-level SST')}${card('vs latest',diff===null?'Not comparable':(diff>0?'+':'')+diff.toFixed(1)+'%',diff===null?'Requires valid quoted rate':diff>0?'Quote above latest':'Quote at/below latest')}</div>`;
}
async function checkHistoricalPrice(){
 const result=$('#historyPriceResults');const f=findFee($('#historyFee').value);
 const supplier=doc?.suppliers.find(s=>s.id===$('#historySupplier').value);
 if(!f||!supplier){result.textContent='Choose one fee and supplier first.';return;}
 if($('#historyScope').value==='same'&&!supplier.name?.trim()){
  result.textContent='Enter the selected supplier name first.';return;
 }
 const b=f.row.bids[supplier.id]||{};
 const origin=String(doc.meta.origin||'').trim(),destination=String(doc.meta.destination||'').trim();
 // V1C·20: a fee name with its own route ("Transport BSB to Soon Hoe Packing") needs no shipment route
 if((!origin||!destination)&&$('#historyRoute')?.value!=='any'&&!/\b(?:TO|FROM)\b|→|->/i.test(f.row.name||'')){result.textContent='Please fill Origin and Destination in Project / shipment first, or write the route in the fee name (e.g. “Transport BSB to Soon Hoe Packing”).';return;}
 const anyRoute=$('#historyRoute')?.value==='any';
 const params=new URLSearchParams({fee:f.row.name,origin,destination,supplier:$('#historyScope').value==='same'?(supplier.name||''):'',uom:b.uom||'',tonnage:f.row.tonnage||'',lengthFt:f.row.lengthFt||'',container:f.row.container||'',docId:doc.id||'',...(anyRoute?{anyRoute:'1'}:{})});
 // 1C23: never wait for ever — elapsed seconds are shown, a second click is ignored, and the search stops after 60 s
 if(checkHistoricalPrice.busy)return;
 checkHistoricalPrice.busy=true;const btn=$('#checkPriceHistory');if(btn)btn.disabled=true;
 const started=Date.now(),ctl=new AbortController(),stop=setTimeout(()=>ctl.abort(),60000);
 const tick=setInterval(()=>{result.textContent='Checking earlier invoices and quotations (read-only)… '+Math.round((Date.now()-started)/1000)+' s';},1000);
 result.textContent='Checking earlier invoices and quotations (read-only)…';
 try{
  const res=await fetch('/api/quotation-history?'+params,{cache:'no-store',signal:ctl.signal});
  const data=await res.json().catch(()=>({error:'The server sent no answer (HTTP '+res.status+')'}));if(!res.ok)throw Error(data.error||'Search failed');
  clearInterval(tick);
  const strict=data.comparable||[],review=data.review||[];
  const quoted=price(b),current=quoted!=null&&Number(b.qty)>0?quoted/Number(b.qty):null;
  let markup=`<div class="history-context"><strong>Comparison basis</strong><div class="history-context-grid"><span><b>Fee</b>${esc(f.row.name)}</span><span><b>Recognised as</b>${esc(data.feeType||'—')}</span><span><b>Route</b>${esc(data.route?.origin||origin)} → ${esc(data.route?.destination||destination)}${data.route?.fromFeeName?' <small>(from the fee name)</small>':''}</span><span><b>Current supplier</b>${esc(supplier.name||'Unnamed')}</span><span><b>Scope</b>${$('#historyScope').value==='same'?'Same supplier only':'All actual suppliers'}</span><span><b>Quoted NET</b>${quoted===null?'Incomplete':'RM '+MONEY(quoted)}</span><span><b>Quoted unit rate</b>${Number.isFinite(current)?'RM '+MONEY(current)+' / '+esc(b.uom):'Incomplete'}</span><span><b>Quantity / UOM</b>${esc(b.qty||'Missing')} ${esc(b.uom||'Missing')}</span><span><b>Equipment</b>${esc([f.row.tonnage&&f.row.tonnage+' T',f.row.lengthFt&&f.row.lengthFt+' FT',f.row.container].filter(Boolean).join(' · ')||'Not specified')}</span></div></div><p class="history-note">${strict.length} strictly comparable ACTUAL line(s) · ${review.length} related line(s) requiring review · ${esc(String(data.matchingCount??(strict.length+review.length)))} candidate(s) matched by fee and route. Results are subject to the backend's per-group limit.</p>`;
  if(strict.length){markup+=historySummary(strict,current,b.uom)+historyChart(strict,current);markup+=`<details class="history-evidence" open><summary>View ${strict.length} comparable source fee line(s)</summary>${historyTable(strict)}</details>`;}
  else markup+=historyChart([],current);
  // 1C40: measured by distance — this quote, the same route before, the same fee on other routes
  const cur=quoteMeasures(f,b,data.routeKm),others=data.otherRoutes||[];
  markup+=historyPerKm(cur,strict.concat(review.filter(r=>r.sameFeeSameRoute)),others);
  // V1C·20: the same fee on the same route (fee names mapped), not certified — shown open, as a guide
  const near=review.filter(r=>r.sameFeeSameRoute),other=review.filter(r=>!r.sameFeeSameRoute);
  if(near.length)markup+=`<details class="history-evidence" open><summary>${near.length} same fee, same route${near.some(r=>r.indicativeRate!=null)?' · guide RM '+MONEY(Math.min(...near.filter(r=>r.indicativeRate!=null).map(r=>r.indicativeRate)))+' – '+MONEY(Math.max(...near.filter(r=>r.indicativeRate!=null).map(r=>r.indicativeRate))):''} — not certified (Excel register / other unit)</summary><p class="history-note">The fee names were mapped to the same fee (e.g. haulage = transportation = trucking). Use as a guide: these lines lack fee-level verification, or their UOM / equipment differs.</p>${historyTable(near.map(r=>({...r,unitRate:r.indicativeRate,uom:r.uom||r.indicativeUom,quantity:r.quantity??(r.indicativeUom==='TRIP'?1:r.quantity),_guide:true})))}</details>`;
  if(others.length)markup+=`<details class="history-evidence"><summary>${others.length} line(s) of the same fee${cur.t?' and lorry size':''} on other routes — compared per km</summary><p class="history-note">Not a rate for this route: each line is a different lane. RM per km (and per tonne-km for a lorry) says whether a price is high for its distance.</p><div class="history-table-wrap"><table><thead><tr><th>Date</th><th>Supplier</th><th>Route</th><th>km · size</th><th>NET</th><th>RM / km</th></tr></thead><tbody>${others.map(r=>`<tr><td>${esc(r.date)}<br><strong>${esc(r.invoice)}</strong></td><td>${esc(r.supplier||'—')}</td><td>${esc(r.origin||'—')} → ${esc(r.destination||'—')}<br><small>${esc(r.fee||'')}</small></td><td>${historyKmCell(r)}</td><td>RM ${MONEY(r.net)}</td><td><b>RM ${MONEY(r.perKm)}</b>${r.perTkm!=null?`<br><small class="history-per">RM ${Number(r.perTkm).toFixed(3)} / t·km</small>`:''}</td></tr>`).join('')}</tbody></table></div></details>`;
  if(other.length)markup+=`<details class="history-evidence"><summary>${other.length} related records needing review</summary><p class="history-note">Not a verified unit-price match: the route is not recorded, the UOM, quantity or equipment differs, or the fee is only related. Records on other routes are not shown.</p>${historyTable(other)}</details>`;
  markup+=`<p class="history-note"><strong>Matching rules:</strong> invoices (ACTUAL) and the suppliers' earlier quotations · positive NET · valid invoice date · matching fee and both route endpoints · matching billing UOM and positive quantity · required equipment details where applicable. Differences in supplier, shipment volume, time period, exclusions and tax still need review.</p><p class="history-note">${esc(data.note||'')} ACTUAL evidence is read-only and does not change quotation prices. A monthly average is descriptive, not a market price.</p>`;
  result.innerHTML=markup;
 }catch(err){clearInterval(tick);result.textContent=err.name==='AbortError'?'Price history did not answer within 60 s — the database may be slow or offline. Press “Compare with history” to try again.':'Price history unavailable: '+err.message}
 finally{clearInterval(tick);clearTimeout(stop);checkHistoricalPrice.busy=false;if(btn)btn.disabled=false;}
}
// 1C36 · History Graph: each supplier's earlier price, one supplier at a time. 1C37: for every fee line of the
// quotation (THC, ocean freight, customs … not only lorries): vehicles by their type, other fees by fee + equipment + unit
const HG={tab:0,band:false,cache:new Map(),chart:null,seq:0,key:'',any:false,sup:''};   // 1C67: any = every route
/* 1D45 (asked) · what a haulier charges beside the trip ("Additional pick up point, 40ft lorry", waiting, a permit …) is not the price of the lorry: such a fee
   is compared with the same fee. The same words are in backend/same_price.py (trip_extra); tests/python/test_v1d45.py compares them */
const TRIP_EXTRAS=[
 ['stop',/\b(?:ADD(?:ITIONAL|'?L)?|EXTRA|MULTIPLE|MULTI|2ND|SECOND|3RD|THIRD|SUBSEQUENT|NEXT|EACH|EVERY)\b[^,;]{0,30}\b(?:PICK|DROP|POINTS?|STOPS?|PLACES?|LOCATIONS?|DELIVER\w*|COLLECT\w*|SITES?)\b|\b(?:PICK\s*-?\s*UP|DROP(?:\s*-?\s*OFF)?|LOADING|UNLOADING|DELIVERY)\s+POINTS?\b|\bDROP\s+(?:CHARGES?|FEES?)\b|\bPICK\s*-?\s*UP\s*\/\s*DROP/],
 ['wait',/\b(?:WAITING|STAND\s*-?\s*BY|OVER\s*-?\s*NIGHT|DETENTION|DEMURRAGE|IDLE)\b/],['cancel',/\bCANCEL\w*|\bABORT\w*|\bDEAD\s*-?\s*FREIGHT\b|\bFUTILE\b/],['permit',/\b(?:PERMITS?|ESCORTS?|POLICE|PILOT\s+CAR|ROAD\s+CLOSURE)\b/],['toll',/\bTOLLS?\b/],
 ['time',/\b(?:MID\s*-?\s*NIGHT|NIGHT\s+(?:DELIVERY|CHARGES?|SURCHARGE|SHIFT)|SUNDAYS?|PUBLIC\s+HOLIDAYS?|OVER\s*-?\s*TIME|AFTER\s+(?:OFFICE\s+)?HOURS)\b/],['fuel',/\b(?:FUEL|DIESEL|BUNKER)\b/],
 ['labour',/\b(?:MAN\s*-?\s*POWER|LABOU?R(?:ERS?)?|HELPERS?|ATTENDANTS?|RIGGERS?|(?:UN)?LOADING\s+(?:CHARGES?|FEES?|AND|&))\b|^\W*(?:LOADING|UNLOADING)\b/],['lash',/\b(?:LASHING|CANVAS|TARPAULIN|SHRINK\s*-?\s*WRAP\w*)\b/],
 ['back',/\b(?:RETURN|ROUND|BACK\s*-?\s*HAUL|EMPTY)\s+(?:TRIP|WAY|LOAD|RUN)\b|\bTWO\s*-?\s*WAYS?\b|\b2\s*-?\s*WAYS?\b/],['tail',/\bTAIL\s*-?\s*(?:GATE|LIFT)\b/],['more',/^\W*(?:ADD(?:ITIONAL|'?L)?|EXTRA)\b/]];
const tripExtra=t=>{const u=String(t||'').toUpperCase().replace(/’/g,"'").replace(/\s+/g,' ').trim();return (TRIP_EXTRAS.find(([,rx])=>rx.test(u))||[''])[0]};
window.BMTripExtra=tripExtra;
/** the vehicle a text names ("20T 40ft"), null when it names none */
const hgVehicle=t=>{const L=window.BMLorry;if(!L)return null;const sp=L.parse(t);return sp.known&&(sp.sized||(sp.kind&&sp.kind!=='lorry'))?sp:null};
/* the one container size the job names: its price "per container" that says no size is for that one, '' when it names two, or none (only_box in backend/cost_history.py) */
const HG_PER_BOX=/^(?:PER)?(?:CONT(?:AINER)?S?|CONTR|CNTRS?|CTNR|BOX)$/,HG_BY_LORRY=/\b(?:lorr(?:y|ies)|trucks?|trailers?|prime\s*movers?|low\s*-?\s*(?:loader|bed|boy)s?|(?:side|self)\s*-?\s*loaders?|curtain\s*-?\s*siders?|tippers?|flat\s*-?\s*beds?|tonners?|transport\w*)\b/i,HG_KIND=/(?:20|40|45)\s*['’]?\s*(?:ft)?\s*(?:GP|HC|HQ|DC|DV|OT|FR|RF)\b|container/i;
function hgBox(){const C=window.BMQuoteCalc,K=window.BMKindHistory,LP=window.BMJobLorryPick;if(!doc||!C)return '';const got=new Set();let feet=false;
 const see=t=>{if(HG_BY_LORRY.test(t)&&!HG_KIND.test(t))return;for(const b of C.boxes(t))if(b==='40')feet=true;else got.add(b==='20FT'?'20GP':b)};
 for(const {r} of flatRows()){see([r.name,r.container].filter(Boolean).join(' '));for(const b of Object.values(r.bids||{})){see(String(b?.uom||''));if(K)for(const p of K.partsOf(b))see(p.name+' '+p.uom)}}
 if(feet&&![...got].some(k=>k.startsWith('40')))got.add('40GP');
 if(!got.size&&K&&LP){const f=K.facts(doc,LP.records());if(f&&C.isBoxLoad(f.load)&&f.load!=='CONT')got.add(f.load==='20FT'?'20GP':f.load==='40FT'?'40GP':f.load)}
 return got.size===1?[...got][0]:''}
/** what the earlier prices of one fee are looked for by: a lorry by its size, any other fee by its name, size and unit */
/** 1D52: what the suppliers of the job call the fee of this row in their own quotations: their earlier prices are looked for under these words too */
function ownWords(row,name){const W=new Set();for(const b of Object.values((row&&row.bids)||{})){const q=b&&!b.notApplicable&&b.quote;if(q&&q.src==='qr'&&q.lineId&&q.vehicle&&!/ \u00b7 /.test(q.vehicle))W.add(String(q.vehicle).trim())}W.delete(name);return [...W].slice(0,12)}
function hgItemOf(name,o={}){name=String(name||'').split('\n')[0].trim();if(!name)return null;const also=(o.names||ownWords(o.row,name)).filter(n=>n&&n!==name);const uom=o.uom||'',rows=o.row?[o.row]:[],eq=o.equipment||(HG_PER_BOX.test(uom.toUpperCase().replace(/[^A-Z]/g,''))&&window.BMQuoteCalc&&!BMQuoteCalc.boxes(name).length?hgBox():'');
 const isTransport=/transport|lorry|truck|haulage|trailer|low\s*loader|crane|forklift|prime\s*mover/i.test(name+' '+(o.section||''))&&!tripExtra(name),sp=isTransport?(hgVehicle(eq)?hgVehicle(eq+' '+name):hgVehicle(name)):null;
 if(sp)return {key:'v|'+BMLorry.key(sp)+'|'+uom,kind:'vehicle',label:sp.label,spec:sp,fee:name,uom,rows,also};
 return {key:'f|'+name.toLowerCase()+'|'+eq.toLowerCase()+'|'+uom,kind:'fee',label:name.length>38?name.slice(0,36)+'…':name,fee:name,equipment:eq,uom,rows,also,section:o.section||''}}
const hgUom=r=>{const u=Object.values(r.bids||{}).map(b=>String(b?.uom||'').trim().toUpperCase()).filter(Boolean);return u.sort((a,b)=>u.filter(x=>x===b).length-u.filter(x=>x===a).length)[0]||''};
function hgItems(){
 if(!doc)return [];const out=[];const seen=new Map(),K=window.BMKindHistory;
 const add=(it,row)=>{if(!it)return;const had=seen.get(it.key);if(had){if(row&&!had.rows.includes(row))had.rows.push(row);return}seen.set(it.key,it);out.push(it)};
 for(const sec of doc.sections||[])for(const r of sec.rows||[]){
  // 1D45: a row for a whole kind of fee ("Freight & surcharges"): the same sum of the earlier quotations; when every supplier has one and the same fee in it, that fee
  const kind=K?K.kindOf(r):'',fees=kind?K.fees(r,doc.suppliers):[];
  if(fees.length===1){const it=hgItemOf(fees[0].name,{uom:fees[0].uom,section:sec.name,row:r,names:Object.values(fees[0].bids).map(b=>b.name)});if(it)it.bids=fees[0].bids;add(it,r);continue}
  if(fees.length){add({key:'k|'+kind+((window.BMQuoteCalc.kindOfRow(r.name)||{}).size?'|'+window.BMQuoteCalc.kindOfRow(r.name).size:''),kind:'kind',label:String(r.name||'').split('\n')[0].trim(),fee:String(r.name||''),uom:'LOT',rows:[r],section:sec.name||''},r);continue}
  add(hgItemOf(r.name,{equipment:[r.container,r.tonnage,r.lengthFt].filter(Boolean).join(' '),uom:hgUom(r),section:sec.name,row:r}),r);
 }
 // the lorry written on the job, when no fee names one
 if(!out.some(x=>x.kind==='vehicle'))String(doc.meta?.lorry||'').split(/[·,;\/]|\band\b/i).forEach(t=>{const sp=hgVehicle(t.replace(/[×x]\s*\d+\s*$/i,''));if(sp)if(!seen.has('v|'+BMLorry.key(sp)+'|TRIP'))out.unshift({key:'v|'+BMLorry.key(sp)+'|TRIP',kind:'vehicle',label:sp.label,spec:sp,fee:'',uom:'TRIP',rows:[]})});
 return out}
/** 1D45: where its earlier prices are read; '' for a kind of fee (worked out from Quote Data here in the page) */
function hgUrl(it,o={}){const m=doc.meta||{},q={origin:String(m.origin||'').trim(),destination:String(m.destination||'').trim(),fee:it.fee||'',uom:it.uom||'',exclude:doc.quotationNumber||'',...(o.any?{anyRoute:'1'}:{})};if(it.kind==='kind')return '';
 const P=it.kind==='vehicle'?new URLSearchParams({...q,lorry:it.label,band:o.band?'4':'0'}):new URLSearchParams({...q,equipment:it.equipment||'',...(o.size?{size:o.size}:{})});for(const n of it.also||[])P.append('also',n);
 return '/api/quotation-trips/'+(it.kind==='vehicle'?'history?':'fee-history?')+P}
async function hgRead(it,o={}){if(it.kind==='kind'){const LP=window.BMJobLorryPick;await LP.load(LP.age()>60000);return BMKindHistory.history(doc,it.rows[0],LP.records(),!!o.any)}
 const r=await fetch(hgUrl(it,o),{credentials:'same-origin',cache:'no-store'});const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'The earlier prices could not be read');return j}
function hgCurrent(item){
 const cur={};
 if(item.bids){for(const s of doc.suppliers||[])if(s.name&&item.bids[s.id])cur[s.name]=item.bids[s.id].rate;return cur}   // 1D45: the one fee in a row for a kind of fee: its price for one
 for(const r of item.rows||[])for(const sup of doc.suppliers||[]){const b=r.bids?.[sup.id];const v=b?Number(String(b.rate||'').replace(/,/g,'')):NaN;if(sup.name&&v>0&&cur[sup.name]==null)cur[sup.name]=Math.round(v*(Number(b.fx)||1)*100)/100}
 if(item.kind==='vehicle'&&!item.rows.length){const k=BMLorry.key(item.spec);
  for(const sec of doc.sections||[])for(const r of sec.rows||[]){const rs=BMLorry.parse([r.tonnage,r.lengthFt,r.container,r.name].filter(Boolean).join(' '));if(!rs.known||BMLorry.key(rs)!==k)continue;
   for(const sup of doc.suppliers||[]){const b=r.bids?.[sup.id];const v=b?Number(String(b.rate||'').replace(/,/g,'')):NaN;if(sup.name&&v>0&&cur[sup.name]==null)cur[sup.name]=Math.round(v*(Number(b.fx)||1)*100)/100}}}
 return cur}
async function renderHistoryGraph(){
 const box=$('#hgChart'),tabs=$('#hgLorries');if(!box||!tabs||!doc||$('#historyBody').hidden)return;
 if(!window.BMHistoryChart){box.innerHTML='';return}
 // 1D45: what an older job's row for a kind of fee is made of stands in Quote Data
 const LP0=window.BMJobLorryPick;if(LP0&&LP0.load&&!isFinite(LP0.age())&&window.BMKindHistory&&flatRows().some(f=>BMKindHistory.kindOf(f.r))){const at=doc;await LP0.load().catch(()=>{});if(doc!==at||!box.isConnected)return}
 const items=hgItems();const o=String(doc.meta?.origin||'').trim(),d=String(doc.meta?.destination||'').trim();
 if(!items.length){tabs.innerHTML='';box.innerHTML='<div class="hg-hint">Add fee lines to the job to see their price history.</div>';return}
 let i=items.findIndex(x=>x.key===HG.key);if(i<0)i=0;HG.key=items[i].key;const item=items[i];
 const chip=(x,j)=>`<button type="button" role="tab" aria-selected="${j===i}" class="${j===i?'on':''} ${x.kind}" data-hg="${j}" title="${esc(x.fee||x.label)}">${x.kind==='vehicle'?'<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:5px"><path d="M3 6h11v10H3zM14 9h4l3 3v4h-7"/><circle cx="7" cy="17.5" r="1.8"/><circle cx="17" cy="17.5" r="1.8"/></svg>':''}${esc(x.label)}</button>`;
 const shown=items.slice(0,8);
 tabs.innerHTML=shown.map(chip).join('')+(items.length>8?`<select class="hg-more" aria-label="Other fee lines"><option value="">More fee lines (${items.length-8})…</option>${items.slice(8).map((x,j)=>`<option value="${j+8}" ${j+8===i?'selected':''}>${esc(x.fee||x.label)}${x.equipment?' · '+esc(x.equipment):''}</option>`).join('')}</select>`:'');
 tabs.querySelectorAll('[data-hg]').forEach(b=>b.onclick=()=>{HG.key=items[+b.dataset.hg].key;renderHistoryGraph()});
 const more=tabs.querySelector('.hg-more');if(more)more.onchange=()=>{if(more.value!==''){HG.key=items[+more.value].key;renderHistoryGraph()}};
 if(item.kind==='vehicle'&&(!o||!d)&&!HG.any){box.innerHTML='<div class="hg-hint">Fill in <b>Origin</b> and <b>Destination</b> to see the price history of this route — or <button type="button" class="hg-any">look on any route</button>.</div>';box.querySelector('.hg-any').onclick=()=>{HG.any=true;renderHistoryGraph()};return}
 const how={any:HG.any,band:HG.band,size:HG.size&&HG.size[item.key]||''},q=hgUrl(item,how)||item.key+'|'+HG.any+'|'+doc.id;
 const seq=++HG.seq;
 if(Date.now()-(HG.cacheAt||0)>60000){HG.cache.clear();HG.cacheAt=Date.now()}   // 1D45: a quotation saved meanwhile
 if(!HG.cache.has(q)){box.innerHTML='<div class="hg-hint">Loading price history…</div>';
  try{HG.cache.set(q,await hgRead(item,how))}
  catch(e){if(seq===HG.seq)box.innerHTML=`<div class="hg-hint bad">${esc(e.message)}</div>`;return}}
 if(seq!==HG.seq)return;
 HG.chart=BMHistoryChart.mount(box,{data:HG.cache.get(q),current:hgCurrent(item),selected:HG.sup,onSize:(v,sup)=>{HG.size={...(HG.size||{}),[item.key]:v};HG.sup=sup;renderHistoryGraph()},onBand:item.kind==='vehicle'?(v=>{HG.band=v;renderHistoryGraph()}):null,
  onRoute:(any,sup)=>{HG.any=any;HG.sup=sup||'';renderHistoryGraph()}});
}
document.addEventListener('change',e=>{if(e.target.matches?.('[data-meta="origin"],[data-meta="destination"],[data-meta="lorry"]'))setTimeout(renderHistoryGraph,50)});
$('#historyToggle').addEventListener('click',()=>{
 const body=$('#historyBody'),toggle=$('#historyToggle'),open=body.hidden;
 body.hidden=!open;toggle.setAttribute('aria-expanded',String(open));
 if(open)setTimeout(renderHistoryGraph,0);
 toggle.innerHTML=open?'Collapse history <span aria-hidden="true">▴</span>':'Expand history <span aria-hidden="true">▾</span>';
 $('#historyPricePanel').classList.toggle('history-collapsed',!open);
});
$('#checkPriceHistory').addEventListener('click',checkHistoricalPrice);

// ═════════════════════ V132A · Excel-speed worksheet engine ═════════════════════
// Keyboard model (like Excel, plus shortcuts Excel does not have):
//  ↵ next cell in the row (rate → qty → UOM → next supplier → next row) · ⇧↵ previous
//  Tab / ⇧Tab next / previous cell · ↑ ↓ ← → move · Ctrl+↑/↓ first / last row · F2 edit text
//  Type to replace · Esc undo cell edit · =120*1.06, 1.2k, 1,250 are calculated
//  Ctrl+D fill down · Ctrl+R copy from the supplier on the left · Alt+A copy QTY+UOM to all suppliers
//  Ctrl+V paste a block copied from Excel (creates rows) · Ctrl+Z undo paste / fill / template
//  Alt+M median past price · Alt+L latest past price · F1 shortcuts
const QX={edit:false,origin:'',cell:null,mouse:false,undo:[],hint:null,hintSeq:0,timer:0,request:null,prices:new Map()};
const qxLocked=()=>cantEdit();
const QX_CELL='textarea[data-name],input[data-bid]';
function qxRows(){return [...($('#sectionList')?.querySelectorAll('tr[data-fee-row]')||[])].filter(r=>!r.hidden&&r.offsetParent!==null&&getComputedStyle(r).display!=='none');}
function qxCells(row){return row?[...row.querySelectorAll(QX_CELL)].filter(x=>!x.disabled&&!x.readOnly&&x.offsetParent!==null):[];}
function qxKey(el){return el.matches('textarea[data-name]')?'name':el.dataset.sid+':'+el.dataset.key;}
function qxCellAt(row,key){if(!row)return null;if(key==='name')return row.querySelector('textarea[data-name]');const [sid,k]=key.split(':');return row.querySelector(`input[data-sid="${CSS.escape(sid)}"][data-key="${CSS.escape(k)}"]`);}
function qxFocus(el,edit=false){if(!el||el.disabled||el.readOnly)return false;el.focus({preventScroll:true});el.scrollIntoView({block:'nearest',inline:'nearest'});QX.edit=edit;QX.origin=el.value;qxCellStatus(el);if(edit){const n=el.value.length;el.setSelectionRange?.(n,n);}else el.select?.();return true;}
function qxSnapshot(label,withSuppliers){if(!doc)return;const snap={label,sections:JSON.stringify(doc.sections),meta:JSON.stringify(doc.meta)};if(withSuppliers){snap.suppliers=JSON.stringify(doc.suppliers);snap.showFx=!!doc.meta.showFx;}QX.undo.push(snap);if(QX.undo.length>25)QX.undo.shift();}
function qxUndo(){const last=QX.undo.pop();if(!last||!doc)return false;const a=document.activeElement?.closest?.(QX_CELL),rowId=a?.closest('tr')?.dataset.feeRow,key=a?qxKey(a):'';doc.sections=JSON.parse(last.sections);if(last.meta){const m=JSON.parse(last.meta);for(const k of ['project','origin','destination','term','weight','cbm'])doc.meta[k]=m[k];syncProjectInputs(doc.meta);}if(last.suppliers){doc.suppliers=JSON.parse(last.suppliers);doc.meta.showFx=!!last.showFx;if($('#showFxColumn'))$('#showFxColumn').checked=doc.meta.showFx;renderSupplierBar();scheduleSupplierFit();}renderSections();renderTotals();changed();if(rowId)qxFocus(qxCellAt($(`#sectionList tr[data-fee-row="${CSS.escape(rowId)}"]`),key));toast('Undone: '+last.label);return true;}
function qxSet(el,value){if(!el||el.value===value)return;el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));el.classList.remove('qx-flash');void el.offsetWidth;el.classList.add('qx-flash');}
// Safe arithmetic (no eval): numbers, + - * / x ( ), k / m suffixes and thousand separators.
function qxCalc(src){
 const s=String(src).replace(/,(?=\d{3}(\D|$))/g,'').replace(/\s+/g,'').replace(/[x×]/gi,'*');let i=0;
 const num=()=>{const m=s.slice(i).match(/^\d*\.?\d+(?:[kKmM](?![a-zA-Z]))?/);if(!m)throw Error('number');i+=m[0].length;let v=parseFloat(m[0]);if(/k$/i.test(m[0]))v*=1e3;if(/m$/i.test(m[0]))v*=1e6;return v;};
 const factor=()=>{if(s[i]==='-'){i++;return -factor();}if(s[i]==='+'){i++;return factor();}if(s[i]==='('){i++;const v=expr();if(s[i]!==')')throw Error(')');i++;return v;}return num();};
 const term=()=>{let v=factor();while(s[i]==='*'||s[i]==='/'){const op=s[i++],r=factor();v=op==='*'?v*r:v/r;}return v;};
 const expr=()=>{let v=term();while(s[i]==='+'||s[i]==='-'){const op=s[i++],r=term();v=op==='+'?v+r:v-r;}return v;};
 const v=expr();if(i!==s.length||!Number.isFinite(v))throw Error('syntax');return v;
}
const qxFmt=v=>String(Math.round(v*10000)/10000);
// Returns {value, uom} when the text should be rewritten, otherwise null (plain numbers are left untouched).
function qxEvaluate(raw,key){
 let text=String(raw??'').trim();if(!text)return null;
 let prefix='',uom='';
 if(key==='rate'){const c=text.match(/^(RM|MYR|US|USD|SGD|EUR)\s*/i);if(c){prefix=c[1].toUpperCase()+' ';text=text.slice(c[0].length);}
  const u=text.match(/\s*(?:\/|\bper\b)\s*([A-Za-z][A-Za-z0-9' -]{0,18})\s*$/i);if(u&&/\d/.test(text.slice(0,u.index))){uom=u[1].trim().toUpperCase();text=text.slice(0,u.index);}}
 const said=typeof BMTypedNumber!=="undefined"&&!/^\d{1,3}(?:,\d{3})+(?:\.\d+)?$/.test(text)?BMTypedNumber.clean(text):null;if(said)text=said;   // 1D29: "1.250,50", "45,50", "850/-"
 const formula=text.startsWith('=');if(formula)text=text.slice(1);
 if(!/^[\d.,+\-*/xX×()\skKmM]+$/.test(text))return uom?{value:raw,uom}:null;
 const needs=formula||/[+\-*/xX×()]/.test(text.replace(/^-/,''))||/\d\s*[kKmM]\b/.test(text)||/\d,\d{3}/.test(text);
 if(!needs&&!uom&&!said)return null;
 try{const v=needs?qxCalc(text):parseFloat(text.replace(/,/g,''));if(!Number.isFinite(v)||v<0)return null;return {value:(prefix==='RM '||prefix==='MYR '?'':prefix)+qxFmt(v),uom};}
 catch(e){return null;}
}
function qxCommit(el){
 if(!el?.dataset?.bid||qxLocked())return;
 const key=el.dataset.key;
 if(key==='rate'||key==='qty'||key==='fx'){
  const out=qxEvaluate(el.value,key);
  if(out){if(out.value!==el.value)qxSet(el,out.value);if(out.uom&&key==='rate'){const row=el.closest('tr'),u=qxCellAt(row,el.dataset.sid+':uom'),q=qxCellAt(row,el.dataset.sid+':qty');if(u&&!u.value.trim())qxSet(u,out.uom);if(q&&!q.value.trim()){qxSet(q,'1');q.classList.add('qx-auto');q.title='Filled automatically: 1 '+out.uom+' — change if needed';}}}
 }
 if(key==='rate'&&el.value.trim())qxAutoFill(el);
}
// A rate without QTY/UOM borrows them from another supplier on the same row (marked "auto").
function qxAutoFill(rateEl){
 const row=rateEl.closest('tr'),sid=rateEl.dataset.sid;if(!row)return;
 const q=qxCellAt(row,sid+':qty'),u=qxCellAt(row,sid+':uom');if(!q||!u)return;
 if(q.value.trim()&&u.value.trim())return;
 const donor=doc.suppliers.map(s=>s.id).filter(x=>x!==sid).map(x=>({q:qxCellAt(row,x+':qty'),u:qxCellAt(row,x+':uom'),name:doc.suppliers.find(s=>s.id===x)?.name})).find(d=>d.q?.value.trim()&&d.u?.value.trim());
 if(!donor)return;
 const filled=[];
 if(!q.value.trim()){qxSet(q,donor.q.value.trim());q.classList.add('qx-auto');q.title='Copied from '+(donor.name||'another supplier')+' — check';filled.push('QTY');}
 if(!u.value.trim()){qxSet(u,donor.u.value.trim());u.classList.add('qx-auto');u.title='Copied from '+(donor.name||'another supplier')+' — check';filled.push('UOM');}
 if(filled.length)worksheetCommandStatus(`${filled.join(' + ')} copied from ${donor.name||'another supplier'} (marked amber). Change it if this supplier bills differently.`);
}
function qxMove(el,dRow,dCol,{wrap=false,edge=false}={}){
 const row=el.closest('tr'),rows=qxRows(),ri=rows.indexOf(row);if(ri<0)return false;
 if(dCol){const cells=qxCells(row),ci=cells.indexOf(el);let next=cells[ci+dCol];
  if(!next&&wrap){const nr=rows[ri+(dCol>0?1:-1)];if(nr){const c=qxCells(nr);next=dCol>0?c[0]:c[c.length-1];}}
  return qxFocus(next);}
 if(dRow){const key=qxKey(el);const target=edge?(dRow<0?rows[0]:rows[rows.length-1]):rows[ri+dRow];return qxFocus(qxCellAt(target,key));}
 return false;
}
function qxEnter(el,back=false){
 const row=el.closest('tr'),cells=qxCells(row),ci=cells.indexOf(el);
 if(back)return qxMove(el,0,-1,{wrap:true});
 if(cells[ci+1])return qxFocus(cells[ci+1]);
 const rows=qxRows(),next=rows[rows.indexOf(row)+1];
 if(next){const first=next.querySelector('input[data-key="rate"]')||qxCells(next)[0];return qxFocus(first);}
 const quick=$('#feeQuickCommand');if(quick&&quick.offsetParent){quick.focus();worksheetCommandStatus('Last row complete. Type the next fee and press Shift+Enter to start entering its rates.');}
 return true;
}
function qxFill(el,from){
 if(qxLocked()||!from)return;
 qxSnapshot(el.matches('textarea')?'fill fee name':'fill '+el.dataset.key);
 qxSet(el,from.value);el.classList.remove('qx-auto');el.select?.();
}
function qxCopyQtyUom(el){
 if(qxLocked()||!el.dataset.sid)return;const row=el.closest('tr'),sid=el.dataset.sid;
 const q=qxCellAt(row,sid+':qty')?.value.trim(),u=qxCellAt(row,sid+':uom')?.value.trim();
 if(!q&&!u)return toast('Enter QTY / UOM for this supplier first');
 qxSnapshot('copy QTY + UOM');let n=0;
 for(const s of doc.suppliers){if(s.id===sid)continue;const tq=qxCellAt(row,s.id+':qty'),tu=qxCellAt(row,s.id+':uom');if(q&&tq){qxSet(tq,q);n++;}if(u&&tu){qxSet(tu,u);n++;}}
 toast(n?`QTY ${q||'—'} · UOM ${u||'—'} copied to every supplier on this row`:'Nothing to copy');
}
// ── Paste a block from Excel / Google Sheets (TSV, quoted cells supported) ──
function qxParseTSV(text){
 const rows=[];let row=[],cell='',q=false;const t=String(text).replace(/\r\n?/g,'\n');
 for(let i=0;i<t.length;i++){const ch=t[i];
  if(q){if(ch==='"'){if(t[i+1]==='"'){cell+='"';i++;}else q=false;}else cell+=ch;continue;}
  if(ch==='"'&&cell==='')q=true;else if(ch==='\t'){row.push(cell);cell='';}else if(ch==='\n'){row.push(cell);rows.push(row);row=[];cell='';}else cell+=ch;}
 if(cell!==''||row.length){row.push(cell);rows.push(row);}
 while(rows.length&&rows[rows.length-1].every(c=>!String(c).trim()))rows.pop();
 return rows.map(r=>r.map(c=>String(c).trim()));
}
const qxCleanNumber=v=>{const s=String(v||'').replace(/^(RM|MYR)\s*/i,'').trim();return /^[\d,]+(\.\d+)?$/.test(s)?s.replace(/,/g,''):String(v||'').trim();};
function qxPasteMatrix(startEl,matrix){
 if(qxLocked()||!matrix.length)return;
 const startRow=startEl.closest('tr'),rows=qxRows(),ri=rows.indexOf(startRow);
 const keys=qxCells(startRow).map(qxKey),ci=keys.indexOf(qxKey(startEl));if(ri<0||ci<0)return;
 qxSnapshot(`paste ${matrix.length}×${Math.max(...matrix.map(r=>r.length))} cells`);
 const ids=rows.slice(ri).map(r=>r.dataset.feeRow);
 let section=findFee(ids[0])?.sec,created=0,cells=0;
 for(let i=0;i<matrix.length;i++){
  let f=ids[i]?findFee(ids[i]):null;
  if(!f){const last=ids[i-1]?findFee(ids[i-1]):null;section=last?.sec||section||doc.sections[doc.sections.length-1];if(!section)break;
   if(section.rows.length>=200){toast('Section limit (200 rows) reached — paste stopped');break;}
   const row=rowFactory('');const at=last?section.rows.indexOf(last.row)+1:section.rows.length;section.rows.splice(at,0,row);ids[i]=row.id;f={sec:section,row};created++;}
  matrix[i].forEach((value,j)=>{const key=keys[ci+j];if(!key)return;
   if(key==='name'){if(value){f.row.name=value.slice(0,300);if(!f.row.description)f.row.description=f.row.name;cells++;}return;}
   const [sid,k]=key.split(':');const bid=f.row.bids[sid]||(f.row.bids[sid]={rate:'',qty:'',uom:'',fx:'1'});
   bid[k]=k==='uom'?value.toUpperCase().slice(0,40):k==='rate'?value.slice(0,48):qxCleanNumber(value);if(value)bid.notApplicable=false;cells++;});
 }
 renderSections();renderTotals();changed();
 const again=qxCellAt($(`#sectionList tr[data-fee-row="${CSS.escape(ids[0])}"]`),keys[ci]);qxFocus(again);
 toast(`Pasted ${cells} cell${cells===1?'':'s'}${created?` · ${created} new fee row${created===1?'':'s'}`:''}. Ctrl+Z to undo.`);
}
// Read-only last-price reference for the currently focused quotation cell.
function qxHintBox(){
 let box=$('#qxHint');
 if(box)return box;
 box=document.createElement('div');
 box.id='qxHint';box.className='qx-hint';box.setAttribute('aria-label','Last price reference');box.hidden=true;
 box.addEventListener('focusout',event=>{
  if(!box.contains(event.relatedTarget)&&event.relatedTarget!==QX.cell)qxHideHint();
 });
 box.addEventListener('keydown',event=>{
  if(event.key==='Escape'){event.preventDefault();QX.cell?.focus({preventScroll:true});qxHideHint();}
 });
 document.body.append(box);return box;
}
function qxHideHint(){QX.hintSeq++;clearTimeout(QX.timer);QX.request?.abort();QX.request=null;const b=$('#qxHint');if(b)b.hidden=true;QX.hint=null;}
function qxPlaceHint(el){
 const box=qxHintBox();if(box.hidden||!el.isConnected)return;
 const r=el.getBoundingClientRect(),w=box.offsetWidth||320;
 const left=Math.max(8,Math.min(r.left,window.innerWidth-w-8));
 const below=window.innerHeight-r.bottom-14,above=r.top-14;
 const placeBelow=below>=box.scrollHeight||below>=above;
 box.style.maxHeight=Math.max(70,placeBelow?below:above)+'px';
 box.style.left=left+'px';box.style.top=Math.max(8,placeBelow?r.bottom+6:r.top-box.offsetHeight-6)+'px';
}
function qxLastEvidence(record){
 const evidence=record.evidence||{},page=String(evidence.location||'').match(/^(?:page\s*)?(\d+)\b/i);
 let href='',label='';
 if(Number.isSafeInteger(evidence.pdfId)&&evidence.pdfId>0){
  href='/api/pdf-library/document/'+evidence.pdfId+(page&&+page[1]>0?'#page='+page[1]:'');
  label='Open source PDF';
 }else if(evidence.canResolvePdf&&evidence.document){
  href='/api/pdf-library/open-source?'+new URLSearchParams({source:evidence.document,page:page?.[1]||''});
  label='Open source PDF';
 }else if(evidence.excel&&evidence.sheet&&Number.isSafeInteger(Number(evidence.row))&&Number(evidence.row)>0&&
           (evidence.workbookSha||evidence.document==='Logistic Land to Land Analysis.xlsx')){
  href='/api/excel-library/view?'+new URLSearchParams({sheet:evidence.sheet,row:String(evidence.row),sha:evidence.workbookSha||''});
  label='Open Excel source row';
 }
 return href?`<a class="qx-price-source" href="${esc(href)}" target="_blank" rel="noopener" title="Alt+I to focus source">${label} ↗</a>`:'';
}
function qxLastCurrencyOK(el){
 const bid=findFee(el.dataset.bid)?.row.bids[el.dataset.sid]||{};
 const parsed=rateAmount(el.value);
 return (!el.value.trim()||parsed&&['MYR','RM'].includes(parsed.currency)) && Number(bid.fx||1)===1;
}
async function qxFetchPrice(params){
 const key=params.toString(),cached=QX.prices.get(key);
 if(cached&&Date.now()-cached.at<15000)return cached.data;
 const request=new AbortController();
 QX.request=request;
 let timedOut=false;
 const timeout=setTimeout(()=>{timedOut=true;request.abort();},20000);
 try{
  const response=await fetch('/api/quotation-cost-history?'+params,{cache:'no-store',signal:request.signal});
  if(response.status===401)throw Error('Session expired. Sign in again to check historical prices.');
  if(response.status===403)throw Error('This account cannot view price history.');
  if(!response.ok)throw Error('The price-history service returned HTTP '+response.status+'. Retry after the server responds.');
  const data=await response.json();
  if(!Array.isArray(data.latest))throw Error('The server returned an incomplete price-history response.');
  if(!data.unavailable?.length){
   if(QX.prices.size>=40)QX.prices.delete(QX.prices.keys().next().value);
   QX.prices.set(key,{at:Date.now(),data});
  }
  return data;
 }catch(error){
  if(timedOut)throw Error('The price-history lookup timed out. Retry to reconnect.');
  if(error instanceof TypeError)throw Error('Could not connect to the price-history service. Check the server connection.');
  throw error;
 }finally{
  clearTimeout(timeout);
  if(QX.request===request)QX.request=null;
 }
}
function qxHint(el, immediate=false){
 qxHideHint();
 if(!doc)return;
 const fee=findFee(el.dataset.bid)?.row;
 if(!fee?.name?.trim())return;
 const supplier=doc.suppliers.find(item=>item.id===el.dataset.sid)?.name?.trim()||'';
 const bid=fee.bids[el.dataset.sid]||{};
 const uom=String(bid.uom||'').trim();
 const feeRoute=String(fee.extraDetails?.trucking?.route||'').trim();
 const endpoints=feeRoute?feeRoute.split(/\s*(?:→|->)\s*|\s+to\s+/i):[doc.meta.origin,doc.meta.destination];
 const [origin,destination]=endpoints.length===2?endpoints.map(value=>String(value||'').trim()):['',''];
 const seq=QX.hintSeq;
 const show=html=>{
  const box=qxHintBox();box.innerHTML=html;box.hidden=false;qxPlaceHint(el);
  box.querySelector('[data-retry-price]')?.addEventListener('mousedown',event=>event.preventDefault());
  box.querySelector('[data-retry-price]')?.addEventListener('click',()=>{el.focus({preventScroll:true});qxHint(el,true);});
 };
 const heading=`<div class="qx-price-heading"><b>Last Price</b>${supplier?`<span title="${esc(supplier)}">${esc(supplier)}</span>`:''}</div>`;
 QX.timer=setTimeout(async()=>{
  if(seq!==QX.hintSeq||document.activeElement!==el)return;
  if(!supplier){show(heading+'<div class="qx-price-note">Enter the supplier name first.</div>');return;}
  const missing=[!origin&&'origin',!destination&&'destination',!uom&&'UOM'].filter(Boolean);
  if(missing.length){show(heading+`<div class="qx-price-note">Enter ${missing.join(', ')} to check the rate.</div>`);return;}
  const withUnit=(value,unit)=>/^\d+(?:\.\d+)?(?:\s*[-–]\s*\d+(?:\.\d+)?)?$/.test(String(value||'').trim())?String(value).trim()+unit:String(value||'');
  const equipment=[withUnit(fee.tonnage,'T'),withUnit(fee.lengthFt,'FT'),fee.container,fee.equipment,fee.vehicleType].filter(Boolean).join(' ');
  const params=new URLSearchParams({purpose:'last-price',fee:fee.name,origin,destination,uom,equipment,supplier,exclude:doc.id});
  show(heading+'<div class="qx-price-note" role="status">Checking past invoices…</div>');
  try{
   const data=await qxFetchPrice(params);
   if(seq!==QX.hintSeq||document.activeElement!==el)return;
   const last=data.latest[0];
   const partial=data.unavailable?.length>0;
   const retry='<button type="button" data-retry-price>Retry</button>';
   if(!last){
    const explanation={
     quote_on_file:'Quotation on file. No invoice found for this fee.',
     no_invoice_fee:'No invoice found for this fee for this supplier.',
     different_route:'This supplier billed this fee on a different route.',
     incomplete_invoice:'Invoice on file. Billing details or review status need checking.',
     different_uom:'Invoice on file, but the billing unit differs or is missing.',
     equipment_or_bundle:'Invoice on file, but equipment or charge scope differs.'
    }[data.reason]||'No matching invoice rate.';
    show(heading+`<div class="qx-price-note">${partial?'Some history could not load.':esc(explanation)}</div>`+(partial?retry:''));
    return;
   }
   if(data.ambiguous){
    show(heading+`<div class="qx-price-note">Different rates on ${esc(displayQuoteDate(last.date))}. Check price history.</div>`);
    return;
   }
   QX.hint={median:partial?null:data.median,latest:partial?null:last.rate,el};
   const source=qxLastEvidence(last);
   show(heading+`<div class="qx-price-value">RM ${MONEY(last.rate)} <small>/ ${esc(last.uom)}</small></div>
    <div class="qx-price-note">${esc(displayQuoteDate(last.date))}${last.ref?' · '+esc(last.ref):''}</div>
    ${partial?`<div class="qx-price-note">Some history could not load. ${retry}</div>`:''}
    ${source||QX.hint.latest&&qxLastCurrencyOK(el)?`<div class="qx-price-actions">${source}${QX.hint.latest&&qxLastCurrencyOK(el)?'<small>Alt+L to use</small>':''}</div>`:''}`);
  }catch(error){
   if(seq===QX.hintSeq&&document.activeElement===el)show(heading+`<div class="qx-price-note" title="${esc(error.message)}">Price history could not load.</div><button type="button" data-retry-price>Retry</button>`);
  }
 },immediate?0:240);
}
// ── Event wiring ──
const qxList=$('#sectionList');
// Excel model: one click selects the cell (arrows move, typing replaces); double-click or F2 edits inside it.
qxList.addEventListener('mousedown',e=>{const el=e.target.closest?.(QX_CELL);if(!el||e.button!==0)return;
 if(el===document.activeElement&&QX.edit)return;               // already editing: place the caret normally
 if(e.detail>=2){QX.edit=true;return;}                          // double-click: edit mode
 e.preventDefault();qxFocus(el,false);});
qxList.addEventListener('dblclick',e=>{const el=e.target.closest?.(QX_CELL);if(el){QX.edit=true;qxCellStatus(el);}});
qxList.addEventListener('focusin',e=>{
 const el=e.target.closest?.(QX_CELL);if(!el)return;
 QX.cell=el;QX.origin=el.value;QX.edit=false;qxCellStatus(el);
 qxList.querySelectorAll('.qx-row-active').forEach(r=>r.classList.remove('qx-row-active'));el.closest('tr')?.classList.add('qx-row-active');
 qxList.querySelectorAll('th.qx-col-active').forEach(t=>t.classList.remove('qx-col-active'));
 if(el.dataset.sid){const idx=doc.suppliers.findIndex(s=>s.id===el.dataset.sid);qxList.querySelectorAll('th.supplier-heading')[idx]?.classList.add('qx-col-active');}
 if(el.dataset.key==='rate')qxHint(el);else qxHideHint();
});
qxList.addEventListener('focusout',e=>{const el=e.target.closest?.(QX_CELL);if(!el)return;qxCommit(el);el.closest('tr')?.classList.remove('qx-row-active');setTimeout(()=>{if(!document.activeElement?.closest?.('#sectionList [data-key="rate"],#qxHint'))qxHideHint();},0);});
qxList.addEventListener('input',e=>{const el=e.target.closest?.(QX_CELL);if(!el)return;el.classList.remove('qx-auto');if(el.dataset.key==='rate'||el.dataset.key==='uom'){const rate=el.dataset.key==='rate'?el:qxCellAt(el.closest('tr'),el.dataset.sid+':rate');if(rate===document.activeElement&&el.dataset.key==='uom')qxHint(rate);}});
qxList.addEventListener('keydown',e=>{
 const el=e.target.closest?.(QX_CELL);if(!el||e.isComposing)return;
 const k=e.key,ctrl=e.ctrlKey||e.metaKey,stop=()=>{e.preventDefault();e.stopImmediatePropagation();};
 const isText=el.matches('textarea');
 if(k==='F2'){stop();QX.edit=true;qxCellStatus(el);const n=el.value.length;el.setSelectionRange?.(n,n);return;}
 if(k==='Escape'){
  if(QX.edit||el.value!==QX.origin){stop();qxSet(el,QX.origin);el.select?.();QX.edit=false;qxCellStatus(el);}
  qxHideHint();return;
 }
 if(k==='F4'&&!e.altKey){stop();qxOpenUnits(el);return;}
 if(e.altKey&&!ctrl&&k.toLowerCase()==='p'){stop();qxShowActivePrice(el);return;}
 if(k==='Enter'){
  if(isText&&e.altKey)return;            // Alt+Enter: new line inside the fee name (Excel convention)
  stop();qxCommit(el);
  if(ctrl)return qxMove(el,1,0);         // Ctrl+Enter: straight down
  return qxEnter(el,e.shiftKey);
 }
 if(k==='Tab'&&!ctrl&&!e.altKey){qxCommit(el);if(qxMove(el,0,e.shiftKey?-1:1,{wrap:true}))stop();return;}
 if(k==='ArrowDown'||k==='ArrowUp'){
  if(isText&&QX.edit&&!ctrl&&!e.altKey)return;      // editing a multi-line fee name: caret moves
  stop();qxCommit(el);qxMove(el,k==='ArrowDown'?1:-1,0,{edge:ctrl});return;
 }
 if((k==='ArrowLeft'||k==='ArrowRight')&&!e.shiftKey){
  if(QX.edit&&!e.altKey)return;
  stop();qxCommit(el);qxMove(el,0,k==='ArrowRight'?1:-1);return;
 }
 if(ctrl&&!e.shiftKey&&k.toLowerCase()==='d'){stop();const rows=qxRows(),row=el.closest('tr');qxFill(el,qxCellAt(rows[rows.indexOf(row)-1],qxKey(el)));return;}
 if(ctrl&&!e.shiftKey&&k.toLowerCase()==='r'){stop();if(!el.dataset.sid)return;const i=doc.suppliers.findIndex(s=>s.id===el.dataset.sid);const left=doc.suppliers[i-1];if(left)qxFill(el,qxCellAt(el.closest('tr'),left.id+':'+el.dataset.key));else toast('This is the first supplier — nothing on the left');return;}
 if(e.altKey&&!ctrl&&k.toLowerCase()==='a'){stop();qxCopyQtyUom(el);return;}
 if(e.altKey&&!ctrl&&k.toLowerCase()==='i'&&el.dataset.key==='rate'){const link=$('#qxHint:not([hidden]) a');if(link){stop();link.focus();}return;}
 if(e.altKey&&!ctrl&&(k.toLowerCase()==='m'||k.toLowerCase()==='l')&&el.dataset.key==='rate'){stop();const h=QX.hint;if(!h||h.el!==el)return toast('No matching invoice rate loaded for this fee');if(!qxLastCurrencyOK(el))return toast('Historical rates are MYR. Use a MYR cell with FX 1.');const v=k.toLowerCase()==='m'?h.median:h.latest;if(!v)return toast('No single rate available for this shortcut. Check the invoice sources.');qxSet(el,qxFmt(v));qxAutoFill(el);qxHint(el);return;}
 if(ctrl&&!e.shiftKey&&k.toLowerCase()==='z'&&el.value===QX.origin&&QX.undo.length){stop();qxUndo();return;}
 if(!ctrl&&!e.altKey&&k.length===1&&!QX.edit&&el.selectionStart===0&&el.selectionEnd===el.value.length){/* type-to-replace: native */}
},true);
qxList.addEventListener('paste',e=>{
 const el=e.target.closest?.(QX_CELL);if(!el||qxLocked())return;
 const text=e.clipboardData?.getData('text/plain')||'';
 if(!/[\t\n]/.test(text.replace(/\n+$/,'')))return;   // single value: normal paste
 e.preventDefault();e.stopImmediatePropagation();qxPasteMatrix(el,qxParseTSV(text));
},true);
window.addEventListener('scroll',()=>{if(QX.cell&&!$('#qxHint')?.hidden)qxPlaceHint(QX.cell);},true);
window.addEventListener('resize',()=>{if(QX.cell&&!$('#qxHint')?.hidden)qxPlaceHint(QX.cell);});
document.addEventListener('keydown',e=>{
 if(!doc||$('#quoteEditor')?.hidden)return;
 if(e.key==='F1'||((e.ctrlKey||e.metaKey)&&e.key==='/')){e.preventDefault();qxShortcuts();}
 if((e.ctrlKey||e.metaKey)&&!e.shiftKey&&e.key.toLowerCase()==='z'&&!e.target.closest?.('input,textarea,select,[contenteditable]')&&QX.undo.length){e.preventDefault();qxUndo();}
});
// ── Bulk entry: paste many lines into Quick add fee ──
$('#feeQuickCommand')?.addEventListener('paste',e=>{
 const text=e.clipboardData?.getData('text/plain')||'';if(!/\n/.test(text.trim())&&!/\t/.test(text))return;
 e.preventDefault();qxOpenPaste(text);
});
// ── Paste-from-Excel dialog with preview ──
function qxParseBulk(text){
 const rows=qxParseTSV(text).filter(r=>r.some(Boolean));if(!rows.length)return {lines:[],suppliers:0};
 const isNum=v=>!!rateAmount(v)||/^[\d,]+(\.\d+)?$/.test(String(v).replace(/^(RM|MYR)\s*/i,''));
 const header=rows[0].length>1&&rows[0].slice(1).every(v=>v&&!isNum(v))&&rows.length>1?rows.shift():null;
 const lines=rows.map(r=>{const name=r[0]||'',rest=r.slice(1);const bids=[];
  if(rest.length&&rest.every(v=>!v||isNum(v))){rest.forEach(v=>bids.push({rate:v,qty:'',uom:''}));}
  else for(let i=0;i<rest.length;i+=3)bids.push({rate:rest[i]||'',qty:qxCleanNumber(rest[i+1]||''),uom:String(rest[i+2]||'').toUpperCase()});
  return {name,bids:bids.slice(0,doc.suppliers.length)};}).filter(l=>l.name);
 return {lines,header,suppliers:Math.max(0,...lines.map(l=>l.bids.length))};
}
/* 1C65 · asking the suppliers for their rates: the e-mail is written from the quotation (project, route, cargo,
   equipment, every fee with its unit and quantity) — one per supplier, to copy or open in the mail program. Nothing
   is sent by the system. */
function qxRfqText(s){const m=doc.meta||{},me=meName();
 const plan=(s&&s.equipmentPlan||[]).filter(e=>e.qty&&e.type).map(e=>e.qty+' x '+e.type).join(', ');
 const lines=[];let n=0;
 for(const sec of doc.sections||[]){const rows=(sec.rows||[]).filter(r=>String(r.name||'').trim());if(!rows.length)continue;lines.push('',String(sec.name||'Charges').toUpperCase());
  for(const r of rows){const b=s&&r.bids&&r.bids[s.id]||{};const u=String(b.uom||'').trim(),q=String(b.qty||'').trim();
   lines.push(`${++n}. ${String(r.name).split('\n')[0].trim()}${u?' — per '+u.replace(/^per\s+/i,''):''}${q&&q!=='1'?' (qty '+q+')':''}`)}}
 const fmt=v=>{const d=/^(\d{4})-(\d{2})-(\d{2})$/.exec(v||'');return d?`${+d[3]} ${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][+d[2]-1]} ${d[1]}`:v||''};
 const subject=`Request for quotation · ${m.project||'BoilerMech'} · ${m.origin||''} → ${m.destination||''}`.replace(/ · +→ +$/,'');
 const body=[`Dear ${s&&s.name?s.name:'Sir / Madam'},`,'',`Please quote your best rates for the shipment below.`,'',
  `Project: ${m.project||'—'}`,`From: ${m.origin||'—'}`,`To: ${m.destination||'—'}`,...(m.term?[`Term: ${m.term}`]:[]),
  ...(m.cargo?[`Cargo: ${m.cargo}`]:[]),...(m.cbm||m.weight?[`Volume / weight: ${[m.cbm?m.cbm+' CBM':'',m.weight?Number(String(m.weight).replace(/,/g,'')).toLocaleString('en-MY')+' kg':''].filter(Boolean).join(' · ')}`]:[]),
  ...(plan||m.lorry?[`Equipment: ${plan||m.lorry}`]:[]),...(m.validFrom&&m.validUntil?[`Rates needed valid from ${fmt(m.validFrom)} to ${fmt(m.validUntil)}`]:m.validUntil?[`Rates needed valid until: ${fmt(m.validUntil)}`]:m.validFrom?[`Rates needed valid from: ${fmt(m.validFrom)}`]:[]),'',
  'Charges to quote (rate per unit):',...lines,'',
  'Please also state the validity of your rates, the currency, and anything that is not included.',
  'If you quote an all-in or lump-sum price, please list the charges it includes and the amount of each.','','Thank you.',...(me?['',me]:[]),'BoilerMech Sdn Bhd'].join('\n');
 return {subject,body}}
function qxRfq(){if(!doc)return;
 let dlg=$('#qxRfqDialog');
 if(!dlg){dlg=document.createElement('div');dlg.id='qxRfqDialog';dlg.className='qx-modal';dlg.hidden=true;document.body.append(dlg);
  dlg.addEventListener('click',async e=>{if(e.target===dlg||e.target.closest('[data-qx-close]')){dlg.hidden=true;return}
   const b=e.target.closest('[data-rfq]');if(!b)return;const s=doc.suppliers.find(x=>x.id===b.dataset.sid)||null;const t=qxRfqText(s);
   if(b.dataset.rfq==='copy'){try{await navigator.clipboard.writeText(t.subject+'\n\n'+t.body);toast('Copied — paste it into the e-mail or WhatsApp')}catch(_){const ta=dlg.querySelector('textarea');ta.value=t.subject+'\n\n'+t.body;ta.select();document.execCommand('copy');toast('Copied')}}
   else if(b.dataset.rfq==='show'){dlg.querySelector('textarea').value=t.subject+'\n\n'+t.body;dlg.querySelectorAll('[data-rfq="show"]').forEach(x=>x.classList.toggle('on',x===b))}
   else if(b.dataset.rfq==='mail'){let body=t.body;if(encodeURIComponent(body).length>1800){try{await navigator.clipboard.writeText(body)}catch(_){}body='(The full list of charges is on your clipboard — paste it here.)'}
    const a=document.createElement('a');a.href='mailto:?subject='+encodeURIComponent(t.subject)+'&body='+encodeURIComponent(body);a.target='_top';document.body.append(a);a.click();a.remove();toast(encodeURIComponent(t.body).length>1800?'E-mail opened — the list of charges is on your clipboard, paste it in':'E-mail opened — choose the supplier’s address and send it')}});
  dlg.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();dlg.hidden=true}})}
 const sups=doc.suppliers.map((s,i)=>({s,name:String(s.name||'').trim()||'Supplier '+(i+1)}));
 const first=qxRfqText(sups[0]?sups[0].s:null);
 dlg.innerHTML=`<div class="qx-modal-card qx-rfq" role="dialog" aria-modal="true" aria-labelledby="qxRfqTitle"><header><div><h3 id="qxRfqTitle">Ask the suppliers for their rates</h3><p>The e-mail is written from this job — the route, the cargo and every fee with its unit. Copy it, or open it in your e-mail; nothing is sent by the system.</p></div><button type="button" class="qx-x" data-qx-close aria-label="Close">×</button></header>
  <div class="qx-rfq-sups">${sups.map((x,i)=>`<div class="qx-rfq-sup"><b>${esc(x.name)}</b><span><button type="button" data-rfq="show" data-sid="${esc(x.s.id)}" class="${i===0?'on':''}">Show</button><button type="button" data-rfq="copy" data-sid="${esc(x.s.id)}">Copy</button><button type="button" class="primary" data-rfq="mail" data-sid="${esc(x.s.id)}">Open e-mail</button></span></div>`).join('')}</div>
  <textarea readonly rows="16" aria-label="The e-mail">${esc(first.subject+'\n\n'+first.body)}</textarea>
  <small class="qx-dim">${flatRows().length} fee${flatRows().length===1?'':'s'} listed. Add or remove fees in the worksheet first if the suppliers should quote something else.</small></div>`;
 dlg.hidden=false;prepareDialog('#qxRfqDialog')}
function qxOpenPaste(prefill=''){
 if(!doc||qxLocked())return;
 let dlg=$('#qxPasteDialog');
 if(!dlg){dlg=document.createElement('div');dlg.id='qxPasteDialog';dlg.className='qx-modal';dlg.hidden=true;dlg.innerHTML=`<div class="qx-modal-card" role="dialog" aria-modal="true" aria-labelledby="qxPasteTitle"><header><div><h3 id="qxPasteTitle">Import Excel comparison</h3><p>Copy rows in Excel: <b>Fee</b> then for each supplier <b>Rate · QTY · UOM</b> (or only rates). One row per fee.</p></div><button type="button" class="qx-x" data-qx-close aria-label="Close">×</button></header><div class="qx-import"><label class="qx-file"><input type="file" id="qxExcelFile" accept=".xlsx,.xlsm"><span>📄 Import Excel comparison file</span></label><select id="qxImportMode" aria-label="Import mode"><option value="replace">Replace all fees</option><option value="add">Add to current fees</option></select><span id="qxImportInfo" class="qx-dim">…or paste rows below</span><label id="qxImportSheetWrap" class="qx-sheet-pick" hidden>Sheet <select id="qxImportSheet" aria-label="Choose the Excel sheet to import"></select></label></div><textarea id="qxPasteText" rows="7" placeholder="Bill of Lading\t250\t1\tSET\t280\t1\tSET&#10;THC 40'HC\t1,150\t2\t40HC&#10;Transport 20T Subang → Port Klang\t1800\t1\tTRIP"></textarea><label class="qx-paste-target">Add to section <select id="qxPasteSection"></select></label><div id="qxPastePreview" class="qx-paste-preview"></div><footer><span id="qxPasteCount"></span><button type="button" data-qx-close>Cancel</button><button type="button" class="primary" id="qxPasteApply">Add fees</button></footer></div>`;document.body.append(dlg);
  dlg.addEventListener('click',e=>{if(e.target===dlg||e.target.closest('[data-qx-close]'))dlg.hidden=true;});
  dlg.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();dlg.hidden=true;}if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();$('#qxPasteApply').click();}});
  $('#qxPasteText').addEventListener('input',qxPreviewPaste);
  // V157B: a workbook with many sheets — read it once, then let the user pick the sheet.
  const readSheet=async(sheet)=>{
   const f=QX.importFile;if(!f)return;const info=$('#qxImportInfo');info.textContent='Reading '+f.name+(sheet?' · '+sheet:'')+'…';QX.import=null;
   try{const h={'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(f.name)};if(sheet)h['X-BM-Sheet']=encodeURIComponent(sheet);
    const r=await fetch('/api/quotation-board/parse-excel',{method:'POST',headers:h,body:QX.importBuf});const d=await r.json();if(!r.ok)throw Error(d.error||'Excel import failed');
    QX.import=d;const list=d.sheetList||[{name:d.sheet}];
    const sel=$('#qxImportSheet');sel.innerHTML=list.map(x=>`<option value="${esc(x.name)}"${x.name===d.sheet?' selected':''}>${esc(x.name)}${x.suppliers?` · ${esc((x.suppliers||[]).join(', '))}`:''}</option>`).join('');
    $('#qxImportSheetWrap').hidden=list.length<2;
    info.textContent=list.length>1?`${f.name} · ${list.length} sheets — choose one →`:`${f.name} · sheet “${d.sheet}”`;qxPreviewImport();}
   catch(err){info.textContent='';toast(err.message);$('#qxPastePreview').innerHTML=`<p class="qx-bad">${esc(err.message)}</p>`;}
  };
  $('#qxExcelFile').addEventListener('change',async e=>{
   const f=e.target.files[0];if(!f)return;QX.importFile=f;QX.importBuf=await f.arrayBuffer();$('#qxImportSheetWrap').hidden=true;
   await readSheet(null);e.target.value='';
  });
  $('#qxImportSheet').addEventListener('change',e=>readSheet(e.target.value));
  $('#qxPasteText').addEventListener('input',()=>{QX.import=null;});
  $('#qxPasteApply').addEventListener('click',()=>{
   if(QX.import){qxApplyImport(QX.import,$('#qxImportMode').value);QX.import=null;dlg.hidden=true;return;}
   const parsed=qxParseBulk($('#qxPasteText').value);if(!parsed.lines.length)return toast('Paste at least one fee row');
   let section=doc.sections.find(s=>s.id===$('#qxPasteSection').value);
   if(!section){section=sectionFactory('Fees');doc.sections.push(section);}
   if(section.rows.length+parsed.lines.length>200)return toast('That would exceed 200 rows in this section');
   qxSnapshot(`paste ${parsed.lines.length} fees`);
   for(const l of parsed.lines){const row=rowFactory(l.name.slice(0,300));l.bids.forEach((b,i)=>{const s=doc.suppliers[i];if(s&&(b.rate||b.qty||b.uom))row.bids[s.id]={rate:b.rate.slice(0,48),qty:b.qty,uom:b.uom.slice(0,40),fx:'1'};});section.rows.push(row);}
   dlg.hidden=true;renderSections();renderTotals();changed();
   const first=section.rows[section.rows.length-parsed.lines.length];qxFocus($(`#sectionList [data-bid="${CSS.escape(first.id)}"][data-key="rate"]`));
   toast(`${parsed.lines.length} fee${parsed.lines.length>1?'s':''} added to ${section.name}. Ctrl+Z to undo.`);
  });
 }
 $('#qxPasteSection').innerHTML=doc.sections.map(s=>`<option value="${esc(s.id)}">${esc(s.name)}</option>`).join('')+'<option value="">New section “Fees”</option>';
 const last=doc.sections[doc.sections.length-1];if(last)$('#qxPasteSection').value=last.id;
 $('#qxPasteText').value=prefill;dlg.hidden=false;qxPreviewPaste();setTimeout(()=>$('#qxPasteText').focus(),20);
}
function qxPreviewImport(){
 const d=QX.import;if(!d)return;
 const rec=d.totals.map(t=>!t.computed&&!t.printed?`<span class="qx-recon">– ${esc(t.supplier)} · no prices in file</span>`:`<span class="qx-recon ${t.reconciled?'ok':'bad'}">${t.reconciled?'✓':'⚠'} ${esc(t.supplier)} · RM ${MONEY(t.computed)}${t.printed!=null?(t.reconciled?' = printed total':` ≠ printed ${MONEY(t.printed)}`):''}</span>`).join('');
 const rows=d.sections.flatMap(sc=>sc.rows.map(r=>({...r,section:sc.name})));
 $('#qxPasteCount').textContent=`${d.rowCount} fees · ${d.suppliers.length} suppliers${d.suppliers.length>MAX_SUPPLIERS?` (first ${MAX_SUPPLIERS} imported)`:''}${d.rowChecks.length?` · ${d.rowChecks.length} row(s) to check`:''}`;
 $('#qxPastePreview').innerHTML=`<div class="qx-recons">${rec}</div><table><thead><tr><th>Fee</th>${d.suppliers.slice(0,MAX_SUPPLIERS).map(n=>`<th>${esc(n)}</th>`).join('')}</tr></thead><tbody>${rows.slice(0,12).map(r=>`<tr><td>${esc(r.name.split('\n')[0].slice(0,60))}</td>${r.bids.slice(0,MAX_SUPPLIERS).map(b=>`<td>${b.rate?`<b>${esc(b.rate)}</b> <small>× ${esc(b.qty||'?')} ${esc(b.uom||'')}${b.fx&&b.fx!=='1'?' · fx '+esc(b.fx):''}</small>`:'<span class="qx-dim">—</span>'}</td>`).join('')}</tr>`).join('')}</tbody></table>${rows.length>12?`<p>…and ${rows.length-12} more fees</p>`:''}`;
}
function qxApplyImport(d,mode){
 if(!doc||qxLocked())return;
 qxSnapshot('import '+d.sheet);
 const names=d.suppliers.slice(0,MAX_SUPPLIERS);
 while(doc.suppliers.length<names.length&&doc.suppliers.length<MAX_SUPPLIERS)doc.suppliers.push({id:uuid(),name:'',tax:'0',discount:'0',sstAmount:'0',equipmentPlan:[]});
 names.forEach((n,i)=>{const sup=doc.suppliers[i];if(mode==='replace'||!String(sup.name||'').trim())sup.name=n;const t=d.sst?.[i];
  if(mode==='replace'){sup.sstAmount=String(Number(t?.amount)?t.amount:'0');sup.sstCalcBase=t?.base?String(t.base):'';sup.sstPercent=t?.percent?String(t.percent):'6';sup.discount=String(Number(d.discount?.[i])?d.discount[i]:'0');sup.equipmentPlan=[];}
  else if(t&&Number(t.amount)){sup.sstAmount=String(t.amount);if(t.base)sup.sstCalcBase=String(t.base);if(t.percent)sup.sstPercent=String(t.percent);}
  // V157B: "6 x 20GP, 1 x 20GP DG" from the Excel header -> this supplier's equipment plan; discount as in Excel.
  const plan=d.equipment?.[i];if(Array.isArray(plan)&&plan.length&&(mode==='replace'||!(sup.equipmentPlan||[]).some(x=>String(x.type||'').trim())))sup.equipmentPlan=plan.map(x=>({qty:String(x.qty||''),type:String(x.type||'')}));
  const disc=d.discount?.[i];if(disc&&Number(disc)&&(mode==='replace'||!Number(sup.discount)))sup.discount=String(disc);});
 // Excel adds unrounded line amounts; an imported comparison keeps Excel's arithmetic.
 if(mode==='replace'||!flatRows().length)doc.meta.lineRounding='excel';
 for(const [k,v] of Object.entries(d.meta||{}))if(k in doc.meta&&v&&doc.meta.enteredProjectText?.[k]!==true&&(mode==='replace'||!String(doc.meta[k]||'').trim()))doc.meta[k]=String(v);
 if(d.hasFx)doc.meta.showFx=true;
 if(mode==='replace')doc.sections=[];
 let added=0;
 for(const sc of d.sections){
  let sec=doc.sections.find(x=>x.name.toLowerCase()===String(sc.name).toLowerCase());if(!sec){sec=sectionFactory(String(sc.name).slice(0,100));doc.sections.push(sec);}
  for(const r of sc.rows){if(sec.rows.length>=200){sec=sectionFactory(sc.name.slice(0,94)+' (2)');doc.sections.push(sec);}
   const row=rowFactory(String(r.name).slice(0,300));row.description=String(r.description||r.name).slice(0,600);if(r.explanation){row.explanation=String(r.explanation).slice(0,2000);row.description=(row.name+'\n'+row.explanation).slice(0,2000);}if(r.evidence)row.evidence=String(r.evidence).slice(0,300);
   r.bids.slice(0,MAX_SUPPLIERS).forEach((b,i)=>{const sid=doc.suppliers[i]?.id;if(!sid)return;if(b.notApplicable)row.bids[sid]={rate:'',qty:'',uom:'',fx:'1',notApplicable:true};else if(b.rate||b.qty||b.uom)row.bids[sid]={rate:b.rate||'',qty:b.qty||'',uom:b.uom||'',fx:b.fx||'1'};});
   sec.rows.push(row);added++;}
 }
 syncProjectInputs(doc.meta);
 if($('#showFxColumn'))$('#showFxColumn').checked=!!doc.meta.showFx;
 renderSupplierBar();renderSections();renderTotals();changed();
 const bad=d.totals.filter(t=>!t.reconciled);
 toast(`Imported ${added} fees for ${names.length} suppliers from “${d.sheet}”. ${bad.length?bad.length+' supplier total(s) differ from the printed total — check them.':'Every supplier total matches the Excel.'} Ctrl+Z to undo.`);
}
function qxPreviewPaste(){
 const parsed=qxParseBulk($('#qxPasteText').value),names=doc.suppliers.map((s,i)=>s.name||'Supplier '+(i+1));
 $('#qxPasteCount').textContent=parsed.lines.length?`${parsed.lines.length} fee${parsed.lines.length>1?'s':''} ready${parsed.header?' · header row skipped':''}`:'';
 $('#qxPastePreview').innerHTML=parsed.lines.length?`<table><thead><tr><th>Fee</th>${names.slice(0,Math.max(1,parsed.suppliers)).map(n=>`<th>${esc(n)}</th>`).join('')}</tr></thead><tbody>${parsed.lines.slice(0,8).map(l=>`<tr><td>${esc(l.name)}</td>${names.slice(0,Math.max(1,parsed.suppliers)).map((n,i)=>{const b=l.bids[i];return `<td>${b&&b.rate?`<b>${esc(b.rate)}</b>${b.qty||b.uom?` <small>× ${esc(b.qty||'?')} ${esc(b.uom||'')}</small>`:''}`:'<span class="qx-dim">—</span>'}</td>`;}).join('')}</tr>`).join('')}</tbody></table>${parsed.lines.length>8?`<p>…and ${parsed.lines.length-8} more</p>`:''}`:'<p class="qx-dim">Preview appears here.</p>';
}
// ── Standard fee templates ──
const QX_TEMPLATES={
 'Export FCL · sea':{'Factory to Port / Jetty':['Container Haulage to Port Klang',"Supply labour and stuffing 40'HC"],'THC / Terminal / Handling':["THC 40'HC",'Depot Gate Charges'],'Forwarding / Customs':['Forwarding Charges','Customs Declaration (K2)','EDI'],'Documentation / B/L / EDI':['Bill of Lading/SMK/Telex','Seal Surcharge','VGM'],'Port to Port / Ocean Freight':["Ocean Freight 40'HC","LSF 40'HC"]},
 'Export LCL · sea':{'Factory to Port / Jetty':['Transport to CFS'],'Forwarding / Customs':['Forwarding Charges','Customs Declaration (K2)','EDI'],'Documentation / B/L / EDI':['Bill of Lading/SMK/Telex'],'Port to Port / Ocean Freight':['Ocean Freight (W/M)','LCL Consolidation / CFS Charges']},
 'Local delivery · land':{'Land to Land (Port Klang)':['Transport','Lorry crane','Waiting time','Toll charges']},
 'Project cargo · heavy haul':{'Permits / Route Survey':['Route survey','Police escort','Over-dimension permit'],'Port to Site / Heavy Haulage':['Low loader transport','Heavy lift mobilization'],'Site / Unloading':['Crane hire','Rigging crew']},
 'Multi-stop · local delivery':{'Local Trucking / Multi-stop':['Scheduled lorry trip','Multi-drop surcharge'],'Truck Standby / Extra Stops':['Waiting after free time','Redelivery']},
 'Warehouse · temporary storage':{'Temporary Storage / Fumigation':['Warehouse receiving','Handling out','Storage per pallet day','Fumigation certificate']},
 'Import · destination':{'Destination Port / Import':['Import THC','D/O fee','Customs Declaration (K1)'],'Port to Site / Delivery':['Port to site delivery']}
};
function qxApplyTemplate(name){
 const t=QX_TEMPLATES[name];if(!t||!doc||qxLocked())return;
 qxSnapshot('template '+name);let added=0;
 for(const [secName,fees] of Object.entries(t)){
  let sec=doc.sections.find(s=>s.name.toLowerCase()===secName.toLowerCase());if(!sec){if(doc.sections.length>=40)continue;sec=sectionFactory(secName);doc.sections.push(sec);}
  for(const fee of fees){if(sec.rows.some(r=>String(r.name||'').toLowerCase()===fee.toLowerCase()))continue;if(sec.rows.length>=200)break;sec.rows.push(rowFactory(fee));added++;}
 }
 renderSections();renderTotals();changed();
 const first=qxRows()[0];qxFocus(first?.querySelector('input[data-key="rate"]'));
 toast(added?`${added} standard fee${added>1?'s':''} added (${name}). Type rates — Enter moves along the row. Ctrl+Z to undo.`:'All fees of this template are already in the job');
}
function qxShortcuts(){
 let dlg=$('#qxKeys');
 if(!dlg){dlg=document.createElement('div');dlg.id='qxKeys';dlg.className='qx-modal';dlg.hidden=true;
  const k=(keys,label)=>`<li><span>${keys.split(' ').map(x=>`<kbd>${x}</kbd>`).join('')}</span>${label}</li>`;
  dlg.innerHTML=`<div class="qx-modal-card qx-keys-card" role="dialog" aria-modal="true" aria-labelledby="qxKeysTitle"><header><div><h3 id="qxKeysTitle">Keyboard shortcuts</h3><p>Built for speed: you never need the mouse to fill a job.</p></div><button type="button" class="qx-x" data-qx-close aria-label="Close">×</button></header><div class="qx-keys-grid"><section><h4>Move</h4><ul>${k('↵','Next cell along the row → next row')}${k('⇧ ↵','Previous cell')}${k('Tab','Next cell · ⇧Tab previous')}${k('↑ ↓ ← →','Move between cells')}${k('Ctrl ↵','Straight down')}${k('Ctrl ↑/↓','First / last fee')}</ul></section><section><h4>Type</h4><ul>${k('F2','Edit text inside the cell')+k('F4','Search and choose a UOM')+k('Alt ↑/↓/←/→','Move even while editing')}${k('Esc','Undo your change in this cell')}${k('=','Formulas: =120*1.06 · 1.2k · 1,250')}${k('600/trip','Rate + UOM in one go')}${k('Alt ↵','New line in a fee name')}</ul></section><section><h4>Fill</h4><ul>${k('Ctrl D','Copy from the fee above')}${k('Ctrl R','Copy from the supplier on the left')}${k('Alt A','QTY + UOM to every supplier')}${k('Ctrl V','Paste an Excel block · creates rows')}${k('Ctrl Z','Undo paste / fill / template')}</ul></section><section><h4>Prices</h4><ul>${k('Alt P','Reopen Last Price')+k('Alt M','Use the median past price')}${k('Alt L','Use the latest past price')}${k('Alt F','Add fee · Alt S add section')}${k('F1','This list')}</ul></section></div></div>`;
  document.body.append(dlg);dlg.addEventListener('click',e=>{if(e.target===dlg||e.target.closest('[data-qx-close]'))dlg.hidden=true;});dlg.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();dlg.hidden=true;}});
 }
 dlg.hidden=false;dlg.querySelector('[data-qx-close]').focus();
}
function qxCellStatus(cell){
 const text=$('#qxCellStatus');
 if(!text||!cell)return;
 const fee=findFee(cell.dataset.bid||cell.dataset.name)?.row;
 const supplier=doc?.suppliers.find(item=>item.id===cell.dataset.sid);
 const label={rate:'Rate',qty:'Quantity',uom:'UOM',fx:'Exchange rate'}[cell.dataset.key]||'Fee description';
 text.textContent=[fee?.name?.split('\n')[0],supplier?.name,label,QX.edit?'Editing':'Selected'].filter(Boolean).join(' · ');
}
function qxShowActivePrice(cell=QX.cell){
 const rate=cell?.dataset.sid?qxCellAt(cell.closest('tr'),cell.dataset.sid+':rate'):cell?.closest('tr')?.querySelector('input[data-key="rate"]');
 if(!rate?.isConnected||!qxFocus(rate))return toast('Select a supplier fee cell first');
 qxHint(rate,true);
}
function qxOpenUnits(cell=QX.cell){
 if(qxLocked())return;
 const unit=cell?.dataset.sid?qxCellAt(cell.closest('tr'),cell.dataset.sid+':uom'):cell?.closest('tr')?.querySelector('input[data-key="uom"]');
 if(!unit?.isConnected||unit.disabled)return toast('Select a supplier fee cell first');
 qxHideHint();
 const dialog=$('#qxUnits'),search=$('#qxUnitSearch'),choices=$('#qxUnitChoices');
 function renderUnits(){
  const term=search.value.trim();
  const results=term?rankChoices(term,preferredChoices([...personalPresets.uoms,...UNITS]),18)
   :preferredChoices([...personalPresets.uoms,'TRIP','SET','20T 40FT','10T 20FT','20GP','40HC','CBM','LUMP SUM',...UNITS]).slice(0,18);
  choices.replaceChildren(...results.map(value=>new Option(value,value)));
 }
 search.value='';
 search.oninput=renderUnits;
 choices.ondblclick=()=>dialog.querySelector('[value="apply"]').click();
 dialog.querySelector('form').onsubmit=event=>{
  if(event.submitter?.value!=='apply')return;
  const value=choices.value||search.value.trim();
  if(!value){event.preventDefault();return;}
  qxSet(unit,value.slice(0,40));
 };
 dialog.onclose=()=>qxFocus(unit);
 renderUnits();dialog.showModal();search.focus();
}
// ── Power bar above the worksheet ──
(function qxPowerBar(){
 const list=$('#sectionList');if(!list||$('#qxPowerBar'))return;
 const bar=document.createElement('div');bar.id='qxPowerBar';bar.className='qx-powerbar';
 bar.innerHTML=`<div class="qx-keys-inline" aria-label="Keyboard shortcuts"><span><kbd>↵</kbd> next cell</span><span><kbd>↑</kbd><kbd>↓</kbd><kbd>←</kbd><kbd>→</kbd> move</span><span><kbd>=</kbd> formula</span><span><kbd>Ctrl</kbd><kbd>D</kbd> fill down</span><span><kbd>Ctrl</kbd><kbd>V</kbd> paste Excel</span><span><kbd>F2</kbd> edit</span></div><div class="qx-power-actions"><button type="button" id="qxPriceBtn">Last Price</button><button type="button" id="qxUomBtn" title="Every fee at one QTY for every supplier — e.g. all at 2, where one quoted 2, one 6, one 4 (F4 still picks a unit for one cell)">Same QTY for all suppliers</button><button type="button" id="qxRfqBtn" title="The e-mail asking each supplier for its rates — written from this job">✉ Ask suppliers for rates</button><button type="button" id="qxPasteBtn">Templates / paste Excel</button><button type="button" id="qxKeysBtn" title="All keyboard shortcuts (F1)">⌨ Shortcuts</button></div><div id="qxCellStatus" class="qx-cell-status">Select a cell to start entering a quote.</div>`;
 (list.parentElement.querySelector('.worksheet-utility')||list.parentElement).append?.(bar);if(!bar.isConnected)list.parentElement.insertBefore(bar,list);
 $('#qxPasteBtn').addEventListener('click',()=>qxOpenPaste(''));
 $('#qxRfqBtn').addEventListener('click',()=>qxRfq());
 $('#qxKeysBtn').addEventListener('click',qxShortcuts);
 $('#qxPriceBtn').addEventListener('click',()=>qxShowActivePrice());
 $('#qxUomBtn').addEventListener('click',()=>qxOpenSameQty());
})();
// V132A: each supplier gets its own colour band (header, cells, totals) so columns are easy to follow.
function qxPaintSuppliers(){
 const grid=$('#sectionList .quote-grid');if(!grid||!doc)return;
 const cols=doc.meta.showFx?5:4;
 doc.suppliers.forEach((s,i)=>{const cls='qx-s'+(i%4+1);
  grid.querySelectorAll(`[data-sid="${CSS.escape(s.id)}"]`).forEach(el=>el.closest('td,th')?.classList.add(cls));
  grid.querySelectorAll(`[data-computed$=":${CSS.escape(s.id)}"],[data-section-sum$=":${CSS.escape(s.id)}"]`).forEach(td=>td.classList.add(cls));
  grid.querySelectorAll('thead tr:first-child th.supplier-heading')[i]?.classList.add(cls);
  [...grid.querySelectorAll('thead tr:nth-child(2) th')].slice(i*cols,(i+1)*cols).forEach(th=>th.classList.add(cls));
 });
}
window.BM_QUOTE_GRID={qxEvaluate,qxCalc,qxParseTSV,qxParseBulk};
/* V156A · Start a quotation from a past one — same equipment (40HC, 20GP DG, conventional vessel / barge …)
   and the same suppliers. Copies the fee structure; old rates are kept only as grey hints unless asked. */
const QT={index:null,loading:null,tpl:null,src:null,eq:new Set(),sup:new Set(),q:'',tab:'blank'};
const qtToday=()=>{const d=new Date();return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`};
function qtDialog(){
 let m=$('#qtDialog');if(m)return m;
 m=document.createElement('div');m.id='qtDialog';m.className='qt-mask';m.hidden=true;
 m.innerHTML=`<section class="qt-dialog" role="dialog" aria-modal="true" aria-labelledby="qtTitle">
  <header class="qt-head"><div><h2 id="qtTitle">Start a job</h2></div><button type="button" class="qt-x" data-qt-close aria-label="Close">✕</button></header>
  <div class="qt-tabs" role="tablist"><button type="button" role="tab" data-qt-tab="blank" aria-selected="true">★ Standard scenario <small>or blank</small></button><button type="button" role="tab" data-qt-tab="workbook" aria-selected="false">⇪ Import Excel workbook <small>all sheets</small></button></div>
  <div class="qt-body" id="qtBody"></div>
 </section>`;
 document.body.append(m);
 m.addEventListener('click',qtClick);
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!m.hidden&&!m.contains(document.activeElement)){e.preventDefault();qtLeave();}});
 m.addEventListener('input',qtInput);
 m.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();qtLeave();}else if(e.key==='Enter'&&e.target.closest?.('.qt-card')&&!e.target.closest('button')){e.preventDefault();QT.fromLibrary=false;qtPick(e.target.closest('.qt-card').dataset.tpl);}});
 return m;
}
/** 1D50 (asked) · the window has the whole screen: the page around it moves up to it, and back when it is closed */
function qtFull(on){try{const P=window.parent,f=window.frameElement;if(P===window||!f||!document.body.classList.contains('embedded'))return;if(on){QT.was=P.scrollY;P.scrollBy({top:f.getBoundingClientRect().top,behavior:'instant'})}else if(QT.was!=null){P.scrollTo({top:QT.was,behavior:'instant'});QT.was=null}}catch(_){}}
function qtClose(){qtFull(false);const m=$('#qtDialog');if(m){m.hidden=true;m.querySelector('.qt-ask')?.remove()}document.body.classList.remove('qt-open');}
/* 1D21: Esc, ✕ or a click beside the window threw away everything typed in it: with something typed, it asks first (on the page) */
function qtTyped(){if(!$('#qtBProject'))return false;const v=id=>String($('#'+id)?.value||'').trim(),given=(t,pre)=>!t||qsNorm(t)===qsNorm(HOME_PLACE)||t===String(pre||'').trim();
 return ['qtBProject','qtBCustomer','qtBSite','qtBPickup','qtBDelivery','qtBTerm','qtBCbm','qtBWeight','qtBTrips'].some(v)||!given(v('qtBOrigin'),QS.pre?.o)||!given(v('qtBDestination'),QS.pre?.d)
  ||QS.sups.length>0||QS.myFees.length>0||!!String(QS.lorry||'').trim()||(QS.eqRows||[]).some(r=>String(r&&r.type||'').trim())}
function qtLeave(){const m=$('#qtDialog');if(!m||m.hidden)return;const old=m.querySelector('.qt-ask');if(old){old.remove();m._back?.focus?.({preventScroll:true});return}
 if(!qtTyped())return qtClose();
 m._back=m.contains(document.activeElement)?document.activeElement:null;const a=document.createElement('div');a.className='qt-ask';a.setAttribute('role','alertdialog');a.setAttribute('aria-label','Leave without creating the job?');
 a.innerHTML='<p><b>Leave without creating the job?</b> What you typed here is not kept.</p><div><button type="button" class="primary" data-qt-stay>Keep typing</button><button type="button" data-qt-leave>Leave</button></div>';
 m.querySelector('.qt-head').after(a);a.querySelector('[data-qt-stay]').focus()}
async function qtOpen(preselectId){
 const m=qtDialog();if(m.hidden)qtFull(true);m.hidden=false;document.body.classList.add('qt-open');
 QT.tab=preselectId?'reuse':'blank';QT.tpl=null;QT.src=null;QT.view=null;QT.eq.clear();QT.sup.clear();QT.q='';QT.fromLibrary=!!preselectId;   // 1C85: no "Reuse a past job" tab (an earlier job of the route can still be reused from the form)
 QT.index=null;QT.indexError='';
 const session={};QT.session=session;
 qtTabs();
 QS.pre=QS.nextPre||null;QS.nextPre=null;QS.data=null;QS.dir=QS.pre?.dir||LIB_DIR||'Export';QS.key='';QS.fees=new Set();QS.sups=[];QS.eq='';QS.eqRows=[];QS.trips='';QS.lorry='';QS.lorryRows=[];QS.supFind='';QS.myFees=[];QS.lpSups=[];QS.lorryOff=new Set();QS.lb=null;QS.lbOn=false;QS.lbSay='';QS.auto={};QS.fill=null;QS.old='';QS.oldFor='';QS.oldAsk=false;QS.moved=null;QS.dirHand='';QS.nearOn='';QS.qb=null;QS.via=[];QS.viaFor=undefined;QS.mv=null;QS.ex=null;QS.fq='';QS.fqOn=false;window.BMJobLorryPick?.setMoves?.([]);qrRead();QS.typed={};qsScenario.last=null;try{window.BMJobLorryPick&&(BMJobLorryPick.reset(),QS.pre?.want&&BMJobLorryPick.want(QS.pre.want))}catch(_){}   // 1C83: a new job starts empty; 1D27: from Quote Data with what was compared there
 if(preselectId)return qtPick(preselectId);
 // Reuse the index fetched in the background for the library (if recent): the dialog opens at once.
 if(LIB_INFO_LOADING){qtRender();await LIB_INFO_LOADING;if(QT.session!==session||m.hidden)return;}
 // 1C59c: a recent copy opens the dialog at once, but the server is always asked too (a quotation made a minute ago
 // — here, from a Request or by someone else — appears without reopening)
 if(QT.prefetched&&Date.now()-QT.prefetched.at<600000){QT.index=QT.prefetched.index;qtRender();}
 else qtRender();
 const had=QT.index;
 try{
  if(!QT.loading)QT.loading=api('/templates').finally(()=>{QT.loading=null;});
  const index=await QT.loading;
  if(QT.session!==session||m.hidden)return;
  QT.prefetched={index,at:Date.now()};
  if(had&&qtSig(had)===qtSig(index))return;
  QT.index=index;
 }catch(error){
  if(QT.session!==session||m.hidden)return;
  if(had)return;
  QT.indexError=error.message;
 }
 if(QT.tab==='reuse'&&!QT.tpl&&!QT.view)qtRender();
}
function qtTabs(){$$('#qtDialog [data-qt-tab]').forEach(b=>b.setAttribute('aria-selected',String(b.dataset.qtTab===QT.tab)));}
function qtRender(){
 const body=$('#qtBody');if(!body)return;
 if(QT.tab==='blank')return qtRenderBlank();
 if(QT.tab==='workbook')return qtRenderWorkbook();
 if(QT.view)return qtRenderView();
 if(QT.tpl)return qtRenderSetup();
 if(!QT.index){
  body.innerHTML=QT.indexError
   ?`<div class="qt-empty"><strong>Could not load past jobs</strong><span>${esc(QT.indexError)}</span><button type="button" data-qt-retry>Retry</button></div>`
   :'<div class="qt-loading" role="status">Loading past jobs…</div>';
  return;
 }
 const ix=QT.index;
 const keep=$('#qtBody .qt-filters')?.scrollTop||0,focus=document.activeElement?.id==='qtSearch';
 const picked=QT.eq.size+QT.sup.size;
 body.innerHTML=`<div class="qt-reuse">
  <aside class="qt-filters${QT.fopen?' open':''}">
   <label class="qt-search"><span>Search</span><input id="qtSearch" type="search" value="${esc(QT.q)}" placeholder="Job no., project, destination, fee…" autocomplete="off"></label>
   <button type="button" class="qt-ftoggle" data-qt-ftoggle aria-expanded="${!!QT.fopen}">${QT.fopen?'Hide filters':'Equipment &amp; supplier filters'}${picked?` <b>${picked}</b>`:''}<span aria-hidden="true">${QT.fopen?'▴':'▾'}</span></button>
   ${picked?`<div class="qt-picked"><span>${picked} filter${picked===1?'':'s'}</span>${[...QT.eq].map(t=>`<button type="button" class="qt-pill" data-qt-eq="${esc(t)}" title="Remove">${esc(t)} ✕</button>`).join('')}${[...QT.sup].map(k=>`<button type="button" class="qt-pill" data-qt-sup="${esc(k)}" title="Remove">${esc(ix.suppliers.find(x=>x.key===k)?.label||k)} ✕</button>`).join('')}<button type="button" class="qt-link" data-qt-clear="all">Clear all</button></div>`:''}
   <div class="qt-group"><div class="qt-group-head"><strong>Equipment / mode</strong>${QT.eq.size?'<button type="button" class="qt-link" data-qt-clear="eq">Clear</button>':''}</div>${qtEqHtml(ix.equipment)}</div>
   <div class="qt-group"><div class="qt-group-head"><strong>Suppliers</strong>${QT.sup.size?'<button type="button" class="qt-link" data-qt-clear="sup">Clear</button>':''}</div>${qtMoreHtml('sup',ix.suppliers.map(x=>({val:x.key,label:x.label,count:x.count})),'sup',10,'No suppliers yet')}</div>
   <p class="qt-hint">Pick the equipment, then the suppliers whose quotations you just received. The numbers show how many past jobs each choice leaves; best matches come first.</p>
  </aside>
  <div class="qt-results" id="qtResults" role="list"></div>
 </div>`;
 const f=$('#qtBody .qt-filters');if(f)f.scrollTop=keep;
 if(focus){const i=$('#qtSearch');i?.focus();i?.setSelectionRange?.(i.value.length,i.value.length);}
 qtRenderResults();
}
/* 1C59c: the equipment list grouped and tidy — containers as a size × type grid, vehicles by size, the rest after. */
const qtSig=ix=>(ix?.templates||[]).map(t=>t.id+'@'+t.updatedAt).join(',');
const QT_OPEN=new Set();
function qtChip(kind,val,label,count,on){return `<button type="button" class="qt-chip${on?' on':''}" data-qt-${kind}="${esc(val)}" aria-pressed="${on}" title="${esc(val)}">${esc(label)}<small data-qt-n>${count}</small></button>`;}
function qtMoreHtml(key,list,kind,max,empty){
 if(!list.length)return `<span class="qt-muted">${esc(empty)}</span>`;
 const on=v=>kind==='eq'?QT.eq.has(v):QT.sup.has(v);
 const open=QT_OPEN.has(key)||list.length<=max+2;
 const shown=open?list:list.filter((x,i)=>i<max||on(x.val));
 const more=list.length-shown.length;
 return `<div class="qt-chips">${shown.map(x=>qtChip(kind,x.val,x.label,x.count,on(x.val))).join('')}${more>0?`<button type="button" class="qt-more" data-qt-more="${key}">+ ${more} more</button>`:open&&list.length>max+2?`<button type="button" class="qt-more" data-qt-more="${key}">Show less</button>`:''}</div>`;
}
function qtEqKind(t){
 if(/^\d+(GP|HC|OT|FR|RF|TK)( DG)?$/.test(t))return 'box';
 if(/crane|forklift|hiab|lift/i.test(t))return 'lift';
 if(/\d\s*(T|ton|tan)\b|\d\s*ft\b|lorry|truck|trailer|loader|prime|van|tipper|fence|curtain|flatbed|land transport/i.test(t))return 'road';
 return 'other';
}
function qtSize(t){const n=String(t).match(/(\d+(?:\.\d+)?)\s*T\b/i),f=String(t).match(/(\d+)\s*ft/i);return [n?+n[1]:999,f?+f[1]:999,String(t)];}
function qtEqHtml(list){
 if(!list.length)return '<span class="qt-muted">No equipment found yet</span>';
 const g={box:[],road:[],lift:[],other:[]};list.forEach(x=>g[qtEqKind(x.tag)].push(x));
 const bySize=(a,b)=>{const x=qtSize(a.tag),y=qtSize(b.tag);return x[0]-y[0]||x[1]-y[1]||x[2].localeCompare(y[2]);};
 g.road.sort(bySize);g.lift.sort(bySize);
 const out=[];
 if(g.box.length){
  const sizes=[...new Set(g.box.map(x=>x.tag.match(/^\d+/)[0]))].sort((a,b)=>a-b);
  const order=['GP','GP DG','HC','HC DG','OT','OT DG','FR','FR DG','RF','RF DG','TK','TK DG'];
  out.push(`<div class="qt-sub"><span class="qt-sub-h">Containers</span><div class="qt-box">${sizes.map(sz=>{
   const row=g.box.filter(x=>x.tag.startsWith(sz)).sort((a,b)=>order.indexOf(a.tag.slice(sz.length))-order.indexOf(b.tag.slice(sz.length)));
   return `<div class="qt-box-row"><b>${sz}′</b><div class="qt-chips">${row.map(x=>qtChip('eq',x.tag,x.tag.slice(sz.length),x.count,QT.eq.has(x.tag))).join('')}</div></div>`}).join('')}</div></div>`);
 }
 const sub=(key,title,arr,max)=>arr.length?`<div class="qt-sub"><span class="qt-sub-h">${title}</span>${qtMoreHtml(key,arr.map(x=>({val:x.tag,label:x.tag,count:x.count})),'eq',max,'')}</div>`:'';
 out.push(sub('road','Lorries &amp; trailers',g.road,8),sub('lift','Cranes &amp; lifting',g.lift,6),sub('other','Sea · air · other',g.other,8));
 return out.join('');
}
/* how many past quotations each chip would leave, with the other filters as they are now */
function qtFacetCounts(){
 const all=QT.index?.templates||[];if(!all.length)return;
 const q=QT.q.trim().toLowerCase(),words=q?q.split(/\s+/):[];
 const base=all.filter(t=>!words.length||qxTm([t.quotationNumber,t.project,t.customer,t.site,t.destination,t.origin,t.term,...t.suppliers.map(s=>s.name),...t.equipment,...t.feePreview,...t.sections.map(s=>s.name)],q));
 const supOk=t=>!QT.sup.size||t.suppliers.some(s=>QT.sup.has(s.key));
 const eqOk=(t,extra)=>[...QT.eq,...(extra?[extra]:[])].every(x=>t.equipment.includes(x));
 $$('#qtBody [data-qt-eq]').forEach(b=>{if(b.classList.contains('qt-pill'))return;const tag=b.dataset.qtEq;const n=base.filter(t=>supOk(t)&&eqOk(t,tag)).length;const sm=b.querySelector('[data-qt-n]');if(sm)sm.textContent=n;b.classList.toggle('zero',!n&&!QT.eq.has(tag));});
 $$('#qtBody [data-qt-sup]').forEach(b=>{if(b.classList.contains('qt-pill'))return;const k=b.dataset.qtSup;const n=base.filter(t=>eqOk(t)&&t.suppliers.some(s=>s.key===k)).length;const sm=b.querySelector('[data-qt-n]');if(sm)sm.textContent=n;b.classList.toggle('zero',!n&&!QT.sup.has(k));});
}
function qtScore(t){
 const keys=new Set(t.suppliers.map(s=>s.key));const supHit=[...QT.sup].filter(k=>keys.has(k)).length;const eqHit=[...QT.eq].filter(x=>t.equipment.includes(x)).length;const planHit=[...QT.eq].filter(x=>(t.planEquipment||[]).includes(x)).length;
 const q=QT.q.trim().toLowerCase();
 const textOk=!q||qxTm([t.quotationNumber,t.project,t.customer,t.site,t.destination,t.origin,t.term,...t.suppliers.map(s=>s.name),...t.equipment,...t.feePreview,...t.sections.map(s=>s.name)],q);
 const ok=textOk&&eqHit===QT.eq.size&&(!QT.sup.size||supHit>0); // equipment: every picked tag; suppliers: any, best match first
 return {ok,supHit,eqHit,score:supHit*40+eqHit*12+planHit*18+(QT.eq.size&&eqHit===QT.eq.size?10:0)+(t.status==='Finalized'?4:0)+Math.min(t.feeCount,60)/30};
}
function qtRenderResults(){
 const host=$('#qtResults');if(!host)return;
 qtFacetCounts();
 const list=(QT.index?.templates||[]).map(t=>({t,s:qtScore(t)})).filter(x=>x.s.ok).sort((a,b)=>b.s.score-a.s.score||String(b.t.updatedAt).localeCompare(String(a.t.updatedAt)));
 if(!list.length){host.innerHTML=`<div class="qt-empty"><strong>No past job matches.</strong><span>Clear a filter, or start a blank worksheet.</span><button type="button" data-qt-tab="blank">★ Standard scenario <small>or blank</small></button></div>`;return}
 const supTotal=QT.sup.size;
 host.innerHTML=`<div class="qt-results-head">${list.length} past job${list.length===1?'':'s'}${supTotal||QT.eq.size?' · best match first':''}</div>`+list.slice(0,60).map(({t,s})=>{
  const sups=t.suppliers.map(x=>`<span class="qt-sup${QT.sup.has(x.key)?' hit':''}" title="${esc(x.plan||'')}">${QT.sup.has(x.key)?'✓ ':''}${esc(x.name||'—')}</span>`).join('');
  const rank=x=>(QT.eq.has(x)?4:0)+((t.planEquipment||[]).includes(x)?2:0);
  const eqAll=[...t.equipment].sort((a,b)=>rank(b)-rank(a)),eqRest=eqAll.slice(8);
  const eq=eqAll.slice(0,8).map(x=>`<span class="qt-tag${QT.eq.has(x)?' hit':''}${(t.planEquipment||[]).includes(x)?' plan':''}" title="${(t.planEquipment||[]).includes(x)?'In a supplier equipment plan':'Mentioned in a fee'}">${esc(x)}</span>`).join('')+(eqRest.length?`<span class="qt-tag qt-tag-more" title="${esc(eqRest.join(', '))}">+${eqRest.length}</span>`:'')||'<span class="qt-muted">Equipment not stated</span>';
  const badge=supTotal?`<span class="qt-match${s.supHit===supTotal?' full':''}">${s.supHit}/${supTotal} suppliers</span>`:'';
  return `<article class="qt-card" role="listitem" tabindex="0" data-tpl="${esc(t.id)}">
   <div class="qt-card-top"><b>${esc(t.quotationNumber||'—')}</b><span class="qt-state">${esc(t.status||'')}</span>${badge}<time>${esc(displayQuoteDate(t.date||localDay(t.updatedAt)))}</time></div>
   <h4>${esc(t.project||'Untitled')}${t.destination?` <span>→ ${esc(t.destination)}</span>`:''}</h4>
   <p>${esc([t.customer,t.site,t.term].filter(Boolean).join(' · ')||'')}</p>
   <div class="qt-tags">${eq}</div><div class="qt-sups">${sups}</div>
   <div class="qt-card-foot"><span>${t.feeCount} fees · ${t.sections.length} section${t.sections.length===1?'':'s'}</span><span class="qt-card-btns"><button type="button" data-qt-view="${esc(t.id)}" aria-label="View the fees of ${esc(t.quotationNumber||'')}">View</button><button type="button" class="primary" data-qt-use="${esc(t.id)}">Use this →</button></span></div>
  </article>`}).join('');
}
/* V163A: start from a standard scenario (usual fees learned from your saved quotations) or empty. */
const QS={typed:{},dir:'Export',data:null,loading:null,key:'',fees:new Set(),sups:[],eq:'',eqRows:[],custom:'',trips:'',lorry:'',lorryRows:[],supFind:'',myFees:[],lpSups:[]};
/* 1C87 · equipment one line per type — for every supplier, or only for the supplier that quotes it; what is quoted (a
   lorry, a barge, containers) one line per type with how many. QS.eq / QS.lorry stay the text the rest reads. */
const qsEqText=rows=>rows.filter(r=>String(r.type||'').trim()&&Number(r.qty)>0).map(r=>`${Math.round(Number(r.qty))} x ${String(r.type).replace(/[,;+&]+/g,' ').trim()}`).join(', ');
function qsEqSync(){const all=QS.eqRows.filter(r=>!r.sup);QS.eq=qsEqText(all.length?all:QS.eqRows)}
/** 1C87 · how many containers the job ships (step 4) — the quotations of the route are compared for as many */
function qsContCount(){let n=0;for(const x of equipParse(QS.eq||''))if(/^(?:20|40|45)|FLAT\s*RACK|OPEN\s*TOP|REEFER|ISO\s*TANK/i.test(String(x.type||'')))n+=Number(x.qty)||0;return n>0?String(Math.min(n,999)):''}
/** the equipment of one supplier: the lines for every supplier and its own lines (same type added up) */
const qsPlanFor=name=>QS.dir==='Local'?[]:equipParse(qsEqText(QS.eqRows.filter(r=>!r.sup||(name&&qsNorm(r.sup)===qsNorm(name)))));
const qsLorryN=v=>Math.max(1,Math.min(20,parseInt(String(v||'').replace(/[^\d]/g,''),10)||1));
function qsLorrySync(){QS.lorry=QS.lorryRows.filter(r=>String(r.type||'').trim()).map(r=>{const t=String(r.type).replace(/[,;]+/g,' ').replace(/\s+/g,' ').trim();const n=qsLorryN(r.qty);return n>1?t+' x'+n:t}).join(', ')}
/** "20T x2, 10T" typed in one line → one line each with how many */
function qsLorrySplit(text){return String(text||'').split(/[,;\n]+/).map(x=>x.replace(/\s+/g,' ').trim()).filter(Boolean).map(p=>{
 let m=/^(\d{1,2})\s*[x×*]\s+(.+)$/i.exec(p);if(m)return {type:m[2].trim(),qty:String(qsLorryN(m[1]))};
 m=/^(.*?)\s*[x×*]\s*(\d{1,2})\s*$/i.exec(p);if(m&&m[1].trim())return {type:m[1].trim(),qty:String(qsLorryN(m[2]))};return {type:p,qty:'1'}})}
function qsNorm(t){return String(t||'').trim().toUpperCase().replace(/\s+/g,' ');}
/* 1C84 · what is quoted follows the scenario: a lorry for land transport, a barge / vessel for conventional, containers for
   FCL / DG / flat rack, the cargo for LCL / air, parcels for courier — the field, its examples and the quotes shown */
const QS_KIND={land:'lorry',conv:'vessel',fcl:'container',dg:'container',oog:'container',lcl:'lcl',air:'air',courier:'courier',local:'lorry'};
const qsKind=()=>QS_KIND[QS.key]||'';
function qsItem(){const k=qsKind();
 const vehicles=(window.BMLorry&&BMLorry.PRESETS?BMLorry.PRESETS.flatMap(g=>g.items):[]).filter((v,i,a)=>a.indexOf(v)===i);
 return ({
  lorry:{label:'Lorry',hint:'one line per lorry type, with how many — e.g. 20T 40ft × 2, then 10T 24ft × 1',ph:'e.g. 20T 40ft',list:vehicles,qty:true,noun:'lorry type'},
  vessel:{label:'Vessel / barge',hint:'one line per vessel, with how many — e.g. barge 300ft × 2, landing craft (LCT)',ph:'e.g. barge 300ft',qty:true,noun:'vessel',list:['Barge 180ft','Barge 230ft','Barge 250ft','Barge 270ft','Barge 300ft','Barge 330ft','Landing craft (LCT)','Tug & barge 300ft','Break-bulk vessel']},
  container:{label:'Containers',hint:'one line per container type, with how many · left empty, the equipment typed further down is used',ph:'e.g. 40HC',qty:true,noun:'container type',list:['1 x 20GP','1 x 40GP','1 x 40HC','1 x 20GP DG','1 x 40HC DG','1 x 20FR','1 x 40FR','1 x 20OT','1 x 40OT']},
  lcl:{label:'Cargo (LCL)',hint:'charged per CBM / W/M — the CBM and weight of step 1 are used; type a rate name to compare it, e.g. LCL freight',ph:'e.g. LCL freight',noun:'rate',list:['LCL freight','LCL ocean freight per W/M']},
  air:{label:'Air cargo',hint:'charged per kg — the weight of step 1 is used; type a rate name to compare it, e.g. Air freight',ph:'e.g. Air freight',noun:'rate',list:['Air freight','Air freight per kg']},
  courier:{label:'Parcels',hint:'one line per kind of parcel, with how many — e.g. Courier documents',ph:'e.g. Courier documents',qty:true,noun:'parcel kind',list:['Courier documents','Courier parcel']},
 })[k]||{label:'Item quoted',hint:'optional — one line per lorry, barge or container type, with how many. A few letters are enough (trai → Trailer); what you type is offered again next time',ph:'e.g. Trailer · 20T 40ft · barge 300ft · 40HC',list:vehicles,qty:true,noun:'item'}}
/** the text the quotes are matched with: what is typed — for containers, the equipment of step 4 when nothing is typed */
const qsItemText=()=>String(QS.lorry||'').trim()||(qsKind()==='container'?String(QS.eq||'').trim():'');
/** the quotes panel shows once the route is known, something is typed or a lorry job is picked */
/* 1D41 · the quotations of a project number, as the Start a job window and the job page list them */
/** 1D45 (asked) · the job as typed so far, for finding its quotations: by the project number, or only by where it goes, or by its customer or site */
const pjqJob=()=>{const v=id=>($('#'+id)?.value||'').trim();return {project:v('qtBProject'),origin:v('qtBOrigin'),destination:v('qtBDestination'),customer:v('qtBCustomer'),site:v('qtBSite')}};
const pjqAll=J=>[...J.own,...J.same,...J.near];
/** 1D45 · "2 quotations to Kulim": what they have in common */
function pjqTo(j,L){const F=window.BMQuoteFind,inward=F&&j.destination&&F.ours(j.destination)&&j.origin&&!F.ours(j.origin),typed=inward?j.origin:j.destination,all=[...new Set(L.map(x=>String(x.at||'')))],said=String(typed||'').split(',')[0].trim().toLowerCase(),at=all.length===1&&said&&!all[0].toLowerCase().includes(said)?all[0].replace(/\s*\(.*\)$/,''):'';   // ("Jakarta" stays Jakarta, not Tanjung Priok)
 if(typed&&L.length&&L.every(x=>x.k==='trip'))return `${inward?'from':'to'} ${at||typed}`;if(L.every(x=>x.k==='who')&&(j.site||j.customer)&&(L.length||!typed))return 'for '+(j.site||j.customer);return !L.length&&typed?`${inward?'from':'to'} ${typed}`:'for this trip'}
const pjqMany=n=>n===1?'1 quotation':n+' quotations',pjqNo=r=>window.BMProject?BMProject.shown(r.project):String(r.project||'').trim();
/** 1D45 · the panel of a job: its project's quotations; those to the same place under other numbers; those close by. The first of them there are is open, the others are one line */
function pjqPanel(j,J,o){const no=window.BMProject?BMProject.shown(j.project):j.project.toUpperCase(),to=pjqTo(j,J.same),near=J.near.every(x=>x.k==='to')?`${to.replace(/^for this trip$/,'to the same place')}, sent from elsewhere`:J.near.some(x=>x.k==='to')?'close by, or sent from elsewhere':'close by';
 const parts=[['own',J.own,`for ${no}${o.map?', not in this job yet':''}`],['same',J.same,to],['near',J.near,near]].filter(p=>p[1].length);let html='';if(!o.shut&&parts[0]&&parts[0][0]==='near')html=`<div class="qt-pjq-h"><b>No quotation ${esc(to)} yet</b>${(o.more||{}).near?o.button:''}</div>`;
 parts.forEach(([k,L,say],i)=>{const first=!i&&k!=='near'&&!o.shut,open=first||(o.more||{})[k];
  if(first)html+=pjqHtml(j.project,L,o.button,o.canUse||L.some(x=>x.st==='valid'),{...o,say,sub:k==='same'&&no?`None of them is for ${no}`:'',others:k!=='own'});
  else html+=`<div class="qt-pjq-more"><button type="button" data-pjq-more="${k}" aria-expanded="${!!open}">${esc(`${i?L.length+' more':pjqMany(L.length)} ${say}${k==='same'&&J.own.length?', other projects':''}`)} <span aria-hidden="true">${open?'▾':'▸'}</span></button>${open?pjqHtml('',L,'',true,{...o,bare:true,others:true}):''}</div>`});
 return html}
function pjqHtml(v,L,button,canUse,o){const rows=o?.others&&L.length>7?L.slice(0,5).map(x=>x.later?{...x,...window.BMJobLorryPick.priced(x.r)}:x):L.slice(0,12);   // a route quoted often: the five newest
 const st=x=>x.st==='expired'?`<em class="end">ended ${esc(fmtDay(x.r.validUntil)||'')}</em>`:x.st==='future'?`<em>from ${esc(fmtDay(x.r.validFrom)||'')}</em>`:x.r.validUntil?`valid until ${esc(fmtDay(x.r.validUntil)||'')}`:'valid';
 return `${o?.bare?'':`<div class="qt-pjq-h"><b>${pjqMany(L.length)} ${esc(o?.say||'for '+v.toUpperCase())}${o?.sub?`<small>${esc(o.sub)}</small>`:''}</b>${canUse?button:'<span>None is valid today. Ask the supplier for a new one.</span>'}</div>`}<ul>${rows.map(x=>`<li><b>${esc(x.r.supplier||'')}${o?.others&&pjqNo(x.r)?`<i class="pj">${esc(pjqNo(x.r))}</i>`:''}</b><span>${esc(x.r.origin||'')} → ${esc(x.r.destination||'')}${o?.others&&x.say&&x.k!=='trip'?`<i class="why">${esc(x.say)}</i>`:''}${x.r.also?`<i class="why">also ${esc(x.r.also.slice(0,3).join('; '))}${x.r.also.length>3?` and ${x.r.also.length-3} more`:''}</i>`:''}</span><strong>${x.total?'RM '+MONEY(x.total)+(x.hi-x.total>.005?`<em class="by">to ${MONEY(x.hi)}, by load</em>`:''):x.fx.length?`<em class="fx">needs the ${esc(x.fx.join(', '))} rate</em>`:'no total'}${window.BMJobLorryPick.paperOf(x.r)?`<em class="fx">their paper: ${MONEY(window.BMJobLorryPick.paperOf(x.r))}</em>`:''}</strong><small>${esc(x.r.recordNo||'')}, ${st(x)}${window.BMJobLorryPick.twinNo?.(x.r)?`, same as ${esc(window.BMJobLorryPick.twinNo(x.r))}`:''}</small><span class="go">${o?.map?`<button type="button" class="qt-link" data-pjq-map="${esc(x.r.id)}">Put in this job</button>`:''}<button type="button" class="qt-link" data-pjq-open="${esc(x.r.id)}">Open</button>${(x.r.files||[]).length?`<a class="qt-link" href="/api/quote-records/files/record/${esc(x.r.paperId||x.r.id)}/${x.r.files[0].sha}" target="_blank" rel="noopener">View document</a>`:''}</span></li>`).join('')}</ul>${L.length>rows.length?`<small>${L.length-rows.length} more in Quote Data</small>`:''}`}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-pjq-open]');if(b)qsOpenQuote('qr:'+b.dataset.pjqOpen);const l=e.target.closest?.('#qxPjq [data-lb-open]');if(l)qsOpenQuote('qr:'+l.dataset.lbOpen)});
/* 1D47 (asked) · a job by road: its hauliers' prices as a table (lorry_board.js): a line for each lorry, a column for each haulier. The lorries ticked are the rows of the job */
/** 1D48: does a quotation go the way of this job: from the same place and to the same place. "Johor Bahru to Kuantan" never stands beside "Subang to Kuantan" */
const oneEnd=(a,b)=>{const F=window.BMQuoteFind;a=String(a||'').trim();b=String(b||'').trim();return !a||!b||samePlace(a,b)||!!F&&(F.ours(a)&&F.ours(b)||F.place(a,b)===3)};
const lbGoes=(j,r)=>{const F=window.BMQuoteFind,C=window.BMQuoteCalc,d=String(j.destination||'').trim(),two=C&&C.yard&&String(j.origin||'').trim()&&String(r.origin||'').trim()&&(C.yard(j.origin)!==C.yard(r.origin)||!C.yard(j.origin)&&C.apart(j.origin,r.origin));return !two&&oneEnd(j.origin,r.origin)&&(oneEnd(d,r.destination)||!!F&&(F.of({origin:'',destination:d,project:''},r)||{n:0}).n>=60)};
function lbBuild(j,J){const LP=window.BMJobLorryPick,LB=window.BMLorryBoard;if(QS.dir!=='Local'||!LB||!window.BMLocalQuotes)return null;const road=x=>x.r.mode==='Land'||!x.r.mode,live=L=>L.filter(x=>x.st==='valid'&&road(x)),mine=live(J.own).filter(x=>lbGoes(j,x.r)),has=new Set(mine.map(x=>LP.normSup(x.r.supplier))),over=J.own.filter(x=>x.st!=='valid'&&road(x)&&!has.has(LP.normSup(x.r.supplier))&&lbGoes(j,x.r)).slice(0,12),own=[...mine,...over],same=live(J.same).filter(x=>QS.nearOn||oneEnd(j.origin,x.r.origin)),near=[...live(J.same).filter(x=>!same.includes(x)),...live(J.near)],st=QS.lb||(QS.lb={k:'',lorries:new Map(),off:new Set(),more:false});
 const hand=exRecs().filter(x=>road(x)&&!own.includes(x)&&!own.some(y=>y.r===x.r)),first=[...(own.length?own:same.filter(x=>!hand.some(y=>y.r===x.r))),...hand],rest=(own.length?[...same,...near]:near).filter(x=>!hand.some(y=>y.r===x.r));if(!first.length)return null;const L=(st.more?[...first,...rest]:first).map(x=>({r:x.r,say:first===own&&own.includes(x)?(j.project&&window.BMProject&&!BMProject.same(x.r.project,j.project)&&pjqNo(x.r)?`quoted for ${pjqNo(x.r)}`:''):[pjqNo(x.r)&&!(own.length&&own.includes(x))?`quoted for ${pjqNo(x.r)}`:'',x.k==='trip'?'':x.say||'',oneEnd(j.origin,x.r.origin)?'':'from '+x.r.origin].filter(Boolean).join(', ')}));
 const M=LB.build(L,{normSup:LP.normSup});if(!M.rows.length)return null;const R=lbSides(),B=R.length?LB.join([{id:'',B:M},...R]):M;   // 1D59: the other routes of the project, each with its own prices
 const gone=B.sups.filter(s=>s.papers.every(p=>qsNotNow(p.r))),k=[window.BMProject?BMProject.key(j.project):qsNorm(j.project),qsNorm(j.destination),own.length?'own':'same',QS.old||''].join('|');
 if(st.k!==k){st.k=k;mvReset();st.lorries=new Map();st.off=new Set(gone.map(s=>s.key));st.asked=false;const W=st.want||LP.wantNow(),hit=W.load&&M.rows.find(r=>r.k===W.load||Object.values(r.cells).some(c=>[c,...c.more].some(x=>x.w.raw===W.load)));if(hit){st.want=W;st.lorries.set(hit.k,LB.many(hit,lbTrips()));if(W.ids.length){const on=new Set(B.sups.filter(s=>s.papers.some(p=>W.ids.includes(p.r.id)||W.ids.includes(LP.paperId(p.r.id)))).map(s=>s.key));if(on.size)for(const s of B.sups)if(!on.has(s.key))st.off.add(s.key)}}else if(M.rows.length===1)st.lorries.set(M.rows[0].k,LB.many(M.rows[0],lbTrips()))}
 const live1=new Set(R.filter(p=>p.on).map(p=>p.id));for(const x of [...st.lorries.keys()])if(!B.rows.some(r=>r.k===x&&(!r.rt||live1.has(r.rt))))st.lorries.delete(x);if(!R.some(p=>p.id===st.rt))st.rt='';st.via=window.BMJobStops?BMJobStops.count(QS.via):null;st.B=B;return {B,st,rest:rest.length,own:own.length>0,gone,side:R.find(p=>p.id===st.rt)||null,many:R.length>0}}
/* 1D59 (asked) · another route of the project ticked beside the job's own one: its lorry has the price of that route, from its start to its end, and a row of its own. The table shows one
   route at a time (the one clicked in the list), so it does not get longer */
const sideKept=new WeakMap();
function sideBoard(ids,no){const LP=window.BMJobLorryPick,LB=window.BMLorryBoard,all=LP&&LP.records?LP.records():[];if(!LB||!window.BMLocalQuotes||!ids||!ids.length||!all.length)return null;const had=sideKept.get(ids);if(had&&had.all===all)return had.B;
 const on=new Set(ids),B=LB.build(all.filter(r=>on.has(r.id)&&(r.mode==='Land'||!r.mode)).map(r=>({r,say:''})),{normSup:LP.normSup,beside:LP.projectTrips(((all.find(r=>on.has(r.id))||{}).project)||'').map(x=>x.r).filter(r=>r.mode==='Land'||!r.mode)});sideKept.set(ids,{all,B});return B}
const sidePart=(w,V)=>{const B=sideBoard(w.ids);return B&&B.rows.length?{id:w.id,B,title:l=>BMJobStops.title(w,w.v>=0?V[w.v].kind:w.kind,l),way:`${w.origin} \u2192 ${w.destination}`,on:w.v>=0,w}:null};
function lbSides(){if(!viaCfg||!window.BMJobStops)return [];const S=BMJobStops.state(viaCfg);return S.W.filter(w=>w.is==='stop').map(w=>sidePart(w,S.V)).filter(Boolean)}
const sideFrom=B=>{const P=B?B.rows.flatMap(r=>Object.values(r.cells).map(c=>c.rate)).filter(v=>v>0):[];return P.length?`${P.length>1?'from ':''}RM ${MONEY(Math.min(...P))}, ${B.sups.length} supplier${B.sups.length===1?'':'s'}`:''};
const lbTrips=()=>{const n=parseInt(String($('#qtBTrips')?.value||'').replace(/[^\d]/g,''),10);return n>0?Math.min(n,999):1},lbDoc=r=>(r.files||[]).length?`<a href="/api/quote-records/files/record/${esc(window.BMJobLorryPick.paperId(r.id))}/${r.files[0].sha}" target="_blank" rel="noopener" title="${esc(r.files[0].name)}">View document</a>`:'',lbWhen=r=>r.future?`starts ${fmtDay(r.validFrom)}`:qsEnded(r)?r.validUntil?`ended ${fmtDay(r.validUntil)}`:'ended':r.validUntil?`valid until ${fmtDay(r.validUntil)}`:'valid, no end date';
/** 1D49 · an ended quotation is there to look at, unticked. Ticked all the same, the line above the table says what to ask */
const qsEnded=r=>r.state==='Expired',qsNotNow=r=>qsEnded(r)||!!r.future,endedNote=(all,used)=>used.length?`${used.map(r=>`${r.recordNo} of ${r.supplier}`).join(' and ')} ${used.length>1?'have':'has'} ended. Ask if the price still stands.`:all?'None of these quotations is valid today. Tick one to use its old price all the same, or ask the supplier for a new one.':'';
function lbHtml(X,j){if(X.side)return BMLorryBoard.html(X.B,X.st,{esc,money:MONEY,doc:lbDoc,when:lbWhen,open:true,ended:qsEnded,trips:lbTrips(),max:BMJobLorryPick.MAX,rt:X.side.id,title:'Lorry prices',sub:X.side.way});
 const no=pjqNo({project:j.project}),st=X.st,more=X.rest?`<button type="button" class="lb-a" data-lb-more>${st.more?'Hide the other quotations':`Show ${X.rest} more quotation${X.rest===1?'':'s'} to the same place or close by`}</button>`:'';
 return BMLorryBoard.html(X.B,st,{esc,money:MONEY,doc:lbDoc,when:lbWhen,open:true,ended:qsEnded,note:endedNote(X.gone.length===X.B.sups.length,X.st.lorries.size?X.gone.filter(s=>BMLorryBoard.using(X.B,X.st,BMJobLorryPick.MAX).includes(s)).map(s=>s.papers[0].r).filter(qsEnded):[]),trips:lbTrips(),max:BMJobLorryPick.MAX,title:X.own&&QS.old?`Lorry prices of ${QS.old}${no?', for '+no:''}`:X.own&&no?`Lorry prices for ${no}`:`Lorry prices ${j.destination?'to '+j.destination:'for this job'}`,sub:!X.own&&no?`No quotation is for ${no} itself`:X.many?`${j.origin} \u2192 ${j.destination}`:''})+`<div class="lb-f">${more}<button type="button" class="lb-a" data-lb-other aria-expanded="${!!st.other}">${st.other?'Hide the other fields':'Another lorry, supplier or fee'}</button></div>`}
/** the table is the choice itself: what is ticked is in the job, nothing else to click */
function lbTake(X){const LP=window.BMJobLorryPick;document.querySelector('.qs-wrap')?.classList.toggle('lb-on',!!X);document.querySelector('.qs-wrap')?.classList.toggle('lb-other',!!(X&&X.st.other));if(!X){if(QS.lbOn){QS.lbOn=false;LP.setBoard(null)}return}
 const was=QS.lbOn;QS.lbOn=true;LP.setBoard({chosen:()=>BMLorryBoard.chosen(X.B,X.st,{trips:lbTrips(),max:LP.MAX,today:qtToday(),paper:LP.paperId,lineAt:LP.lineAt}),off:k=>{if(!X.st.off.has(k)){lbDrop(X.st,k);setTimeout(()=>qsShowQ&&qsShowQ(),0)}}},was&&QS.lbSay===(QS.lbSay=[X.st.k,[...X.st.lorries].join(),[...X.st.off].join(),lbTrips(),X.st.more,JSON.stringify(X.st.via||'')].join('|')))}
let qsShowQ=null;
/* 1D60 (asked) · a fee on two rows: the user puts it on one, in the table of Start a job (export, import, local alike). fee_moves.js */
function mvNow(by){const M=QS.mv||(QS.mv=window.BMFeeMoves?BMFeeMoves.fresh():null);if(M&&M.by!==by){M.by=by;M.pick=null}return M}
function mvReset(){QS.mv=null;window.BMJobLorryPick?.setMoves?.([])}
/* 1D61 (asked) · one layout for every job. The quotations of the project come up by themselves; one that is not there is found by a few words and put into the same table */
const exKey=()=>{const j=pjqJob();return QS.dir+'|'+(window.BMProject?BMProject.key(j.project):qsNorm(j.project))};
const exIds=()=>{const k=exKey();if(!QS.ex||QS.ex.k!==k)QS.ex={k,ids:new Set()};return QS.ex.ids};
function exRecs(){const LP=window.BMJobLorryPick,I=exIds();if(!I.size||!LP)return [];return LP.records().filter(r=>I.has(r.id)).map(r=>({...LP.priced(r),k:'hand',say:`${r.origin||''} \u2192 ${r.destination||''}`}))}
const fqWay=r=>{const LP=window.BMJobLorryPick;return QS.dir==='Local'?r.mode==='Land'||!r.mode:!LP.jobWay(r)||LP.jobWay(r)===QS.dir};
function findShow(){const q=$('#qtBQuotes'),LP=window.BMJobLorryPick;if(!q||!LP)return;let el=$('#qsFind');if(!el){el=document.createElement('div');el.id='qsFind';el.className='qt-dupe qt-pjq fq';($('#qsSheet')||q).after(el);
  el.addEventListener('input',e=>{if(e.target.id==='fqText'){QS.fq=e.target.value;fqList()}});
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const d=b.dataset;if(d.fqOpen!==undefined){QS.fqOn=!QS.fqOn;QS.fq='';findShow();$('#fqText')?.focus();return}if(d.fqLook){qsOpenQuote('qr:'+LP.paperId(d.fqLook));return}if(!d.fqPut)return;const I=exIds(),id=d.fqPut,at=QS.qb&&QS.qb.on&&QS.qb.ids.includes(id);
   if(I.has(id)||at&&LP.taken(id)){I.delete(id);LP.setWhole([],[id])}else{I.add(id);const rec=LP.records().find(r=>r.id===id);if(QS.dir!=='Local'){const same=LP.records().filter(r=>r.id!==id&&LP.taken(r.id)&&LP.normSup(r.supplier)===LP.normSup(rec.supplier)).map(r=>r.id);LP.setWhole([id],same)}else if(QS.lb)QS.lb.off.delete(LP.normSup(rec.supplier))}
   qsShowQ&&qsShowQ();qsFootText();el.querySelector(`[data-fq-put="${CSS.escape(id)}"]`)?.focus({preventScroll:true})})}
 const j=pjqJob(),board=!!(QS.lbOn||QS.qb&&QS.qb.on),no=j.project?pjqNo({project:j.project}):'',near=!q.hidden&&!board,say=board?'':near?'':!j.project&&!(QS.dir==='Import'?j.origin:j.destination)&&!j.customer&&!j.site?'<p class="lb-no"><b>Type the project number.</b> Its quotations in Quote Data come up here by themselves.</p>':`<p class="lb-no">${QS.fill&&(QS.fill.none||QS.fill.other)?'':`<b>${esc(no?`No ${QS.dir} quotation of ${no} goes to this place.`:'No quotation to this place yet.')}</b> `}When it is saved in Quote Data, it comes up here by itself.</p>`;
 const k=[board,say,!!QS.fqOn].join('|');if(el._k!==k||!el.childElementCount){el._k=k;el.innerHTML=`${say}<div class="fq-h"><button type="button" class="fq-b" data-fq-open aria-expanded="${!!QS.fqOn}">${QS.fqOn?'Close':'Find another quotation'}</button>${QS.fqOn?`<input id="fqText" type="search" value="${esc(QS.fq||'')}" placeholder="Supplier, place, project or quotation no." aria-label="Find a quotation" autocomplete="off">`:''}</div><div id="fqList"></div>`}
 el.classList.toggle('slim',board&&!QS.fqOn);fqList()}
function fqList(){const box=$('#fqList'),LP=window.BMJobLorryPick;if(!box||!LP)return;const t=String(QS.fq||'').trim();if(!QS.fqOn||t.length<2){box.innerHTML='';return}const all=LP.search(t,fqWay),L=all.slice(0,8),I=exIds();
 box.innerHTML=!L.length?`<p class="lb-no">No ${esc(QS.dir)} quotation with these words.</p>`:`<ul>${L.map(x=>{const r=x.r,on=I.has(r.id)||QS.lbOn&&QS.lb.B&&QS.lb.B.sups.some(s=>s.papers.some(p=>p.r===r))||QS.qb&&QS.qb.on&&QS.qb.ids.includes(r.id)&&LP.taken(r.id);return `<li><div><b lang="en">${esc(r.supplier||'')}</b><small><button type="button" class="lb-a" data-fq-look="${esc(r.id)}">${esc(r.recordNo||'Open')}</button> ${esc([pjqNo(r),`${r.origin||''} \u2192 ${r.destination||''}`].filter(Boolean).join(', '))}</small></div><span>${x.total?'RM '+MONEY(x.total):''}<small${qsEnded(r)?' class="end"':''}>${esc(lbWhen(r))}</small></span>${on&&!I.has(r.id)&&QS.dir==='Local'?'<em>In the table</em>':`<button type="button" class="fq-b" data-fq-put="${esc(r.id)}">${on?'Take it out':'Put it in'}</button>`}</li>`}).join('')}</ul>${all.length>L.length?`<p class="lb-no">${all.length-L.length} more. Type another word.</p>`:''}`}
/** the worksheet of a Local job as it will be: every lorry ticked, of every route, under one another */
function sheetShow(){sheetDraw();findShow()}
function sheetDraw(){let el=$('#qsSheet');const LP=window.BMJobLorryPick,q=$('#qtBQuotes');if(!q||!window.BMFeeMoves)return;if(!el){el=document.createElement('div');el.id='qsSheet';el.className='qt-dupe qt-pjq is-lb';q.after(el)}
 const lp=QS.dir==='Local'&&QS.lbOn&&QS.lb&&QS.lb.lorries.size?LP.chosen():null,html=lp?BMFeeMoves.sheet(lp,mvNow('lorry'),{esc,money:MONEY}):'';el.hidden=!html;if(el._h!==html){el._h=html;el.innerHTML=html}}
function mvGo(say,at){const M=QS.mv;if(!M)return;window.BMJobLorryPick.setMoves(M.moves);qsShowQ&&qsShowQ();qsFootText();if(say)toast(say);if(at)document.querySelector('.qs-wrap '+at)?.focus({preventScroll:true})}
{const inTable=e=>QS.mv&&QS.mv.on&&e.target.closest?.('.qs-wrap .mv-on [data-mv-row]'),spot=e=>{const tr=inTable(e);if(!tr)return null;const c=e.target.closest('[data-mv]'),n=e.target.closest('[data-mv-name]');return {row:tr.dataset.mvRow,id:c?c.dataset.mv:'',name:!!n,said:c?`${tr.querySelector('th b')?.textContent||''}, ${c.querySelector('.lb-who')?.textContent||''} ${c.querySelector('b')?.textContent||''}`:''}};
 const go=(e,s)=>{e.preventDefault();e.stopPropagation();mvGo(BMFeeMoves.click(QS.mv,s),s.id?`[data-mv="${CSS.escape(s.id)}"]`:'')};
 document.addEventListener('click',e=>{const b=e.target.closest?.('.qs-wrap [data-mv-do]');if(b&&QS.mv){BMFeeMoves.act(QS.mv,b.dataset.mvDo);mvGo('','[data-mv-do]');return}if(e.target.closest?.('button,a,input,label'))return;const s=spot(e);if(s)go(e,s)});
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&QS.mv&&QS.mv.pick&&document.querySelector('.qs-wrap .mv-on')){e.preventDefault();e.stopPropagation();BMFeeMoves.act(QS.mv,'drop');mvGo('');return}if(e.key!=='Enter'&&e.key!==' '||!e.target.matches?.('[data-mv],[data-mv-name]'))return;const s=spot(e);if(s)go(e,s)},true);
 document.addEventListener('dragstart',e=>{const s=spot(e);if(!s||!s.id)return;QS.mv.pick=null;BMFeeMoves.click(QS.mv,s);e.dataTransfer.effectAllowed='move';e.dataTransfer.setData('text/plain',s.said)});
 document.addEventListener('dragover',e=>{const tr=inTable(e);if(!tr||!QS.mv.pick)return;e.preventDefault();document.querySelectorAll('.mv-over').forEach(x=>x!==tr&&x.classList.remove('mv-over'));tr.classList.add('mv-over')});
 document.addEventListener('drop',e=>{const s=spot(e);if(!s||!QS.mv.pick)return;go(e,s)});
 document.addEventListener('dragend',()=>{if(QS.mv&&QS.mv.on&&QS.mv.pick){QS.mv.pick=null;mvGo('')}})}
/* 1D48 (asked) · an export or an import job: the quotations of its project as one table (quote_board.js), what is ticked is in the job. Those of the project are ticked to begin
   with (more than a job can have: the lowest); quotations of another project to the same place are there to tick */
function qbShow(el,j,J){const LP=window.BMJobLorryPick,QB=window.BMQuoteBoard,wrap=document.querySelector('.qs-wrap'),stop=()=>{if(QS.qb&&QS.qb.on){const drop=QS.qb.ids;QS.qb=null;wrap?.classList.remove('lb-on','lb-other');LP.setWhole([],drop)}el.classList.remove('is-lb');return false};
 if(!LP||!LP.preview||!QB||QS.dir==='Local')return stop();if(QS.qb&&QS.qb.busy)return true;
 // the project's quotations count when they go the way of this job: its lorries to Kulim are nothing for an export to Semarang. 1D49: a shipment to Sabah is an Export job; those that have ended stand beside them, unticked
 const fits=r=>{const w=LP.jobWay(r);return !w||w===QS.dir},far=QS.dir==='Import'?['origin','destination']:['destination','origin'],F=window.BMQuoteFind,goes=r=>{const a=String(j[far[0]]||'').trim();return (!a||oneEnd(a,r[far[0]])||!!F&&(F.of({origin:QS.dir==='Import'?a:'',destination:QS.dir==='Import'?'':a,project:''},r)||{n:0}).n>=60)&&(r.mode!=='Land'||oneEnd(j[far[1]],r[far[1]]))},
  sup=x=>LP.normSup(x.r.supplier),pk=x=>window.BMProject?BMProject.key(x.r.project):String(x.r.project||''),one=L=>{const seen=new Set();return L.filter(x=>!seen.has(sup(x))&&seen.add(sup(x)))},jo={...j,project:QS.old||j.project};
 const now0=J.own.some(x=>x.st==='valid'&&fits(x.r))?LP.boardPick(jo,J,fits):[],now=!j.destination&&!j.origin||now0.some(x=>goes(x.r))?now0:[],over=LP.boardOver(J,now,r=>fits(r)&&goes(r)),twin=J.own.filter(x=>x.st==='valid'&&fits(x.r)&&goes(x.r)&&!now.includes(x)&&!now.some(y=>y.r===x.r)&&!LP.twinNo(x.r)),hand=exRecs(),own=now.length+over.length>0,had=pjqAll(J).filter(x=>LP.taken(x.r.id)),
  to=one(LP.boardPick(j,{...J,own:[],same:J.same.filter(x=>(QS.nearOn||oneEnd(j.origin,x.r.origin))&&fits(x.r))}));
 // the project's own; without one, those of the project most suppliers quoted. The other suppliers wait behind "Show 5 more suppliers"
 const lead=to[0]?pk(to[0]):'',some=[...(own?[...now,...twin,...over]:to.filter(x=>QS.nearOn||pk(x)===lead)),...had,...hand],mine=some.filter((x,i)=>some.findIndex(y=>y.r===x.r)===i),others=to.filter(x=>!mine.some(y=>sup(y)===sup(x))),L=(QS.qb&&QS.qb.more?[...mine,...others]:mine).slice(0,12);if(!L.length)return stop();
 const k=[window.BMProject?BMProject.key(j.project):qsNorm(j.project),qsNorm(j.destination),QS.dir,own?'own':'same',QS.old||''].join('|'),fresh=!QS.qb||QS.qb.k!==k,was=QS.qb?QS.qb.ids:[];
 if(fresh)mvReset();
 if(fresh)QS.qb={k,open:new Set(),other:!!(QS.qb&&QS.qb.other),more:false,asked:false,ids:[]};const st=QS.qb;st.busy=true;
 const at=new Map(L.map((x,i)=>[x.r.id,i])),uniq=V=>{const seen=new Set();return V.slice().sort((a,b)=>LP.taken(b.r.id)-LP.taken(a.r.id)||at.get(a.r.id)-at.get(b.r.id)).filter(w=>!seen.has(LP.normSup(w.r.supplier))&&seen.add(LP.normSup(w.r.supplier)))};st.uniq=uniq;   // 1D61: two quotations of one supplier stand beside each other, one of them is in the job
 try{LP.update({project:j.project,origin:j.origin,destination:j.destination,customer:j.customer,site:j.site});const ids=L.map(x=>x.r.id);LP.fitLoad(ids);let P=LP.preview(ids);if(!P||!P.W.length){st.busy=false;return stop()}
  // another load chosen (LCL, not 40HC): those that have a price for it
  if(!fresh&&st.load!==P.load&&(own||had.length)){LP.setWhole(uniq(P.W.filter(w=>!w.off&&(!qsNotNow(w.r)||LP.taken(w.r.id)))).map(w=>w.r.id),ids);P=LP.preview(ids)}
  if(fresh&&!had.length){const best=uniq(P.W.filter(w=>!w.off&&!qsNotNow(w.r))).sort((a,b)=>a.off-b.off||(a.gap||[]).length-(b.gap||[]).length||(a.e.total||1e12)-(b.e.total||1e12)).slice(0,LP.MAX).map(w=>w.r.id);LP.setWhole(own?best:[],was);P=LP.preview(ids)}
  st.load=P.load;st.ids=P.W.map(w=>w.r.id);st.on=true;const no=pjqNo({project:j.project}),near=new Map(L.map(x=>[x.r.id,x.k&&x.k!=='trip'&&x.k!=='project'&&x.say||''])),C=window.BMQuoteCalc;
  el.hidden=false;el.classList.add('is-lb');el.innerHTML=QB.html(P,{esc,money:MONEY,on:id=>LP.taken(id),mv:mvNow(LP.rowsBy()),max:LP.MAX,title:own&&QS.old?`Quotations of ${QS.old}${no?', for '+no:''}`:own?`Quotations for ${no}`:`Quotations ${pjqTo(j,J.same)}`,ended:qsEnded,note:endedNote(P.W.every(w=>qsNotNow(w.r)),P.W.filter(w=>qsEnded(w.r)&&LP.taken(w.r.id)).map(w=>w.r)),sub:own||!no?'':`None of them is for ${no} itself.`,bars:P.bars+(P.measured?'<p class="lqp-warn">Type the CBM and the weight above: these prices are by the CBM or the weight.</p>':''),by:LP.rowsBy(),open:st.open,load:P.load,what:P.load&&P.load!=='OTHER'&&C?(P.many&&P.many.what==='conts'&&!P.load.includes('+')?`${P.many.n} x ${C.loadName(P.load)}`:[C.loadName(P.load,true),P.words].filter(Boolean).join(', ')):P.words,doc:lbDoc,when:lbWhen,say:r=>[j.project&&window.BMProject&&BMProject.same(r.project,j.project)?'':pjqNo(r)?`quoted for ${pjqNo(r)}`:'',near.get(r.id)].filter(Boolean).join(', ')})
   +`<div class="lb-f">${st.ids.length>1?`<button type="button" class="lb-a" data-qb-all="${st.ids.some(i=>LP.taken(i))?0:1}">${st.ids.some(i=>LP.taken(i))?'Untick all':'Tick all'}</button>`:''}${others.length?`<button type="button" class="lb-a" data-qb-wide>${st.more?'Hide the other suppliers':`Show ${others.length} more supplier${others.length===1?'':'s'} to the same place`}</button>`:''}<button type="button" class="lb-a" data-qb-other aria-expanded="${!!st.other}">${st.other?'Hide the other fields':'Add a supplier, equipment or other fees'}</button></div>`;
  LP.only(st.ids);wrap?.classList.add('lb-on');wrap?.classList.toggle('lb-other',!!st.other);return true}finally{st.busy=false}}
function qbTick(e){const c=e.target.closest('[data-qb-on]');if(!c||!QS.qb)return;const LP=window.BMJobLorryPick,id=c.dataset.qbOn,n=QS.qb.ids.filter(i=>LP.taken(i)).length;if(c.checked&&n>=LP.MAX&&!QS.qb.ids.some(i=>i!==id&&LP.taken(i)&&LP.normSup((LP.records().find(r=>r.id===i)||{}).supplier)===LP.normSup((LP.records().find(r=>r.id===id)||{}).supplier))){c.checked=false;return toast(`A job compares up to ${LP.MAX} suppliers. Untick one of them first.`)}
 const rec=LP.records().find(r=>r.id===id),same=c.checked&&rec?QS.qb.ids.filter(i=>i!==id&&LP.taken(i)&&LP.normSup((LP.records().find(r=>r.id===i)||{}).supplier)===LP.normSup(rec.supplier)):[];if(same.length)toast(`${rec.supplier}: ${rec.recordNo} is used now, not ${same.map(i=>(LP.records().find(r=>r.id===i)||{}).recordNo).join(', ')}`);
 LP.setWhole(c.checked?[id]:[],c.checked?same:[id]);qsShowQ&&qsShowQ();qsFootText();document.querySelector(`#qtBQuotes [data-qb-on="${CSS.escape(id)}"]`)?.focus({preventScroll:true})}
function qbClick(e){const b=e.target.closest('button'),d=b&&b.dataset,st=QS.qb;if(!d||!st||!st.on)return false;let at='';const LP=window.BMJobLorryPick;
 if(d.qbRow!==undefined){st.open.has(d.qbRow)?st.open.delete(d.qbRow):st.open.add(d.qbRow);at=`[data-qb-row="${CSS.escape(d.qbRow)}"]`}
 else if(d.qbWide!==undefined){st.more=!st.more;at='[data-qb-wide]'}else if(d.qbOther!==undefined){st.other=!st.other;at='[data-qb-other]'}else if(d.qbAll!==undefined){LP.setWhole(d.qbAll==='1'?st.uniq(LP.preview(st.ids).W.filter(w=>!w.off&&!qsNotNow(w.r))).slice(0,LP.MAX).map(w=>w.r.id):[],st.ids);at='[data-qb-all]'}
 else if(d.lbOpen!==undefined){qsOpenQuote('qr:'+LP.paperId(d.lbOpen));return true}else return false;
 qsShowQ&&qsShowQ();qsFootText();document.querySelector('#qtBQuotes '+at)?.focus({preventScroll:true});return true}
/** a haulier left out: those beyond the most a job can have do not take its place by themselves */
function lbDrop(st,k){const LB=window.BMLorryBoard;if(st.B&&st.lorries.size){const now=LB.using(st.B,st,BMJobLorryPick.MAX);for(const s of LB.going(st.B,st))if(!now.includes(s))st.off.add(s.key)}st.off.add(k)}
/** a lorry of another route ticked: the route is in the job too */
function sideTick(K){const st=QS.lb;if(!viaCfg||!st)return;for(const w of BMJobStops.state(viaCfg).W)if(w.is==='stop'&&w.v<0&&QS.via.length<8&&K.some(k=>k.startsWith(w.id+'|')&&st.lorries.has(k)))QS.via=[...QS.via,{kind:w.kind,place:w.place,route:true,own:true}]}
function lbClick(e){const st=QS.lb,b=e.target.closest('button,input');if(!st||!b||!b.closest('.lb,.lb-f'))return false;const d=b.dataset;let at='';
 if(d.lbLorry!==undefined){st.lorries.has(d.lbLorry)?st.lorries.delete(d.lbLorry):st.lorries.set(d.lbLorry,BMLorryBoard.many(st.B&&st.B.rows.find(r=>r.k===d.lbLorry),lbTrips()));sideTick([d.lbLorry]);at=`[data-lb-lorry="${CSS.escape(d.lbLorry)}"]`}
 else if(d.lbSup!==undefined){const LB=window.BMLorryBoard,MX=BMJobLorryPick.MAX,now=st.B&&st.lorries.size?LB.using(st.B,st,MX):null,out=now?!now.some(s=>s.key===d.lbSup):st.off.has(d.lbSup);if(out&&now&&now.length>=MX){b.checked=false;toast(`A job compares up to ${MX} suppliers. Untick one of them first.`);return true}if(out)st.off.delete(d.lbSup);else lbDrop(st,d.lbSup);at=`[data-lb-sup="${CSS.escape(d.lbSup)}"]`}
 else if(d.lbN!==undefined){st.lorries.set(d.lbN,Math.max(1,Math.min(20,(st.lorries.get(d.lbN)||1)+Number(d.d))));at=`[data-lb-n="${CSS.escape(d.lbN)}"][data-d="${d.d}"]`}
 else if(d.lbAll!==undefined){const L=[...document.querySelectorAll('#qtBQuotes [data-lb-lorry]')].map(x=>x.dataset.lbLorry);if(d.lbAll==='1'){for(const k of L)if(!st.lorries.has(k))st.lorries.set(k,BMLorryBoard.many(st.B&&st.B.rows.find(r=>r.k===k),lbTrips()));sideTick(L)}else for(const k of L)st.lorries.delete(k);at='[data-lb-all]'}
 else if(d.lbMore!==undefined){st.more=!st.more;at='[data-lb-more]'}else if(d.lbOther!==undefined){st.other=!st.other;at='[data-lb-other]'}
 else if(d.lbOpen!==undefined){qsOpenQuote('qr:'+d.lbOpen);return true}else return false;
 qsShowQ&&qsShowQ();qsFootText();document.querySelector('#qtBQuotes '+at)?.focus({preventScroll:true});return true}

/* 1D47 (asked) · the project number typed: from where to where, for whom, the term and the cargo come in by themselves, for an export, an import and a local job. From its
   quotations (the trip most suppliers quote); 1D63 (asked): never from a job. What was typed by hand stays; another number, and what was filled in for the first one goes */
const FILL_IDS={qtBOrigin:'origin',qtBDestination:'destination',qtBCustomer:'',qtBSite:'site',qtBTerm:'term',qtBCbm:'CBM',qtBWeight:'weight'};
const fillHome=id=>QS.dir==='Import'?(id==='qtBDestination'?HOME_PLACE:''):(id==='qtBOrigin'?HOME_PLACE:'');
function qsUnfill(){for(const [id,v] of Object.entries(QS.auto||{})){const i=$('#'+id);if(i&&i.value.trim()===v){i.value=fillHome(id);if(id in QS.typed)QS.typed[id]=i.value;if(id==='qtBTrips')QS.trips=''}}QS.auto={};QS.fill=null}
function qsFacts(v){const LP=window.BMJobLorryPick,C=window.BMQuoteCalc,F=window.BMQuoteFind,dirOf=LP.jobWay,local=QS.dir==='Local'&&!!LP.projectTrips,all=(local?LP.projectTrips(v):LP.projectRecs(v)).filter(x=>x.r.origin||x.r.destination),fit=all.filter(x=>!dirOf(x.r)||dirOf(x.r)===QS.dir),L0=fit,live=L0.filter(x=>x.st==='valid'),L=live.length&&!local?live:L0,ok=new Set(live.map(x=>x.r));   // 1D58: a Local job has all its routes to choose from
 const n=g=>new Set(g.filter(r=>ok.has(r)).map(r=>LP.normSup(r.supplier))).size*100+new Set(g.map(r=>LP.normSup(r.supplier))).size,G=L.length?(C&&C.tripGroups?C.tripGroups(L.map(x=>x.r)):[L.map(x=>x.r)]).map(g=>g.some(r=>ok.has(r))?g.filter(r=>ok.has(r)):g).sort((a,b)=>n(b)-n(a)):[],trips=G.map(g=>{const best=C&&C.fullest?C.fullest(g):g[0],home=g.find(r=>F&&F.ours(r.origin)&&(!local||!C||!C.yard||C.yard(r.origin)));return {g,origin:QS.dir!=='Import'&&home?HOME_PLACE:best.origin||'',destination:QS.dir==='Import'&&F&&F.ours(best.destination)?HOME_PLACE:best.destination||''}});
 return {trips,L}}
function qsFill(to){const LP=window.BMJobLorryPick,pin=$('#qtBProject');if(!pin||!LP||!LP.projectRecs||LP.age()===0)return false;const v=pin.value.trim(),key=v.length>=3?(window.BMProject?BMProject.key(v):qsNorm(v)):'';QS.auto=QS.auto||{};
 if(QS.old&&QS.oldFor!==key){QS.old='';QS.oldAsk=false}const no=QS.old||v,want=[key,QS.dir,QS.old||''].join('|');if(QS.fill&&QS.fill.k===want&&to===undefined)return false;if(!key){if(QS.fill||Object.keys(QS.auto).length){qsUnfill();fillSay();return true}return false}
 // 1D49: its quotations say what kind of job it is: PB0958 has lorry prices only, so it is a Local job. A kind clicked by hand after the number stays
 const other=qsOtherWay(no);if(other&&QS.dirHand!==key){QS.moved={no,to:other.way};qsGoDir(other.way);const i=$('#qtBProject');if(i){i._quiet=true;i.focus({preventScroll:true});i.setSelectionRange(i.value.length,i.value.length)}return false}
 const X=other?{trips:[],L:[]}:qsFacts(no);if(!X.trips.length){const was=Object.keys(QS.auto).length;if(was)qsUnfill();QS.fill={k:want,none:v,other,got:[],trips:[],from:[]};fillSay();return !!was}
 qsUnfill();const t=X.trips[to||0],g=t.g,C=window.BMQuoteCalc,one=L=>{const s=[...new Set(L.filter(Boolean).map(String))];return s.length===1?s[0]:''},who=L=>{const s=L.map(x=>String(x||'').trim()).filter(Boolean).sort((a,b)=>b.length-a.length),k=s.map(LP.normSup);return s.length&&k.every(x=>k[0].startsWith(x)||x.startsWith(k[0]))?s[0]:''},cg=g.map(r=>C?C.cargoOf(r):r.cargo||{}),got=[],put=(id,x,say)=>{const i=$('#'+id);x=String(x||'').trim();if(!i||!x)return;const cur=i.value.trim();if(cur&&cur!==fillHome(id))return;if(cur===x)return;i.value=x;if(id!=='qtBOrigin'&&id!=='qtBDestination')QS.typed[id]=x;QS.auto[id]=x;got.push(say)};
 put('qtBOrigin',t.origin,'origin');put('qtBDestination',t.destination,'destination');
 if(!QS.old&&QS.dir!=='Import')put('qtBCustomer',who(g.map(r=>r.consignee)),QS.dir==='Local'?'receiver':'customer');put('qtBTerm',one(g.map(r=>r.term)),'term');put('qtBCbm',one(cg.map(c=>c.cbm)),'CBM');put('qtBWeight',one(cg.map(c=>c.kg)),'weight');
 if(QS.dir==='Local'&&window.BMLorryBoard){put('qtBTrips',BMLorryBoard.tripsOf(g)||'','number of trips');if(QS.auto.qtBTrips)QS.trips=QS.auto.qtBTrips}   // 1D82
 QS.fill={k:want,at:to||0,other,also:alsoWay(no),got,from:g.slice(0,3).map(r=>r.recordNo).filter(Boolean),trips:X.trips.map(x=>`${x.origin} \u2192 ${x.destination}`),ways:X.trips.map(x=>({origin:x.origin,destination:x.destination,ids:x.g.map(r=>r.id)}))};fillSay();return true}
function fillSay(){viaDraw();let el=$('#qtBFill');if(!el){el=document.createElement('p');el.id='qtBFill';el.className='qt-fill';el.setAttribute('role','status');$('.qs-project')?.after(el);el.addEventListener('click',e=>{const d=e.target.closest('button')?.dataset;if(!d)return;if(d.fillTo!==undefined){qsFill(Number(d.fillTo));fillGo()}else if(d.fillWay){QS.moved=null;qsGoDir(d.fillWay)}else if(d.fillOld!==undefined){QS.oldAsk=d.fillOld==='1';if(!QS.oldAsk&&QS.old){oldGo('');return}fillSay();if(QS.oldAsk)$('#qtBOld')?.focus()}})}
 const f=QS.fill,no=v=>esc(window.BMProject?BMProject.shown(v):v),me=no($('#qtBProject')?.value||''),ask=!!f&&(!QS.old&&(f.none&&!f.other||QS.oldAsk)),k=JSON.stringify([f&&{...f},QS.old,QS.oldAsk,QS.moved,QS.dir]);if(el.dataset.k===k)return;el.dataset.k=k;el.hidden=!f;if(!f){el.innerHTML='';return}
 const and=L=>L.length<2?L.join(''):L.slice(0,-1).join(', ')+' and '+L[L.length-1],a=w=>(w==='Local'?'a ':'an ')+w,out=[];
 if(f.other)out.push(`<span class="to">${no(QS.old||$('#qtBProject')?.value||'')} has ${f.other.n===1?'a quotation':f.other.n+' quotations'} for ${a(f.other.way)} job, not for ${a(QS.dir)} one. <button type="button" data-fill-way="${f.other.way}">Make it ${a(f.other.way)} job</button></span>`);
 else if(QS.moved&&QS.moved.to===QS.dir)out.push(`<span>${no(QS.moved.no)} has ${QS.dir} quotations, so ${QS.dir} is chosen. Another kind of job? Click it above.</span>`);
 if(QS.old)out.push(`<span class="to">The prices of <b>${no(QS.old)}</b> are used for <b>${me}</b>. <button type="button" data-fill-old="0">Do not use them</button></span>`);
 if(f.got.length&&!QS.old)out.push(`<span>Filled in from ${esc(and(f.from))}: ${esc(and(f.got))}. Change any of them.</span>`);
 if(f.also&&!f.other)out.push(`<span class="to">${no(QS.old||me)} also has ${f.also.n===1?'a quotation':f.also.n+' quotations'} for ${a(f.also.way)} job. <button type="button" data-fill-way="${f.also.way}">Make it ${a(f.also.way)} job</button></span>`);
 if(f.trips.length>1&&!(QS.dir==='Local'&&window.BMJobStops))out.push(`<span class="to">${no(QS.old||me)} has ${f.trips.length} routes. Which one is this job? ${f.trips.slice(0,6).map((x,i)=>`<button type="button" data-fill-to="${i}" aria-pressed="${i===f.at}">${esc(x)}</button>`).join('')}</span>`);
 if(ask)out.push(`<label class="old"><b>${f.none?`${me} has no ${QS.dir} quotation yet.`:'Use the quotations of another project.'}</b> <span>Which old project goes the same way?</span><input id="qtBOld" placeholder="Old project no., e.g. PB0958" autocomplete="off"><small id="qtBOldSay" role="status"></small></label>`);
 else if(!QS.old&&!f.other)out.push('<button type="button" class="plain" data-fill-old="1">Use the quotations of another project</button>');
 el.innerHTML=out.join(' ');const i=$('#qtBOld');if(!i)return;window.BMProject&&BMProject.attach(i,{say:false,quotes:true,list:L=>L.filter(x=>!BMProject.same(x.no,$('#qtBProject')?.value))});
 let t=0;const go=last=>{const v=i.value.trim(),LP=window.BMJobLorryPick;if(!i.isConnected||v.length<3)return;if(LP.projectRecs(v).length)return oldGo(v);const s=$('#qtBOldSay');if(s)s.textContent=last?`${window.BMProject?BMProject.shown(v):v} has no quotation in Quote Data.`:''};
 i.addEventListener('input',()=>{clearTimeout(t);t=setTimeout(go,450)});i.addEventListener('change',()=>{clearTimeout(t);t=setTimeout(()=>go(true),200)});i.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();clearTimeout(t);t=setTimeout(()=>go(true),200)}})}
/** 1D49 (asked) · a new project number that goes the way of an old one: the old number is typed, and its places and its prices are there */
function oldGo(v){const pin=$('#qtBProject'),LP=window.BMJobLorryPick;if(!pin)return;const P=window.BMProject;QS.old=v?P?P.shown(v):v:'';QS.oldFor=P?P.key(pin.value):qsNorm(pin.value);QS.oldAsk=false;QS.moved=null;if(QS.old&&QS.dirHand===QS.oldFor)QS.dirHand='';
 const drop=[...(QS.qb&&QS.qb.ids||[])];if(drop.length)LP.setWhole([],drop);QS.qb=null;QS.lb=null;if(qsFill())fillGo();else qsShowQ&&qsShowQ()}
/** 1D49 · a project with no quotation and no job of the kind chosen, but with some of another kind: {way, n} */
function qsOtherWay(v){const LP=window.BMJobLorryPick,all=LP.projectRecs(v).filter(x=>x.st!=='future'),way=x=>LP.jobWay(x.r);if(all.some(x=>!way(x)||way(x)===QS.dir))return null;
 const live=all.filter(x=>x.st==='valid'),kinds=(live.length?live:all).map(way),L=kinds;if(!L.length)return null;
 const n=new Map();for(const w of L)n.set(w,(n.get(w)||0)+1);const [w,c]=[...n].sort((a,b)=>b[1]-a[1])[0];return {way:w,n:c}}
/** another kind of job: Boilermech changes sides, what was typed stays */
function qsGoDir(dir){if(QS.dir===dir)return;qsUnfill();QS.dir=dir;const o=$('#qtBOrigin'),d=$('#qtBDestination');if(o&&d&&(dir==='Import'?o:d).value.trim()===HOME_PLACE&&(dir!=='Local'||!o.value.trim())){const v=o.value;o.value=d.value;d.value=v}qtRenderBlank()}
/** 1D61: a project with quotations of this kind, and some of another kind: {way, n} */
function alsoWay(v){const LP=window.BMJobLorryPick,n=new Map();for(const x of LP.projectRecs(v)){const w=LP.jobWay(x.r);if(x.st==='valid'&&w&&w!==QS.dir)n.set(w,(n.get(w)||0)+1)}const top=[...n].sort((a,b)=>b[1]-a[1])[0];return top?{way:top[0],n:top[1]}:null}
/* 1D61 (asked) · a quotation saved in Quote Data is in Start a job at once: read again when the window opens, when a number is typed, when the page is looked at again, and when Quote
   Data says that it saved something */
function qrRead(){const LP=window.BMJobLorryPick;return LP&&LP.load?LP.load(true).catch(()=>null):Promise.resolve(null)}
const qrSign=()=>{const LP=window.BMJobLorryPick;return LP?LP.records().map(r=>[r.id,r.updatedAt,r.state].join()).join('|'):''};
async function qrAgain(){const m=$('#qtDialog'),LP=window.BMJobLorryPick;if(!LP||!LP.load)return;if(!m||m.hidden||!$('#qtBProject')){if(doc&&!$('#quoteEditor').hidden&&LP.age())pjqPaint(true);return}if(qrAgain.busy)return;qrAgain.busy=true;
 try{const was=qrSign();await qrRead();if(m.hidden||!$('#qtBProject')||qrSign()===was)return;
  const f=QS.fill,at=f&&f.trips&&f.trips[f.at];QS.fill=null;const got=qsFill();if(at&&QS.fill&&QS.fill.trips){const i=QS.fill.trips.indexOf(at);if(i>0)qsFill(i)}if(got||QS.fill)fillGo();else{fillSay();qsShowQ&&qsShowQ()}}finally{qrAgain.busy=false}}
window.addEventListener('storage',e=>{if(e.key==='bm.qr.changed')qrAgain()});
{const back=()=>{if(document.visibilityState!=='hidden'&&(window.BMJobLorryPick?.age?.()||0)>8000)qrAgain()};window.addEventListener('focus',back);document.addEventListener('visibilitychange',back);
 if(window.IntersectionObserver)new IntersectionObserver(L=>{if(L.some(x=>x.isIntersecting))back()}).observe(document.documentElement)}
/** the lists under it look again */
let qsLpShow=null;
/* 1D58 (asked) · the routes of the project and the stops on the way are one list (job_stops.js): the route of the job is ticked; another route ticked beside it is a stop, a
   pick-up or a drop-off. The worksheet gets the row for it */
let viaRedraw=null,viaCfg=null;
function viaDraw(){if(viaRedraw&&$('#qsVia'))viaRedraw()}
const endSame=(a,b,start)=>{const C=window.BMQuoteCalc;return !start&&samePlace(a,b)||!!(C&&C.sameEnd&&C.sameEnd(a,b,null,null,'','',start))};
function viaStart(){const box=$('#qsVia');viaRedraw=null;viaCfg=null;if(!box||!window.BMJobStops)return;QS.via=QS.via||[];const pj=()=>{const v=($('#qtBProject')?.value||'').trim();return v.length<3?'':window.BMProject?BMProject.key(v):qsNorm(v)};if(QS.viaFor!==undefined&&QS.viaFor!==pj())QS.via=QS.via.filter(x=>!x.route);QS.viaFor=pj();
 const cfg={esc,same:endSame,title:()=>QS.old||(window.BMProject?BMProject.shown($('#qtBProject')?.value||''):$('#qtBProject')?.value||''),routes:()=>{if(pj()!==QS.viaFor){QS.via=QS.via.filter(x=>!x.route);QS.viaFor=pj()}return QS.fill&&QS.fill.ways||[]},job:()=>({origin:($('#qtBOrigin')?.value||'').trim(),destination:($('#qtBDestination')?.value||'').trim(),at:QS.fill?QS.fill.at:-1}),
  priced:w=>w.is==='main'?!!(QS.lb&&QS.lb.B&&QS.lb.B.rows.some(r=>!r.rt)):!!(sideBoard(w.ids)||{rows:[]}).rows.length,shown:()=>QS.lb&&QS.lb.rt||'',show:id=>{if(QS.lb){QS.lb.rt=id;qsShowQ&&qsShowQ()}},
  note:(w,on)=>{const st=QS.lb,id=w.is==='main'?'':w.id,B=st&&st.B;if(!B||!QS.lbOn)return '';if(w.is==='other')return sideFrom(sideBoard(w.ids));const T=B.rows.filter(r=>(r.rt||'')===id&&st.lorries.has(r.k));if(T.length)return T.map(r=>`${st.lorries.get(r.k)>1?st.lorries.get(r.k)+' x ':''}${r.base||r.name}`).join(' + ');return on&&id&&sideBoard(w.ids)?.rows.length?'Tick its lorry below':sideFrom(id?sideBoard(w.ids):{rows:B.rows.filter(r=>!r.rt),sups:B.sups.filter(s=>!s.side)})},
  ticked:(w,on)=>{const st=QS.lb,B=sideBoard(w.ids);if(!st)return;if(!on){for(const k of [...st.lorries.keys()])if(k.startsWith(w.id+'|'))st.lorries.delete(k);st.rt='';return}if(!B||!B.rows.length)return;st.rt=w.id;if(B.rows.length===1)st.lorries.set(w.id+'|'+B.rows[0].k,BMLorryBoard.many(B.rows[0],lbTrips()))},
  main:i=>{if(QS.lb)QS.lb.rt='';qsFill(i);fillGo()},wire:i=>wireStop(i,()=>({...pjqJob(),via:QS.via})),get:()=>QS.via,set:(L,done)=>{QS.via=L;clearTimeout(qsShowQ&&qsShowQ._v);if(qsShowQ)qsShowQ._v=setTimeout(()=>qsShowQ&&qsShowQ(),done?0:350)}};
 viaCfg=cfg;viaRedraw=BMJobStops.edit(box,cfg)}
function fillGo(){qsShowQ&&qsShowQ();qsLpShow&&qsLpShow()}
function qsFirst(){const i=$('#qtBProject');if(i){i._quiet=true;i.focus({preventScroll:true})}}
function qsQuotesOn(){if(window.BMJobLorryPick)return true;   // 1D14: "Find a quote" is always at hand
 const o=($('#qtBOrigin')?.value??'Boilermech, Subang').trim(),d=($('#qtBDestination')?.value||'').trim();
 return !!(o&&d)||QS.key==='land'||!!qsItemText()||!!(window.BMJobLorryPick&&BMJobLorryPick.active())}
/** a JSON POST from the dialog (the review of a quote record) — with the session's CSRF token */
async function qsPost(url,body){if(window.BM_AUTH_READY)await window.BM_AUTH_READY;let csrf=qxCsrf();
 if(!csrf){const a=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'});if(!a.ok)throw Error('Session expired; please sign in again');csrf=(await a.json()).csrf}
 const r=await fetch(url,{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-BM-CSRF':csrf},body:JSON.stringify(body||{})});
 let j={};try{j=await r.json()}catch(_){}if(!r.ok)throw Error(r.status===403?'Only a manager or reviewer can mark a quote as reviewed':(j.error||'Not saved ('+r.status+')'));return j}
/** a quote opened where it is kept (Request › Quote records, Shipping › Lorry Quotes) */
function qsOpenQuote(key){const [src,id]=String(key||'').split('~')[0].split(':');let P=null;try{P=window.parent!==window?window.parent:null}catch(_){P=null}
 try{if(src==='qr'&&P&&P.BMRequestView&&P.BMRequestView.openQuoteRecord){P.BMRequestView.openQuoteRecord(id);return}
  if(src==='lq'&&P&&P.BMLorryView){P.BMLorryView.go({id});return}}catch(_){}
 toast(src==='qr'?'Open Quote Data › Quote records to see it':'Open Quote Data › Lorry Quotes to see it')}
async function qsLoad(){if(QS.data)return QS.data;if(!QS.loading)QS.loading=api('/scenarios').then(d=>QS.data=d).catch(()=>QS.data={scenarios:[]}).finally(()=>QS.loading=null);return QS.loading;}
function qsScenario(){return (QS.data?.scenarios||[]).find(x=>x.key===QS.key)||null;}
/** a fee that is ticked at the start: usual in the past jobs — of a Local job, those the list marks (the lorry itself) */
const qsUsual=(sc,f)=>sc.key==='local'?!!f.on:f.share>=45||sc.count<=2;
function qsPick(key){
 QS.key=key;const sc=qsScenario();QS.fees=new Set();QS.lorryOff=new Set();   // 1C87: the equipment lines typed stay when another scenario is picked
 // the suppliers ticked in the quotations and those typed stay; 1D63: no supplier of past jobs is added to them
 if(sc){sc.sections.forEach((sec,si)=>sec.fees.forEach((f,fi)=>{if(qsUsual(sc,f)&&!QX_SVC.test(f.name))QS.fees.add(si+':'+fi);}));
  if(sc.key==='lcl'&&!QS.eqRows.some(r=>/^LCL$/i.test(String(r.type).trim()))){QS.eqRows.push({qty:'1',type:'LCL',sup:''});qsEqSync()}}
 qtRenderBlank();
}
/* 1C83 · fumigation and insurance come from their own suppliers, not from the forwarders compared in the job: they are
   kept out of the comparison (doc.services) and added on top in the grand total */
const QX_SVC=/fumigat|insuran/i;
const qxSvcKind=n=>/fumigat/i.test(n)?'Fumigation':/insuran/i.test(n)?'Insurance':'Other service';
/** the suppliers of Quote Data, for the suggestions while typing (1D63: not those of the jobs) */
function qsKnownSuppliers(){const out=new Map();const add=n=>{const v=String(n||'').trim();if(v&&!out.has(v.toUpperCase()))out.set(v.toUpperCase(),v)};
 try{for(const r of window.BMJobLorryPick?BMJobLorryPick.rows():[])add(r.name)}catch(_){}
 try{for(const n of window.BMJobLorryPick&&BMJobLorryPick.allSuppliers?BMJobLorryPick.allSuppliers():[])add(n)}catch(_){}   // 1C87: every supplier of Lorry Quotes and Quote records
 return [...out.values()].sort((a,b)=>a.localeCompare(b))}
/** every fee name of the scenarios, for the suggestions while typing a fee */
function qsKnownFees(){const out=new Map();for(const sc of QS.data?.scenarios||[])for(const sec of sc.sections||[])for(const f of sec.fees||[]){const k=qsNorm(f.name);if(k&&!out.has(k))out.set(k,{name:f.name,uom:f.uom||''})}
 return [...out.values()].sort((a,b)=>a.name.localeCompare(b.name))}
/** several names typed or pasted at once ("CLS, CNC; FM Global") */
const qsSplit=v=>String(v||'').split(/[,;\n\t]+/).map(x=>x.trim()).filter(Boolean);
function qsAddSuppliers(list){let full=false;for(const v of list){if(QS.sups.some(x=>qsNorm(x)===qsNorm(v)))continue;if(QS.sups.length>=MAX_SUPPLIERS){full=true;break}QS.sups.push(v)}if(full)toast(`Up to ${MAX_SUPPLIERS} suppliers`)}
/* 1C87: every known supplier is listed to tap (1D63: those of Quote Data) — the chosen ones first, then the rest A–Z; typing above narrows the list */
const qsSupHead=()=>`${QS.sups.length} of ${MAX_SUPPLIERS} chosen · tap a name to compare it, or type a new one`;
function qsSupChips(sc){
 const lorry=new Set((QS.lpSups||[]).map(qsNorm));
 const seen=new Set(),list=[];const add=(n,grp)=>{const k=qsNorm(n);if(!k||seen.has(k))return;seen.add(k);list.push({n:String(n).trim(),k,grp})};
 QS.sups.forEach(n=>add(n,0));qsKnownSuppliers().forEach(n=>add(n,2));
 const f=qsNorm(QS.supFind||'');const shown=list.filter(x=>x.grp===0||!f||x.k.includes(f));
 const more=f&&!list.some(x=>x.k===f)?`<span class="qt-muted qs-sup-new">“${esc(String(QS.supFind).trim())}” is new — press Enter to add it.</span>`:'';
 if(!list.length)return '<span class="qt-muted">No supplier in Quote Data yet. Type the names above.</span>';
 return shown.map(x=>{const on=x.grp===0,tag=lorry.has(x.k)?'<small title="From the quotes of the route">quote</small>':'';
  return `<button type="button" class="qt-chip${on?' on':''}" data-qs-sup="${esc(x.n)}" aria-pressed="${on}" title="${on?'Chosen — click to leave out':'Click to compare'}">${on?'<i aria-hidden="true">✓</i>':''}${esc(x.n)}${tag}</button>`}).join('')+more}
/** 1C87 · the equipment lines (step 4) */
const QS_EQ_TYPES=['20GP','40GP','40HC','20GP DG','40HC DG','20FR','40FR','20OT','40OT','20RF','40RF','LCL'];
function qsEqRowsHtml(){
 const opt=r=>`<option value="">Every supplier</option>${QS.sups.map(n=>`<option value="${esc(n)}"${qsNorm(n)===qsNorm(r.sup)?' selected':''}>${esc(n)}</option>`).join('')}${r.sup&&!QS.sups.some(n=>qsNorm(n)===qsNorm(r.sup))?`<option value="${esc(r.sup)}" selected>${esc(r.sup)} (not chosen)</option>`:''}`;
 return QS.eqRows.map((r,i)=>{const bad=String(r.qty).trim()!==''&&!(Number.isInteger(Number(r.qty))&&Number(r.qty)>0);
  return `<div class="qs-row qs-eqrow${r.sup&&!QS.sups.some(n=>qsNorm(n)===qsNorm(r.sup))?' off':''}" data-i="${i}"><input class="qs-n${bad?' bad':''}" data-qs-eqf="qty" inputmode="numeric" value="${esc(r.qty)}" placeholder="1" aria-label="How many (line ${i+1})"><span class="qs-times" aria-hidden="true">×</span><input data-qs-eqf="type" value="${esc(r.type)}" placeholder="e.g. 40HC, 20GP DG" autocomplete="off" aria-label="Equipment type (line ${i+1})"><select data-qs-eqf="sup" aria-label="For which supplier (line ${i+1})">${opt(r)}</select><button type="button" class="qs-x" data-qs-eqdel="${i}" aria-label="Remove equipment line ${i+1}">×</button></div>`}).join('')||'<p class="qt-muted qs-norows">No equipment yet — add a line, or tap a type below.</p>'}
/** what the equipment comes to, per supplier when they differ */
function qsEqReadText(){const lines=QS.eqRows.filter(r=>String(r.type||'').trim());if(!lines.length)return '';
 const fmt=pl=>pl.map(x=>`${x.qty} × ${x.type}`).join(' · ');const common=qsPlanFor('');
 const own=[...new Set(lines.filter(r=>r.sup).map(r=>r.sup))].map(n=>{const pl=equipParse(qsEqText(lines.filter(r=>qsNorm(r.sup)===qsNorm(n))));
  return pl.length?`${n}${common.length?' also':' only'}: ${fmt(pl)}${QS.sups.some(x=>qsNorm(x)===qsNorm(n))?'':' (not chosen)'}`:''}).filter(Boolean);
 return [common.length?'Every supplier: '+fmt(common):own.length?'':'',...own].filter(Boolean).join(' — ')}
/** 1C87 · what is quoted, one line per type with how many (step 2) */
function qsLorryRowsHtml(item,qty){if(!QS.lorryRows.length)QS.lorryRows.push({type:'',qty:'1'});
 return QS.lorryRows.map((r,i)=>`<div class="qs-row qs-lrow${qty?'':' no-qty'}" data-i="${i}"><input data-qs-lf="type" value="${esc(r.type)}" placeholder="${esc(item.ph)}" autocomplete="off" aria-label="${esc(item.label)} (line ${i+1})">${qty?`<span class="qs-times" aria-hidden="true">×</span><input class="qs-n" data-qs-lf="qty" inputmode="numeric" value="${esc(r.qty)}" placeholder="1" aria-label="How many (line ${i+1})">`:''}<button type="button" class="qs-x" data-qs-ldel="${i}" aria-label="Remove line ${i+1}"${QS.lorryRows.length<2&&!String(r.type).trim()?' disabled':''}>×</button></div>`).join('')}
/** what the fees step lists: the scenario's usual fees by section, the fees typed here, and — on their own — fumigation
 *  and insurance (other suppliers, outside the comparison) */
function qsFeesHtml(sc){
 const secs=sc?sc.sections.map((sec,si)=>({sec,si,fees:sec.fees.map((f,fi)=>({f,fi})).filter(x=>!QX_SVC.test(x.f.name))})).filter(x=>x.fees.length):[];
 const svc=sc?sc.sections.flatMap((sec,si)=>sec.fees.map((f,fi)=>({f,si,fi})).filter(x=>QX_SVC.test(x.f.name))):[];
 const mine=QS.myFees.map((f,i)=>({f,i}));const mineSvc=mine.filter(x=>QX_SVC.test(x.f.name)),mineFee=mine.filter(x=>!QX_SVC.test(x.f.name));
 const lab=(key,f,extra)=>`<label class="qs-fee"><input type="checkbox" data-qs-fee="${key}" ${QS.fees.has(key)?'checked':''}><span>${esc(f.name)}</span>${f.uom?`<code>${esc(f.uom)}</code>`:'<code class="none">—</code>'}${extra}</label>`;
 const mineRow=x=>`<div class="qs-fee mine"><span class="qs-mine-dot" aria-hidden="true"></span><span>${esc(x.f.name)}</span>${x.f.uom?`<code>${esc(x.f.uom)}</code>`:'<code class="none">—</code>'}<button type="button" class="qs-x" data-qs-myfee-del="${x.i}" aria-label="Remove ${esc(x.f.name)}">×</button></div>`;
 const off=QS.lorryOff||new Set();
 let h=secs.map(x=>`<div class="qs-sec"><div class="qs-sec-head">${esc(x.sec.name)}</div>${x.fees.map(y=>lab(x.si+':'+y.fi,y.f,off.has(x.si+':'+y.fi)?'<em class="qs-lqtag" title="Unticked: the quotes of the route above give this rate — tick it to keep it as well">'+(sc.key==='local'?'one per lorry above':'from the quotes')+'</em>':y.f.share==null?'':`<em title="Share of past ${esc(sc.label)} jobs with this fee">${y.f.share}%</em>`)).join('')}</div>`).join('');
 if(mineFee.length)h+=`<div class="qs-sec"><div class="qs-sec-head">Your fees</div>${mineFee.map(mineRow).join('')}</div>`;
 if(svc.length||mineSvc.length)h+=`<div class="qs-sec qs-svc"><div class="qs-sec-head">Other services <span>other suppliers · not in the comparison</span></div>
   <p class="qs-svc-note">Quoted by their own supplier, not by the forwarders above — kept out of the comparison and added to every supplier's grand total.</p>
   ${svc.map(y=>lab(y.si+':'+y.fi,y.f,`<em>${y.f.share}%</em>`)).join('')}${mineSvc.map(mineRow).join('')}</div>`;
 if(!h)h=`<p class="qt-muted qs-nofees">${sc?'':'An empty worksheet: '}type the fees below — or add them later in the worksheet with + Add fee.</p>`;
 return h}
function qsFeeCount(sc){let n=0,v=0;for(const k of QS.fees){const [si,fi]=k.split(':').map(Number);const f=sc?.sections?.[si]?.fees?.[fi];if(!f)continue;if(QX_SVC.test(f.name))v++;else n++}
 for(const f of QS.myFees)if(QX_SVC.test(f.name))v++;else n++;return {n,v}}
/* 1D14 · Export, Import or (1D17) Local, said first — it changes what the boxes ask for */
function dirPick(who,dir){return `<div class="dir-pick" role="group" aria-label="Type of job">${JOB_DIRS.map(k=>`<button type="button" data-dir-pick="${who}:${k}" aria-pressed="${dir===k}"><b>${k}</b><span>${DIR_HINT[k]}</span></button>`).join('')}</div>`}
/* 1D14 · suggestions from a few letters (bm_pick.js): places (a country by its code — cn, my, sg), items quoted, customers */
function placeName(v){v=String(v||'').trim();const low=v.toLowerCase(),short={jb:'Johor Bahru',kl:'Kuala Lumpur'}[low];if(short)return short;
 // 1D21: a place typed in small letters is kept as it is written on the job and its print ("port klang" → Port Klang)
 const S=window.BMSmartSearch,big=v===low&&v.length>4&&/^[a-z][a-z .,'()\/-]*$/.test(v)?v.replace(/(^|[\s,(\/-])([a-z])/g,(m,a,b)=>a+b.toUpperCase()):v;
 if(!S||!S.countriesOf||v.length>4)return big;const c=S.countriesOf(v,true).filter(x=>x.codes.includes(low)||x.box.includes(low));return c.length===1?c[0].name:v}
/* 1D63 (asked) · what Start a job offers under its fields comes from Quote Data only, no job in it: the project numbers, the places, the customers, the items and the suppliers */
function placesUsed(side){const m=new Map();const add=(p,n)=>{p=String(p||'').trim();if(!p)return;const id=p.toUpperCase().replace(/[^A-Z0-9]+/g,' ').trim(),x=m.get(id)||{name:p,quotes:0};x.quotes+=n;m.set(id,x)};
 try{for(const p of window.BMJobLorryPick&&BMJobLorryPick.places?BMJobLorryPick.places():[])add(p.name,side?p[side]:p.o+p.d)}catch(_){}
 return [...m.values()]}
const PLACE_MEM=new Map();
function placeChoices(text,side){const S=window.BMSmartSearch,q=text.trim();const said=x=>`${x.quotes} quote${x.quotes===1?'':'s'}`;
 if(!q)return placesUsed(side).filter(x=>x.quotes).sort((a,b)=>b.quotes-a.quotes).slice(0,6).map(x=>({v:x.name,tag:said(x)}));
 const used=placesUsed(),out=used.map(x=>({v:x.name,tag:said(x),fit:S&&S.placeMatch(x.name,q,{box:true})?72:0,w:Math.min(6,x.quotes)}));
 const cs=S&&S.countriesOf?S.countriesOf(q,true):[];for(const c of cs.slice(0,3))out.push({v:c.name,sub:'Country',fit:86});
 if(q.length>=2&&window.BMPlaces&&BMPlaces.search){const k=q.toLowerCase();if(PLACE_MEM.has(k))for(const p of PLACE_MEM.get(k))out.push({v:p.name,sub:p.area||'',w:-14});
  else{PLACE_MEM.set(k,[]);BMPlaces.search(q,6).then(r=>{PLACE_MEM.set(k,r||[]);if((r||[]).length)BMPick.refresh()}).catch(()=>{})}}
 return BMPick.rank(q,out,8)}
const ITEM_WORDS=['Trailer','Lorry','Low loader','Flatbed','Prime mover','Extendable trailer','Curtain sider','Box van','Tipper','Crane','Lorry crane (HIAB)','Forklift','Container','Barge','Landing craft (LCT)','Tug & barge','Break-bulk vessel'];
function itemKeep(v){const t=String(v||'').replace(/\s+/g,' ').trim();if(!window.BMPick||t.length<2)return;BMPick.keep('items',t)}
function itemChoices(text,kind){const q=text.trim();const mine=[...BMPick.mine('items'),...(personalPresets.items||[])];
 const isBox=v=>/^(?:20|40|45)\s*(?:GP|HC|FR|OT|RF)/i.test(v)||/^LCL$/i.test(v);
 let quotes=[];try{quotes=window.BMJobLorryPick&&BMJobLorryPick.items?BMJobLorryPick.items():[]}catch(_){}
 const list=kind==='equipment'?[...QS_EQ_TYPES,...(qsScenario()?.equipment||[])]:qsItem().list.map(v=>v.replace(/^1 x /,''));
 const out=[...mine.map(v=>({v,tag:'you typed before',w:9})),...quotes.map(x=>({v:x.label,k:x.words,tag:`${x.n} supplier${x.n===1?'':'s'} quoted${x.here?' · this route':''}`,w:x.here?8:5})),
  ...(kind==='equipment'?[]:ITEM_WORDS).map(v=>({v,w:2})),...list.map(v=>({v}))];
 // what is shipped in the containers of a job is a container type; anything typed before stays
 const L=out.filter(x=>kind!=='equipment'||isBox(x.v)||x.tag==='you typed before');
 return BMPick.rank(q,q?L:[...L.filter(x=>x.tag==='you typed before').slice(0,4),...L.filter(x=>/this route/.test(x.tag||'')),...L.filter(x=>x.tag!=='you typed before')],8)}
function partyChoices(text,dir){const m=new Map(),LP=window.BMJobLorryPick,F=window.BMQuoteFind;if(dir==='Import')return [];   // who sends an import is not on the quotations
 for(const r of LP&&LP.records?LP.records():[]){const v=String(r.consignee||'').replace(/\s+/g,' ').trim(),way=LP.jobWay?LP.jobWay(r):'';if(!v||way&&way!==dir||F&&F.ours&&F.ours(v))continue;const k=v.toUpperCase(),y=m.get(k)||{v,ids:new Set()};y.ids.add(LP.paperId?LP.paperId(r.id):r.id);m.set(k,y)}
 const said=x=>`${x.ids.size} quote${x.ids.size===1?'':'s'}`,L=[...m.values()];return text.trim()?BMPick.rank(text,L.map(x=>({v:x.v,tag:said(x),w:Math.min(5,x.ids.size)})),6):L.sort((a,b)=>b.ids.size-a.ids.size).slice(0,6).map(x=>({v:x.v,tag:said(x)}))}
function wirePlace(i,side){if(!i)return;BMPick.attach(i,{items:t=>placeChoices(t,side)});i.addEventListener('change',()=>{const v=placeName(i.value);if(v!==i.value.trim()){i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}})}
/* 1D55 (asked) · a stop on the way: chosen from a list, or typed. First the places of this project's quotations, then those of the others (1D63: not of the jobs) */
function wireStop(i,job){if(!i||!window.BMPick||!window.BMJobStops)return;
 BMPick.attach(i,{free:true,items:t=>{const j=job(),q=i._all?'':t,PJ=window.BMProject,all=(window.BMJobLorryPick?.records?.()||[]).filter(r=>r.mode==='Land'&&r.direction!=='Export'&&r.direction!=='Import'),recs=all.filter(r=>j.project&&(PJ?PJ.same(r.project,j.project):r.project===j.project));
  const own=[j.origin,j.destination,...(j.via||[]).filter((x,n)=>n!==Number(i.dataset.via)).map(x=>x.place)],L=BMJobStops.choices([[recs.flatMap(r=>[r.origin,r.destination]),j.project?'in the quotations of '+String(j.project).toUpperCase():''],[all.flatMap(r=>[r.destination,r.origin]),'']],own,q,q?6:12);
  if(!q)return L;const had=new Set(L.map(x=>x.v.toUpperCase()));return [...L,...placeChoices(q).filter(x=>x.sub!=='Country'&&!had.has(String(x.v).toUpperCase()))].slice(0,10)}});
 i.addEventListener('blur',()=>{i._all=false});i.addEventListener('change',()=>{const v=placeName(i.value);if(v!==i.value.trim()){i.value=v;i.dispatchEvent(new Event('input',{bubbles:true}))}})}
function qsSuggest(){if(!window.BMPick)return;wirePlace($('#qtBOrigin'),'o');wirePlace($('#qtBDestination'),'d');BMPick.attach($('#qtBCustomer'),{items:t=>partyChoices(t,QS.dir)});
 $$('#qsLorryRows [data-qs-lf="type"]').forEach(i=>BMPick.attach(i,{items:t=>itemChoices(t,'item')}));qsEqSuggest()}
function qsEqSuggest(){if(window.BMPick)$$('#qsEqRows [data-qs-eqf="type"]').forEach(i=>BMPick.attach(i,{items:t=>itemChoices(t,'equipment')}))}
function qtSuggest(){if(!window.BMPick)return;window.BMProject&&BMProject.attach($('#qtProject'),{quotes:true});wirePlace($('#qtOrigin'),'o');wirePlace($('#qtDestination'),'d');BMPick.attach($('#qtCustomer'),{items:t=>partyChoices(t,jobDir(QT.tpl?.meta))})}
/* 1D17 · the lorries hired most for a local trip */
const QS_LORRIES=['20T 40ft','10T 24ft','5T 17ft','3T 14ft','40ft low loader','40ft flatbed trailer','10T lorry crane (HIAB)'];
const qsTickedText=(sc,n)=>`${n} of ${sc.sections.reduce((a,x)=>a+x.fees.length,0)} ticked`+(sc.sections.some(s=>s.fees.some(f=>f.share!=null))?' · % = how often it appears':'');
function qtRenderBlank(){
 const body=$('#qtBody');
 if(!QS.data){body.innerHTML='<div class="qt-loading">Loading standard scenarios…</div>';qsLoad().then(()=>{if(QT.tab==='blank')qtRenderBlank();});return;}
 if(QS.dir==='Local'&&QS.key!=='local')return qsPick('local');if(QS.dir!=='Local'&&QS.key==='local')return qsPick('');   // 1D17
 const local=QS.dir==='Local';
 // what only one type of job asks for is kept while another type is looked at
 for(const id of ['qtBTerm','qtBCbm','qtBSite','qtBPickup','qtBDelivery']){const el=$('#'+id);if(el)QS.typed[id]=el.value}
 const keep={p:$('#qtBProject')?.value,c:$('#qtBCustomer')?.value,site:QS.typed.qtBSite,o:$('#qtBOrigin')?.value,d:$('#qtBDestination')?.value,t:QS.typed.qtBTerm,cbm:QS.typed.qtBCbm,w:$('#qtBWeight')?.value,trips:$('#qtBTrips')?.value};
 if(QS.pre){if(keep.p===undefined&&QS.pre.project)keep.p=QS.pre.project;if(keep.o===undefined)keep.o=QS.pre.o;if(keep.d===undefined)keep.d=QS.pre.d;const W=QS.pre.want;if(W){if(keep.cbm===undefined&&W.cbm)keep.cbm=String(W.cbm);if(keep.w===undefined&&W.kg)keep.w=String(W.kg);if(keep.trips===undefined&&W.trips)keep.trips=String(W.trips)}}   // 1D19: the route it was started from
 const scrollTop=body.scrollTop;
 const scs=QS.data.scenarios||[];const sc=qsScenario();
 const cards=[`<button type="button" class="qt-scn${!QS.key?' on':''}" aria-pressed="${!QS.key}" data-qs-pick=""><strong>Empty worksheet</strong><small>Type your own suppliers and fees below</small></button>`,
  ...scs.filter(x=>x.key!=='local').map(x=>`<button type="button" class="qt-scn${QS.key===x.key?' on':''}" aria-pressed="${QS.key===x.key}" data-qs-pick="${esc(x.key)}"><strong>${esc(x.label)}</strong><small>${esc(x.hint)}</small></button>`)].join('');
 const eqChips=(sc?.equipment||[]).map(t=>`<button type="button" class="qt-chip" data-qs-eq="${esc(t)}" title="Add a line of ${esc(t)}">+ ${esc(t)}</button>`).join('');
 const nAll=sc?sc.sections.reduce((a,x)=>a+x.fees.length,0):0;const fc=qsFeeCount(sc);
 const item=qsItem();
 const lorryOn=qsQuotesOn();
 const detail=`<div class="qs-detail">
   <div class="qs-col">
    <div class="qs-step"><b></b> Suppliers <small id="qsSupHead">${qsSupHead()}</small></div>
    <div class="qs-add"><input id="qsSupAdd" value="${esc(QS.supFind||'')}" placeholder="Find a supplier, or type a new one — Enter adds it (paste a list: A, B, C)" autocomplete="off" aria-label="Find or add a supplier" aria-controls="qsSupChips"></div>
    <div class="qs-chips qs-suplist" id="qsSupChips" role="group" aria-label="Suppliers to compare">${qsSupChips(sc)}</div>
    ${local?`<p class="qt-muted qs-note">QTY is filled in for you: fees charged per trip take the number of trips × the lorries. SST starts at 6% for every supplier — change it below the worksheet when a haulier does not charge it.</p>`:`<div class="qs-step"><b></b> Equipment <small>one line per type · for every supplier, or only for the supplier that quotes it</small></div>
    <div class="qs-rows" id="qsEqRows">${qsEqRowsHtml()}</div>
    <div class="qs-row-tools"><button type="button" class="qt-link" data-qs-eqadd>+ Add equipment line</button></div>
    <small class="qs-eq-read" id="qsEqRead" aria-live="polite">${esc(qsEqReadText())}</small>
    ${eqChips?`<div class="qs-chips small">${eqChips}</div>`:''}
    <p class="qt-muted qs-note">QTY is filled in for you: fees charged per container take the container count, per CBM fees take the CBM, per trip fees take the number of trips, per set / B/L fees take 1. You only type the rates.</p>`}
   </div>
   <div class="qs-col qs-fees"><div class="qs-step"><b></b> Fees <small id="qsFeeCount">${sc?qsTickedText(sc,fc.n):`${fc.n} typed`}${fc.v?` · ${fc.v} other service${fc.v===1?'':'s'}`:''}</small>${sc?`<span class="qs-fee-tools"><button type="button" class="qt-link" data-qs-all="1">Tick all</button> · <button type="button" class="qt-link" data-qs-all="common">Usual only</button> · <button type="button" class="qt-link" data-qs-all="0">None</button></span>`:''}</div>
    <div class="qs-fee-list" id="qsFeeList">${qsFeesHtml(sc)}</div>
    <div class="qs-fee-add" role="group" aria-label="Add a fee"><input id="qsFeeName" list="qsFeeNames" placeholder="Type a fee — e.g. ${local?'Waiting time, Extra drop':'Port handling, Fumigation'}" autocomplete="off" aria-label="Fee name"><input id="qsFeeUom" list="allUoms" placeholder="UOM" autocomplete="off" aria-label="Unit (UOM)"><button type="button" class="qt-link" data-qs-fee-add>+ Add</button>
     <datalist id="qsFeeNames">${qsKnownFees().map(f=>`<option value="${esc(f.name)}"${f.uom?` label="${esc(f.uom)}"`:''}>`).join('')}</datalist></div>
   </div>
  </div>`;
 // 1C69: the project first (who it is for, from where to where), then what is being quoted
 body.innerHTML=`<div class="qt-blank qs-wrap">
  <div class="qs-step"><b></b> Project <small>Type the project number. Its quotations in Quote Data come up below.</small></div>
  ${dirPick('qs',QS.dir)}
  <div class="qt-grid qs-grid qs-project"><label>Project No./PO No.<input id="qtBProject" placeholder="e.g. PB0950" autocomplete="off"></label>${local?'<label>Pick up from<input id="qtBPickup" placeholder="Company — e.g. Example Fabricator" autocomplete="off" title="The company the lorry loads at"></label>':''}<label>${partyWord(QS.dir)}<input id="qtBCustomer" placeholder="${PARTY_PH[QS.dir]}" autocomplete="off"${local?' title="The company, mill or site that receives the goods"':''}></label>${local?'':'<label>Site<input id="qtBSite" placeholder="e.g. Example Oil Mill, Sibu" autocomplete="off" title="Where the goods go or are used — the mill, plant or project site"></label>'}<label>Origin<input id="qtBOrigin" placeholder="${{Import:'e.g. China, or Shanghai',Local:'e.g. Johor Bahru'}[QS.dir]||'e.g. Boilermech, Subang'}" autocomplete="off"></label><label>Destination<input id="qtBDestination" placeholder="${{Import:'e.g. Boilermech, Subang',Local:'e.g. Penang'}[QS.dir]||'e.g. Sibu'}" autocomplete="off"></label>${local?'<label>Delivery date<input id="qtBDelivery" type="date"></label>':''}<label>Term<input id="qtBTerm" placeholder="${local?'e.g. Door to door':'CIF / FOB / D2D'}" autocomplete="off"></label><label>CBM<input id="qtBCbm" inputmode="decimal" autocomplete="off"></label><label>Weight / KG<input id="qtBWeight" inputmode="decimal" autocomplete="off"></label><label>No. of trips<input id="qtBTrips" inputmode="numeric" placeholder="e.g. 3" autocomplete="off" title="How many trips the lorries make — per-trip fees take it as their QTY"></label></div>${local?'<div id="qsVia" class="js-box" role="group" aria-label="The route and the stops on the way"></div>':''}
  ${local?'<div class="qs-step qs-which"><b></b> Which lorry? <small>tap a usual one, or type it below</small></div>':`<div class="qs-step qs-which"><b></b> What are you quoting? <small>Pick one and its usual fees are there.</small></div>
  <div class="qs-cards">${cards}</div>`}
  <div class="qs-lorry" data-kind="${esc(qsKind()||'any')}"><div class="qs-lorry-head"><b>${esc(item.label)}</b> <small>${esc(item.hint)}</small></div><div class="qs-rows" id="qsLorryRows">${qsLorryRowsHtml(item,!!item.qty)}</div><div class="qs-row-tools"><button type="button" class="qt-link" data-qs-ladd>+ Add another ${esc(item.noun||'line')}</button></div>${local?`<div class="qs-chips small qs-lorry-usual" role="group" aria-label="Usual lorries">${QS_LORRIES.map(t=>`<button type="button" class="qt-chip" data-qs-lt="${esc(t)}" title="Add ${esc(t)}">+ ${esc(t)}</button>`).join('')}</div>`:''}</div>
  <div id="qsLq" hidden><div id="qsLqHost" data-shut="1"></div></div>
  ${detail}
  <div class="qt-foot"><span class="qt-muted" id="qsFoot"></span><button type="button" class="primary" data-qt-create-blank>${sc||QS.sups.length||QS.myFees.length||lorryOn?'Create job →':'Create blank job →'}</button></div></div>`;
 const set=(id,v)=>{const el=$('#'+id);if(el&&v!==undefined)el.value=v;};
 // 1D63 (asked): only the quotations of the project come up here, not its jobs
 const pin=$('#qtBProject');if(pin&&!pin.dataset.wired){pin.dataset.wired='1';
  // 1D41 (asked): the quotations kept under this number in Quote Data, and one click to take them
  const LP0=()=>window.BMJobLorryPick,showQ=()=>{const LP=window.BMJobLorryPick,v=pin.value.trim();if(!pin.isConnected)return;let el=$('#qtBQuotes');if(!LP||!LP.projectRecs)return;
   if(!el){el=document.createElement('div');el.id='qtBQuotes';el.className='qt-dupe qt-pjq';el.setAttribute('role','status');($('#qsVia')||$('#qtBFill')||$('.qs-project')).after(el);
    window.BMJobLorryPick.bind(el);el.addEventListener('change',qbTick);el.addEventListener('click',e=>{if(qbClick(e))return;if(lbClick(e))return;const n=e.target.closest('[data-qs-near]');if(n){QS.nearOn=n.dataset.qsNear;showQ()}})}
   const j=pjqJob(),at=[QS.dir,qsNorm(j.origin),qsNorm(j.destination)].join('|');if(QS.nearOn&&QS.nearOn!==at)QS.nearOn='';let J=LP.jobRecs({...j,project:QS.old||(v.length>=3?v:'')});if(QS.nearOn)J={...J,same:[...J.same,...J.near],near:[]};
   const X=lbBuild(j,J);el.hidden=!X;el.classList.toggle('is-lb',!!X);if(X){el.innerHTML=lbHtml(X,j);lbTake(X);viaDraw();sheetShow();return}lbTake(null);viaDraw();if(qbShow(el,j,J)){sheetShow();return}LP.only([]);
   // 1D49: no table: only what is close by is left to show
   const near=[...J.same,...J.near].filter(x=>x.st==='valid'&&(LP.jobWay(x.r)||QS.dir)===QS.dir),to=pjqTo(j,[]);el.hidden=!near.length||QS.nearOn===at;el.innerHTML=el.hidden?'':`<p class="lb-no"><b>No quotation ${esc(to)} yet.</b> <button type="button" class="lb-a" data-qs-near="${esc(at)}">Show ${near.length===1?'one':near.length} close by or from another place</button></p>`;sheetShow();
   if(J.own.length)try{LP.update({project:v})}catch(_){}};qsShowQ=showQ;
  // 1D45 (asked): only the destination typed, or the customer or the site, finds them as well
  let late=0;for(const id of ['qtBOrigin','qtBDestination','qtBCustomer','qtBSite'])$('#'+id)?.addEventListener('input',()=>{clearTimeout(late);late=setTimeout(()=>{const LP=window.BMJobLorryPick;if(LP&&LP.load)LP.load().then(showQ).catch(()=>{})},300)});
  let wait=0;pin.addEventListener('input',()=>{clearTimeout(wait);wait=setTimeout(()=>{const go=()=>{if(qsFill())fillGo();showQ();try{lpShow()}catch(_){}};window.BMJobLorryPick&&BMJobLorryPick.load?BMJobLorryPick.load(BMJobLorryPick.age()>20000).then(go,go):go()},250)});window.BMProject&&BMProject.attach(pin,{quotes:true});setTimeout(()=>{const LP=window.BMJobLorryPick;if(LP&&LP.load)LP.load().then(()=>{if(qsFill())fillGo();else fillSay();showQ()}).catch(()=>{})},0)}
 set('qtBProject',keep.p);set('qtBCustomer',keep.c);set('qtBSite',keep.site);set('qtBPickup',QS.typed.qtBPickup);set('qtBDelivery',QS.typed.qtBDelivery);set('qtBOrigin',keep.o===undefined?(QS.dir==='Import'?'':HOME_PLACE):keep.o);set('qtBDestination',keep.d===undefined?(QS.dir==='Import'?HOME_PLACE:''):keep.d);set('qtBTerm',keep.t);set('qtBCbm',keep.cbm);set('qtBWeight',keep.w);set('qtBTrips',keep.trips===undefined?QS.trips:keep.trips);
 qsSuggest();
 viaStart();   // 1D55 · 1D58
 // 1C83: the lorry quotes of the route — the panel follows the route, the trips and the lorry typed
 const LP=window.BMJobLorryPick;
 const lpCtx=()=>({dir:QS.dir,project:($('#qtBProject')?.value||'').trim(),customer:pjqJob().customer,site:pjqJob().site,origin:($('#qtBOrigin')?.value||'').trim(),destination:($('#qtBDestination')?.value||'').trim(),trips:($('#qtBTrips')?.value||'').trim(),toast,
  kind:qsKind(),cbm:qsFigure($('#qtBCbm')?.value),weight:qsFigure($('#qtBWeight')?.value,true),conts:qsContCount(),equip:equipParse(QS.eq||''),post:qsPost,openQuote:qsOpenQuote,
  onTrips:v=>{QS.trips=v;const i=$('#qtBTrips');if(i&&i.value!==v)i.value=v;qsFootText()},
  onSuppliers:names=>{const was=new Set((QS.lpSups||[]).map(qsNorm));QS.sups=QS.sups.filter(n=>!was.has(qsNorm(n)));QS.lpSups=names.slice();
   if(QS.qb&&QS.qb.on&&!QS.qb.busy&&qsShowQ)setTimeout(()=>{if(QS.qb&&QS.qb.on&&!QS.qb.busy)qsShowQ()},0);   // 1D48: the table of quotations follows
   const rest=QS.sups.slice();QS.sups=[];qsAddSuppliers([...names,...rest]);const ch=$('#qsSupChips');if(ch)ch.innerHTML=qsSupChips(qsScenario());const st=$('#qsSupHead');if(st)st.textContent=qsSupHead();qsEqRowsRefresh();qsLorryDedupe();qsFootText()}});
 const lpShow=()=>{const on=qsQuotesOn();const box=$('#qsLq');if(!box)return;if(on&&LP){const h=$('#qsLqHost');if(h&&!h.dataset.on){h.dataset.on='1';LP.mount(h,lpCtx())}else LP.update(lpCtx())}};
 qsLpShow=()=>{lpShow();qsFootText()};
 const lorryChanged=()=>{qsLorrySync();if(!LP)return;clearTimeout(lorryChanged._t);lorryChanged._t=setTimeout(()=>{LP.setText(QS.lorry||qsItemText());lpShow();qsLorryDedupe();qsFootText()},250)};
 {const box=$('#qsLorryRows');
  box?.addEventListener('input',e=>{const el=e.target.closest('[data-qs-lf]');const row=el&&el.closest('[data-i]');if(!row)return;const r=QS.lorryRows[Number(row.dataset.i)];if(!r)return;
   r[el.dataset.qsLf]=el.value;if(el.dataset.qsLf==='qty')el.classList.toggle('bad',el.value.trim()!==''&&!/^\d{1,2}$/.test(el.value.trim()));lorryChanged()});
  // "20T x2, 10T" typed in one line → one line each, with how many
  box?.addEventListener('change',e=>{const el=e.target.closest('[data-qs-lf="type"]');const row=el&&el.closest('[data-i]');if(!row)return;const i=Number(row.dataset.i);
   if(window.BMPick&&el.value.trim()){const done=el.value.split(/([,;]+)/).map(x=>/^[,;]/.test(x)?x:BMPick.complete(x)).join('').trim();if(done!==el.value.trim()){el.value=done;QS.lorryRows[i].type=done;lorryChanged()}}   // 1D14: trai → Trailer
   const parts=qsLorrySplit(el.value);for(const x of parts)itemKeep(x.type);
   if(parts.length>1||(parts[0]&&(parts[0].type!==el.value.trim()))){if(!parts.length)return;const keepQty=parts.length===1&&parts[0].qty==='1'?QS.lorryRows[i].qty:null;QS.lorryRows.splice(i,1,...parts.map(x=>({type:x.type,qty:keepQty||x.qty})));lorryChanged();qtRenderBlank();}})}
 if(LP){
  for(const id of ['qtBOrigin','qtBDestination','qtBTrips','qtBCbm','qtBWeight','qtBCustomer','qtBSite'])$('#'+id)?.addEventListener('input',e=>{if(id==='qtBTrips')QS.trips=e.target.value;clearTimeout(lpShow._t);lpShow._t=setTimeout(()=>{if(id==='qtBTrips'&&QS.lbOn&&qsShowQ)qsShowQ();lpShow();qsFootText()},300)});
  // a container job: the equipment typed in step 4 is what the container quotes are compared for (nothing typed above)
  $('#qsEqRows')?.addEventListener('input',()=>{if(qsKind()!=='container'||String(QS.lorry||'').trim())return;clearTimeout(lpShow._e);lpShow._e=setTimeout(()=>{LP.setText(qsItemText());lpShow();qsLorryDedupe();qsFootText()},400)});
  // 1C87: how many containers — the whole quotations of the route are compared for as many (any kind of job)
  $('#qsEqRows')?.addEventListener('input',()=>{clearTimeout(lpShow._c);lpShow._c=setTimeout(()=>{lpShow();qsFootText()},450)});
  if(qsItemText()&&!LP.active())LP.setText(qsItemText());
  lpShow()}
 // 1C83: equipment as it is read ("2 × 40HC · 1 × 20GP"), suppliers typed or pasted, fees typed
 // 1C87: equipment lines (how many × type, for every supplier or one), suppliers found or typed, fees typed
 const eqRead=()=>{const el=$('#qsEqRead');if(el)el.textContent=qsEqReadText()};
 {const box=$('#qsEqRows');
  box?.addEventListener('input',e=>{const el=e.target.closest('[data-qs-eqf]');const row=el&&el.closest('[data-i]');if(!row)return;const r=QS.eqRows[Number(row.dataset.i)];if(!r)return;
   r[el.dataset.qsEqf]=el.value;if(el.dataset.qsEqf==='qty')el.classList.toggle('bad',el.value.trim()!==''&&!(Number.isInteger(Number(el.value))&&Number(el.value)>0));
   if(el.dataset.qsEqf==='sup')row.classList.remove('off');qsEqSync();eqRead();qsFootText()});
  // the type as it is written in the worksheet ("40' high cube" → 40HC); "2 x 40HC, 1 x 20GP" typed in one line → one line each
  box?.addEventListener('change',e=>{const el=e.target.closest('[data-qs-eqf="type"]');const row=el&&el.closest('[data-i]');if(!row)return;const i=Number(row.dataset.i);const r=QS.eqRows[i];if(!r)return;
   const items=/\d\s*[xX×*]\s*\S/.test(el.value)?equipParse(el.value):[];
   if(items.length){QS.eqRows.splice(i,1,...items.map(x=>({qty:x.qty,type:x.type,sup:r.sup})));qsEqSync();qtRenderBlank();return}
   const n=equipNormalize(el.value);if(n&&n!==el.value.trim()){el.value=n;r.type=n;qsEqSync();eqRead()}itemKeep(el.value)})}
 const supFind=$('#qsSupAdd');
 supFind?.addEventListener('input',e=>{QS.supFind=e.target.value;const ch=$('#qsSupChips');if(ch)ch.innerHTML=qsSupChips(qsScenario())});
 const supAdd=v=>{const parts=qsSplit(v);if(!parts.length)return;const known=qsKnownSuppliers();
  // a name typed that matches one known supplier is that supplier (its spelling kept)
  const pick=parts.map(p=>{const k=qsNorm(p);const exact=known.find(n=>qsNorm(n)===k);if(exact)return exact;const like=known.filter(n=>qsNorm(n).includes(k));return parts.length===1&&like.length===1?like[0]:p});
  qsAddSuppliers(pick);QS.supFind='';qtRenderBlank();setTimeout(()=>$('#qsSupAdd')?.focus(),20)};
 supFind?.addEventListener('keydown',e=>{
  if(e.key==='Backspace'&&!e.target.value){const typed=QS.sups.slice();if(typed.length){e.preventDefault();QS.sups.splice(QS.sups.lastIndexOf(typed[typed.length-1]),1);qtRenderBlank();setTimeout(()=>$('#qsSupAdd')?.focus(),20)}return}
  if(e.key==='Escape'&&e.target.value){e.preventDefault();e.stopPropagation();e.target.value='';QS.supFind='';const ch=$('#qsSupChips');if(ch)ch.innerHTML=qsSupChips(qsScenario());return}
  if(e.key!=='Enter'&&e.key!==','&&e.key!==';')return;const v=e.target.value.trim();if(!v){if(e.key==='Enter')e.preventDefault();return}e.preventDefault();supAdd(v)});
 supFind?.addEventListener('paste',e=>{const t=(e.clipboardData||window.clipboardData)?.getData('text')||'';if(!/[,;\n\t]/.test(t))return;e.preventDefault();supAdd(t)});
 // 1C87: the suppliers of Lorry Quotes and Quote records are listed too — they arrive a moment later
 if(window.BMJobLorryPick&&BMJobLorryPick.load&&!qtRenderBlank._lp){qtRenderBlank._lp=1;BMJobLorryPick.load().then(()=>{const ch=$('#qsSupChips');if(ch&&QT.tab==='blank')ch.innerHTML=qsSupChips(qsScenario());try{BMPick.refresh()}catch(_){}}).catch(()=>{}).finally(()=>{qtRenderBlank._lp=0})}
 const addFee=()=>{const n=($('#qsFeeName')?.value||'').trim();if(!n)return $('#qsFeeName')?.focus();
  const known=qsKnownFees().find(f=>qsNorm(f.name)===qsNorm(n));const u=($('#qsFeeUom')?.value||'').trim().toUpperCase()||(known?.uom||'');
  for(const name of qsSplit(n)){if(QS.myFees.some(f=>qsNorm(f.name)===qsNorm(name)))continue;QS.myFees.push({name,uom:qsSplit(n).length>1?'':u})}
  qtRenderBlank();setTimeout(()=>$('#qsFeeName')?.focus(),20)};
 $('#qsFeeName')?.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();addFee()}});
 // the usual unit of a known fee shows in the UOM box (kept when nothing else is typed there)
 $('#qsFeeName')?.addEventListener('input',e=>{const k=qsKnownFees().find(f=>qsNorm(f.name)===qsNorm(e.target.value));const u=$('#qsFeeUom');if(u)u.placeholder=k&&k.uom?k.uom:'UOM'});
 $('#qsFeeUom')?.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();addFee()}});
 body.querySelector('[data-qs-fee-add]')?.addEventListener('click',addFee);
 qsFigureField($('#qtBCbm'));qsFigureField($('#qtBWeight'),true);
 $('#qsFeeList')?.addEventListener('change',e=>{const cb=e.target.closest('[data-qs-fee]');if(!cb)return;cb.checked?QS.fees.add(cb.dataset.qsFee):QS.fees.delete(cb.dataset.qsFee);QS.lorryOff&&QS.lorryOff.delete(cb.dataset.qsFee);const sc2=qsScenario();const f2=qsFeeCount(sc2);const n=$('#qsFeeCount');
  if(n)n.textContent=(sc2?qsTickedText(sc2,f2.n):`${f2.n} typed`)+(f2.v?` · ${f2.v} other service${f2.v===1?'':'s'}`:'');qsFootText()});
 qsFootText();
 body.scrollTop=scrollTop;
 if(!keep.p&&![keep.c,keep.site,QS.dir==='Import'?keep.o:keep.d].some(v=>String(v||'').trim()))setTimeout(()=>qsFirst(),30);   // 1D45: not when only the place is typed
}
/** 1C87: the equipment lines follow the chosen suppliers (the "only for" choices) */
function qsEqRowsRefresh(){const box=$('#qsEqRows');if(box){box.innerHTML=qsEqRowsHtml();qsEqSuggest()}const el=$('#qsEqRead');if(el)el.textContent=qsEqReadText()}
/** the line beside "Create job": what the job will have */
function qsFootText(){const el=$('#qsFoot');if(!el)return;const sc=qsScenario();const f=qsFeeCount(sc);const LP=window.BMJobLorryPick;
 {const btn=$('[data-qt-create-blank]');if(btn&&!btn.disabled)btn.textContent=sc||QS.sups.length||QS.myFees.length||qsItemText()||(LP&&LP.active())?'Create job →':'Create blank job →'}
 const lp=LP&&LP.active()?LP.chosen():null;const lr=lp?lp.types.length:0;const cols=Math.max(2,QS.sups.length);
 // 1D70: the quotations of the project are in the job — the boxes to type suppliers, equipment and fees wait behind one button, so that "Create job" stands right under the prices
 document.querySelector('.qs-wrap')?.classList.toggle('lb-in',!!(lp&&lp.suppliers.length&&lr&&!f.n&&!f.v&&!QS.myFees.length&&QS.sups.length<=lp.suppliers.length));
 const bits=[];if(f.n)bits.push(`${f.n} fee${f.n===1?'':'s'}`);if(lr&&!lp.suppliers.length)bits.push(`${lr} fee${lr===1?'':'s'} for what you typed in step 2`);else if(lr)bits.push(`${lr} fee${lr===1?'':'s'} from the quotes of the route (${lp.suppliers.length} supplier${lp.suppliers.length===1?'':'s'} filled in)`);if(f.v)bits.push(`${f.v} other service${f.v===1?'':'s'} outside the comparison`);
 el.textContent=bits.length?bits.join(' · ')+` · ${cols} supplier columns`:(QS.sups.length?`${cols} supplier columns, no fees yet`:'An empty worksheet with 3 supplier columns')}
function qsClick(b){
 if(b.dataset.qsPick!==undefined){qsPick(b.dataset.qsPick);return true;}
 if(b.dataset.qsMyfeeDel!==undefined){QS.myFees.splice(Number(b.dataset.qsMyfeeDel),1);qtRenderBlank();return true;}
 if(b.dataset.qsSup!==undefined){const n=b.dataset.qsSup;const i=QS.sups.findIndex(x=>qsNorm(x)===qsNorm(n));if(i>=0){QS.sups.splice(i,1);if((QS.lpSups||[]).some(x=>qsNorm(x)===qsNorm(n))){QS.lpSups=QS.lpSups.filter(x=>qsNorm(x)!==qsNorm(n));try{window.BMJobLorryPick&&BMJobLorryPick.untick(n)}catch(_){}}}else if(QS.sups.length<MAX_SUPPLIERS)QS.sups.push(n);else toast(`Up to ${MAX_SUPPLIERS} suppliers`);qtRenderBlank();return true;}
 // 1C87: equipment and what is quoted, one line per type
 if(b.dataset.qsEq!==undefined){const t=equipNormalize(b.dataset.qsEq)||b.dataset.qsEq;const hit=QS.eqRows.find(r=>!r.sup&&equipNormalize(r.type)===t);
  if(hit)hit.qty=String((parseInt(hit.qty,10)||0)+1);else QS.eqRows.push({qty:'1',type:t,sup:''});qsEqSync();qtRenderBlank();return true;}
 if(b.dataset.qsEqadd!==undefined){QS.eqRows.push({qty:'1',type:'',sup:''});qtRenderBlank();setTimeout(()=>$$('#qsEqRows [data-qs-eqf="type"]').at(-1)?.focus(),20);return true;}
 if(b.dataset.qsEqdel!==undefined){QS.eqRows.splice(Number(b.dataset.qsEqdel),1);qsEqSync();qtRenderBlank();return true;}
 if(b.dataset.qsLadd!==undefined){QS.lorryRows.push({type:'',qty:'1'});qtRenderBlank();setTimeout(()=>$$('#qsLorryRows [data-qs-lf="type"]').at(-1)?.focus(),20);return true;}
 if(b.dataset.qsLt!==undefined){const t=b.dataset.qsLt,hit=QS.lorryRows.find(r=>qsNorm(r.type)===qsNorm(t)),empty=QS.lorryRows.find(r=>!String(r.type).trim());   // 1D17: a usual lorry tapped — again adds one more
  if(hit)hit.qty=String(Math.min(20,qsLorryN(hit.qty)+1));else if(empty)empty.type=t;else QS.lorryRows.push({type:t,qty:'1'});
  qsLorrySync();try{window.BMJobLorryPick&&BMJobLorryPick.setText(QS.lorry)}catch(_){}qtRenderBlank();qsLorryDedupe();qsFootText();return true;}
 if(b.dataset.qsLdel!==undefined){QS.lorryRows.splice(Number(b.dataset.qsLdel),1);qsLorrySync();try{window.BMJobLorryPick&&BMJobLorryPick.setText(QS.lorry||qsItemText())}catch(_){}qtRenderBlank();return true;}
 if(b.dataset.qsAll!==undefined){const sc=qsScenario();if(!sc)return true;QS.fees=new Set();QS.lorryOff=new Set();sc.sections.forEach((sec,si)=>sec.fees.forEach((f,fi)=>{if(b.dataset.qsAll==='1'||(b.dataset.qsAll==='common'&&qsUsual(sc,f)))QS.fees.add(si+':'+fi);}));if(b.dataset.qsAll!=='0')qsLorryDedupe();qtRenderBlank();return true;}   // 1D21: "Tick all" asked for the transport twice — once per lorry typed, once more as a fee
 return false;
}
let qsWeight='';
/* 1C65: revenue tonnes (W/M): the bigger of the volume in CBM and the weight in tonnes */
function qxChargeable(cbm,kg,ft){const f=amount(String(ft||'').trim());if(f!==null&&f>0)return String(Math.round(f*1000)/1000);   // the packing list's own W/M, package by package
 const c=amount(String(cbm||'').replace(/,/g,'').trim()),w=amount(String(kg||'').replace(/,/g,'').trim());
 const t=w!==null?w/1000:null;const v=Math.max(c||0,t||0);return v>0?String(Math.round(v*1000)/1000):String(cbm||'').trim()}
const QX_PER_CBM=/^(cbm|m3|m³|per\s*cbm|per\s*m3)$/i,QX_PER_RT=/^(rt|frt|w\/m|per\s*rt|per\s*w\/m)$/i;
function qsQty(f,plan,cbm){
 const u=String(f.uom||'').trim();if(!u)return '';
 if(/^(trips?|per\s*trip)$/i.test(u)&&qsTrips)return String(qsTrips);   // 1C83: per-trip fees take the number of trips
 const tag=equipNormalize(u);const hit=plan.find(p=>p.type.toUpperCase()===tag.toUpperCase()||p.type.toUpperCase().replace(/\s/g,'')===u.toUpperCase().replace(/[\s']/g,''));
 if(hit)return hit.qty;
 if(/^(rt|frt|w\/m|per\s*rt|per\s*w\/m)$/i.test(u))return qxChargeable(cbm,qsWeight);   // 1C65: the bigger of CBM and tonnes
 if(/^(cbm|m3|m³|per\s*cbm)$/i.test(u))return String(cbm||'').trim();
 if(/^(cont|container|unit|units)$/i.test(u)&&plan.length===1)return plan[0].qty;
 if(/^1(\.0+)?$/.test(String(f.qty||'').trim())||/^(trip|set|bl|b\/l|per\s*bl|per\s*set|shp|shpt|job|lump\s*sum|lot|doc|entry|per\s*entry)$/i.test(u))return '1';
 return '';
}
async function qtPick(id){
 QT.tab='reuse';qtTabs();$('#qtBody').innerHTML='<div class="qt-loading">Opening the past job…</div>';
 try{const src=(await api('/'+encodeURIComponent(id))).quotation;QT.src=src;}catch(e){toast(e.message);QT.tpl=null;QT.tab='blank';qtTabs();return qtRender();}
 const s=QT.src;
 QT.tpl={id,sections:new Set((s.sections||[]).map(x=>x.id)),keepRates:false,
  meta:{direction:jobDir(s.meta),project:'',customer:s.meta?.customer||'',site:s.meta?.site||'',origin:s.meta?.origin||'',destination:s.meta?.destination||'',term:s.meta?.term||'',pickupCompany:s.meta?.pickupCompany||'',deliveryDate:''},
  suppliers:(s.suppliers||[]).map(x=>({from:x.id,name:x.name||'',original:x.name||''}))};
 // Suppliers chosen in the filter but missing from this quotation are offered as new slots.
 const summary=(QT.index?.templates||[]).find(x=>x.id===id);const have=new Set((summary?.suppliers||[]).map(x=>x.key).filter(Boolean));
 if(!QT.fromLibrary)for(const key of QT.sup){if(have.has(key)||QT.tpl.suppliers.length>=MAX_SUPPLIERS)continue;const label=(QT.index?.suppliers||[]).find(k=>k.key===key)?.label||key;QT.tpl.suppliers.push({from:null,name:label,original:''});}
 qtRenderSetup();
}
function qtRateCount(sid){let n=0;for(const sec of QT.src.sections||[])for(const r of sec.rows||[]){const b=r.bids?.[sid];if(b&&String(b.rate??'').trim())n++;}return n;}
function qtRenderSetup(){
 const t=QT.tpl,s=QT.src;const secs=s.sections||[];
 const fees=secs.filter(x=>t.sections.has(x.id)).reduce((n,x)=>n+(x.rows||[]).length,0);
 const hasFx=secs.some(x=>(x.rows||[]).some(r=>Object.values(r.bids||{}).some(b=>b&&String(b.fx||'1').trim()!==''&&Number(b.fx||1)!==1)));
 $('#qtBody').innerHTML=`<div class="qt-setup">
  <div class="qt-setup-head"><button type="button" class="qt-link" data-qt-back>← Start differently</button><div><span class="qt-eyebrow">STARTING FROM</span><h3>${esc(s.quotationNumber||'')} · ${esc(s.meta?.project||'Untitled')}</h3><p>${esc([s.meta?.customer,s.meta?.site,s.meta?.destination,s.meta?.term].filter(Boolean).join(' · '))}</p></div></div>
  <div class="qt-steps">
   <section><h4><b>1</b> New project</h4>${dirPick('qt',jobDir(t.meta))}<div class="qt-grid">
    <label>Project No./PO No.<input id="qtProject" value="${esc(t.meta.project)}" placeholder="New project number" autocomplete="off"></label>
    ${jobDir(t.meta)==='Local'?`<label>Pick up from<input id="qtPickup" value="${esc(t.meta.pickupCompany||'')}" placeholder="Company the lorry loads at" autocomplete="off"></label>`:''}
    <label>${partyWord(jobDir(t.meta))}<input id="qtCustomer" placeholder="${PARTY_PH[jobDir(t.meta)]}" value="${esc(t.meta.customer)}" autocomplete="off"></label>
    ${jobDir(t.meta)==='Local'&&!t.meta.site?'':`<label>Site<input id="qtSite" value="${esc(t.meta.site||'')}" placeholder="Mill, plant or project site" autocomplete="off"></label>`}
    <label>Origin<input id="qtOrigin" value="${esc(t.meta.origin||'')}" autocomplete="off"></label>
    <label>Destination<input id="qtDestination" value="${esc(t.meta.destination)}" autocomplete="off"></label>
    ${jobDir(t.meta)==='Local'?`<label>Delivery date<input id="qtDelivery" type="date" value="${esc(t.meta.deliveryDate||'')}"></label>`:''}<label>Term<input id="qtTerm" value="${esc(t.meta.term||'')}" autocomplete="off"></label>
    <label>No. of trips<input id="qtTrips" value="${esc(t.meta.trips||'')}" inputmode="numeric" placeholder="e.g. 3" autocomplete="off" title="Per-trip fees take it as their QTY"></label></div></section>
   <section><h4><b>2</b> Suppliers <small>2–${MAX_SUPPLIERS} · rename to swap a supplier</small></h4><div class="qt-sup-list">${t.suppliers.map((x,i)=>`<div class="qt-sup-row"><span class="qt-num">${i+1}</span><input data-qt-supname="${i}" value="${esc(x.name)}" placeholder="Supplier name" aria-label="Supplier ${i+1}"><small>${x.from?(x.name.trim()&&x.name.trim()!==x.original.trim()?`replaces ${esc(x.original)} · old rates not used`:`${qtRateCount(x.from)} old rates`):'new supplier · fees copied, no old rates'}</small><button type="button" class="qt-icon" data-qt-supdel="${i}" ${t.suppliers.length<=2?'disabled':''} aria-label="Remove supplier ${i+1}">✕</button></div>`).join('')}</div>${t.suppliers.length<4?'<button type="button" class="qt-link" data-qt-supadd>+ Add supplier</button>':''}</section>
   <section><h4><b>3</b> Fees to copy <small>untick sections you do not need · you can still delete single fees later</small></h4><div class="qt-secs">${secs.map(x=>`<label class="qt-sec"><input type="checkbox" data-qt-sec="${esc(x.id)}" ${t.sections.has(x.id)?'checked':''}><span>${esc(x.name)}</span><small>${(x.rows||[]).length} fee${(x.rows||[]).length===1?'':'s'}</small></label>`).join('')}</div></section>
   <section><h4><b>4</b> Rates</h4><div class="qt-radios">
    <label class="qt-radio"><input type="radio" name="qtRates" value="clear" ${t.keepRates?'':'checked'}><span><strong>Clear rates — show old rate as a grey hint</strong><small>Type the new rate. Type <kbd>=</kbd> in a rate cell to keep the old one.</small></span></label>
    <label class="qt-radio"><input type="radio" name="qtRates" value="keep" ${t.keepRates?'checked':''}><span><strong>Keep old rates</strong><small>Only change what is different. Renamed or new suppliers start empty.</small></span></label></div>
    ${hasFx?'<p class="qt-note">This job uses exchange rates — check the Ex Rate column after copying.</p>':''}</section>
  </div>
  <div class="qt-foot"><span id="qtSummary">${fees} fees · ${t.suppliers.length} suppliers · QTY & UOM copied${t.keepRates?' · rates kept':' · rates cleared'}</span><button type="button" class="primary" data-qt-create ${fees?'':'disabled'}>Create &amp; enter rates →</button></div>
 </div>`;
 qtSuggest();setTimeout(()=>$('#qtProject')?.focus(),30);
}
function qtInput(e){
 const el=e.target;
 if(el.id==='qtSearch'){QT.q=el.value;return qtRenderResults();}
 const t=QT.tpl;if(!t)return;
 if(el.dataset.qtSupname!==undefined){t.suppliers[Number(el.dataset.qtSupname)].name=el.value;const small=el.parentElement.querySelector('small');const x=t.suppliers[Number(el.dataset.qtSupname)];if(small&&x.from)small.textContent=x.name.trim()&&x.name.trim()!==x.original.trim()?`replaces ${x.original} · old rates not used`:`${qtRateCount(x.from)} old rates`;return}
 if(el.id==='qtTrips'){t.meta.trips=el.value;return}
 if(el.id==='qtPickup'){t.meta.pickupCompany=el.value;return}if(el.id==='qtDelivery'){t.meta.deliveryDate=el.value;return}
 if(el.id==='qtProject')t.meta.project=el.value;else if(el.id==='qtCustomer')t.meta.customer=el.value;else if(el.id==='qtSite')t.meta.site=el.value;else if(el.id==='qtOrigin')t.meta.origin=el.value;else if(el.id==='qtDestination')t.meta.destination=el.value;else if(el.id==='qtTerm')t.meta.term=el.value;
 else if(el.dataset.qtSec){el.checked?t.sections.add(el.dataset.qtSec):t.sections.delete(el.dataset.qtSec);qtRenderSetup();}
 else if(el.name==='qtRates'){t.keepRates=el.value==='keep';qtRenderSetup();}
}
async function qtClick(e){
 const b=e.target.closest('button,[data-qt-close]');if(e.target===e.currentTarget)return qtLeave();if(!b){const card=e.target.closest('.qt-card');if(card){QT.fromLibrary=false;qtPick(card.dataset.tpl);}return;}
 if(b.dataset.qtClose!==undefined||b.dataset.qtStay!==undefined)return qtLeave();if(b.dataset.qtLeave!==undefined)return qtClose();
 if(b.dataset.qtRetry!==undefined)return qtOpen();
 if(b.dataset.qtTab){QT.tab=b.dataset.qtTab;QT.view=null;qtTabs();return qtRender();}
 if(b.dataset.qtEq){QT.eq.has(b.dataset.qtEq)?QT.eq.delete(b.dataset.qtEq):QT.eq.add(b.dataset.qtEq);return qtRender();}
 if(b.dataset.qtSup){QT.sup.has(b.dataset.qtSup)?QT.sup.delete(b.dataset.qtSup):QT.sup.add(b.dataset.qtSup);return qtRender();}
 if(b.dataset.qtFtoggle!==undefined){QT.fopen=!QT.fopen;return qtRender();}
 if(b.dataset.qtMore){QT_OPEN.has(b.dataset.qtMore)?QT_OPEN.delete(b.dataset.qtMore):QT_OPEN.add(b.dataset.qtMore);return qtRender();}
 if(b.dataset.qtClear){if(b.dataset.qtClear==='all'){QT.eq.clear();QT.sup.clear();}else QT[b.dataset.qtClear].clear();return qtRender();}
 if(b.dataset.qtView)return qtView(b.dataset.qtView);
 if(b.dataset.qtViewBack!==undefined){QT.view=null;return qtRender();}
 if(b.dataset.qtUse){QT.fromLibrary=false;QT.view=null;return qtPick(b.dataset.qtUse);}
 if(b.dataset.dirPick){const [who,dir]=b.dataset.dirPick.split(':');
  if(who==='qs'){if(QS.dir===dir)return;const v=$('#qtBProject')?.value||'';QS.dirHand=v.trim().length>=3?window.BMProject?BMProject.key(v):qsNorm(v):'';QS.moved=null;qsGoDir(dir);qsFirst();return}
  if(who==='qt'&&QT.tpl){QT.tpl.meta.direction=dir;return qtRenderSetup()}
  return}
 if(b.dataset.qtBack!==undefined){QT.tpl=null;QT.src=null;QT.tab='blank';QT.view=null;qtTabs();return qtRender();}
 const t=QT.tpl;
 if(b.dataset.qtSupdel!==undefined&&t){if(t.suppliers.length>2){t.suppliers.splice(Number(b.dataset.qtSupdel),1);qtRenderSetup();}return}
 if(b.dataset.qtSupadd!==undefined&&t){if(t.suppliers.length<MAX_SUPPLIERS){t.suppliers.push({from:null,name:'',original:''});qtRenderSetup();$$('[data-qt-supname]').at(-1)?.focus();}return}
 if(b.dataset.qtCreate!==undefined)return qtCreate(b);
 if(qsClick(b))return;
 if(b.dataset.qtCreateBlank!==undefined)return qtCreateBlank(b);
 if(b.dataset.qtWbCommit!==undefined)return qtWbCommit(b);
 if(b.dataset.qtWbOpen){qtClose();return openById(b.dataset.qtWbOpen);}
 if(b.dataset.qtWbAll!==undefined){const on=b.dataset.qtWbAll==='1';$$('#qtDialog [data-qt-wb-sheet]:not(:disabled)').forEach(x=>x.checked=on);return qtWbCount();}
}
/* V157A: a whole supplier-comparison workbook → one quotation per sheet (preview first, nothing saved). */
const QW={file:null,preview:null,busy:false};
const QW_LABEL={ok:'Totals match Excel',check:'Excel total differs',unverified:'No Excel total',exists:'Already imported',error:'Not imported'};
function qtRenderWorkbook(){
 const body=$('#qtBody');
 body.innerHTML=`<div class="qt-wb">
  <div class="qt-wb-intro"><div><strong>One job per sheet, straight from your Excel file</strong>
   </div>
   <label class="qt-wb-file"><input type="file" id="qtWbFile" accept=".xlsx,.xlsm,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"><span>Choose Excel file…</span></label></div>
  <div id="qtWbResult">${QW.preview?'':'<p class="qt-muted">Nothing is saved until you press <b>Create jobs</b>.</p>'}</div></div>`;
 $('#qtWbFile').addEventListener('change',e=>qtWbUpload(e.target.files?.[0]));
 if(QW.preview)qtWbRenderPreview();
}
async function qtWbUpload(file){
 if(!file)return;if(file.size>12*1024*1024)return toast('Excel file must be under 12 MB');
 QW.file=file;QW.preview=null;$('#qtWbResult').innerHTML=`<div class="qt-loading">Reading ${esc(file.name)} — checking every sheet against its Excel totals…</div>`;
 try{QW.preview=await api('/workbook-import/preview',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-BM-File-Name':encodeURIComponent(file.name)},body:file});qtWbRenderPreview();}
 catch(e){$('#qtWbResult').innerHTML=`<div class="qt-empty"><strong>Could not read this file</strong><span>${esc(e.message)}</span></div>`;}
}
function qtWbRenderPreview(){
 const p=QW.preview,host=$('#qtWbResult');if(!p||!host)return;
 const money=v=>v===null||v===undefined?'—':Number(v).toLocaleString('en-MY',{minimumFractionDigits:2,maximumFractionDigits:2});
 const c=p.counts||{};
 const rows=p.sheets.map((s,i)=>{const can=['ok','check','unverified'].includes(s.status);const pre=s.status==='ok'||s.status==='check';
  const sup=(s.suppliers||[]).map(t=>`<span class="qt-wb-sup${t.match?'':' bad'}" title="${t.excelTotal===null?'No Excel total':'Excel '+money(t.excelTotal)}">${esc(t.supplier)} <b>${t.total===0&&t.excelTotal===0?'not quoted':money(t.total)}</b>${t.match?'':' <em>Excel '+money(t.excelTotal)+'</em>'}</span>`).join('');
  return `<tr class="qt-wb-${s.status}"><td><input type="checkbox" data-qt-wb-sheet="${esc(s.sheet)}" ${can?'':'disabled'} ${can&&pre?'checked':''} aria-label="Import ${esc(s.sheet)}"></td>
   <td><strong>${esc(s.sheet)}</strong>${s.project?`<small>${esc(s.project)}${s.destination?' → '+esc(s.destination):''}${s.date?' · '+esc(displayQuoteDate(s.date)):''}</small>`:''}</td>
   <td>${s.fees??''}</td><td><div class="qt-wb-sups">${sup||`<small>${esc(s.message||'')}</small>`}</div></td>
   <td><span class="qt-wb-pill ${s.status}">${QW_LABEL[s.status]||s.status}</span>${s.status!=='ok'&&s.suppliers?`<small>${esc(s.message||'')}</small>`:''}</td></tr>`;}).join('');
 host.innerHTML=`<div class="qt-wb-summary"><strong>${esc(p.file)}</strong><span>${p.sheets.length} sheet${p.sheets.length===1?'':'s'}</span>${['ok','check','unverified','exists','error'].filter(k=>c[k]).map(k=>`<span class="qt-wb-pill ${k}">${c[k]} ${QW_LABEL[k].toLowerCase()}</span>`).join('')}
   <span class="qt-wb-sel"><button type="button" class="qt-link" data-qt-wb-all="1">Tick all</button> · <button type="button" class="qt-link" data-qt-wb-all="0">Untick all</button></span></div>
  <div class="qt-wb-table"><table><thead><tr><th></th><th>Sheet / project</th><th>Fees</th><th>Supplier totals (MYR)</th><th>Check</th></tr></thead><tbody>${rows}</tbody></table></div>
  <div class="qt-foot"><span id="qtWbCount" class="qt-muted"></span><button type="button" class="primary" data-qt-wb-commit>Create jobs</button></div>`;
 host.addEventListener('change',e=>{if(e.target.matches('[data-qt-wb-sheet]'))qtWbCount();});
 qtWbCount();
}
function qtWbCount(){const n=$$('#qtDialog [data-qt-wb-sheet]:checked').length;const el=$('#qtWbCount');if(el)el.textContent=n?n===1?'This sheet becomes a new job.':`${n} sheets become ${n} new jobs.`:'Tick the sheets to import.';const btn=$('#qtDialog [data-qt-wb-commit]');if(btn){btn.disabled=!n;btn.textContent=n?`Create ${n} job${n>1?'s':''}`:'Create jobs';}}
async function qtWbCommit(btn){
 if(QW.busy||!QW.preview)return;const sheets=$$('#qtDialog [data-qt-wb-sheet]:checked').map(x=>x.dataset.qtWbSheet);if(!sheets.length)return;
 QW.busy=true;btn.disabled=true;btn.textContent='Creating…';
 try{
  const r=await api('/workbook-import/commit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:QW.preview.token,sheets})});
  QW.preview=null;
  $('#qtWbResult').innerHTML=`<div class="qt-wb-done"><strong>${r.created.length} job draft${r.created.length===1?'':'s'} created from ${esc(r.file)}</strong>${r.skipped?`<span class="qt-muted">${r.skipped} already existed and were left unchanged.</span>`:''}
   <ul>${r.created.map(c=>`<li><span class="qt-wb-q">${esc(c.quotationNumber)}</span> ${esc(c.sheet)} <button type="button" class="qt-link" data-qt-wb-open="${esc(c.id)}">Open →</button></li>`).join('')}</ul></div>`;
  loadLibrary();
 }catch(e){toast(e.message);btn.disabled=false;qtWbCount();}
 finally{QW.busy=false;}
}
/* V157B: look inside a past quotation (all fees, rates, details, totals) before using it. */
async function qtView(id){
 const body=$('#qtBody');body.innerHTML='<div class="qt-loading">Opening the job…</div>';
 try{QT.view=(await api('/'+encodeURIComponent(id))).quotation;qtRenderView();body.scrollTop=0;}
 catch(e){QT.view=null;body.innerHTML=`<div class="qt-empty"><strong>Could not open it</strong><span>${esc(e.message)}</span><button type="button" data-qt-view-back>← Back</button></div>`;}
}
function qtRenderView(){
 const d=QT.view,body=$('#qtBody');if(!d||!body)return;
 const saved=doc;doc=d;let totals;try{totals=d.suppliers.map(s=>tot(s));}finally{doc=saved;}
 const money=v=>MONEY(v);const m=d.meta||{};
 const cell=(r,s)=>{const b=r.bids?.[s.id];
  if(!b||b.notApplicable||!String(b.rate??'').trim())return '<td class="qt-v-na">—</td>';
  const p=price(b,m.lineRounding==='excel');
  return `<td><span>${esc(b.rate)} × ${esc(b.qty)} ${esc(b.uom||'')}${String(b.fx||'1')!=='1'?` × ${esc(b.fx)}`:''}</span><b>${p===null?'—':money(p)}</b></td>`;};
 const rows=d.sections.map(sec=>`<tr class="qt-v-sec"><th colspan="${d.suppliers.length+1}">${esc(sec.name)}</th></tr>`+sec.rows.map(r=>`<tr><td class="qt-v-fee"><strong>${esc(r.name)}</strong>${r.explanation?`<small>${esc(r.explanation).replace(/\n/g,'<br>')}</small>`:''}</td>${d.suppliers.map(s=>cell(r,s)).join('')}</tr>`).join('')).join('');
 body.innerHTML=`<div class="qt-view">
  <div class="qt-setup-head"><button type="button" class="qt-link" data-qt-view-back>← Back to the list</button>
   <h3>${esc(d.quotationNumber||'')} · ${esc(m.project||'Untitled')}${m.destination?' → '+esc(m.destination):''}</h3>
   <p class="qt-muted">${esc([m.origin,m.term,m.date?displayQuoteDate(m.date):''].filter(Boolean).join(' · '))}</p></div>
  <div class="qt-v-table"><table><thead><tr><th>Fee</th>${d.suppliers.map(s=>`<th>${esc(s.name||'Supplier')}${(s.equipmentPlan||[]).some(x=>x.type)?`<small class="qt-v-eq">${esc((s.equipmentPlan||[]).filter(x=>x.type).map(x=>(x.qty?x.qty+' × ':'')+x.type).join(', '))}</small>`:''}</th>`).join('')}</tr></thead>
   <tbody>${rows}</tbody>
   <tfoot><tr><th>Discount</th>${d.suppliers.map(s=>`<td>${money(amount(s.discount)||0)}</td>`).join('')}</tr>
    <tr><th>SST</th>${totals.map(t=>`<td>${money(t.sst)}</td>`).join('')}</tr>
    <tr class="qt-v-total"><th>Total (MYR)</th>${totals.map(t=>`<td>${t.priced?money(t.gross):'Not quoted'}</td>`).join('')}</tr></tfoot></table></div>
  <div class="qt-foot"><span>${d.sections.reduce((a,x)=>a+x.rows.length,0)} fees · ${d.suppliers.length} suppliers · read-only preview</span><span class="qt-card-btns"><button type="button" data-qt-view-back>← Back</button><button type="button" class="primary" data-qt-use="${esc(d.id)}">Use this →</button></span></div>
 </div>`;
}
const QT_SOURCE_ONLY=['sourceTotal','sourceRef','calculatedTotal','reconciled','reconciliation','invoiceRef','invoiceMatch','excelFormula','note','lumpSum','shownOnly','remark','uomPlaceholder','qtyPlaceholder','fxPlaceholder'];
function buildFromTemplate(src,opt){
 const d=docFactory();
 const m=src.meta||{};
 d.meta={...d.meta,direction:jobDir(opt.meta.direction?opt.meta:m),...(Array.isArray(m.items)?{items:m.items.slice(0,30)}:{}),origin:String(opt.meta.origin??m.origin??'').trim()||(jobDir(opt.meta.direction?opt.meta:m)==='Import'?'':d.meta.origin),customer:opt.meta.customer.trim(),site:String(opt.meta.site||'').trim(),destination:opt.meta.destination.trim(),term:opt.meta.term.trim(),project:opt.meta.project.trim(),cargo:m.cargo||'',showFx:!!m.showFx,date:qtToday(),
  notes:`Started from ${src.quotationNumber||''} ${m.project||''}`.trim()+(opt.keepRates?' (rates copied — confirm each with the new supplier quotation).':' (rates cleared; previous rates shown as hints).'),
  basedOn:{id:src.id,quotationNumber:src.quotationNumber||'',project:m.project||'',keepRates:!!opt.keepRates,at:new Date().toISOString()}};
 if(d.meta.direction==='Local'){d.meta.pickupCompany=String(opt.meta.pickupCompany||'').trim();d.meta.deliveryDate=opt.meta.deliveryDate||'';if(m.lorry)d.meta.lorry=m.lorry;if(window.BMJobStops&&BMJobStops.clean(m.via).length&&samePlace(d.meta.destination,m.destination))d.meta.via=BMJobStops.clean(m.via);else for(const sec of d.sections||[])sec.rows=(sec.rows||[]).filter(r=>!r.stop&&!r.route)}   // 1D17 · 1D55
 // 1C83: the number of trips typed — the per-trip fees of the past job take it as their QTY
 {const t=parseInt(String(opt.meta.trips||'').replace(/[^\d]/g,''),10);if(t>0)d.meta.trips=String(Math.min(t,999));}
 const idMap=new Map();
 d.suppliers=opt.suppliers.map(x=>{const old=x.from?(src.suppliers||[]).find(s=>s.id===x.from):null;const id=uuid();const renamed=!!old&&x.name.trim()!==String(old.name||'').trim();if(old)idMap.set(old.id,{id,renamed});
  return {id,name:x.name.trim(),taxBasis:old?.taxBasis,discount:'0',...(d.meta.direction==='Local'?newSst('Local'):{tax:old?.tax??'0',sstAmount:'0'}),equipmentPlan:old?structuredClone(old.equipmentPlan||[]):[]};});
 d.sections=(src.sections||[]).filter(sec=>opt.sections.has(sec.id)).map(sec=>({id:uuid(),name:sec.name,rows:(sec.rows||[]).map(r=>{
  const row={...structuredClone(r),id:uuid(),images:[],evidence:'',bids:{}};
  for(const [oldSid,b] of Object.entries(r.bids||{})){const map=idMap.get(oldSid);if(!map||!b||typeof b!=='object')continue;
   const nb=structuredClone(b);for(const k of QT_SOURCE_ONLY)delete nb[k];
   const oldRate=String(b.rate??'').trim();
   if(map.renamed){nb.rate='';delete nb.prevRate;}
   else if(!opt.keepRates){nb.rate='';if(oldRate)nb.prevRate=oldRate;else delete nb.prevRate;}
   else delete nb.prevRate;
   if(map.renamed||!opt.keepRates)delete nb.quote;   // 1C83: the lorry quote a rate came from goes with that rate
   row.bids[map.id]=nb;}
  return row;})}));
 for(const s of d.suppliers)if(s.taxBasis===undefined)delete s.taxBasis;
 // per-trip QTY: the new number of trips — times the lorries of the line when the past job's QTY was its trips × lorries
 if(d.meta.trips){const nt=+d.meta.trips,ot=parseInt(String(m.trips||'').replace(/[^\d]/g,''),10);
  for(const sec of d.sections)for(const r of sec.rows)for(const b of Object.values(r.bids||{}))if(b&&/^(trips?|per\s*trip)$/i.test(String(b.uom||'').trim())){
   const q=amount(String(b.qty||'').trim()),k=ot>0&&q>0&&Number.isInteger(q/ot)?q/ot:1;b.qty=String(nt*k);if(b.quote)b.quote.lorries=k}}
 // 1C83: fumigation / insurance of the past job (its own suppliers, outside the comparison) come across too, without rates
 if(Array.isArray(src.services)&&src.services.length)d.services=src.services.slice(0,QX_SVC_MAX).map(x=>({...x,id:uuid(),rate:opt.keepRates?x.rate:'',prevRate:opt.keepRates?undefined:(String(x.rate||'').trim()||undefined)}));
 return d;
}
async function qtCreate(btn){
 const t=QT.tpl;if(!t||!QT.src)return;
 const names=t.suppliers.map(x=>x.name.trim());
 if(names.filter(Boolean).length<2)return toast('Enter at least two supplier names');
 const dupe=names.filter(Boolean).find((n,i,a)=>a.findIndex(x=>x.toLowerCase()===n.toLowerCase())!==i);if(dupe)return toast(`Supplier “${dupe}” is listed twice`);
 const d=buildFromTemplate(QT.src,t);
 btn.disabled=true;btn.textContent='Creating…';
 try{const created=await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});d._dbRevision=created.updatedAt;d.quotationNumber=created.quotationNumber;qtClose();openEditor(d);qtGoRates();toast(`${created.quotationNumber} created from ${QT.src.quotationNumber||'past quotation'}`);}
 catch(e){toast(e.message);btn.disabled=false;btn.textContent='Create & enter rates →';}
}
/** a lorry fee of the scenario ("20'Open Truck", "Transportation — 20T 40ft", "Lorry transport") — given by the lorry quotes */
function qsIsLorryFee(f){const n=String(f&&f.name||'');let k='';try{const p=window.BMLorry?BMLorry.parse(n):null;k=p&&p.known?p.kind:''}catch(_){}
 return ['lorry','flatbed','trailer','primemover','lowloader','boxvan','tipper','curtain'].includes(k)||/\b(lorry|lorries|truck|trailer|haulage|low\s*-?\s*(?:loader|bed|boy)|(?:side|self)\s*-?\s*loader|step\s*-?\s*deck|prime\s*mover|transport(?:ation)?)\b/i.test(n)&&!/clearance|custom|document|insuran|fumigat|forklift|crane|port|thc|handling/i.test(n)}
/** 1C84 · the same for the other kinds the quotes give: a barge / vessel charter, the ocean freight of containers or LCL,
 *  the air freight, the courier charge — never the port, handling, customs or document charges around them */
const QS_NOT_FREIGHT=/clearance|custom|document|insuran|fumigat|forklift|port|thc|handling|stevedor|wharf|seal|bl\b|b\/l|telex|survey|storage|demurrage|detention|lashing|inspection/i;
function qsIsQuoteFee(f,kinds,fams){const n=String(f&&f.name||'');if(!n)return false;
 if(fams&&fams.size){let fa='';try{fa=window.BMQuoteAligner?BMQuoteAligner.family(n):''}catch(_){fa=''}if(fa&&fams.has(fa))return true}   // 1C85: a whole quotation gives this fee
 if(kinds.has('lorry')&&qsIsLorryFee(f))return true;if(QS_NOT_FREIGHT.test(n))return false;
 if(kinds.has('vessel')&&/\b(barge|vessel|lct|landing\s*craft|tug|charter|break\s*-?\s*bulk|conventional)\b/i.test(n))return true;
 if((kinds.has('container')||kinds.has('lcl'))&&/\b(ocean|sea)\s*freight\b|^\s*freight\b|\blcl\s*freight\b/i.test(n))return true;
 if(kinds.has('air')&&/\bair\s*freight\b/i.test(n))return true;
 if(kinds.has('courier')&&/\bcourier\b/i.test(n))return true;
 return false}
/** the items picked in the quotes: the scenario's own fees for them are unticked (the quotes give them) — said in the list */
function qsLorryDedupe(){const LP=window.BMJobLorryPick,sc=qsScenario();if(!LP||!sc)return;QS.lorryOff=QS.lorryOff||new Set();let n=0;
 const ch=LP.active()?LP.chosen():null;const kinds=new Set(ch?ch.types.map(t=>t.kind):[]);
 const fams=new Set(ch?ch.types.filter(t=>t.kind==='quote').map(t=>{try{return window.BMQuoteAligner?BMQuoteAligner.family(t.name):''}catch(_){return ''}}).filter(Boolean):[]);
 // what is no longer given by the quotes comes back
 for(const k of [...QS.lorryOff]){const [si,fi]=k.split(':').map(Number);const f=sc.sections[si]?.fees[fi];if(!f||!qsIsQuoteFee(f,kinds,fams)){QS.lorryOff.delete(k);QS.fees.add(k);n++}}
 if(kinds.size){for(const k of [...QS.fees]){const [si,fi]=k.split(':').map(Number);const f=sc.sections[si]?.fees[fi];if(f&&qsIsQuoteFee(f,kinds,fams)){QS.fees.delete(k);QS.lorryOff.add(k);n++}}}
 if(n){const list=$('#qsFeeList');if(list)list.innerHTML=qsFeesHtml(sc);const f2=qsFeeCount(sc);const c=$('#qsFeeCount');if(c)c.textContent=qsTickedText(sc,f2.n)+(f2.v?` · ${f2.v} other service${f2.v===1?'':'s'}`:'');qsFootText()}}
let qsTrips='';
/** asked once: the quotations, or the lorry, nobody ticked */
function qsAsk(){
 if(QS.qb&&QS.qb.on&&!QS.qb.asked&&!QS.qb.ids.some(i=>BMJobLorryPick.taken(i))&&!BMJobLorryPick.active()){QS.qb.asked=true;$('#qtBQuotes')?.scrollIntoView({block:'center',behavior:'smooth'});toast('Tick the quotations this job uses first. Or click Create job again to make it without them');return true}   // 1D48
 if(QS.lbOn&&QS.lb&&!QS.lb.lorries.size&&!QS.lorryRows.some(x=>String(x.type||'').trim())&&!QS.lb.asked){QS.lb.asked=true;$('#qtBQuotes')?.scrollIntoView({block:'center',behavior:'smooth'});toast('Tick the lorry this job needs first. Or click Create job again to make it without one');return true}   // 1D47
 if(QS.lbOn&&QS.lb&&!QS.lb.askedSide){const p=lbSides().find(p=>p.on&&!p.B.rows.some(r=>QS.lb.lorries.has(p.id+'|'+r.k)));if(p){QS.lb.askedSide=true;QS.lb.rt=p.id;qsShowQ&&qsShowQ();$('#qtBQuotes')?.scrollIntoView({block:'center',behavior:'smooth'});toast(`Tick the lorry for ${p.way} first. Or untick that route`);return true}}   // 1D59
 return false}
async function qtCreateBlank(btn){
 if(qsAsk())return;
 for(const id of ['qtBOrigin','qtBDestination']){const i=$('#'+id);if(i)i.value=placeName(i.value)}   // 1D14: "cn" is kept as China
 const d=docFactory();d.meta.direction=QS.dir;
 {const it=[...new Map([...QS.lorryRows,...(QS.dir==='Local'?[]:QS.eqRows)].map(x=>String(x.type||'').replace(/\s+/g,' ').trim().slice(0,100)).filter(x=>x.length>1).map(x=>[x.toLowerCase(),x])).values()].slice(0,30);if(it.length)d.meta.items=it}
 d.meta.project=($('#qtBProject')?.value||'').trim();d.meta.customer=($('#qtBCustomer')?.value||'').trim();d.meta.site=($('#qtBSite')?.value||'').trim();d.meta.destination=($('#qtBDestination')?.value||'').trim();
 {const o=($('#qtBOrigin')?.value||'').trim();if(o||$('#qtBOrigin'))d.meta.origin=o;}d.meta.term=($('#qtBTerm')?.value||'').trim();d.meta.date=qtToday();   // 1C69: Origin is asked too · 1C70: the term and the date were lost behind that comment
 if(QS.dir==='Local'){d.meta.pickupCompany=($('#qtBPickup')?.value||'').trim();d.meta.deliveryDate=$('#qtBDelivery')?.value||'';const via=window.BMJobStops?BMJobStops.clean(QS.via):[];if(via.length)d.meta.via=via}   // 1D17 · 1D55
 d.meta.cbm=qsFigure($('#qtBCbm')?.value);d.meta.weight=qsFigure($('#qtBWeight')?.value,true);   // 1D21: "45,000" was lost
 {const t=parseInt(String($('#qtBTrips')?.value||'').replace(/[^\d]/g,''),10);if(t>0)d.meta.trips=String(Math.min(t,999));}   // 1C83: the number of trips
 const sc=qsScenario();const LP=window.BMJobLorryPick;const lp=LP&&LP.active()?LP.chosen():null;
 // 1C87: each supplier has its own equipment (the lines for every supplier and its own lines)
 qsEqSync();const plan=qsPlanFor('');
 const custom=QS.myFees.filter(f=>!QX_SVC.test(f.name)),svcTyped=QS.myFees.filter(f=>QX_SVC.test(f.name));
 const scFees=sc?sc.sections.map((sec,si)=>({sec,fees:sec.fees.map((f,fi)=>QS.fees.has(si+':'+fi)?f:null).filter(Boolean)})):[];
 const svcFees=[...scFees.flatMap(x=>x.fees.filter(f=>QX_SVC.test(f.name))),...svcTyped];
 const anything=sc||lp||custom.length||svcFees.length||QS.sups.length;
 if(anything){
  const names=QS.sups.slice(0,MAX_SUPPLIERS);while(names.length<2)names.push('');
  const eqLp=QS.dir!=='Local'&&lp&&lp.equip||null,plans=new Map(names.map(n=>{const q=qsPlanFor(n);return [n,q.length||!eqLp?q:eqLp]}));   // 1D26
  d.suppliers=names.map(n=>({id:uuid(),name:n,discount:'0',...newSst(QS.dir),equipmentPlan:plans.get(n).map(x=>({...x}))}));
  qsWeight=d.meta.weight;qsTrips=d.meta.trips||'';
  const row=f=>{const r=rowFactory(f.name);for(const sp of d.suppliers)r.bids[sp.id]={rate:'',qty:qsQty(f,sp.equipmentPlan,d.meta.cbm),uom:f.uom||'',fx:'1'};return r};
  d.sections=scFees.map(x=>({id:uuid(),name:x.sec.name,rows:x.fees.filter(f=>!QX_SVC.test(f.name)).map(row)})).filter(x=>x.rows.length);
  if(custom.length){const sec=d.sections.find(x=>/^other/i.test(x.name));const rows=custom.map(row);if(sec)sec.rows.push(...rows);else d.sections.push({id:uuid(),name:'Other charges',rows})}
  // 1C83 / 1C84: the fees from the quotes of the route — one section per kind (Lorry transport, Vessel / barge, Freight …),
  // each ticked supplier's rate in its column, the quote it came from kept with it
  if(lp&&lp.types.length){const route=[lp.route.from,lp.route.to].filter(Boolean).join(' → ');const byDay=lp.basis==='Day',base=byDay?(lp.days||1):lp.trips;
   const NOUN={lorry:['lorry','lorries'],vessel:['vessel','vessels'],container:['container','containers']};
   const secs=new Map();
   for(const t of lp.types){const veh=t.kind==='lorry'||t.kind==='vessel';const r=rowFactory(t.name);if(t.stop)r.stop=t.stop;if(t.rt){r.route=t.rt;r.routeName=t.short;if(!t.extra)r.routeLorry=t.lk}const noun=NOUN[t.kind];
    const way1=t.way||route;r.explanation=t.explain?`${way1?way1+' · ':''}${t.explain}`:`${way1?way1+' · ':''}`+(veh?`${base} ${byDay?'day':'trip'}${base===1?'':'s'} × ${t.n} ${noun[t.n===1?0:1]}`:t.kind==='container'?`${t.n} ${noun[t.n===1?0:1]}`:t.kind==='lcl'?`${d.meta.cbm||'?'} CBM`:t.kind==='air'?`${d.meta.weight||'?'} kg`:`× ${t.n}`)+(lp.suppliers.length?' — rates from the quotes of the route':'');
    const dflt=t.kind==='quote'?{qty:t.dqty||'',uom:t.duom||''}:veh?{qty:String(base*t.n),uom:byDay?'DAY':'TRIP'}:t.kind==='container'?{qty:String(t.n),uom:'CONT'}:t.kind==='lcl'?{qty:String(d.meta.cbm||''),uom:'CBM'}:t.kind==='air'?{qty:String(d.meta.weight||''),uom:'KG'}:{qty:String(t.n),uom:''};
    for(const sp of d.suppliers){const q=lp.suppliers.find(x=>qsNorm(x.name)===qsNorm(sp.name));const c=q&&q.cells.find(x=>x.typeKey===t.key&&x.rate!=null);
     // 1C85: a fee a supplier's whole quotation does not have is not charged by it — N/A, not "not priced"
     // 1D21: but a kind of fee the others charge and its quotation does not mention at all stays open ("not priced")
     const naWhole=t.extra?!!q:t.kind==='quote'&&q&&!(q.gapKinds||[]).includes(t.fkind)&&!(q.openKeys||[]).includes(t.key)&&q.cells.some(x=>x.quote&&x.quote.src==='qr'&&lp.types.some(y=>y.kind==='quote'&&y.key===x.typeKey));
     r.bids[sp.id]=c?{rate:String(c.rate),qty:String(c.qty),uom:c.uom,fx:'1',quote:c.quote}:naWhole?{rate:'',...dflt,fx:'1',notApplicable:true}:{rate:'',...dflt,fx:'1'}}
    const name=t.section||'Lorry transport';if(!secs.has(name))secs.set(name,[]);secs.get(name).push(r)}
   d.sections.unshift(...[...secs].map(([name,rows])=>({id:uuid(),name,rows})));
   // 1C85: the SST of a whole quotation's fees (on the fees it marks) — the supplier's SST amount
   // 1C87: its discount — taken off the supplier's total (the job has no fee below zero)
   for(const sp of d.suppliers){const q=lp.suppliers.find(x=>qsNorm(x.name)===qsNorm(sp.name));if(q&&(q.sst>0||q.sst===0&&QS.dir==='Local'))sp.sstAmount=String(Math.round(q.sst*100+1e-6)/100);
    if(q&&q.discount>0)sp.discount=String(Math.round(q.discount*100)/100);
    if(q&&q.cells.some(c=>c.rate!=null)&&q.cells.every(c=>c.rate==null||(lp.types.find(t=>t.key===c.typeKey)||{}).rt))sp.forRoute=true}   // 1D59: it is here only for another route
   const veh=lp.types.filter(t=>t.kind==='lorry'),ves=lp.types.filter(t=>t.kind==='vessel');
   if(veh.length||ves.length)d.meta.lorry=[...new Set([...veh,...ves].map(t=>(t.short||t.label)+(t.n>1?' × '+t.n:'')))].join(', ');
   if(ves.length)d.meta.vessel=ves.map(t=>t.label+(t.n>1?' × '+t.n:'')).join(', ');
   if(veh.length||ves.length){d.meta.lorryBasis=lp.basis;if(byDay&&lp.days)d.meta.days=String(lp.days)}}
  // 1C83: fumigation and insurance — their own supplier, outside the comparison
  {const svcPlan=plan.length?plan:(d.suppliers[0]?.equipmentPlan||[]);
   if(svcFees.length)d.services=svcFees.map(f=>({id:uuid(),kind:qxSvcKind(f.name),name:f.name,supplier:'',rate:'',qty:qsQty(f,svcPlan,d.meta.cbm)||'1',uom:f.uom||'',note:''}));
   }
  // 1C89: the lorry from hauliers that quoted only the lorry (with the forwarders' whole quotations): beside the comparison,
  // one line per haulier and lorry — a lorry it did not quote is an empty line (never the lowest); the lowest counted
  if(lp&&lp.leg&&lp.leg.length){const legSvc=lp.leg.slice(0,QX_SVC_MAX).map(x=>({id:uuid(),kind:'Lorry transport',name:String(x.name||x.label||'Lorry').slice(0,200),supplier:String(x.supplier||'').slice(0,200),
    rate:x.rate!=null?String(x.rate):'',qty:String(x.qty||'1'),uom:String(x.uom||'TRIP'),note:x.quote?[x.quote.ref,x.quote.where,x.quote.route,x.quote.validUntil?'valid until '+x.quote.validUntil:''].filter(Boolean).join(' · ').slice(0,700):'Not quoted by this supplier',
    ...(x.quote?{src:String(x.quote.src||''),srcId:String(x.quote.id||''),srcRef:String(x.quote.ref||'').slice(0,120),srcLine:String(x.quote.lineId||''),srcVehicle:String(x.quote.vehicle||'').slice(0,120),lorries:Number(x.quote.lorries)||1}:{})}));
   d.services=[...legSvc,...(d.services||[])].slice(0,QX_SVC_MAX);
   if(!d.meta.lorry)d.meta.lorry=[...new Set(lp.leg.map(x=>x.label).filter(Boolean))].join(', ')}
  if(sc)d.meta.scenario=sc.label;
 }
 if((d.meta.via||[]).length)viaSync(d);   // 1D55: a row for the stops, also when no quotation is ticked
 btn.disabled=true;btn.textContent='Creating…';
 const nFees=d.sections.reduce((a,x)=>a+x.rows.length,0);
 try{const created=await api('',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});d._dbRevision=created.updatedAt;d.quotationNumber=created.quotationNumber;qtClose();openEditor(d);
  toast(`${created.quotationNumber} created`+(nFees?` · ${nFees} fee${nFees===1?'':'s'} ready${lp&&lp.suppliers.length?' — rates filled in from the quotes of the route':' — type the rates'}`:'')+(d.services?.length?` · ${svcWords(d.services).toLowerCase()} below the comparison`:''));if(nFees)qtGoRates();}
 catch(e){toast(e.message);btn.disabled=false;btn.textContent=anything?'Create job →':'Create blank job →';}
}
/* 1D55 (asked) · the stops of a Local job and their rows in the worksheet: "Additional pick-up point", QTY = the stops × the trips, each haulier's own price for it. The row
   comes with the first stop, follows how many there are, and goes with the last one */
/** what the haulier's own quotation asks for a stop, for the lorry this job has from it */
function viaPrice(d,sid,kind){const LP=window.BMJobLorryPick,LQ=window.BMLocalQuotes,V=window.BMJobStops;if(!LP||!LQ||!V)return null;let best=null;
 for(const s of d.sections)for(const r of s.rows){const q=r.stop||r.route?null:(r.bids?.[sid]||{}).quote;if(!q||q.src!=='qr'||!q.id)continue;const rec=LP.records().find(x=>x.id===q.id);if(!rec)continue;
  const W=LQ.rows([rec]),named=W.filter(w=>String(w.l.type||'').replace(/\s+/g,' ').trim()===String(q.vehicle||''));   // by its words: a price replaced since moved the places
  for(const w of named.length?named:W)if(named.length||String(LP.lineAt(rec,w.l))===String(q.lineId)){const l=V.fee(w.extra,kind);if(l&&(!l.currency||l.currency==='MYR')&&(!best||Number(l.rate)>best.rate))best={rate:Number(l.rate),sst:l.sst?Number(rec.sstPercent)||0:0,quote:{src:'qr',id:q.id,ref:q.ref,where:q.where,validUntil:q.validUntil,state:q.state,route:q.route,at:q.at,lineId:String(LP.lineAt(rec,l)),vehicle:String(l.type||''),rate:Number(l.rate),per:'TRIP'}}}}
 return best}
/** 1D59: a route with a lorry of its own is no stop of the other lorry; after an Excel import only the name of its row says so ("Pick up: from Alpha Works, Kapar (Platform 45ft)") */
function ownVia(d){const key=v=>' '+String(v||'').toUpperCase().replace(/[^A-Z0-9]+/g,' ').trim()+' ',N=d.sections.flatMap(s=>s.rows.filter(r=>!r.stop).map(r=>key(String(r.name||'').split('\n')[0])));return (d.meta.via||[]).map(x=>x.own||key(x.place).trim()&&N.some(n=>[' FROM',' TO'].some(w=>n.endsWith(w+key(x.place))||/^ (?:PICK UP|DROP OFF) /.test(n)&&n.includes(w+key(x.place))))?{...x,own:true}:x)}
/** 1D60 (asked): what is picked up or dropped off somewhere else has a section of its own, under the lorries */
function pickSection(d){const V=window.BMJobStops;let s=d.sections.find(x=>x.name===V.SECTION);if(s)return s;s=sectionFactory(V.SECTION);const i=d.sections.findIndex(x=>/lorry|transport|haulage/i.test(x.name));d.sections.splice(i<0?d.sections.length:i+1,0,s);return s}
const pickTidy=d=>{const V=window.BMJobStops;d.sections=d.sections.filter(s=>s.name!==V.SECTION||s.rows.length)};
function viaSync(d,sid){const V=window.BMJobStops;if(!V||!d)return 0;const tax=(sp,b,more)=>{const pct=b.quote&&Number(b.quote.sst)||0;if(pct&&more&&String(sp.sstAmount||'').trim())sp.sstAmount=String(Math.max(0,Math.round((Number(sp.sstAmount)+more*pct/100)*100)/100))};   // its SST is an amount: what the stop adds is added
 const C=V.count(jobDir(d.meta)==='Local'?ownVia(d):[]),trips=Math.max(1,parseInt(String(d.meta.trips||'').replace(/[^\d]/g,''),10)||1);let k=0;
 for(const kind of ['pick','drop']){const n=C[kind];let at=null;for(const s of d.sections)for(const r of s.rows)if(r.stop===kind)at={s,r};
  if(!n){if(at){at.s.rows=at.s.rows.filter(x=>x!==at.r);pickTidy(d);k++;for(const sp of d.suppliers){const b=at.r.bids?.[sp.id];if(b&&!b.notApplicable)tax(sp,b,-(Number(b.rate)||0)*(Number(b.qty)||0))}}continue}
  if(!at)for(const s of d.sections)for(const r of s.rows)if(!at&&!r.route&&V.kinds(String(r.name||'').split('\n')[0]).includes(kind)){at={s,r};r.stop=kind}   // typed by hand before: that one is the row
  if(!at){const s=pickSection(d);const r=rowFactory(V.NAME[kind]);r.stop=kind;s.rows.push(r);at={s,r};k++}
  const words=`${n} stop${n===1?'':'s'} on the way`;if(!at.r.explanation||/ on the way$/.test(at.r.explanation))at.r.explanation=words;
  for(const sp of d.suppliers){const b=at.r.bids[sp.id]||(at.r.bids[sp.id]={rate:'',qty:'',uom:'TRIP',fx:'1'}),was=(Number(b.rate)||0)*(Number(b.qty)||0);if(b.notApplicable)continue;
   const hand=at.r.stopQty!==undefined&&sid!==sp.id&&String(b.qty??'').trim()&&String(b.qty)!==String(at.r.stopQty)&&String(b.qty)!==String(n*trips);   // 1D58: two lorries stop there, QTY 2 typed by hand: it stays
   if(!String(b.uom||'').trim())b.uom='TRIP';if(!hand&&/^(trips?|per\s*trip)$/i.test(b.uom)&&b.qty!==String(n*trips)){b.qty=String(n*trips);k++}
   const p=String(b.rate??'').trim()?null:viaPrice(d,sp.id,kind);if(p){b.rate=String(p.rate);b.quote={...p.quote,sst:p.sst};k++}if(b.quote&&!hand)b.quote.lorries=n;
   tax(sp,b,(Number(b.rate)||0)*(Number(b.qty)||0)-was)}at.r.stopQty=String(n*trips)}
 return k}
function viaPaint(){const box=$('#jobVia');if(!box||!window.BMJobStops||!doc)return;const local=jobDir(doc.meta)==='Local',L=Array.isArray(doc.meta.via)?doc.meta.via:[];box.hidden=!local||!L.length&&cantEdit();if(box.hidden)return;
 const LP0=window.BMJobLorryPick;if(LP0&&LP0.load&&LP0.age&&LP0.age()===0&&!viaPaint.asked){viaPaint.asked=true;LP0.load().then(()=>{if(doc&&!$('#jobVia')?.contains(document.activeElement))viaPaint()}).catch(()=>{})}
 BMJobStops.edit(box,{esc,same:endSame,page:true,...jobSideCfg,ro:()=>cantEdit()||window.BM_QUOTATION_CAN_EDIT===false,title:()=>doc.meta.project,routes:jobWaysKept,job:()=>({origin:doc.meta.origin,destination:doc.meta.destination,at:-1}),wire:i=>wireStop(i,()=>({project:doc.meta.project,origin:doc.meta.origin,destination:doc.meta.destination,via:doc.meta.via})),get:()=>doc.meta.via||[],set:(L,done)=>{if(cantEdit())return;const S0=BMJobStops.state(jobViaCfg());doc.meta.via=L;if(!done){changed();return}
  {const S1=BMJobStops.state(jobViaCfg());let k=0;for(const w of S1.W){const o=S0.W.find(x=>x.id===w.id);if(w.is!=='stop'||w.v<0||!o||o.v===undefined||o.v<0||S0.V[o.v].kind===S1.V[w.v].kind)continue;for(const {r} of sideRows(w.id))if(r.routeName&&r.name===BMJobStops.title(w,S0.V[o.v].kind,r.routeName)){r.name=BMJobStops.title(w,S1.V[w.v].kind,r.routeName);if(r.description)r.description=r.name;k++}}if(k)renderSections()}
  const go=()=>{if(!doc||cantEdit())return;const n=viaSync(doc);if(n){renderSections();renderTotals()}changed()},LP=window.BMJobLorryPick;LP&&LP.load?LP.load().then(go,go):go()}})}
/** the routes of the project of this job, as Quote Data has them now */
function jobWays(d){const LP=window.BMJobLorryPick,C=window.BMQuoteCalc,v=String(d.meta.project||'').trim();if(!LP||!LP.projectTrips||!C||!C.tripGroups||v.length<3)return [];const L=LP.projectTrips(v).map(x=>x.r).filter(r=>(r.origin||r.destination)&&(!LP.jobWay(r)||LP.jobWay(r)==='Local'));return C.tripGroups(L).map(g=>{const b=C.fullest(g);return {origin:b.origin||'',destination:b.destination||'',ids:g.map(r=>r.id)}})}
/* 1D59 (asked) · the same on the page of a job: a route ticked, its lorry ticked, and the row is in the worksheet with every supplier's price for that route */
const JS={id:'',rt:'',at:null,ways:null};
const jobWaysKept=()=>{const all=window.BMJobLorryPick?.records?.()||[],k=doc.id+'|'+doc.meta.project;if(JS.at!==all||JS.k!==k){JS.at=all;JS.k=k;JS.ways=jobWays(doc)}if(JS.id!==doc.id){JS.id=doc.id;JS.rt=''}return JS.ways};
const sideRows=id=>doc.sections.flatMap(s=>s.rows.filter(r=>r.route===id).map(r=>({s,r})));
const jobSide=id=>{const S=BMJobStops.state(jobViaCfg()),w=S.W.find(x=>x.is==='stop'&&x.id===id);return w?sidePart(w,S.V):null};
const jobViaCfg=()=>({routes:jobWaysKept,job:()=>({origin:doc.meta.origin,destination:doc.meta.destination,at:-1}),same:endSame,page:true,get:()=>doc.meta.via||[]});
function sideLorries(p){const M=new Map();for(const {r} of sideRows(p.id))if(r.routeLorry){const b=Object.values(r.bids||{}).find(b=>b&&b.quote&&b.quote.lorries>0);M.set(p.id+'|'+r.routeLorry,b?b.quote.lorries:1)}return M}
const jobSideCfg={priced:w=>!!(sideBoard(w.ids)||{rows:[]}).rows.length,shown:()=>JS.rt||'-',show:id=>{JS.rt=JS.rt===id?'':id},
 note:(w,on)=>{if(w.is==='main')return '';const L=sideRows(w.id).filter(x=>x.r.routeLorry).map(x=>String(x.r.name||'').split('\n')[0]);return L.length?'In the worksheet: '+L.join(' + '):on&&sideBoard(w.ids)?.rows.length?'Tick its lorry':sideFrom(sideBoard(w.ids))},
 ticked:(w,on)=>{const B=sideBoard(w.ids);if(!on){const p={id:w.id};for(const {r} of sideRows(w.id))sideDrop(r);if(JS.rt===p.id)JS.rt='';sideDone();return}if(!B||!B.rows.length)return;JS.rt=w.id;if(B.rows.length===1){const p=sidePart({...w,v:-1},[]);sidePut(p,B.rows[0].k,1);sideDone()}},
 below:()=>{const p=JS.rt?jobSide(JS.rt):null;if(!p)return '';const LB=window.BMLorryBoard,B=LB.join([p]);return `<div class="js-below">${LB.html(B,{lorries:sideLorries(p),off:new Set()},{esc,money:MONEY,doc:lbDoc,when:lbWhen,open:true,ended:qsEnded,trips:1,max:99,rt:p.id,sups:false,foot:false,title:'Lorry prices',sub:p.way})}</div>`}};
function sideDone(){renderSupplierBar();renderSections();renderTotals();scheduleSupplierFit();changed()}
const sideTax=(sp,b,sign)=>{const pct=b&&b.quote&&Number(b.quote.sst)||0,sum=(Number(b&&b.rate)||0)*(Number(b&&b.qty)||0)*pct/100;if(sum&&String(sp.sstAmount??'').trim())sp.sstAmount=String(Math.max(0,Math.round((Number(sp.sstAmount)+sign*sum)*100)/100))};
/** a row goes: its SST too, and a supplier that came only for this route */
function sideDrop(row){for(const s of doc.sections)s.rows=s.rows.filter(r=>r!==row);pickTidy(doc);for(const sp of doc.suppliers)sideTax(sp,row.bids?.[sp.id],-1);
 if(row.routeLorry){const base=String(row.routeName||''),L=String(doc.meta.lorry||'').split(',').map(x=>x.trim()).filter(Boolean);if(L.includes(base)&&!flatRows().some(({r})=>r.routeName===base||String(r.name||'').startsWith(base))){doc.meta.lorry=L.filter(x=>x!==base).join(', ');syncProjectInputs(doc.meta)}}
 if(row.routeLorry&&!sideRows(row.route).some(x=>x.r.routeLorry))for(const {r} of sideRows(row.route))sideDrop(r);
 for(const sp of [...doc.suppliers])if(sp.forRoute&&doc.suppliers.length>2&&!flatRows().some(({r})=>String(r.bids?.[sp.id]?.rate??'').trim())){doc.suppliers=doc.suppliers.filter(x=>x!==sp);for(const {r} of flatRows())delete r.bids[sp.id]}}
/** the lorry of a route comes in: a row, each supplier's price of that route, a supplier that is not in the job yet gets a column */
function sidePut(p,k,n){const LB=window.BMLorryBoard,LP=window.BMJobLorryPick,trips=Math.max(1,parseInt(String(doc.meta.trips||'').replace(/[^\d]/g,''),10)||1),B=LB.join([p]),ch=LB.chosen(B,{lorries:new Map([[p.id+'|'+k,n]]),off:new Set()},{trips,max:99,today:todayIso(),paper:LP.paperId,lineAt:LP.lineAt}),left=[];
 const priced=sp=>flatRows().some(({r})=>String(r.bids?.[sp.id]?.rate??'').trim());
 const col=new Map();for(const x of ch.suppliers){if(!x.cells.some(c=>c.rate>0))continue;const key=LP.normSup(x.name);let sp=doc.suppliers.find(s=>s.name&&LP.normSup(s.name)===key);
  if(!sp){sp=doc.suppliers.find(s=>!String(s.name||'').trim()&&!priced(s));if(sp)sp.name=x.name;else if(doc.suppliers.length<MAX_SUPPLIERS){sp={id:uuid(),name:x.name,discount:'0',...newSst(jobDir(doc.meta)),equipmentPlan:[]};doc.suppliers.push(sp)}else{left.push(x.name);continue}sp.forRoute=true;sp.sstAmount='0'}
  else if(!String(sp.sstAmount??'').trim()&&!priced(sp))sp.sstAmount='0';col.set(sp.id,x)}
 const sec=doc.sections.find(s=>s.rows.some(r=>r.route===p.id))||pickSection(doc);
 for(const t of ch.types){if(t.extra&&sideRows(p.id).some(x=>x.r.name===t.name))continue;const r=rowFactory(t.name);r.route=p.id;r.routeName=t.short;if(!t.extra){r.routeLorry=t.lk;const L=String(doc.meta.lorry||'').split(',').map(x=>x.trim()).filter(Boolean);if(!L.includes(t.short)){doc.meta.lorry=[...L,t.short].join(', ').slice(0,300);syncProjectInputs(doc.meta)}}r.explanation=`${p.way} · ${trips} trip${trips===1?'':'s'} × ${n} lorr${n===1?'y':'ies'}`;
  for(const sp of doc.suppliers){const c=col.get(sp.id)?.cells.find(c=>c.typeKey===t.key);r.bids[sp.id]=c?{rate:String(c.rate),qty:String(c.qty),uom:c.uom,fx:'1',quote:c.quote}:{rate:'',qty:String(trips*n),uom:'TRIP',fx:'1'};if(c)sideTax(sp,r.bids[sp.id],1)}
  const last=sec.rows.reduce((m,x,i)=>x.stop?m:i,-1);sec.rows.splice(last+1,0,r)}
 if(left.length)toast(`Up to ${MAX_SUPPLIERS} suppliers per job. Not added: ${left.join(', ')}`)}
document.addEventListener('click',e=>{const b=e.target.closest?.('#jobVia .lb button, #jobVia .lb input');if(!b||!doc||cantEdit())return;const d=b.dataset,p=JS.rt?jobSide(JS.rt):null;if(d.lbOpen!==undefined){qsOpenQuote('qr:'+window.BMJobLorryPick.paperId(d.lbOpen));return}if(!p)return;
 const on=sideLorries(p),drop=k=>{for(const {r} of sideRows(p.id))if(p.id+'|'+r.routeLorry===k)sideDrop(r)},put=(k,n)=>sidePut(p,k.slice(p.id.length+1),n);let at='';
 if(d.lbLorry!==undefined){on.has(d.lbLorry)?drop(d.lbLorry):put(d.lbLorry,1);at=`[data-lb-lorry="${CSS.escape(d.lbLorry)}"]`}
 else if(d.lbN!==undefined){const n=Math.max(1,Math.min(20,(on.get(d.lbN)||1)+Number(d.d)));sideCount(p,d.lbN,n);at=`[data-lb-n="${CSS.escape(d.lbN)}"][data-d="${d.d}"]`}
 else if(d.lbAll!==undefined){for(const r of p.B.rows){const k=p.id+'|'+r.k;if(d.lbAll==='1'){if(!on.has(k))put(k,1)}else if(on.has(k))drop(k)}at='[data-lb-all]'}else return;
 if(sideRows(p.id).length&&!p.on)doc.meta.via=[...(doc.meta.via||[]),{kind:p.w.kind,place:p.w.place,own:true}];sideDone();viaPaint();$('#jobVia '+at)?.focus({preventScroll:true})});
/** how many of that lorry: QTY and SST go along */
function sideCount(p,k,n){for(const {r} of sideRows(p.id))if(p.id+'|'+r.routeLorry===k)for(const sp of doc.suppliers){const b=r.bids?.[sp.id];if(!b||b.notApplicable)continue;const was=b.quote&&b.quote.lorries>0?b.quote.lorries:Number(b.qty)||1,trips=Math.max(1,parseInt(String(doc.meta.trips||'').replace(/[^\d]/g,''),10)||1);sideTax(sp,b,-1);b.qty=String(/^(trips?|per\s*trip|lot|set|unit)$/i.test(b.uom||'')?trips*n:Math.round((Number(b.qty)||1)/was*n*100)/100);if(b.quote)b.quote.lorries=n;sideTax(sp,b,1)}
 for(const {r} of sideRows(p.id))if(p.id+'|'+r.routeLorry===k)r.explanation=String(r.explanation||'').replace(/ × \d+ lorr(?:y|ies)$/,` × ${n} lorr${n===1?'y':'ies'}`)}
/* 1D56 (asked) · a job made before the lorries were known by their kind has "Lorry" and "Platform 30T, 45ft" on two rows for the same lorry: said above the table, one click makes
   them one. Only rows filled from Quote Data, and only when no haulier has a price in both */
function lorryTwins(d){const LP=window.BMJobLorryPick,LB=window.BMLorryBoard;if(!d||!LP||!LB||!LP.records||jobDir(d.meta)!=='Local')return [];const t=v=>String(v||'').replace(/\s+/g,' ').trim(),rows=[],ids=new Set();
 for(const s of d.sections)for(const r of s.rows){if(r.stop||r.route)continue;const Q=Object.entries(r.bids||{}).filter(([,b])=>b&&b.quote&&b.quote.src==='qr'&&b.quote.id&&!b.notApplicable&&String(b.rate??'').trim());if(!Q.length)continue;rows.push({s,r,Q});for(const [,b] of Q)ids.add(b.quote.id)}
 if(!rows.length)return [];const recs=LP.records().filter(x=>ids.has(x.id)&&(x.mode==='Land'||!x.mode));if(!recs.length)return [];const B=LB.build(recs.map(r=>({r})),{normSup:LP.normSup}),at=new Map();
 for(const b of B.rows)for(const c0 of Object.values(b.cells))for(const c of [c0,...(c0.more||[])]){const k=LP.paperId(c.r.id)+'|'+t(c.l.type);at.set(k,at.has(k)&&at.get(k)!==b?null:b)}
 const by=new Map();for(const x of rows){const K=new Set(x.Q.map(([,b])=>at.get(b.quote.id+'|'+t(b.quote.vehicle))));const b=K.size===1?[...K][0]:null;if(!b||!b.w.load)continue;if(!by.has(b))by.set(b,[]);by.get(b).push(x)}
 const out=[];for(const [b,L] of by){const S=L.flatMap(x=>x.Q.map(([sid])=>sid)),name=x=>t(String(x.r.name||'').split('\n')[0]);if(new Set(S).size!==S.length)continue;if(L.length>1||/^lorry(?:, size not written)?$/i.test(name(L[0]))&&b.name!==name(L[0]))out.push({name:b.name,L,was:L.map(name)})}
 return out}
function lorryTwinsPaint(){const el=$('#qxTwins');if(!el)return;const T=cantEdit()?[]:lorryTwins(doc);el.hidden=!T.length;el.innerHTML=T.map((x,i)=>`<div><p>${x.L.length>1?`<b>${x.was.map(v=>'\u201c'+esc(v)+'\u201d').join(' and ')} are the same lorry.</b> It is a ${esc(x.name)}.`:`<b>\u201c${esc(x.was[0])}\u201d is a ${esc(x.name)}.</b>`}</p><button type="button" data-twins="${i}">${x.L.length>1?'Put them on one row':'Change the name'}</button></div>`).join('')}
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-twins]');if(!b||!doc||cantEdit())return;const x=lorryTwins(doc)[+b.dataset.twins];if(!x)return;const keep=x.L[0].r;
 for(const o of x.L.slice(1)){for(const [sid,bid] of o.Q)keep.bids[sid]=bid;o.s.rows=o.s.rows.filter(r=>r!==o.r)}
 keep.name=x.name;if(keep.description)keep.description=x.name;renderSections();renderTotals();changed();toast(x.L.length>1?`One row now: ${x.name}`:`Changed to ${x.name}`)});
{const later=()=>{clearTimeout(lorryTwinsPaint._t);lorryTwinsPaint._t=setTimeout(()=>{const LP=window.BMJobLorryPick,d=doc;if(!d||jobDir(d.meta)!=='Local'||!LP||!LP.load){lorryTwinsPaint();return}LP.load().then(()=>{if(doc===d)lorryTwinsPaint()}).catch(()=>{})},500)};
 const _rs=renderSections;renderSections=function(){const o=_rs.apply(this,arguments);later();return o};const _ms=refreshManagementStatus;refreshManagementStatus=function(){const o=_ms.apply(this,arguments);later();return o}}
/* 1D62 · 1D63 (asked) · the prices that came from Quote Data are looked at again (quote_links.js): a price corrected there, a fee or a quotation deleted there is said above the table.
   One line first; opened, one row for each: the fee and the supplier, which quotation it is, the price here, the price there. Nothing changes by itself. An approved job stays as it was */
const qxLinkOpt=()=>{const LP=window.BMJobLorryPick;return {paperId:LP.paperId,normSup:LP.normSup}};
function qxLinks(){const LP=window.BMJobLorryPick,K=window.BMQuoteLinks;return doc&&LP&&LP.records&&K&&!cantEdit()?K.check(doc,LP.records(),qxLinkOpt()):[]}
function qxLinksPaint(){const el=$('#qxLinks');if(!el)return;const L=qxLinks(),rm=v=>'RM '+MONEY(v),n=L.length,open=qxLinksPaint.open??n<=2;el.hidden=!n;
 for(const m of $$('#sectionList .qx-qsrc.moved'))m.classList.remove('moved');
 for(const x of L){const m=$(`#sectionList .qx-qsrc[data-qsrc-row="${CSS.escape(x.row)}"][data-qsrc-sid="${CSS.escape(x.sid)}"]`);if(m)m.classList.add('moved')}
 if(!n){el.innerHTML='';return}
 const no=x=>x.toRef||x.ref||'Quotation',there=x=>x.kind==='price'?`<b>${rm(x.now)}</b>${x.as&&qsNorm(x.as)!==qsNorm(x.name)?`<small>${esc(x.as)}</small>`:''}`:x.kind==='line'?`<b>Not there any more</b>${x.by?`<small>${esc(x.by)} replaced it</small>`:''}`:x.kind==='parts'?x.parts.slice(0,4).map(p=>`<small>${esc(p.type)}: ${p.was==null?`<b>${rm(p.now)}, there again</b>`:`${rm(p.was)} before, <b>${p.now==null?'not there any more':rm(p.now)+' now'}</b>`}</small>`).join('')+(x.parts.length>4?`<small>and ${x.parts.length-4} more</small>`:''):x.kind==='gone'?'<b>Quotation deleted</b>':`<b>Quotation not used any more</b>${x.by?`<small>${esc(x.by)} replaced it</small>`:''}`;
 const from=x=>{const id=x.toId||x.id,t=[x.toRef?`the price here is from ${x.ref}`:x.quoteRef?'their no. '+x.quoteRef:'',x.toRoute||x.route].filter(Boolean);return `${id&&x.kind!=='gone'?`<a href="#" role="button" class="qxl-go" data-qlink-open="${esc(id)}" title="Open this quotation">${esc(no(x))}</a>`:`<b>${esc(no(x))}</b>`}${t.map(v=>`<small>${esc(v)}</small>`).join('')}`};
 // the prices of one quotation stand together
 const at=new Map(),R=L.map((x,i)=>({x,i,g:at.get(no(x)+x.sid)??(at.set(no(x)+x.sid,at.size),at.size-1)})).sort((p,q)=>p.g-q.g||p.i-q.i),P=R.filter(y=>y.x.now>0),nq=at.size,names=[...new Map(R.map(({x})=>[no(x)+x.sid,`${esc(no(x))} (${esc(x.supplier)})`])).values()];
 el.innerHTML=`<div class="qxl-h"><p><b>${n===1?'One price in this job is':n+' prices in this job are'} not the same as in Quote Data now.</b> ${open?'Nothing changes until you click.':`From ${names.slice(0,4).join(', ')}${nq>4?` and ${nq-4} more`:''}.`}</p><button type="button" data-qlink-show="${open?0:1}" aria-expanded="${open}">${open?'Hide':'See which'}</button></div>${open?`<div class="qxl-t" role="table" aria-label="Prices that are not the same"><div class="qxl-r h" role="row"><span role="columnheader">Fee and supplier</span><span role="columnheader">Quotation</span><span role="columnheader">In this job</span><span role="columnheader">In Quote Data now</span><span></span></div>${R.map(({x,i})=>`<div class="qxl-r" role="row"><span role="cell"><a href="#" role="button" class="qxl-go" data-qlink-go="${i}" title="Show this price in the table">${esc(x.name)}</a><small>${esc(x.supplier)}</small></span><span role="cell" data-l="Quotation">${from(x)}</span><span role="cell" data-l="In this job">${rm(x.was)}</span><span role="cell" data-l="In Quote Data now">${there(x)}</span><span role="cell" class="do">${x.now>0?`<button type="button" data-qlink="${i}" data-do="use">Use ${rm(x.now)}</button>`:x.kind==='parts'&&x.now!==0||x.kind==='old'?'':`<button type="button" data-qlink="${i}" data-do="out">Empty this price</button>`}<button type="button" data-qlink="${i}" data-do="keep">Keep ${rm(x.was)}</button></span></div>`).join('')}</div>${n>2?`<footer>${P.length>1?`<button type="button" data-qlink-all="use" data-ids="${P.map(y=>y.i).join()}">Use all ${P.length} new prices</button>`:''}<button type="button" data-qlink-all="keep" data-ids="${R.map(y=>y.i).join()}">Keep all ${n} prices of this job</button></footer>`:''}`:''}`}
document.addEventListener('click',e=>{const box=e.target.closest?.('#qxLinks'),t=box&&e.target.closest('button,a'),D=t&&t.dataset;if(!D||!doc)return;e.preventDefault();
 if(D.qlinkShow!==undefined){qxLinksPaint.open=D.qlinkShow==='1';qxLinksPaint();$('#qxLinks [data-qlink-show]')?.focus({preventScroll:true});return}
 if(D.qlinkOpen){let P=null;try{P=window.parent!==window?window.parent:null}catch(_){P=null}try{if(P&&P.BMRequestView&&P.BMRequestView.openQuoteRecord)P.BMRequestView.openQuoteRecord(D.qlinkOpen);else toast('Open it in Quote Data, in the menu on the left')}catch(_){}return}
 if(cantEdit())return;const L=qxLinks(),of=i=>{const x=L[+i],b=x&&flatRows().find(y=>y.r.id===x.row)?.r.bids?.[x.sid];return b&&b.quote?{x,b}:null};
 if(D.qlinkGo!==undefined){const y=of(D.qlinkGo),i=y&&$(`#sectionList input[data-bid="${CSS.escape(y.x.row)}"][data-sid="${CSS.escape(y.x.sid)}"][data-key="rate"]`);if(i){i.scrollIntoView({block:'center',inline:'nearest'});i.focus({preventScroll:true})}return}
 const how=D.qlinkAll||D.do,A=(D.qlinkAll?String(D.ids).split(','):[D.qlink]).map(of).filter(Boolean);if(!how)return;if(!A.length){qxLinksPaint();return}
 const go=({x,b})=>{if(how==='keep')b.quote.kept=x.sig;else if(how==='use'){b.rate=String(x.now);b.quote.rate=x.now;b.quote.at=todayIso();delete b.quote.kept;if(x.as)b.quote.vehicle=x.as;
  if(x.next){const on=new Set(x.next.map(p=>p.d)),off=[...(b.quote.off||[]),...b.quote.parts].filter(p=>!on.has(p.d));if(off.length)b.quote.off=off.slice(-20);else delete b.quote.off;b.quote.parts=x.next;b.quote.vehicle=x.next.map(p=>`${p.d} ${MONEY(p.a)}`).join(' \u00b7 ').slice(0,300);delete b.quote.sst;delete b.quote.sstMix;const k=sstIn(b.quote);if(k){b.quote.sst=k.pct;if(k.mix)b.quote.sstMix=k.mix}}if(x.toId)Object.assign(b.quote,{id:x.toId,ref:x.toRef,lineId:x.lineId,route:x.toRoute,validUntil:x.until,state:'valid'})}else{b.rate='';delete b.quote}};
 if(how==='keep')A.forEach(go);else sstFollow(doc,()=>A.forEach(go));
 renderSupplierBar();renderSections();renderTotals();changed();const x=A[0].x;toast(A.length>1?`${A.length} prices ${how==='use'?'changed':'stay as they are'}`:how==='use'?`${x.name}: RM ${MONEY(x.now)} now`:how==='out'?`${x.name}: the price is taken out`:`${x.name}: RM ${MONEY(x.was)} stays`)});
{const later=()=>{clearTimeout(qxLinksPaint._t);qxLinksPaint._t=setTimeout(()=>{const LP=window.BMJobLorryPick,d=doc;if(qxLinksPaint.doc!==(d&&d.id)){qxLinksPaint.doc=d&&d.id;qxLinksPaint.open=undefined}
  if(!d||cantEdit()||!LP||!LP.load||!d.sections.some(s=>s.rows.some(r=>Object.values(r.bids||{}).some(b=>b&&b.quote&&b.quote.src==='qr')))){const el=$('#qxLinks');if(el)el.hidden=true;return}LP.load().then(()=>{if(doc===d)qxLinksPaint()}).catch(()=>{})},600)};
 const _rs=renderSections;renderSections=function(){const o=_rs.apply(this,arguments);later();return o};const _ms=refreshManagementStatus;refreshManagementStatus=function(){const o=_ms.apply(this,arguments);later();return o};
 window.addEventListener('storage',e=>{if(e.key==='bm.qr.changed')setTimeout(later,1500)})}
function qtGoRates(){
 setTimeout(()=>{const panel=$('#worksheetPanel');panel?.scrollIntoView({block:'start',behavior:'smooth'});const first=$$('#sectionList input[data-key="rate"]').find(i=>!i.value.trim());setTimeout(()=>{first?.focus({preventScroll:false});first?.select?.()},350);},60);
}
function qtPending(){
 if(!doc)return {total:0,left:0};let total=0,left=0;
 for(const sec of doc.sections)for(const r of sec.rows)for(const s of doc.suppliers){const b=r.bids?.[s.id];if(b&&b.prevRate){total++;if(!String(b.rate??'').trim()&&!b.notApplicable)left++;}}
 return {total,left};
}
function qtBanner(){
 const panel=$('#worksheetPanel');if(!panel)return;let bar=$('#qtBanner');
 const based=doc?.meta?.basedOn;const p=qtPending();
 if(!doc||!based||(!p.total&&!based.keepRates)){bar?.remove();return}
 if(!bar){bar=document.createElement('div');bar.id='qtBanner';bar.className='qt-banner';bar.setAttribute('role','status');panel.querySelector('.worksheet-toolbar')?.before(bar);}
 const done=p.total-p.left;const pct=p.total?Math.round(done/p.total*100):100;
 bar.innerHTML=`<div class="qt-banner-main"><span class="qt-eyebrow">STARTED FROM ${esc(based.quotationNumber||'')} · ${esc(based.project||'')}</span><strong>${based.keepRates?'Rates copied — confirm each against the new supplier quotations.':p.left?`${p.left} of ${p.total} rates still to update`:'All copied fees have new rates ✓'}</strong><small>${based.keepRates?'Edit only what changed. Delete fees you do not need with ×, or + Add fee.':'Grey numbers are the old rates. Type the new rate · type <kbd>=</kbd> to keep the old one · × deletes a fee you do not need.'}</small></div>${based.keepRates?'':`<div class="qt-banner-meter" aria-hidden="true"><span style="width:${pct}%"></span></div><button type="button" data-qt-next>Next rate to update →</button>`}`;
}
document.addEventListener('click',e=>{const b=e.target.closest('#qtBanner [data-qt-next]');if(!b)return;const first=$$('#sectionList input[data-key="rate"]').find(i=>!i.value.trim()&&i.dataset.prev);if(first){first.scrollIntoView({block:'center'});first.focus();}else toast('No empty rates left');});
// “=” in an empty rate cell re-uses the previous quotation's rate.
$('#sectionList').addEventListener('input',e=>{
 const el=e.target;if(el.dataset?.key!=='rate'||!el.dataset.prev)return;
 if(el.value.trim()==='='){el.value=el.dataset.prev;el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));}
 clearTimeout(qtBanner._t);qtBanner._t=setTimeout(qtBanner,250);
},true);
{const _qtOpenEditor=openEditor;openEditor=function(d){_qtOpenEditor(d);qtBanner();};}
{const _oe2=openEditor;openEditor=function(d){_oe2(d);try{const b=$('#qxPlPick');if(b)b.hidden=true;qxPlNote()}catch(_){}};}   // 1C65
{const _qtRender=renderSections;renderSections=function(){_qtRender();qtBanner();};}
$('#createQuotation').onclick=()=>qtOpen();

/* ── 1C83 · Fumigation & insurance: quoted by their own suppliers (not the forwarders compared in the worksheet), so
   they are kept beside the comparison — doc.services — and added on top of every supplier's total: the grand total.
   A fee of the comparison that is fumigation or insurance can be moved out with one click. ── */
const QX_SVC_MAX=20;
/** 1C89 · what is kept beside the comparison, in words: fumigation & insurance (as before), the lorry from a haulier
 *  ("Lorry transport"), or both */
function svcWords(list){const L=Array.isArray(list)?list:(doc&&Array.isArray(doc.services)?doc.services:[]);const k=new Set(L.map(x=>x&&x.kind||'Other service'));
 const lorry=k.has('Lorry transport'),fi=[...k].some(x=>x!=='Lorry transport');return lorry&&fi?'Lorry transport and other services':lorry?'Lorry transport':'Other services'}   // 1D64 (asked): not only fumigation and insurance
function svcList(){if(!doc)return [];if(!Array.isArray(doc.services))doc.services=[];return doc.services}
function svcAmount(x){const r=rateAmount(x&&x.rate);const q=amount(String(x&&x.qty!=null&&String(x.qty).trim()!==''?x.qty:'1').replace(/,/g,'').trim());
 return r&&r.currency!=='USD'&&r.value>=0&&q!==null&&q>0?round(r.value*q):null}
/** 1C85 · two suppliers quoting the same service (two fumigation quotes): one is counted — the one chosen (pick), else
 *  the lowest supplier of that kind; one supplier only: all its lines count */
/** 1D16 · what is one and the same service: fumigation is fumigation; two "Other service" lines only when they have the same
 *  name (a survey and a courier are both paid, whoever charges them) — the same rule in workorders.py */
const svcKind=x=>{const k=x&&x.kind||'Other service';return k==='Other service'?k+'|'+String(x&&x.name||'').toUpperCase().replace(/[^A-Z0-9]/g,''):k};
function svcCounted(x){if(!doc||!Array.isArray(doc.services)||!x)return false;const k=svcKind(x);const same=doc.services.filter(y=>svcKind(y)===k);
 const sup=y=>String(y.supplier||'').trim().toUpperCase();const sups=[...new Set(same.map(sup))];if(sups.length<2)return true;
 const picked=same.find(y=>y.pick);if(picked)return sup(x)===sup(picked);
 const tot=n=>same.filter(y=>sup(y)===n).reduce((a,y)=>a+(svcAmount(y)??Infinity),0);const best=sups.reduce((a,b)=>tot(b)<tot(a)?b:a);return sup(x)===best}
function svcUse(i){const L=svcList();const x=L[i];if(!x||cantEdit())return;const k=svcKind(x);for(const y of L)if(svcKind(y)===k)delete y.pick;x.pick=true;
 qxServicesRender();updateGrandTotals();renderTotals();changed()}
function svcTotal(){return doc&&Array.isArray(doc.services)?round(doc.services.reduce((a,x)=>a+(svcCounted(x)?(svcAmount(x)||0):0),0)):0}
const svcAny=()=>!!(doc&&Array.isArray(doc.services)&&doc.services.length);
function svcInComparison(){const out=[];for(const sec of doc?.sections||[])for(const r of sec.rows||[])if(QX_SVC.test(String(r.name||'').split('\n')[0]))out.push({sec,r});return out}
function qxServicesRender(){try{svcDrawn=svcSig()}catch(_){}
 if(!doc)return;const list=$('#sectionList');if(!list)return;let host=$('#qxSvcPanel');
 if(!host){host=document.createElement('section');host.id='qxSvcPanel';host.className='qx-svc';host.setAttribute('aria-labelledby','qxSvcTitle');list.after(host);
  host.addEventListener('input',svcInput);host.addEventListener('change',svcInput);host.addEventListener('click',svcClick)}
 const locked=cantEdit();const L=svcList();const inCmp=svcInComparison();
 const sups=(doc.suppliers||[]).map(s=>String(s.name||'').trim()).filter(Boolean);
 if(!L.length&&!inCmp.length){host.className='qx-svc shut';host.innerHTML=locked?'':`<span class="qx-svc-lead"><b>Other services</b> such as ${jobDir(doc.meta)==='Local'?'insurance or a permit':'fumigation, insurance or a survey'}, from another supplier? They are kept out of the comparison:</span>${jobDir(doc.meta)==='Local'?'':'<button type="button" data-svc-add="Fumigation">+ Fumigation</button>'}<button type="button" data-svc-add="Insurance">+ Insurance</button><button type="button" data-svc-add="Other service">+ Other</button>`;host.hidden=locked;return}
 host.hidden=false;host.className='qx-svc';
 const kinds=['Fumigation','Insurance','Other service',...(L.some(x=>x.kind==='Lorry transport')?['Lorry transport']:[])];
 const row=(x,i)=>{const a=svcAmount(x);const prev=x.prevRate&&!String(x.rate||'').trim()?` placeholder="${esc(x.prevRate)}" title="Last time: ${esc(x.prevRate)} — type the new rate"`:' placeholder="0.00"';
  return `<tr data-svc-row="${i}"><td><select data-svc-i="${i}" data-svc-f="kind" aria-label="Service ${i+1}" ${locked?'disabled':''}>${kinds.map(k=>`<option ${x.kind===k?'selected':''}>${k}</option>`).join('')}</select></td>
   <td><input data-svc-i="${i}" data-svc-f="name" value="${esc(x.name||'')}" placeholder="e.g. Fumigation of wooden crates" aria-label="Description ${i+1}" ${locked?'disabled':''}></td>
   <td><input data-svc-i="${i}" data-svc-f="supplier" value="${esc(x.supplier||'')}" list="qxSvcSuppliers" placeholder="Who quoted it" aria-label="Supplier of service ${i+1}" ${locked?'disabled':''}></td>
   <td class="num"><input data-svc-i="${i}" data-svc-f="rate" value="${esc(x.rate||'')}" inputmode="decimal"${prev} aria-label="Rate of service ${i+1}" ${locked?'disabled':''}></td>
   <td class="num"><input data-svc-i="${i}" data-svc-f="qty" value="${esc(x.qty??'1')}" inputmode="decimal" aria-label="QTY of service ${i+1}" ${locked?'disabled':''}></td>
   <td><input data-svc-i="${i}" data-svc-f="uom" value="${esc(x.uom||'')}" list="allUoms" placeholder="UOM" aria-label="UOM of service ${i+1}" ${locked?'disabled':''}></td>
   <td class="num amt" data-svc-amt="${i}">${a===null?'—':MONEY(a)}${svcCounted(x)?'':`<small class="qx-svc-alt">not counted${locked?'':` · <button type="button" class="qx-svc-usebtn" data-svc-use="${i}" title="Count this supplier's ${esc(String(x.kind||'service').toLowerCase())} instead">use this</button>`}</small>`}</td>
   <td>${locked?'':`<button type="button" class="qx-svc-x" data-svc-del="${i}" aria-label="Remove ${esc(x.name||x.kind||'service')}">×</button>`}</td></tr>`};
 const move=inCmp.length&&!locked?`<div class="qx-svc-move" role="status"><span><b>${inCmp.length} fee${inCmp.length===1?'':'s'} in the comparison ${inCmp.length===1?'is an other service':'are other services'}</b> — ${inCmp.slice(0,4).map(x=>esc(String(x.r.name||'').split('\n')[0])).join(', ')}${inCmp.length>4?' …':''}. Usually another supplier quotes them, not the forwarders compared above.</span><button type="button" class="primary" data-svc-move>Move ${inCmp.length===1?'it':'them'} out of the comparison</button></div>`:'';
 host.innerHTML=`<div class="qx-svc-head"><div><h3 id="qxSvcTitle">${esc(svcWords(L))} <small>other suppliers · not in the comparison</small></h3><p>Quoted by their own supplier, not by the forwarders compared above — added to every supplier's total as the grand total.${L.some(x=>x.kind==='Lorry transport')?' Two hauliers quoting the lorry: the lowest is counted — “use this” counts another.':''}</p></div>
  ${locked?'':`<div class="qx-svc-adds">${jobDir(doc.meta)==='Local'?'':'<button type="button" data-svc-add="Fumigation">+ Fumigation</button>'}<button type="button" data-svc-add="Insurance">+ Insurance</button><button type="button" data-svc-add="Other service">+ Other</button></div>`}</div>
  ${move}
  ${L.length?`<div class="qx-svc-scroll"><table class="qx-svc-table"><thead><tr><th>Service</th><th>Description</th><th>Supplier</th><th class="num">Rate (RM)</th><th class="num">QTY</th><th>UOM</th><th class="num">Amount (RM)</th><th><span class="sr">Remove</span></th></tr></thead>
   <tbody>${L.map(row).join('')}</tbody><tfoot><tr><th colspan="6">${esc(svcWords(L))} · total</th><td class="num" id="qxSvcTotal">${MONEY(svcTotal())}</td><td></td></tr></tfoot></table></div>`:''}
  <datalist id="qxSvcSuppliers">${[...new Set([...L.map(x=>String(x.supplier||'').trim()).filter(Boolean),...sups])].map(n=>`<option value="${esc(n)}">`).join('')}</datalist>`}
function svcInput(e){const t=e.target; if(t.dataset.svcI===undefined||!doc||cantEdit())return;const x=svcList()[+t.dataset.svcI];if(!x)return;
 const f=t.dataset.svcF;x[f]=t.value;if(f==='rate'&&String(t.value).trim())delete x.prevRate;
 const a=$(`[data-svc-amt="${t.dataset.svcI}"]`);if(a){const v=svcAmount(x);a.textContent=v===null?'—':MONEY(v)}
 const tt=$('#qxSvcTotal');if(tt)tt.textContent=MONEY(svcTotal());
 const bad=f==='rate'&&String(t.value).trim()&&!rateAmount(t.value);t.toggleAttribute('aria-invalid',!!bad);
 updateGrandTotals();renderTotals();changed();
 // 1C85: which supplier is counted may change — drawn again only then, after the focus has moved on (Tab keeps its place)
 if(e.type==='change'&&['rate','qty','supplier','kind','name'].includes(f)&&(f==='kind'||svcSig()!==svcDrawn))setTimeout(()=>{const a=document.activeElement;
  const k=a&&a.dataset&&a.dataset.svcI!==undefined?{i:a.dataset.svcI,f:a.dataset.svcF,s:a.selectionStart,e:a.selectionEnd}:null;qxServicesRender();
  if(k){const n=$(`[data-svc-i="${k.i}"][data-svc-f="${k.f}"]`);if(n){n.focus();try{n.setSelectionRange(k.s,k.e)}catch(_){}}}},0)}
let svcDrawn='';const svcSig=()=>svcList().map(y=>svcCounted(y)?1:0).join('');
async function svcClick(e){const b=e.target.closest('button');if(!b||!doc||cantEdit())return;
 if(b.dataset.svcUse!==undefined)return svcUse(+b.dataset.svcUse);
 if(b.dataset.svcAdd){const L=svcList();if(L.length>=QX_SVC_MAX)return toast(`Up to ${QX_SVC_MAX} services`);L.push({id:uuid(),kind:b.dataset.svcAdd,name:b.dataset.svcAdd==='Other service'?'':b.dataset.svcAdd,supplier:'',rate:'',qty:'1',uom:b.dataset.svcAdd==='Insurance'?'SET':'LOT',note:''});
  qxServicesRender();updateGrandTotals();renderTotals();changed();setTimeout(()=>$(`#qxSvcPanel [data-svc-i="${L.length-1}"][data-svc-f="${b.dataset.svcAdd==='Other service'?'name':'supplier'}"]`)?.focus(),30);return}
 if(b.dataset.svcDel!==undefined){const L=svcList();const x=L[+b.dataset.svcDel];if(!x)return;if(String(x.rate||'').trim()&&!(await askYes({title:`Remove ${x.name||x.kind}?`,rows:[['Supplier',x.supplier||'not chosen'],['Rate',`RM ${x.rate}`]],button:'Remove',no:'Keep it',bad:true})))return;const at=svcList().indexOf(x);if(at<0)return;L.splice(at,1);if(!L.length)delete doc.services;
  qxServicesRender();updateGrandTotals();renderTotals();changed();return}
 if(b.dataset.svcMove!==undefined)return svcMoveOut()}
/** the fumigation / insurance fees of the comparison → services: the supplier that priced it (the lowest when several
 *  did, the others said in the note), its rate, QTY and UOM; the fee leaves the comparison */
function svcMoveOut(){const list=svcInComparison();if(!list.length)return;const L=svcList();let n=0;
 for(const {sec,r} of list){if(L.length>=QX_SVC_MAX)break;
  const priced=(doc.suppliers||[]).map(sp=>({sp,b:r.bids?.[sp.id],p:price(r.bids?.[sp.id])})).filter(x=>x.p!==null);priced.sort((a,b)=>a.p-b.p);const best=priced[0];
  const nm=String(r.name||'').split('\n')[0].trim();
  L.push({id:uuid(),kind:qxSvcKind(nm),name:nm,supplier:best?String(best.sp.name||'').trim():'',rate:best?String(best.b.rate??''):'',qty:best?String(best.b.qty??'1'):'1',uom:best?String(best.b.uom||''):'',
   note:priced.length>1?'Was in the comparison: '+priced.map(x=>`${String(x.sp.name||'Supplier').trim()} RM ${MONEY(x.p)}`).join(', '):''});
  sec.rows=sec.rows.filter(x=>x!==r);n++}
 doc.sections=doc.sections.filter(sec=>sec.rows.length||!list.some(x=>x.sec===sec));
 renderSections();renderTotals();changed();toast(`${n} fee${n===1?'':'s'} moved out of the comparison — check who quoted ${n===1?'it':'them'} and the rate`)}
/* the grand total of every supplier: its total + fumigation & insurance (the same for every supplier) */
function qxGrand(s){const t=tot(s);return {...t,svc:svcTotal(),grand:round(t.gross+svcTotal())}}
{const _ugt=updateGrandTotals;updateGrandTotals=function(){_ugt();if(!doc)return;const any=svcAny(),svc=svcTotal();
 for(const s of doc.suppliers){const v=tot(s);const set=(k,txt,empty)=>{const el=document.querySelector(`[data-grand="${k}:${CSS.escape(s.id)}"]`);if(el){el.textContent=txt;el.classList.toggle('xl-empty',!!empty)}};
  set('svc',svc?MONEY(svc):'–',!svc);set('grand2',v.priced?MONEY(round(v.gross+svc)):'Not quoted',!v.priced);const g2=document.querySelector(`[data-grand="grand2:${CSS.escape(s.id)}"]`);if(g2)totMark(g2,v,totLowest())}
 document.querySelectorAll('#sectionList .xl-total-svc,#sectionList .xl-total-grand2').forEach(r=>r.hidden=!any)}}
{const _rt=renderTotals;renderTotals=function(){_rt();if(!doc||!svcAny())return;const svc=svcTotal();
 $$('#supplierTotals .total-card').forEach((card,i)=>{const s=doc.suppliers[i];if(!s)return;const v=tot(s);const st=card.querySelector('strong');
  let g=card.querySelector('.qx-grand');if(!v.priced){g?.remove();return}if(!g){g=document.createElement('div');g.className='qx-grand';st?.after(g)}
  g.innerHTML=`<span>+ ${esc(svcWords())} RM ${MONEY(svc)}</span><b>Grand total RM ${MONEY(round(v.gross+svc))}</b>`})}}
/* 1D40 · the job at a glance (job_glance.js): route, cargo, validity and every supplier's total, right under the title —
   the first price used to be two screens down. The same totals as in the worksheet, services included. */
let glanceDue=0;
function glanceSoon(){clearTimeout(glanceDue);if(doc&&$('#qxGlance')?._job!==doc.id)glancePaint();glanceDue=setTimeout(glancePaint,60)}   // another job: at once, so the page does not move under the reader
function glancePaint(){const el=$('#qxGlance');if(!el||!window.BMJobGlance)return;if(!doc){el.hidden=true;return}
 el._job=doc.id;const m=doc.meta||{},planOf=s=>(s.equipmentPlan||[]).filter(e=>Number(e.qty)>0&&String(e.type||'').trim()).map(e=>e.qty+' × '+e.type).join(', ');
 const svc=svcAny()?svcTotal():0,list=doc.suppliers.map((s,i)=>{const t=tot(s);return {id:s.id,name:String(s.name||'').trim()||'Supplier '+(i+1),amount:round(t.gross+svc),priced:t.priced,na:t.na,missing:t.missing,total:t.total,complete:t.complete,plan:planOf(s)}});
 const priced=list.filter(s=>s.priced>0),plans=[...new Set(priced.map(s=>s.plan).filter(Boolean))],one=plans.length===1&&priced.every(s=>s.plan);if(plans.length<2)for(const s of list)s.plan='';
 const from=String(m.origin||m.pickupCompany||'').trim(),to=String(m.destination||m.site||'').trim(),decided=['Finalized','Manager Approved'].includes(doc.managementDecision?.status||doc.status);
 const over=m.validUntil&&!decided&&m.validUntil<todayIso(),qty=$('#qtyNote'),left=$('#qxLeftOut');
 const h=BMJobGlance.html({esc,MONEY,suppliers:list,chosen:decided?doc.selectedSupplierId:'',title:from&&to?from+' → '+to:from||to||'At a glance',
  facts:[{text:m.direction||'Export'},{text:one||plans.length===1?plans[0]:''},{text:m.cbm?m.cbm+' CBM':''},{text:m.weight?m.weight+' kg':''},{text:m.validUntil?(over?'Rates expired on ':'Rates valid until ')+displayQuoteDate(m.validUntil):'',bad:over}],
  notes:[{text:qty?'QTY is not the same for every supplier':'',go:'qtyNote'},{text:left&&!left.hidden?'A price was left out of the total':'',go:'qxLeftOut'}],
  foot:svc?`With ${svcWords()} RM ${MONEY(svc)}, the same for every supplier`:''});
 el.hidden=!h;if(el._h!==h){el._h=h;el.innerHTML=h}}
$('#qxGlance')?.addEventListener('click',e=>{const b=e.target.closest('[data-glance]');if(!b)return;const t=document.getElementById(b.dataset.glance);if(t)t.scrollIntoView({behavior:'smooth',block:b.dataset.glance==='comparisonPanel'?'start':'center'})});
{const _rw=refreshWorkflow;refreshWorkflow=function(){const r=_rw.apply(this,arguments);glanceSoon();return r}
 const _rm=refreshManagementStatus;refreshManagementStatus=function(){const r=_rm.apply(this,arguments);glanceSoon();return r}}
/* ── 1C83 · a rate that came from a lorry quote keeps where it came from: a small mark in the rate cell (QR = Request ›
   Quote records, LQ = Shipping › Lorry Quotes) — its quote, the rate quoted, until when it is valid; changed since, or
   expired since, it says so. A click opens the quote. ── */
function qxQuoteMarks(){if(!doc)return;const t=todayIso();
 for(const sec of doc.sections)for(const r of sec.rows)for(const s of doc.suppliers){const b=r.bids?.[s.id];if(!b||!b.quote||b.quote.src==='fixed')continue;   // 1D31: a price of the former Fixed Prices stays as it is, there is nothing to open
  const inp=document.querySelector(`#sectionList input[data-bid="${CSS.escape(r.id)}"][data-sid="${CSS.escape(s.id)}"][data-key="rate"]`);const wrap=inp&&inp.closest('.bid-rate-wrap');if(!wrap)continue;
  let m=wrap.querySelector('.qx-qsrc');if(!m){m=document.createElement('button');m.type='button';m.className='qx-qsrc';m.dataset.qsrcRow=r.id;m.dataset.qsrcSid=s.id;wrap.append(m)}
  qxQuoteMark(m,b,t)}}
function qxQuoteMark(m,b,t){const q=b.quote;const v=rateAmount(b.rate);const expired=q.validUntil&&q.validUntil<(t||todayIso());
 // 1C87: the rate as it went into the job; jobs made before kept a foreign or per-unit rate there (USD 10 for RM 44.00, the
 // rate under a minimum charge, a percentage) — the same rate in ringgit, the minimum, a percentage are not "changed"
 const near=(a,b2)=>Math.abs(a-b2)<=0.01,qr=Number(q.rate)||0,fx=Number(q.fx)||0;
 const edited=!v||!(near(v.value,qr)||fx&&near(v.value,Math.round(qr*fx*100)/100)||String(q.per||'')==='%');
 const cur=v&&v.currency&&v.currency!=='MYR'?v.currency:'RM';
 m.textContent=q.src==='qr'?'QR':q.src==='file'?'Σ':'LQ';m.className='qx-qsrc'+(expired?' expired':'')+(edited?' edited':'');
 m.title=`${q.where||(q.src==='qr'?'Quote records':'Lorry Quotes')} · ${q.ref||''} · ${q.vehicle||''} ${cur} ${MONEY(qr)} / ${String(q.per||'trip').toLowerCase()}${q.quoted?' ('+q.quoted+')':''}${q.route?' · '+q.route:''}${q.validUntil?(expired?' · expired '+displayQuoteDate(q.validUntil)+' — ask for a new rate':' · valid until '+displayQuoteDate(q.validUntil)):''}${edited?` · the rate here was changed from ${cur} ${MONEY(qr)}`:''}${q.src==='file'?'':' — click to open the quote'}`;
 m.setAttribute('aria-label',m.title)}
document.addEventListener('click',e=>{const m=e.target.closest&&e.target.closest('.qx-qsrc');if(!m||!doc)return;e.preventDefault();
 const r=flatRows().find(x=>x.r.id===m.dataset.qsrcRow)?.r;const q=r?.bids?.[m.dataset.qsrcSid]?.quote;if(!q)return;
 let P=null;try{P=window.parent!==window?window.parent:null}catch(_){P=null}
 const LP=window.BMJobLorryPick,sup=doc.suppliers.find(x=>x.id===m.dataset.qsrcSid),moved=q.src==='qr'&&window.BMQuoteLinks&&LP&&LP.records?BMQuoteLinks.where(q,sup&&sup.name,doc.meta.project,LP.records(),qxLinkOpt()):null;   // 1D63: the price is in a newer quotation now: that one
 try{if(q.src==='qr'&&P&&P.BMRequestView&&P.BMRequestView.openQuoteRecord){P.BMRequestView.openQuoteRecord(moved?moved.id:q.id);return}
  if(q.src==='lq'&&P&&P.BMLorryView){P.BMLorryView.go({id:q.id});return}}catch(_){}
 toast(m.title)});
$('#sectionList').addEventListener('input',e=>{const el=e.target;if(el.dataset?.key!=='rate')return;const r=flatRows().find(x=>x.r.id===el.dataset.bid)?.r;const b=r?.bids?.[el.dataset.sid];
 const m=el.closest('.bid-rate-wrap')?.querySelector('.qx-qsrc');if(b&&b.quote&&m)setTimeout(()=>qxQuoteMark(m,b),0)});
{const _rs=renderSections;renderSections=function(){_rs();try{qxServicesRender();qxQuoteMarks();updateGrandTotals()}catch(err){console.warn(err)}}}
/* 1C83 · the number of trips: the fees billed per trip follow it — a lorry rate from the quotes takes trips × its
   lorries, any other per-trip fee that had the old number of trips takes the new one */
/* 1D57 · an SST filled in from a quotation is an amount: when the QTY or the rate under it changes (more trips), it has to go along. By the SST of each price as its quotation says it;
   for a job made before that was kept, only when the amount is one percentage of everything (6% or 8%). An SST typed by hand on other sums is left alone */
const SSTL={doc:null,snap:null,zero:new Set()};   // the prices of the open job as they were after the last change
/** the SST in a price, in %: it is kept with the price (1D84; with a lorry always). For a job made before, what its quotation in Quote Data says */
function sstIn(q){const F=window.BMSstFollow;if(!q||!F)return null;if(q.sst!=null)return {pct:Number(q.sst)||0,mix:Number(q.sstMix)||0};
 const many=Array.isArray(q.parts)&&q.parts.length>0,own=many?F.ofParts(q.parts):null;if(own)return own;
 const LP=window.BMJobLorryPick,K=window.BMQuoteLinks,C=window.BMQuoteCalc;if(q.src!=='qr'||!q.id||!LP||!LP.records||!K)return null;const R=LP.records().filter(r=>LP.paperId(r.id)===q.id);if(!R.length)return null;
 const pct=C&&C.sstRate?C.sstRate(R[0]):Number(R[0].sstPercent)||0,L=R.flatMap(r=>[...(r.lines||[]),...(r.hiddenLines||[])]),of=(type,rate)=>{const l=K.lineOf(L,type,rate);return l?l.sst?pct:0:null};
 if(many)return F.ofParts(q.parts.map(p=>({...p,s:of(p.d,Number(p.r))})));const v=of(q.vehicle,Number(q.rate));return v==null?null:{pct:v,mix:0}}
const sstPut=L=>{for(const x of L){x.s.sstAmount=String(x.now);if(String(x.s.sstCalcBase||'').trim())x.s.sstCalcBase=String(x.base);if(x.now)SSTL.zero.delete(x.s.id);else SSTL.zero.add(x.s.id)}return L.length};
const sstRow=b=>price(b,true);
function sstFollow(d,go){const F=window.BMSstFollow;if(!F)return go();const was=F.snap(d,sstRow),out=go();sstPut(F.follow(was,d,sstIn,SSTL.zero,sstRow));return out}
const sstMark=()=>{const F=window.BMSstFollow;if(F&&doc){SSTL.doc=doc;SSTL.snap=F.snap(doc,sstRow)}};
/** 1D84 · a price typed over, a fee deleted or set to N/A, a block pasted, an undo: the SST of the quotation changes by the part of that fee. Typed by hand, it stays as it is */
function sstAlong(){const F=window.BMSstFollow;if(!F||!doc)return;const n=SSTL.doc===doc&&SSTL.snap?sstPut(F.follow(SSTL.snap,doc,sstIn,SSTL.zero,sstRow)):0;sstMark();if(n)renderTotals()}
{const _rt=renderTotals;renderTotals=function(){const o=_rt.apply(this,arguments);if(doc&&SSTL.doc!==doc)sstMark();return o};document.addEventListener('focusin',()=>{if(doc&&SSTL.doc!==doc)sstMark()})}
/** fees with and without SST in one price, and another total typed over it: which fee it is, only the user knows */
{const cell=e=>{const t=e.target;return t.dataset&&t.dataset.bid&&t.dataset.key==='rate'?t:null};
 $('#sectionList').addEventListener('focusin',e=>{const t=cell(e);if(t)t._was=t.value});
 $('#sectionList').addEventListener('change',e=>{const t=cell(e);if(!t||!doc||cantEdit()||t._was===undefined||t._was===t.value)return;t._was=t.value;const b=findFee(t.dataset.bid)?.row.bids?.[t.dataset.sid],s=doc.suppliers.find(x=>x.id===t.dataset.sid),k=b&&sstIn(b.quote),now=amount(b&&b.rate);
  if(k&&k.mix&&s&&now!=null&&Math.abs(now-(Number(b.quote.rate)||0))>.011&&Number(s.sstAmount)>0)toast(`Look at the SST of ${s.name||'this supplier'}: some fees in this price have SST, some do not`)})}
function qxTripsFollow(before){if(!doc||cantEdit())return 0;const o=parseInt(before||'',10),n=parseInt(String(doc.meta.trips||'').replace(/[^\d]/g,''),10);if(!(n>0)||o===n)return 0;let k=0;sstFollow(doc,()=>{
 for(const {r} of flatRows())for(const b of Object.values(r.bids||{})){if(!b||b.notApplicable||!/^(trips?|per\s*trip)$/i.test(String(b.uom||'').trim()))continue;const q=amount(String(b.qty||'').trim());
  // a lorry rate from the quotes: trips × its lorries; another per-trip fee that was the old trips (× its lorries): the new
  const by=b.quote&&b.quote.lorries>0?b.quote.lorries:0,typed=by&&q>0&&q!==(o>0?o:1)*by&&Number.isInteger(q/(o>0?o:1));   // 1D58: the QTY typed by hand (2 lorries, not 1) goes along too
  const want=typed?n*(q/(o>0?o:1)):b.quote&&b.quote.lorries>0?n*b.quote.lorries:o>0&&q>0&&Number.isInteger(q/o)?n*(q/o):null;
  if(want!=null&&String(b.qty)!==String(want)){b.qty=String(want);k++}}
 });k+=viaSync(doc);   // the stops on the way follow too, also where no price is written yet
 if(k){renderSections();renderTotals();toast(`QTY updated on ${k} per-trip line${k>1?'s':''} — ${n} trip${n>1?'s':''}`)}return k}
{const el=$('[data-meta="trips"]');if(el){el.addEventListener('focus',()=>{el.dataset.before=String(doc?.meta?.trips||'')});
 el.addEventListener('change',()=>{if(qxTripsFollow(el.dataset.before))changed();el.dataset.before=String(doc?.meta?.trips||'')})}}


/* ── V164A · Supplier quote aligner — every supplier words its quote differently.
   Paste the supplier's email / WhatsApp / PDF text (or upload their PDF / Excel); each line is
   matched to this sheet's fee rows by meaning, then written into one supplier column after review.
   Confirmed wording is remembered (bm_quote_fee_alias) so the next quote is matched by itself. ── */
const QAE=window.BMQuoteAligner;
quoteDialogs.push('#qaDialog'); // placed in the visible part of the tall iframe like the other dialogs
const QA={lines:[],plan:[],aliases:null,aliasAt:0,drafts:null,src:'paste',gap:new Map(),fx:{},timer:0,supplierHint:''};
const QA_FX_NATIVE=new Set(['USD','SGD','EUR']);
const QA_MEASURE=new Set(['CBM','W/M','TON','KG']);
async function qaLoadAliases(force){
 if(!force&&QA.aliases&&Date.now()-QA.aliasAt<300000)return QA.aliases;
 const map=new Map();
 try{const d=await api('/fee-aliases');if(window.BMFeeTypes)BMFeeTypes.setNames(d.names||[]);for(const a of d.aliases||[]){if(!map.has(a.phrase))map.set(a.phrase,new Set());map.get(a.phrase).add(a.target);}}catch(_){}
 QA.aliases=map;QA.aliasAt=Date.now();return map;
}
function qaRows(){return flatRows().map(({sec,r})=>({id:r.id,secId:sec.id,secName:sec.name,name:r.name||'',description:r.description||'',row:r}));}
function qaOthers(r,sid){
 const bids=doc.suppliers.filter(s=>s.id!==sid).map(s=>r.bids?.[s.id]).filter(b=>b&&!b.notApplicable&&String(b.rate||'').trim());
 const top=k=>{const m=new Map();for(const b of bids){const v=String(b[k]||'').trim();if(v)m.set(v,(m.get(v)||0)+1);}return [...m.entries()].sort((a,b)=>b[1]-a[1])[0]?.[0]||'';};
 const prices=doc.suppliers.filter(s=>s.id!==sid).map(s=>price(r.bids?.[s.id],false)).filter(v=>v!==null);
 // unit rates in RM with their UOM, so a supplier's rate is compared per the same unit
 const units=bids.map(b=>{const a=rateAmount(b.rate),fx=amount(b.fx||'1');if(!a||!(fx>0))return null;if(a.currency!=='MYR'&&a.currency!=='RM'&&!(fx>1))return null;return {rate:a.value*fx,uom:QAE.normUom(b.uom),qty:String(b.qty||'').trim()};}).filter(Boolean);
 return {qty:top('qty'),uom:top('uom'),prices,units};
}
function qaTargetSid(){const v=$('#qaTarget')?.value||'';return v==='new'||v==='svc:lorry'?'':v;}
/** 1C89 · a haulier's lorry rates can go beside the comparison (Lorry transport) instead of a supplier column */
const qaToLeg=()=>($('#qaTarget')?.value||'')==='svc:lorry';
function qaDefaultTarget(){
 // 1 · the column already named after this supplier  2 · an empty column (named columns only when the
 // quote names no supplier — teams often type the supplier names first)  3 · a new column
 const hint=QAE.norm(QA.supplierHint),nm=x=>QAE.norm(x.name);
 if(hint){const s=doc.suppliers.find(x=>nm(x)&&(nm(x)===hint||nm(x).includes(hint)||hint.includes(nm(x))));if(s)return s.id;}
 const empties=doc.suppliers.filter(s=>!flatRows().some(({r})=>String(r.bids?.[s.id]?.rate||'').trim()||r.bids?.[s.id]?.notApplicable));
 const blank=empties.find(s=>!nm(s));if(blank)return blank.id;
 if(!hint&&empties.length)return empties[0].id;
 if(doc.suppliers.length<MAX_SUPPLIERS)return 'new';
 return empties[0]?empties[0].id:'';   // 1D32: no column is free: the person says which one — the last supplier's prices were written over
}
function qaFillTargets(keep){
 const sel=$('#qaTarget');const prev=keep?sel.value:'';
 const n=s=>flatRows().filter(({r})=>String(r.bids?.[s.id]?.rate||'').trim()).length;
 const lq=QA.record&&QA.record.kind==='lq'&&qaFromRecord(),leg=(doc.services||[]).some(x=>x&&x.kind==='Lorry transport');
 sel.innerHTML=doc.suppliers.map((s,i)=>`<option value="${esc(s.id)}">Supplier ${i+1} · ${esc(s.name||'(no name yet)')}${n(s)?` — ${n(s)} rates`:' — empty'}</option>`).join('')+(doc.suppliers.length<MAX_SUPPLIERS?'<option value="new">＋ New supplier column</option>':'')
  +(lq?`<option value="svc:lorry">＋ Lorry transport — beside the comparison${leg?' (with the other hauliers)':''}</option>`:'');
 // 1C89: a haulier's rate card for a job whose lorry is beside the comparison goes there too
 if(!sel.value||doc.suppliers.length>=MAX_SUPPLIERS)sel.insertAdjacentHTML('afterbegin','<option value="">— Choose the column —</option>');
 sel.value=QA.targetManual&&prev&&[...sel.options].some(o=>o.value===prev)?prev:lq&&leg&&!doc.suppliers.some(s=>QAE.norm(s.name)&&QAE.norm(s.name)===QAE.norm(QA.supplierHint))?'svc:lorry':qaDefaultTarget();
 qaTargetChanged();
}
function qaTargetChanged(){
 const v=$('#qaTarget').value;const sup=doc.suppliers.find(s=>s.id===v);
 $('#qaNewName').value=v==='new'||v==='svc:lorry'?(QA.supplierHint||''):(sup?.name||QA.supplierHint||'');
 $('#qaNewName').placeholder=v==='new'?'Name of the new supplier':v==='svc:lorry'?'The haulier':'Supplier name';
 $('#qaDialog')?.classList.toggle('qa-to-leg',v==='svc:lorry');
 qaBuildPlan(true);
}
// V164F: a line found by the whole-document reader (BMQuoteDoc) — keeps where it came from and why
function qaLineFromDoc(l){return {description:String(l.description||'').slice(0,300),rate:l.rate,qty:l.qty,uom:l.uom||'',total:l.total??null,currency:l.currency||'MYR',status:l.status||'',family:l.family||QAE.family(l.description),raw:String(l.raw||'').slice(0,300),warnings:l.warnings||[],page:l.page||0,sheet:l.sheet||'',section:l.section||'',confidence:l.confidence||'high',docUse:l.use!==false,reasons:l.reasons||[],qtyFromCargo:l.qtyFromCargo||null,qtyNote:l.qtyNote||'',qtyFromDoc:!!(l.qtyNote||l.qtySource==='doc'),optional:!!l.optional,excluded:!!l.excluded};}
function qaUseDoc(res){
 QA.doc=res&&res.lines?res:null;QA.docExtra=[];if(!QA.doc){QA.lines=[];return;}
 // one price per container size ("THC 20GP 520 / 40HC 780"): your sheet has one row per fee, so the sizes are
 // combined for the cargo (1 × 520 + 2 × 780) — unless the sheet already has a row per container size
 const eqRows=qaRows().some(r=>/\b(20|40|45)\s*'?\s*(?:ft\b\s*)?(gp|hc|hq|dc|dv|rf|ot|fr)\b/i.test(r.name));
 QA.eqMode=eqRows?'split':'combine';
 QA.lines=qaDocLines();
 if(QA.doc.meta?.supplier&&!QA.supplierHintManual)QA.supplierHint=String(QA.doc.meta.supplier).slice(0,80);
}
function qaEquipGroups(src){const g=new Map();src.forEach((l,i)=>{if(!l.eqTag||l.status)return;const k=[l.page,l.section,l.descRaw,l.currency].join('|');if(!g.has(k))g.set(k,[]);g.get(k).push(i);});return [...g.values()].filter(a=>a.length>1);}
function qaDocLines(){
 const src=QA.doc.lines,groups=qaEquipGroups(src),drop=new Set(),put=new Map();
 for(const ix of groups){
  const act=ix.filter(i=>!src[i].notInCargo);
  const known=act.length>1&&act.every(i=>src[i].rate!=null&&(src[i].qty||src[i].qtyFromCargo));
  if(QA.eqMode==='combine'&&known){
   const parts=act.map(i=>{const l=src[i],q=l.qty||l.qtyFromCargo;return {q,eq:l.eqTag,rate:l.rate};});
   const tot=Math.round(parts.reduce((a,x)=>a+x.rate*x.q,0)*100)/100,first=src[act[0]];
   const line=qaLineFromDoc({...first,description:first.descRaw||first.description,rate:tot,qty:1,uom:'LOT',qtyFromCargo:null,use:act.some(i=>src[i].use!==false),
    confidence:act.some(i=>src[i].confidence==='low')?'low':act.some(i=>src[i].confidence==='medium')?'medium':'high',
    warnings:[`Combined for the cargo: ${parts.map(x=>`${x.q} × ${x.eq} @ ${MONEY(x.rate)}`).join(' + ')}`,...(first.warnings||[]).filter(w=>!/^Combined/.test(w))],reasons:first.reasons||[]});
   line.combined=parts;line.raw=act.map(i=>src[i].raw||src[i].description).filter((v,j,a)=>a.indexOf(v)===j).join(' | ').slice(0,300);
   put.set(act[0],line);act.slice(1).forEach(i=>drop.add(i));
  }else if(act.length>1&&!known){act.forEach(i=>{src[i].warnings=src[i].warnings||[];if(!src[i].warnings.some(w=>/container sizes/.test(w)))src[i].warnings.push('Several container sizes quoted — keep only the sizes in this shipment');});}
 }
 const out=[];src.forEach((l,i)=>{if(drop.has(i))return;out.push(put.get(i)||qaLineFromDoc(l));});
 return out.concat(QA.docExtra||[]);
}
function qaSetEqMode(m){if(!QA.doc||QA.eqMode===m)return;QA.eqMode=m;QA.lines=qaDocLines();QA.plan=[];qaBuildPlan(false);}
function qaLineFromDraft(l){return {description:String(l.description||'').slice(0,300),rate:typeof l.unitPrice==='number'?l.unitPrice:null,qty:Number(l.quantity)>0?Number(l.quantity):null,uom:QAE.normUom(l.uom==='UNIT'?'':l.uom||''),total:l.total??null,currency:'MYR',status:'',family:QAE.family(l.description),raw:String(l.evidence||'').slice(0,300),warnings:l.warnings||[]};}
function qaBuildPlan(keepEdits){
 const rows=qaRows(),sid=qaTargetSid(),old=keepEdits?QA.plan:[];
 const as=QAE.assign(QA.lines,rows,QA.aliases||new Map(),jobDir(doc.meta));
 QA.plan=QA.lines.map((l,i)=>{
  const a=as[i],prev=old[i]&&old[i].sig===l.description?old[i]:null;
  let action=a.action;if(action==='new'&&l.status)action='skip';
  // 1D00: one price for the whole job is its own line — never the rate of one fee of the sheet ("Local charges (lump sum)")
  const whole=QA.record&&QA.record.read&&QA.record.lump&&qaFromRecord()&&l.rate!=null&&!l.status&&action==='match'&&!['exact','learned'].includes(a.kind);
  if(whole)action='new';
  const rowId=a.row!=null&&!whole?rows[a.row].id:'';
  // 1C23: "At cost" / "TBA" without a price is noted, not entered as a fee
  const noPrice=l.rate==null&&(l.status==='at-cost'||l.status==='tba');
  const p={sig:l.description,use:action!=='skip'&&l.docUse!==false&&!l.excluded&&!noPrice,action,rowId,newSec:'',kind:whole?"new":a.kind,score:whole?0:a.score,why:whole?"One price for the whole job":a.why||'',alts:a.alts||[],edited:{}};
  const sec=QAE.suggestSection(l,doc.sections,jobDir(doc.meta));p.newSec=sec.id?sec.id:'name:'+sec.name;
  if(prev){for(const k of ['use','action','rowId','newSec'])if(prev.edited[k]){p[k]=prev[k];p.edited[k]=true;}}
  qaFillDefaults(p,l,sid,prev);return p;});
 try{qaLorryFit(rows,sid,old)}catch(_){}
 qaByKind(rows,sid,old);
 qaRender();
}
/* 1D32 · a job made from whole quotations has one row for each kind of fee ("Port & handling"). The fees of the quotation are added up in
   them the same way — each fee was a new row before (THC beside "Port & handling"), and the suppliers could not be compared any more. */
const qaKindName=t=>String(t||'').split('\n')[0].trim().toLowerCase();
function qaKindRows(rows){const C=window.BMQuoteCalc,out=new Map();if(!C||!C.kindOfRow)return out;
 for(const x of rows){const k=C.kindOfRow(qaKindName(x.name)),id=k&&k.kind+(k.size?'|'+k.size:'');if(k&&!out.has(id))out.set(id,x)}return out.size>1?out:new Map()}
function qaByKind(rows,sid,old){QA.kindRows=qaKindRows(rows);if(!QA.kindRows.size||qaToLeg())return;const C=window.BMQuoteCalc,mine=new Set([...QA.kindRows.values()].map(x=>x.id)),sec=[...QA.kindRows.values()][0].secId;
 // 1D51: the 40ft and the low loader of the paper are two rows, as in Start a job; a kind the job has by size already stays by size
 const as=QA.lines.map(l=>({type:l.description,uom:l.uom,section:l.section,rate:l.rate,...(l.kind?{kind:l.kind}:{})})),rec=QA.record||null,priced=as.filter((x,i)=>QA.lines[i]&&QA.lines[i].rate!=null&&QA.plan[i]&&QA.plan[i].action!=='skip'),KR=C.kindRows([{rec:rec&&rec.lines?rec:{lines:as},lines:priced}]),sizes=C.sizesIn(rec&&rec.lines?rec:{lines:as},as);
 const bySize=k=>KR.split.has(k)||[...QA.kindRows.keys()].some(x=>x.startsWith(k+'|')),sizeRows=k=>[...QA.kindRows.keys()].filter(x=>x.startsWith(k+'|')).map(x=>x.slice(k.length+1));
 // 1D52: "20ft lorry" goes to the row "Lorry 40T 20ft", "Haulage to port" to the only lorry of the job
 const nameOf=(k,l)=>{const z=sizes.get(l)||'',main=!!window.BMFeeTypes&&BMFeeTypes.classify(l.type).types.join()==='TRANSPORT',fit=bySize(k)?C.fitSize(sizeRows(k),z,C.factsOf(l.type),main):'',row=fit&&QA.kindRows.get(k+'|'+fit);return row?String(row.name).split('\n')[0].trim():C.rowName(k,z,bySize(k))};
 QA.plan.forEach((p,i)=>{const l=QA.lines[i];if(!l||l.rate==null||p.edited.rowId||p.action==='skip'&&l.family==='TAX')return;
  if(p.action==='match'&&!mine.has(p.rowId)&&['exact','learned'].includes(p.kind))return;                     // the job has a row for this very fee
  const k=C.bucketOf(as[i],rec),label=nameOf(k,as[i]),at=C.kindOfRow(label),to=QA.kindRows.get(at.kind+(at.size?'|'+at.size:''));p.kind='strong';p.score=0;p.byKind=true;
  if(to){p.action='match';p.rowId=to.id;p.why=`Added up in “${label}”`}else{p.action='new';p.rowId='';p.newSec=sec;p.asName=label}
  qaFillDefaults(p,l,sid,old[i]&&old[i].sig===l.description?old[i]:null)})}
// 1C36: a supplier quotation lists several lorry sizes ("40 ft, below 22T 1,000", "24 ft, below 10T 800") — each
// lorry row of this quotation (tonnage + feet) takes the size that fits: same length, carries at least the tonnes,
// the closest size, then the lowest price. Sizes no row asks for are left unticked (tick one to use it).
function qaLorryFit(rows,sid,old){
 if(!window.BMLorry)return;
 const want=rows.map(x=>{const r=x.row||x;let spec=BMLorry.parse([r.tonnage,r.lengthFt,r.container].filter(Boolean).join(' '));if(!spec.known)spec=BMLorry.parse(r.name||'');return {r,spec}}).filter(x=>x.spec.known&&(x.spec.sized||(x.spec.kind&&x.spec.kind!=='lorry')));
 if(!want.length)return;
 const offers=QA.lines.map((l,i)=>{let spec=BMLorry.parse((l.description||'')+' '+(l.eqTag||''));const sr=BMLorry.parse(l.raw||'');if(sr.known&&(spec.feet==null||spec.tonnes==null)&&(sr.feet!=null||sr.tonnes!=null))spec={...sr,feet:sr.feet??spec.feet,tonnes:sr.tonnes??spec.tonnes,label:sr.label};return spec.known&&l.rate!=null&&!l.status?{i,spec,rate:l.rate,label:spec.label,extra:/\b(additional|extra|per\s+drop|waiting|detention|overnight|standby)\b/i.test(l.description||'')}:null}).filter(Boolean);
 if(!offers.length)return;
 if(QA.recordLoad&&qaFromRecord())return;   // 1D22: the fees shown are for the load picked in the dialog
 const boxes=want.some(w=>w.spec.kind==='container');
 const taken=new Set(),differ=(o,w)=>{const s=window.BMFeeTypes?BMFeeTypes.sameFee(QA.lines[o.i].description,w.r.name):null;return s===''||s==='extra'};   // 1D32: the same size is not the same fee (an ocean freight 40HC went to "THC 40HC")
 for(const w of want){
  const best=BMLorry.ranked(w.spec,offers.filter(o=>!taken.has(o.i)&&!differ(o,w)))[0];if(!best)continue;
  const p=QA.plan[best.i];if(p.edited.rowId||p.edited.use)continue;
  taken.add(best.i);p.action='match';p.rowId=w.r.id;p.use=true;p.kind=best.fit.score===100?'exact':'good';p.score=best.fit.score/100;
  p.why=`${w.spec.kind==='container'?'':'Lorry '}${best.label} for “${(w.r.name||'').slice(0,40)}”${best.fit.why?' — '+best.fit.why:''}`;
  qaFillDefaults(p,QA.lines[best.i],sid,old[best.i]&&old[best.i].sig===QA.lines[best.i].description?old[best.i]:null);
 }
 for(const o of offers){if(taken.has(o.i)||o.extra||o.spec.kind==='container'&&!boxes)continue;const p=QA.plan[o.i];   // 1D22: the ocean freight of a 40HC is not "another lorry size"
 if(p.edited.use||p.edited.rowId)continue;
  if(p.action==='match'&&want.some(w=>w.r.id===p.rowId)){p.action='skip';p.use=false;p.why='Another lorry size — not one of this job’s lorries'}
  else if(p.action==='new'){p.use=false;p.why='Another lorry size — not one of this job’s lorries (tick it to add it)'}}
}
function qaFillDefaults(p,l,sid,prev){
 const row=p.action==='match'&&p.rowId?flatRows().find(x=>x.r.id===p.rowId)?.r:null;
 const o=row?qaOthers(row,sid):{qty:'',uom:'',prices:[],units:[]};
 const keep=k=>prev&&prev.edited[k];
 p.rate=keep('rate')?prev.rate:(l.rate!=null?String(Math.round(l.rate*10000)/10000):'');
 const sameUnit=!l.uom||!o.uom||QAE.normUom(o.uom)===l.uom;
 // a rate card says "1 CBM"; the sheet's other suppliers already priced the shipment's real quantity
 const unit=l.uom||QAE.normUom(o.uom),agreed=[...new Set((o.units||[]).filter(x=>x.uom===unit).map(x=>x.qty).filter(Boolean))];
 const shipQty=agreed.length===1&&Number(agreed[0])>0?agreed[0]:'';
 // the quote's own quantity (printed, or its chargeable W/M) wins over what the other suppliers used
 const rateCard=!l.qtyFromDoc&&l.qty===1&&QA_MEASURE.has(unit)&&shipQty&&Number(shipQty)!==1;
 p.qty=keep('qty')?prev.qty:(l.qty&&!rateCard?String(l.qty):l.qtyFromCargo&&!l.qty?String(l.qtyFromCargo):(shipQty||(o.qty&&sameUnit?o.qty:'1')));
 p.uom=keep('uom')?prev.uom:(l.uom||o.uom||(p.rate?'LOT':''));
 p.qtyHint=!l.qty&&l.qtyFromCargo&&!keep('qty')?(l.qtyNote||`QTY ${l.qtyFromCargo} from the quote’s cargo line${QA.doc?.meta?.cargo?' ('+QA.doc.meta.cargo+')':''}`):rateCard?`Supplier quoted per ${unit}; QTY ${shipQty} from the other suppliers`:(!l.qty&&(shipQty||o.qty&&sameUnit)?'QTY from the other suppliers':'');
 p.uomHint=!l.uom&&o.uom?'UOM from the other suppliers':'';
 p.others=o.prices;p.units=o.units;
}
function qaRowOptions(p){
 const secOpts=doc.sections.map(s=>`<optgroup label="${esc(s.name)}">${s.rows.map(r=>`<option value="r:${esc(r.id)}"${p.action==='match'&&p.rowId===r.id?' selected':''}>${esc((r.name||'(unnamed fee)').split('\n')[0].slice(0,70))}</option>`).join('')}</optgroup>`).join('');
 const sugg=p.newSec.startsWith('name:')?p.newSec.slice(5):'';
 const newOpts=doc.sections.map(s=>`<option value="new:${esc(s.id)}"${p.action==='new'&&p.newSec===s.id?' selected':''}>＋ New row in “${esc(s.name.slice(0,40))}”</option>`).join('')+(sugg?`<option value="new:name:${esc(sugg)}"${p.action==='new'&&p.newSec==='name:'+sugg?' selected':''}>＋ New row in new section “${esc(sugg)}”</option>`:'');
 return `<option value="skip"${p.action==='skip'?' selected':''}>— Skip this line —</option><optgroup label="Add as a new fee">${newOpts}</optgroup>${secOpts}`;
}
const QA_KIND={exact:['Exact','ok'],learned:['Learned','ok'],strong:['Strong','ok'],good:['Good','good'],check:['Check','check'],weak:['Check','check'],new:['New fee','new'],tax:['Tax line','skip']};
const QA_STATUS={included:'Included by supplier','excluded':'Excluded by supplier','at-cost':'At cost','tba':'Price to be advised',if:'Only if incurred',alt:'Alternative — not in their total'};
function qaRender(){
 const body=$('#qaRows');if(!body)return;
 const sid=qaTargetSid();
 // 1D32: lines that go to one row are added up (the last one was written over the others)
 const goes=new Map();for(const p of QA.plan)if(p.use&&p.action==='match'&&p.rowId)goes.set(p.rowId,(goes.get(p.rowId)||0)+1);
 const shared=p=>p.use&&p.action==='match'&&goes.get(p.rowId)>1&&!p.byKind?`<small class="qa-sum">${goes.get(p.rowId)} lines go to this fee: they are added up</small>`:'';
 body.innerHTML=QA.lines.length?QA.lines.map((l,i)=>{const p=QA.plan[i];
  const k=p.action==='skip'?['Skipped','skip']:p.action==='new'?QA_KIND.new:(p.edited.rowId?['Your choice','ok']:QA_KIND[p.kind]||QA_KIND.check);
  const pct=p.action==='match'&&!p.edited.rowId&&p.score?` ${Math.round(p.score*100)}%`:'';
  const cur=l.currency&&l.currency!=='MYR'?`<span class="qa-cur">${esc(l.currency)}</span>`:'';
  const st=l.status?`<span class="qa-status qa-st-${esc(l.status)}">${esc(QA_STATUS[l.status]||l.status)}</span>`:'';
  const u=QAE.normUom(p.uom),same=(p.units||[]).filter(x=>x.uom&&x.uom===u),qs=[...new Set(same.map(x=>x.qty).filter(Boolean))];
  const qtyDiff=same.length&&qs.length===1&&Number(qs[0])!==Number(p.qty||1);
  const range=p.action!=='match'?'':same.length?`<small class="qa-range">others: RM ${MONEY(Math.min(...same.map(x=>x.rate)))}${same.length>1&&Math.max(...same.map(x=>x.rate))>Math.min(...same.map(x=>x.rate))?' – '+MONEY(Math.max(...same.map(x=>x.rate))):''} / ${esc(u)}${qs.length===1?` × ${esc(qs[0])}`:''}</small>`:p.others.length?`<small class="qa-range">others' line total: RM ${MONEY(Math.min(...p.others))}${p.others.length>1&&Math.max(...p.others)>Math.min(...p.others)?' – '+MONEY(Math.max(...p.others)):''}</small>`:'';
  const qtyNote=qtyDiff?`<button type="button" class="qa-useqty" data-qa-qty="${esc(qs[0])}" title="Use the quantity the other suppliers priced">use ${esc(qs[0])}</button>`:'';
  return `<tr data-i="${i}" class="qa-${k[1]}${p.use?'':' qa-off'}${l.confidence==='low'?' qa-lowconf':''}">
   <td class="qa-use"><input type="checkbox" data-qa-use ${p.use?'checked':''} aria-label="Use this line"></td>
   <td class="qa-line" title="${esc(l.raw||l.description)}"><b>${esc(l.description)}</b>${st}${(k=>k?`<small>${esc(k)}</small>`:'')(window.BMFeeTypes&&BMFeeTypes.label(l.description)||QAE.FAMILY_LABEL[l.family]||'')}${qaWhere(l)}${[...(l.reasons||[]),...(l.warnings||[])].filter(w=>!/exchange rate/.test(w)).slice(0,2).map(w=>`<small class="qa-warn">${esc(w)}</small>`).join('')}</td>
   <td class="qa-num"><div class="qa-ratebox">${cur}<input data-qa-f="rate" value="${esc(p.rate)}" inputmode="decimal" placeholder="${l.status?'—':'rate'}" aria-label="Rate"></div>${range}</td>
   <td class="qa-num"><input data-qa-f="qty" value="${esc(p.qty)}" inputmode="decimal" aria-label="Quantity" title="${esc(p.qtyHint||'')}"${p.qtyHint?' class="qa-hinted"':''}>${qtyNote}</td>
   <td><input data-qa-f="uom" value="${esc(p.uom)}" aria-label="Unit" list="qaUoms" title="${esc(p.uomHint||'')}"${p.uomHint?' class="qa-hinted"':''}></td>
   <td class="qa-target"><select data-qa-f="row" aria-label="Fee row">${qaRowOptions(p)}</select><div class="qa-kind"><span class="qa-pill qa-p-${k[1]}">${esc(p.byKind&&!p.edited.rowId&&p.action==='match'?'By kind':k[0])}${pct}</span>${p.why&&(p.action==='match'&&!p.edited.rowId||!p.use)?`<small>${esc(p.why)}</small>`:p.byKind&&p.action==='new'&&!p.edited.rowId?`<small>As “${esc(p.asName)}”, one row for this kind</small>`:''}${shared(p)}</div></td></tr>`;}).join(''):`<tr class="qa-empty"><td colspan="6"><b>Pick a quote from Quote Data, upload a file or paste its text</b><span>Lines appear here with the fee row each one belongs to.</span></td></tr>`;
 qaRenderGaps();qaSummary();qaRenderDoc();
}
function qaWhere(l){if(!l.page&&!l.section&&!l.sheet)return '';const w=[l.sheet?esc(l.sheet):l.page&&QA.doc&&QA.doc.pages>1?'p.'+l.page:'',l.section?esc(String(l.section).slice(0,48)):'',l.optional?'optional':'',l.confidence==='low'?'<b class="qa-low">low confidence</b>':''].filter(Boolean);return w.length?`<small class="qa-where">${w.join(' · ')}</small>`:'';}
// V164F: what the reader found besides the fee lines — quote details, the printed-total check, lines not read as fees
function qaRenderDoc(){
 const box=$('#qaDocInfo');if(!box)return;const D=QA.doc;
 if(!D&&qaFromRecord()&&QA.record){box.hidden=false;box.innerHTML=qaRecordBoxHtml();return;}
 if(!D){box.innerHTML='';box.hidden=true;return;}
 box.hidden=false;const M=D.meta||{},F=D.facts||{};const n2=v=>Number(v).toLocaleString('en-MY',{maximumFractionDigits:3});
 const route=F.origin||F.destination?[F.origin||'?',F.destination||'?'].join(' → '):(M.pol||M.pod?[M.pol,M.pod].filter(Boolean).join(' → '):'');
 const vol=[F.volumeCbm!=null?n2(F.volumeCbm)+' CBM':'',F.chargeableCbm!=null&&F.chargeableCbm!==F.volumeCbm?'chargeable '+n2(F.chargeableCbm):'',F.roundUpCbm!=null?'rounded up '+n2(F.roundUpCbm):''].filter(Boolean).join(' · ');
 const wt=[F.weightKg!=null?n2(F.weightKg)+' kg':'',F.chargeableKg!=null&&F.chargeableKg!==F.weightKg?'chargeable '+n2(F.chargeableKg)+' kg':''].filter(Boolean).join(' · ');
 const chips=[['Supplier ref',M.ref],['Project',F.project],['Route',route],['Term',F.term],['Mode',F.mode],['Equipment',(F.equipment||[]).map(e=>e.qty+' × '+e.type).join(', ')||M.cargo],['Weight',wt],['Volume',vol],['Dimensions',[F.dims,F.packages].filter(Boolean).join(' · ')],['Date',M.date],['Valid until',M.validity]].filter(x=>x[1]);
 // live cross-check: what is ticked now, per currency, against the totals printed in the quote
 const sum={};QA.plan.forEach((p,i)=>{const l=QA.lines[i];if(!p||!p.use||p.action==='skip'||l.optional)return;const r=Number(String(p.rate).replace(/,/g,''));if(!(r>0))return;const c=l.currency||'MYR';sum[c]=(sum[c]||0)+r*(Number(p.qty)||1);});
 const checks=(D.check||[]).map(c=>{const now=Math.round((sum[c.currency]||0)*100)/100,tax=(D.taxes||[]).filter(t=>t.currency===c.currency).reduce((a,t)=>a+t.amount,0),tol=Math.max(1,c.printed*.002),plain=Math.abs(now-c.printed)<=tol,withTax=!plain&&tax>0&&Math.abs(now+tax-c.printed)<=tol,ok=plain||withTax;
  return `<div class="qa-check-row ${ok?'qa-ok':'qa-bad'}"><b>${ok?'✓':'⚠'}</b><span>${ok?`Ticked ${esc(c.currency)} fees ${withTax?`+ SST ${MONEY(tax)} `:''}add up to the quote’s printed <i>${esc(String(c.label||'Total').trim())}</i> — ${esc(c.currency)} ${MONEY(c.printed)}${c.page&&D.pages>1?' (p.'+c.page+')':''}`:`Ticked ${esc(c.currency)} fees = ${esc(c.currency)} ${MONEY(now)}, but the quote prints <i>${esc(String(c.label||'Total').trim())}</i> ${esc(c.currency)} ${MONEY(c.printed)}${c.page&&D.pages>1?' (p.'+c.page+')':''} — a fee may be missing, doubled or optional. Check the unticked and “not read” lines.`}</span></div>`;}).join('');
 const ig=D.ignored||[];
 box.innerHTML=`${chips.length?`<div class="qa-meta">${chips.map(([k,v])=>`<span><small>${esc(k)}</small>${esc(String(v).slice(0,60))}</span>`).join('')}</div>`:''}${checks}
  ${qaFillHtml(D)}
  ${qaEquipGroups(D.lines).length?`<div class="qa-eqmode" role="group" aria-label="Container-size prices"><span>${qaEquipGroups(D.lines).length} fee${qaEquipGroups(D.lines).length>1?'s are':' is'} priced per container size${D.meta?.cargo?' · cargo '+esc(D.meta.cargo):''}</span><button type="button" data-qa-eq="combine" aria-pressed="${QA.eqMode==='combine'}">One row per fee (sizes added up)</button><button type="button" data-qa-eq="split" aria-pressed="${QA.eqMode==='split'}">One line per size</button></div>`:''}
  ${ig.length?`<details class="qa-ignored"><summary>${ig.length} line${ig.length>1?'s':''} with numbers not read as fees <small>(address, bank, totals, terms, tax…) — open to check</small></summary><ul>${ig.slice(0,300).map((x,j)=>`<li><span><small>${x.page&&D.pages>1?'p.'+x.page+' · ':''}${esc(x.reason||'')}</small>${esc(x.text)}</span><button type="button" data-qa-addign="${j}" title="Read this line as a fee">+ use</button></li>`).join('')}</ul></details>`:''}`;
}
// V165A: what the quote says about the shipment can fill the quotation — equipment, empty project fields, SST
function qaFillPlan(D){
 const F=D.facts||{},sid=qaTargetSid(),sup=doc.suppliers.find(x=>x.id===sid),out={};
 if((F.equipment||[]).length)out.equip={text:F.equipment.map(e=>e.qty+' × '+e.type).join(', '),items:F.equipment,has:!!(sup&&(sup.equipmentPlan||[]).some(e=>String(e.type||'').trim()))};
 const want={project:F.project,origin:F.origin,destination:F.destination,term:F.term};
 const empty=Object.entries(want).filter(([k,v])=>v&&!String(doc.meta?.[k]||'').trim()||(k==='origin'&&v&&String(doc.meta?.origin||'').trim()==='Boilermech, Subang'&&v!=='Boilermech, Subang'&&false));
 if(empty.length)out.details={fields:empty};
 const taxMyr=(D.taxes||[]).filter(t=>t.currency==='MYR');if(taxMyr.length)out.sst={amount:Math.round(taxMyr.reduce((a,t)=>a+t.amount,0)*100)/100,percent:taxMyr[0].percent};
 return out;
}
const QA_FIELD={project:'Project No./PO No.',origin:'Origin',destination:'Destination',term:'Term'};
function qaFillHtml(D){
 const P=qaFillPlan(D);QA.fill=QA.fill||{};const on=k=>QA.fill[k]!==false&&!(k==='equip'&&P.equip&&P.equip.has&&QA.fill[k]!==true);
 const rows=[P.equip?`<label><input type="checkbox" data-qa-fill="equip" ${on('equip')?'checked':''}><span>Equipment for this supplier: <b>${esc(P.equip.text)}</b>${P.equip.has?' <small>(replaces what is there)</small>':''}</span></label>`:'',
  P.details?`<label><input type="checkbox" data-qa-fill="details" ${on('details')?'checked':''}><span>Fill the empty job fields: ${P.details.fields.map(([k,v])=>`${QA_FIELD[k]} <b>${esc(v)}</b>`).join(' · ')}</span></label>`:'',
  P.sst?`<label><input type="checkbox" data-qa-fill="sst" ${on('sst')?'checked':''}><span>SST on the quote: <b>RM ${MONEY(P.sst.amount)}</b>${P.sst.percent?` (${P.sst.percent}%)`:''} → this supplier’s SST amount</span></label>`:''].filter(Boolean);
 return rows.length?`<div class="qa-fill"><b>Also from the quote</b>${rows.join('')}<small>Weight and m³ are shown above for checking — type them yourself in the project details.</small></div>`:'';
}
function qaAddIgnored(j){
 const D=QA.doc;const x=D?.ignored?.[j];if(!x)return;
 let found=(window.BMQuoteDoc?BMQuoteDoc.parse(x.text).lines:[]).filter(l=>l.rate!=null||l.status);
 if(!found.length)found=QAE.parseText(x.text).map(l=>({...l,use:true}));
 if(!found.length){const a=QAE.amounts(' '+x.text+' ')[0];found=[{description:x.text.replace(/\s+/g,' ').slice(0,120),rate:a?a.value:null,currency:a?.currency||'MYR',uom:'',qty:null,use:true}];}
 found.forEach(l=>{l.page=x.page;l.use=true;l.confidence='medium';l.reasons=['Added by you from “not read as fees”'];const nl=qaLineFromDoc(l);QA.docExtra.push(nl);QA.lines.push(nl);});
 D.ignored.splice(j,1);qaBuildPlan(true);
}
function qaMatchedRowIds(){return new Set(QA.plan.filter(p=>p.use&&p.action==='match'&&p.rowId).map(p=>p.rowId));}
function qaRenderGaps(){
 const box=$('#qaGaps');if(!box)return;
 if(!QA.lines.length){box.innerHTML='';return;}
 const sid=qaTargetSid(),used=qaMatchedRowIds(),replace=$('#qaReplace').checked,gaps=[];
 for(const {sec,r} of flatRows()){
  if(used.has(r.id))continue;const own=sid?r.bids?.[sid]:null;
  if(own?.notApplicable)continue;if(!replace&&sid&&price(own,false)!==null)continue;
  const o=qaOthers(r,sid);if(!o.prices.length)continue;
  gaps.push({id:r.id,name:(r.name||'').split('\n')[0],sec:sec.name,min:Math.min(...o.prices),max:Math.max(...o.prices)});
 }
 const notes=QA.lines.map((l,i)=>({l,p:QA.plan[i]})).filter(x=>x.l.status&&x.l.status!=='included');
 box.innerHTML=`<div class="qa-gap-head"><b>Scope check</b><span>${gaps.length?`${gaps.length} fee${gaps.length>1?'s':''} the other suppliers priced ${gaps.length>1?'are':'is'} not in this quote`:'This quote covers every fee the other suppliers priced'}</span></div>`+
  (gaps.length?`<ul class="qa-gap-list">${gaps.slice(0,40).map(g=>`<li><span><b>${esc(g.name)}</b><small>${esc(g.sec)} · others RM ${MONEY(g.min)}${g.max>g.min?' – '+MONEY(g.max):''}</small></span><select data-qa-gap="${esc(g.id)}" aria-label="What to do with ${esc(g.name)}"><option value="blank"${QA.gap.get(g.id)!=='na'?' selected':''}>Leave blank · ask supplier</option><option value="na"${QA.gap.get(g.id)==='na'?' selected':''}>Not applicable / included</option></select></li>`).join('')}</ul>`:'')+
  (notes.length?`<p class="qa-notes">${notes.map(x=>`<span>${esc(x.l.description)}: <b>${esc(QA_STATUS[x.l.status])}</b></span>`).join('')}</p>`:'');
}
/** what the chosen column holds already, when it is another supplier's */
function qaTargetNote(){let el=$('#qaTargetNote');const sel=$('#qaTarget');if(!sel)return;if(!el){el=document.createElement('p');el.id='qaTargetNote';el.className='qa-tnote';el.setAttribute('role','status');sel.closest('label')?sel.closest('label').after(el):sel.after(el)}
 const s=doc.suppliers.find(x=>x.id===sel.value),n=s?flatRows().filter(({r})=>String(r.bids?.[s.id]?.rate||'').trim()).length:0,h=QAE.norm(QA.supplierHint),k=s?QAE.norm(s.name):'';
 const other=n&&k&&h&&!(k.includes(h)||h.includes(k));
 el.textContent=!sel.value?`All ${MAX_SUPPLIERS} columns are in use. Choose the one this quotation goes to, or take a supplier out of the job first.`:other&&$('#qaReplace').checked?`This column holds ${n} price${n===1?'':'s'} of ${s.name}. The prices matched here are written over.`:'';el.hidden=!el.textContent}
function qaSummary(){
 const P=QA.plan.filter(p=>p.use);const m=P.filter(p=>p.action==='match').length,n=P.filter(p=>p.action==='new').length,s=QA.plan.length-m-n;
 let tot=0;QA.plan.forEach((p,i)=>{if(!p.use||p.action==='skip')return;const r=Number(String(p.rate).replace(/,/g,'')),q=Number(p.qty)||1;const cur=QA.lines[i].currency;if(Number.isFinite(r)&&r>0)tot+=r*q*(cur&&cur!=='MYR'?(Number(QA.fx[cur])||0):1);});
 $('#qaSummary').textContent=QA.plan.length?`${QA.plan.length} line${QA.plan.length>1?'s':''} · ${m} matched · ${n} new · ${s} skipped · RM ${MONEY(tot)}${qaFromRecord()&&QA.recordDiscount>0&&QA.fill.disc!==false?` · less discount RM ${MONEY(QA.recordDiscount)} (the supplier's discount)`:''}`:'';
 const curs=[...new Set(QA.plan.map((p,i)=>p.use&&p.action!=='skip'?QA.lines[i].currency:'').filter(c=>c&&c!=='MYR'))];
 const fxw=$('#qaFxWrap');fxw.hidden=!curs.length;
 fxw.innerHTML=curs.map(c=>`<label>${esc(BMCur.ask(c))}<input data-qa-fx="${esc(c)}" inputmode="decimal" placeholder="${esc(BMCur.eg(c))}" value="${esc(BMCur.shown(c,QA.fx[c]))}"></label>`).join('')+(curs.length?'<small>Needed for foreign-currency lines. The Ex Rate column is switched on.</small>':'');
 const missingFx=curs.some(c=>!(Number(QA.fx[c])>0));
 const none=!$('#qaTarget').value;qaTargetNote();
 const ready=(m+n)>0&&!missingFx&&!none&&(!['new','svc:lorry'].includes($('#qaTarget').value)||!!$('#qaNewName').value.trim());
 const btn=$('#qaApply');btn.disabled=!ready;
 const target=$('#qaTarget').value==='svc:lorry'?'Lorry transport':$('#qaTarget').value==='new'?($('#qaNewName').value.trim()||'new supplier'):(doc.suppliers.find(s=>s.id===$('#qaTarget').value)?.name||'this supplier');
 const needName=['new','svc:lorry'].includes($('#qaTarget').value)&&!$('#qaNewName').value.trim();
 btn.textContent=none&&(m+n)>0?'Choose the supplier column':missingFx?'Enter the exchange rate':needName&&(m+n)>0?'Type the supplier name':`Apply to ${target}`;
}
/* 1D00 · a quotation written in sentences, a chat message, or one price for the whole job: read on the server
   (quote_text_read.best) — by the system, and by Claude when a price is left over. It is used when the fees read here
   prove nothing (no printed total they add up to). The lines come the way a quote record's do: what a lump sum covers,
   what is charged only if incurred (unticked), alternatives (unticked). */
const qaProved=res=>!!(res&&res.lines&&res.lines.some(l=>l.use&&l.rate!=null)&&res.check&&qaGrandOk(res));
const qaRecPriced=r=>(r&&r.lines||[]).filter(l=>Number(l.rate)>0);
async function qaSentences(body,name){try{const h={'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(name)};
  const g=await api('/supplier-quote/text-read',{method:'POST',headers:h,body});return g&&g.record&&qaRecPriced(g.record).length?g:null}catch(_){return null}}
/** the reading is used when it is proved, when the quotation is written in sentences, or when nothing was found here */
function qaTakeSentences(g,res){if(!g)return false;const c=g.record.check||{},had=(res&&res.lines||[]).filter(l=>l.use&&l.rate!=null).length;
 return c.ok&&c.theirs!=null||!!g.prose||g.readBy==='ai'||!had}
/* 1D07 · the two readings of a supplier's file compared. The server knows more kinds of tables (a price for every lorry or container size,
   two tables side by side, units × days, options, a currency that is only in the cell's format): its reading is used when it adds up to the
   printed total and the one made here does not agree with it, and, with no total to prove either, when they differ and it leaves no price out. */
const qaRates=a=>a.map(v=>Math.round(Number(v)*100)/100).filter(v=>v).sort((x,y)=>x-y);
function qaServerBetter(g,res){
 if(!g||!g.record||g.readBy==='ai')return false;
 const c=g.record.check||{},proved=!!(c.ok&&c.theirs!=null),here=qaProved(res),mine=(res&&res.lines||[]).filter(l=>l.rate!=null);
 const a=qaRates(qaRecPriced(g.record).map(l=>l.rate)),b=qaRates(mine.map(l=>Math.abs(l.rate)));
 if(!a.length)return false;
 const same=a.length===b.length&&a.every((v,i)=>Math.abs(v-b[i])<.011),other=qaRecPriced(g.record).filter(l=>l.alt).length;
 if(same)return !here&&other>0&&mine.filter(l=>l.use).length>a.length-other;      // the same prices, but one lorry of several is used, not all of them
 if(proved)return true;
 return !here&&(!(g.record.unread||[]).length||a.length>=b.length)}
function qaUseReading(g,label,quiet){const src=QA.source,r={...g.record,id:'',recordNo:label||'Supplier’s quotation',read:g.readBy||'text',unread:g.record.unread||[]};
 const manual=QA.supplierHintManual,hint=QA.supplierHint;if(!r.supplier&&hint)r.supplier=hint;
 qaUseRecord(r,true);QA.source=src;QA.sourceOk=false;QA.contentOk=false;if(manual){QA.supplierHint=hint;QA.supplierHintManual=true;qaFillTargets(false)}
 if(!quiet)toast(`${qaRecPriced(r).length} price${qaRecPriced(r).length===1?'':'s'} read from the sentences — check each one against the quotation`)}
async function qaPastedSentences(text,res){
 const mine=(QA.textRun=(QA.textRun||0)+1);if(!text.trim()||text.length>60000||qaProved(res)||!/\d/.test(text))return;
 const g=await qaSentences(new Blob([text]),'pasted.txt');
 if(mine!==QA.textRun||$('#qaText').value!==text||!qaTakeSentences(g,res))return;
 qaUseReading(g,'Pasted text',true)}
function qaParseNow(){
 QA.contentOk=false;QA.sourceOk=false;QA.dupWarnOk=false;QA.dupBlock=null;   // 1C37: new text is checked again
 const text=$('#qaText').value;if(window.BMQuoteDoc&&text.trim())qaUseDoc(BMQuoteDoc.parse(text));else{QA.doc=null;QA.lines=QAE.parseText(text);}
 const m=/^\s*(?:from|supplier|company)\s*[:\-]\s*(.+)$/im.exec(text)||/\b(?:regards|thanks)[,!.]?\s*\n+\s*(?:[A-Z][a-z]+\s*\n+)?\s*([A-Z][A-Za-z0-9&.,' -]{2,60}(?:SDN\.?\s*BHD\.?|BHD|LOGISTICS|SHIPPING|FREIGHT|EXPRESS|LINE|TRANSPORT|AGENCY|SERVICES)[A-Za-z .]*)/m.exec(text);
 if(m&&!QA.supplierHintManual&&!QA.doc?.meta?.supplier){QA.supplierHint=m[1].trim().slice(0,80);}
 QA.fromRecord=null;qaFillTargets(true);
 qaPastedSentences(text,QA.doc);
}
// 1C33: when the normal reading of a supplier's file does not add up to its printed total (or finds no fees), Claude
// reads the file itself. Its reading is used only on proof: its lines add up to its total AND that total is printed in
// the file. Every line it gives is marked "read by the AI — check it". Without a Claude key nothing happens.
function qaFileText(d){const out=[String(d.body||'')];const add=pages=>{for(const p of pages||[])for(const l of p.lines||[])out.push((l.cells||[]).map(c=>c.t).join(' '))};
 add(d.pages);for(const s of d.sources||[])add(s.pages);return out.join('\n')}
function qaPrinted(text,v){if(v==null||!(v>0))return false;const flat=String(text).replace(/(\d)[ ,](?=\d{3}\b)/g,'$1');const a=v.toFixed(2);return flat.includes(a)||flat.includes(a.replace('.',','))||(Number.isInteger(v)&&new RegExp('(^|[^\\d.])'+v+'(?![\\d])').test(flat))}
function qaAiToText(r){const cur=c=>(!c||c==='MYR'||c==='RM')?'RM':c;const m=v=>v==null?'':Number(v).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2});
 const rows=['Description\tQty\tUOM\tUnit Price\tAmount'];
 for(const l of r.lines){const q=l.quantity!=null?l.quantity:(l.unitPrice&&l.amount?Math.round(l.amount/l.unitPrice*10000)/10000:1);
  const name=(l.description||'Charge').replace(/\t/g,' ')+(l.optional?' (optional)':'');
  rows.push(l.unitPrice==null&&l.amount==null?`${name}\t${q||1}\t${l.uom||'UNIT'}\tTBA\t`:`${name}\t${q||1}\t${l.uom||'UNIT'}\t${cur(l.currency)} ${m(l.unitPrice!=null?l.unitPrice:l.amount/(q||1))}\t${cur(l.currency)} ${m(l.amount!=null?l.amount:l.unitPrice*(q||1))}`)}
 const c=cur(r.currency);if(r.subtotal!=null)rows.push(`Sub Total\t\t\t\t${c} ${m(r.subtotal)}`);
 if(r.tax){const pc=(r.lines.find(l=>l.taxPercent)||{}).taxPercent;rows.push(`SST ${pc||6}%\t\t\t\t${c} ${m(r.tax)}`)}
 if(r.total!=null)rows.push(`Grand Total\t\t\t\t${c} ${m(r.total)}`);return rows.join('\n')}
async function qaAiRead(f,buf,d,info,why){
 if(!window.BMQuoteDoc)return null;const was=info.textContent;
 info.textContent=`${why} — the AI is reading ${f.name} (usually 10–30 seconds)…`;
 try{const ans=await api('/supplier-quote/ai-read',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(f.name)},body:buf});
  const r=ans&&ans.reading;if(!r||!r.lines||!r.lines.length){info.textContent=was;return null}
  const res=BMQuoteDoc.parse(qaAiToText(r));const text=qaFileText(d);
  const proved=res.lines.some(l=>l.use)&&qaGrandOk(res)&&(qaPrinted(text,r.total)||qaPrinted(text,r.subtotal));
  if(!proved){info.textContent=was;QA.aiNote=`The AI read ${r.lines.length} line(s)${r.total!=null?` with a total of ${r.currency||'RM'} ${r.total}`:''}, but that total is not printed in the file — not used.`;return null}
  for(const l of res.lines)l.warnings=['Read by the AI (Claude) — check against the file',...(l.warnings||[])];
  res.readingLabel='AI reading (Claude) — adds up to the printed total';res.aiRead=true;
  if(r.supplier){res.meta=res.meta||{};if(!res.meta.supplier)res.meta.supplier=String(r.supplier).slice(0,80)}
  return res}
 catch(_){info.textContent=was;return null}}
async function qaReadFile(f){
 QA.dupBlock=null;QA.dupWarn=null;QA.contentOk=false;QA.sourceOk=false;QA.dupWarnOk=false;try{QA.dupWarnEl&&QA.dupWarnEl.remove()}catch(_){}
 await qaReadFileInner(f);
 if(QA.lines&&QA.lines.length&&!$('#qaFileInfo').classList.contains('qa-dup')){
  const res=await qaContentCheck(QA.lines,QA.supplierHint||(QA.doc&&QA.doc.meta&&QA.doc.meta.supplier)||'');
  if(qaShowDup(res)){QA.lines=[];QA.plan=[];QA.doc=null;try{qaRender()}catch(_){}}}
}
async function qaReadFileInner(f){
 if(!f)return;const info=$('#qaFileInfo');info.textContent='Reading '+f.name+' on the server…';info.className='';
 // V1C·13: a scanned quotation shows how many pages the server has read ("OCR · 2 of 5 pages read")
 const job='qa'+Date.now().toString(36)+Math.random().toString(36).slice(2,8);let live=true;
 const poll=setInterval(async()=>{try{const r=await fetch('/api/scan/progress?job='+job,{credentials:'same-origin'});const p=r.ok?await r.json():null;
   if(live&&p&&p.stage&&p.pages)info.textContent=`Reading ${f.name} — ${p.stage==='ocr'?'OCR · ':''}${Math.min(p.pages,p.page||0)} of ${p.pages} page${p.pages>1?'s':''} read…`}catch(_){}},900);
 try{const buf=await f.arrayBuffer();
  const d=await api('/supplier-quote/extract',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Original-Filename':encodeURIComponent(f.name),'X-Scan-Job':job,'X-Quotation-Id':doc?.id||''},body:buf});
  // 1C36: one supplier quotation is used for one quotation only (same file, or same quotation number)
  QA.source=null;
  if(d.usedBefore&&d.usedBefore.length){const u=d.usedBefore[0];live=false;clearInterval(poll);
   const e=Error(`Duplicate quotation — this supplier quotation${u.quoteRef?' ('+u.quoteRef+')':''} was already used in ${u.quotationNumber||'another job'}${u.project?' · '+u.project:''} on ${displayQuoteDate(localDay(u.usedAt))} (${u.match||'same file'}). It cannot be used again.`);e.duplicate=u;throw e}
  if(d.sha||d.quoteRef)QA.source={sha:d.sha||'',ref:d.quoteRef||'',name:f.name};
  await qaFillAlternates(d,f.name,info);
  live=false;clearInterval(poll);
  if(d.kind==='email'){let ai=null;
   try{const opts={subject:d.subject,bodyText:d.body,senderCompany:d.senderCompany};const rs=[];if(String(d.body||'').trim())rs.push(BMQuoteDoc.parse(d.body,opts));for(const s of d.sources||[])if(s.pages&&s.pages.length)rs.push(qaBestReading(s.pages,opts));
    if(!rs.some(r=>r.lines.some(l=>l.use)&&qaGrandOk(r)))ai=await qaAiRead(f,buf,d,info,'No part of this e-mail adds up to its printed total');}catch(_){}
   // 1D00: an e-mail written in sentences, with no total that proves any part of it
   if(!ai){const opts={subject:d.subject,bodyText:d.body,senderCompany:d.senderCompany};let best=null,any=false;
    try{const rs=[];if(String(d.body||'').trim())rs.push(BMQuoteDoc.parse(d.body,opts));for(const s of d.sources||[])if(s.pages&&s.pages.length)rs.push(qaBestReading(s.pages,opts));any=rs.some(qaProved);best=rs.sort((a,b)=>qaMailScore(b)-qaMailScore(a))[0]||null}catch(_){}
    const own=!(d.sources||[]).some(s=>(s.pages||[]).some(p=>p.ocr));
    if(!any||own&&(d.sources||[]).length){info.textContent=`Reading ${f.name}…`;const g=await qaSentences(buf,f.name);
     if(!any&&qaTakeSentences(g,best)||qaServerBetter(g,best)){QA.mail=null;$('#qaMailSrc').hidden=true;QA.drafts=null;$('#qaDraft').hidden=true;if(!g.record.supplier&&d.senderCompany)g.record.supplier=d.senderCompany;qaUseReading(g,f.name);
      info.textContent=`${f.name} · e-mail from ${d.from||d.fromEmail||'supplier'} · read ${g.readBy==='ai'?'by the AI (Claude)':'sentence by sentence'}${g.record.lump?' · one price for the whole job':''} — check each price against the e-mail`;return}}}
   return qaUseMail(d,f.name,ai);}
  // V164F: PDFs and single-supplier sheets are read page by page — every line is classified (fee / not a fee)
  QA.mail=null;$('#qaMailSrc').hidden=true;
  let docRes=d.pages&&d.pages.length&&d.kind!=='excel-comparison'&&window.BMQuoteDoc?qaBestReading(d.pages):null;
  QA.aiNote='';
  // 1D07: a PDF or an Excel file with its own text is read by the server's table reader as well (well under a second); a scan only when the fees prove nothing
  let srv=null;
  if(docRes&&(!qaProved(docRes)||!d.pages.some(p=>p.ocr))){info.textContent=`Reading the tables of ${f.name}…`;srv=await qaSentences(buf,f.name);
   if(qaServerBetter(srv,docRes)){const c=srv.record.check||{},n=qaRecPriced(srv.record).length;QA.drafts=null;$('#qaDraft').hidden=true;qaUseReading(srv,f.name,true);
    info.textContent=`${f.name} · ${n} price${n===1?'':'s'} read${c.ok&&c.theirs!=null?` — they add up to the printed total RM ${MONEY(c.theirs)}`:''}${srv.record.lump?' · one price for the whole job':''} · check each against the quotation`;return}}
  // 1D00: no total is printed to prove the fees — a letter or an e-mail in sentences, a lump sum
  if(docRes&&!qaProved(docRes)&&!(docRes.totals||[]).length){const g=srv;
   if(qaTakeSentences(g,docRes)){QA.drafts=null;$('#qaDraft').hidden=true;qaUseReading(g,f.name);
    info.textContent=`${f.name} · read ${g.readBy==='ai'?'by the AI (Claude)':'sentence by sentence'} · ${qaRecPriced(g.record).length} price${qaRecPriced(g.record).length===1?'':'s'}${g.record.lump?' · one price for the whole job':''} — check each against the quotation`;return}}
  // 1D10: Claude read this file a moment ago (the server's reading) and it was not proved either: it is not asked once more in another way
  if(docRes&&!(docRes.lines.some(l=>l.use)&&qaGrandOk(docRes))){const ai=srv&&srv.asked?null:await qaAiRead(f,buf,d,info,docRes.lines.length?'The fees do not add up to the printed total':'No fee lines found');
   if(ai){const facts={...(ai.facts||{})};for(const [k,v] of Object.entries(docRes.facts||{}))if(facts[k]==null)facts[k]=v;docRes={...ai,facts,pages:docRes.pages,readings:1}}
   else if((docRes.totals||[]).length){const g=srv,c=g&&g.record.check||{};   // 1D00: the other reading of the system adds up
    if(c.ok&&c.theirs!=null){QA.drafts=null;$('#qaDraft').hidden=true;qaUseReading(g,f.name);info.textContent=`${f.name} · ${qaRecPriced(g.record).length} fees — they add up to the printed total RM ${MONEY(c.theirs)} · check each against the quotation`;return}}}
  if(docRes&&(docRes.lines.length||!(d.drafts||[]).length)){
   if(!docRes.lines.length){const scanned=d.kind==='image'||d.pages.some(p=>p.ocr||p.noText);
    throw Error(scanned&&d.ocr&&d.ocr.engine==='none'?d.ocr.message:scanned&&d.pages.every(p=>p.noText)?'No text could be read from this '+(d.kind==='image'?'picture':'scan')+' — try a sharper picture or the original PDF / Excel':'No fee lines found in this file — paste the text instead, or check it is the supplier’s quote');}
   QA.drafts=null;$('#qaDraft').hidden=true;qaUseDoc(docRes);
   if(docRes.aiRead){info.textContent=`${f.name} · read by the AI (Claude) — the fees add up to the printed total · ${docRes.lines.filter(l=>l.use).length} fees ticked — check every amount`;qaFillTargets(false);return;}
   const ai=d.pages.filter(p=>p.aiRead).length,ocr=d.pages.filter(p=>p.ocr&&!p.aiRead).length,ticked=docRes.lines.filter(l=>l.use).length;
   // 1C87: scanned pages are read by Claude first; Tesseract only reads a page Claude was not used for (the reason is shown)
   const why=[...new Set(d.pages.filter(p=>p.aiWhy).map(p=>p.aiWhy))][0];
   info.textContent=`${f.name} · ${d.kind==='pdf'?'PDF':d.kind==='image'?'Picture':'Excel'} · ${docRes.pages} page${docRes.pages>1?'s':''}${d.truncated?' (first '+docRes.pages+' read)':''}${ai?` · ${ai} scanned page${ai>1?'s':''} read by the AI (Claude)${docRes.check.some(x=>x.ok)?' — adds up to the printed total':''}`:''}${ocr?` · ${ocr} scanned page${ocr>1?'s':''} read by ${d.ocr?.engine==='windows'?'Windows OCR':d.ocr?.engine==='tesseract'?'Tesseract':'OCR'}${why?' (AI not used: '+why+')':''}${docRes.readings>1?` (best of ${docRes.readings} readings${docRes.check.some(x=>x.ok)?' — adds up to the printed total':''})`:''}`:''}${ai||ocr?' — check every amount':''} · ${docRes.lines.length} fee line${docRes.lines.length>1?'s':''} found, ${ticked} ticked`;
   if(QA.aiNote)info.textContent+=' · '+QA.aiNote;
   qaFillTargets(false);return;}
  QA.doc=null;QA.drafts=d.drafts||[];if(!QA.drafts.length)throw Error('No fee lines found in this file');
  const sel=$('#qaDraft');sel.innerHTML=QA.drafts.map((x,i)=>`<option value="${i}">${esc(x.supplier||'Supplier '+(i+1))} · ${x.lines.length} lines${x.totalNet?` · RM ${MONEY(x.totalNet)}`:''}</option>`).join('');sel.hidden=QA.drafts.length<2;
  info.textContent=`${f.name} · ${d.kind==='pdf'?'PDF (OCR suggestions — check every amount)':'Excel'} · ${QA.drafts.length>1?QA.drafts.length+' supplier columns — choose one':QA.drafts[0].lines.length+' lines'}`;
  qaUseDraft(0);
 }catch(err){
  if(err.duplicate){const u=err.duplicate;QA.lines=[];QA.plan=[];QA.doc=null;QA.source=null;try{qaRender()}catch(_){}
   info.className='qa-bad qa-dup';info.innerHTML=`<b>⛔ Duplicate quotation — it cannot be used again</b><span>${esc(f.name)}${u.quoteRef?' · Ref '+esc(u.quoteRef):''} was already used in <b>${esc(u.quotationNumber||'another job')}</b>${u.project?' · '+esc(u.project):''} on ${esc(displayQuoteDate(localDay(u.usedAt)))} (${esc(u.match||'same file')}). Each supplier quotation can be used for one job only.</span>`;
   toast(`Duplicate quotation — already used in ${u.quotationNumber||'another job'}`);try{$('#qaApply').disabled=true}catch(_){}}
  else{info.textContent=err.message;info.className='qa-bad';}}
 finally{live=false;clearInterval(poll)}
}
// V165A: an Outlook e-mail — the quote may be the body text, an attached PDF / Excel, or a picture pasted in the mail
// 1C23: a quotation picture comes back read in several ways (OCR differs between PCs). Every reading is parsed and
// the one whose fees add up to the printed total wins; on a tie the first (normal) reading stays.
// proof = the ticked fees add up to the LARGEST total printed in that currency (a subtotal alone proves only part)
function qaGrandOk(res){return res.check.some(c=>{if(!c.ok)return false;const tax=(res.taxes||[]).filter(t=>t.currency===c.currency).reduce((a,t)=>a+t.amount,0);
   return !res.totals.some(t=>t.currency===c.currency&&!t.option&&t.value>c.printed+0.01&&Math.abs(t.value-c.printed-tax)>0.05&&Math.abs(t.value-c.sum-tax)>0.05);});}
// 1C26 cloud (one CPU): a quotation picture's three extra readings are made only when the normal reading does not add
// up to the largest printed total — then they are asked for (in parallel) and qaBestReading chooses as always
async function qaFillAlternates(d,fname,info){
 const mailOpts={subject:d.subject,bodyText:d.body,senderCompany:d.senderCompany};
 const groups=d.kind==='email'?(d.sources||[]).filter(s=>s.pages&&s.pages.length).map(s=>({pages:s.pages,opts:mailOpts})):(d.pages&&d.pages.length?[{pages:d.pages,opts:undefined}]:[]);
 const asks=[];
 // an e-mail whose own text already adds up to the printed total needs no extra picture readings
 let textProved=false;try{if(d.kind==='email'&&String(d.body||'').trim()&&window.BMQuoteDoc){const t=BMQuoteDoc.parse(d.body,mailOpts);textProved=t.lines.some(l=>l.use&&l.rate!=null)&&qaGrandOk(t);}}catch(_){}
 for(const g of groups){
  if(!g.pages.some(p=>p.alternatesLater))continue;
  if(textProved){g.pages.forEach(p=>{delete p.alternatesLater});continue;}
  let res=null;try{res=window.BMQuoteDoc?BMQuoteDoc.parse({pages:g.pages},g.opts):null}catch(_){}
  if(res&&res.lines.length&&qaGrandOk(res)){g.pages.forEach(p=>{delete p.alternatesLater});continue;}
  for(const p of g.pages)if(p.alternatesLater)asks.push(api('/supplier-quote/alternates',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:p.alternatesLater})})
    .then(r=>{p.alternates=r.alternates||[]}).catch(()=>{p.alternates=[]}).finally(()=>{delete p.alternatesLater}));
 }
 if(asks.length&&info)info.textContent='Reading '+(fname||'the picture')+' once more in three ways — the first reading did not add up to the printed total…';
 await Promise.all(asks);
}
function qaBestReading(pages,opts){
 const variants=[{label:'',pages}];
 const alt=Math.max(0,...pages.map(p=>(p.alternates||[]).length));
 for(let k=0;k<alt;k++)variants.push({label:pages.map(p=>p.alternates?.[k]?.label).find(Boolean)||'reading '+(k+2),pages:pages.map(p=>p.alternates?.[k]?{...p,lines:p.alternates[k].lines}:p)});
 const grandOk=qaGrandOk;
 const all=variants.map((v,i)=>{const res=BMQuoteDoc.parse({pages:v.pages},opts);return {i,res,score:qaMailScore(res),label:v.label,ok:grandOk(res),
   sum:Math.round(res.lines.filter(l=>l.use&&l.rate!=null&&!l.notInTotal).reduce((a,l)=>a+l.rate*(l.qty||l.qtyFromCargo||1),0)*100)/100};});
 // several readings that add up to the total and agree with each other win; on a tie the normal reading stays.
 // Without any proof the normal reading stays (more lines is not proof) and the total warning is shown.
 const proved=all.filter(x=>x.ok);let best;
 if(proved.length){const groups=new Map();for(const x of proved){const k=x.sum.toFixed(2);groups.set(k,(groups.get(k)||[]).concat(x));}
   const top=[...groups.values()].sort((a,b)=>b.length-a.length||(a.some(x=>x.i===0)?-1:b.some(x=>x.i===0)?1:0)||Math.max(...b.map(x=>x.score))-Math.max(...a.map(x=>x.score)))[0];
   best=top.find(x=>x.i===0)||top.reduce((a,b)=>b.score>a.score+1e-9?b:a);}
 else if((best=qaMergeReadings(all))){}   // 1C27: no single reading adds up, but the readings combined line by line do
 else{
   // no reading adds up: the one closest to the printed total is the least wrong (the total warning still shows)
   const grand=x=>Math.max(0,...x.res.totals.filter(t=>!t.option).map(t=>t.value));
   const off=x=>grand(x)>0?Math.abs(x.sum-grand(x))/grand(x):Infinity;
   best=all[0].score>0?all[0]:all.reduce((a,b)=>b.score>a.score+1e-9?b:a);
   const near=all.filter(x=>x.score>0&&isFinite(off(x))).sort((a,b)=>off(a)-off(b))[0];
   if(near&&isFinite(off(near))&&off(near)+0.02<off(best))best=near;}
 best.res.readings=variants.length;best.res.readingLabel=best.label;return best.res;
}
// 1C27: OCR misreads a digit in one reading and a different one in another ("83.00" read "63.00" here, right there).
// When no reading adds up to the printed total on its own, each priced line may take the value another reading gave for
// the same line; the one combination that reaches a printed total exactly (with the fewest changes) is used, and every
// changed line says so. No combination, or more than one, changes nothing.
function qaMergeReadings(all){
 if(!all||all.length<2)return null;
 const base=all[0].res;if(!base||!base.lines||!base.totals)return null;
 const key=l=>String(l.description||'').toLowerCase().replace(/[^a-z]+/g,' ').trim().split(' ').filter(w=>w.length>2).slice(0,4).join(' ');
 const idx=base.lines.map((l,i)=>i).filter(i=>{const l=base.lines[i];return l.use&&l.rate!=null&&!l.notInTotal&&!l.optional&&!l.excluded});
 if(!idx.length||idx.length>40)return null;
 const cur=base.lines[idx[0]].currency||'MYR';
 const amt=(c,l)=>Math.round(c.rate*(c.qty||l.qtyFromCargo||1)*100)/100;
 const cands=idx.map(i=>{const l=base.lines[i],k=key(l),seen=new Map();const add=(rate,qty)=>{if(rate==null||!(rate>0))return;const kk=rate+'|'+(qty||'');if(!seen.has(kk))seen.set(kk,{rate,qty})};add(l.rate,l.qty);
   if(k)for(const x of all.slice(1)){const ys=x.res.lines.filter(y=>y.rate!=null&&key(y)===k);const m=ys.find(y=>(y.uom||'')===(l.uom||''))||ys[0];if(m)add(m.rate,m.qty??l.qty);}
   return [...seen.values()];});
 const vary=cands.map((c,j)=>j).filter(j=>cands[j].length>1);if(!vary.length)return null;
 let combos=1;for(const j of vary){combos*=cands[j].length;if(combos>50000)return null;}
 const tax=Math.round((base.taxes||[]).filter(t=>t.currency===cur).reduce((a,t)=>a+t.amount,0)*100)/100;
 const printed=base.totals.filter(t=>!t.option&&t.currency===cur).map(t=>t.value);if(!printed.length)return null;
 const targets=[...new Set(printed.concat(tax?printed.map(v=>Math.round((v-tax)*100)/100):[]))].filter(v=>v>0);
 const fixed=cands.reduce((a,c,j)=>a+(c.length>1?0:amt(c[0],base.lines[idx[j]])),0);
 const pick=new Array(cands.length).fill(0),sols=[];
 (function dfs(k,sum){if(sols.length>50)return;if(k===vary.length){const s=Math.round(sum*100)/100;const t=targets.find(v=>Math.abs(s-v)<=0.011);if(t!=null)sols.push({pick:pick.slice(),sum:s,target:t});return;}
   const j=vary[k];for(let n=0;n<cands[j].length;n++){pick[j]=n;dfs(k+1,sum+amt(cands[j][n],base.lines[idx[j]]));}pick[j]=0;})(0,fixed);
 if(!sols.length)return null;
 const changes=s=>s.pick.filter(v=>v>0).length;const fewest=Math.min(...sols.map(changes));const top=sols.filter(s=>changes(s)===fewest);
 if(new Set(top.map(s=>s.pick.join(','))).size!==1)return null;
 const sol=top[0];const res=JSON.parse(JSON.stringify(base));
 sol.pick.forEach((n,j)=>{if(!n)return;const l=res.lines[idx[j]],c=cands[j][n];const was=l.rate;l.rate=c.rate;if(c.qty!=null)l.qty=c.qty;l.total=null;
   l.warnings=(l.warnings||[]).slice();l.warnings.unshift(`Read ${was} in one reading and ${c.rate} in another — ${c.rate} makes the fees add up to the supplier’s total; check it`);l.confidence='medium';});
 const grand=Math.max(...printed);
 res.check=[{currency:cur,sum:sol.sum,printed:sol.target,label:'Total',ok:true,withTax:false,tax:0,option:false}];
 if(grand>sol.target+0.01&&tax&&Math.abs(grand-sol.target-tax)<=0.05)res.check[0].tax=tax;
 return {i:-1,res,score:qaMailScore(res),label:'combined readings',ok:true,sum:sol.sum};
}
function qaMailScore(r){const fees=r.lines.filter(l=>l.use&&l.rate!=null).length;if(!fees)return 0;return fees+(r.check.some(c=>c.ok)?20:0)+r.lines.filter(l=>l.family&&l.rate!=null).length*.5;}
function qaUseMail(d,fname,ai){
 const opts={subject:d.subject,bodyText:d.body,senderCompany:d.senderCompany};const cands=[];
 if(ai)cands.push({name:'AI reading (Claude)',kind:'ai',res:ai});
 if(String(d.body||'').trim())cands.push({name:'E-mail text',kind:'text',res:BMQuoteDoc.parse(d.body,opts)});
 for(const s of d.sources||[])if(s.pages&&s.pages.length)cands.push({name:s.name,kind:s.kind,ocr:s.kind==='image'||s.pages.some(p=>p.ocr),res:qaBestReading(s.pages,opts)});
 cands.forEach(c=>c.score=qaMailScore(c.res));
 const order=cands.map((c,i)=>i).sort((a,b)=>cands[b].score-cands[a].score);
 if(!cands.length||!cands[order[0]].score){const pics=(d.sources||[]).filter(s=>s.kind==='image').length,ocr=d.ocr||{};
  throw Error(`No fee lines found in this e-mail${(d.sources||[]).length?' or its '+d.sources.length+' attachment'+(d.sources.length>1?'s':''):''}`+(ocr.engine==='none'&&pics?` — ${ocr.message}`:pics?` — ${pics} picture${pics>1?'s were':' was'} read, but no prices were recognised in ${pics>1?'them':'it'}. Paste the rates as text or upload the original PDF / Excel.`:''));}
 QA.mail={...d,fname,cands};const sel=$('#qaMailSrc');
 sel.innerHTML=cands.map((c,i)=>`<option value="${i}">${esc(c.kind==='text'?'E-mail text':c.name)}${c.kind==='ai'?' — checked':''}${c.kind==='image'?' (picture · OCR)':c.kind==='pdf'?' (PDF)':c.kind==='excel'?' (Excel)':''} · ${c.res.lines.filter(l=>l.use).length} fees${c.res.check.some(x=>x.ok)?' · total ✓':''}</option>`).join('');
 sel.hidden=cands.length<2;qaUseMailSrc(order[0]);
}
function qaUseMailSrc(i){
 const M=QA.mail,c=M&&M.cands[i];if(!c)return;$('#qaMailSrc').value=String(i);
 // shipment facts: the chosen part first, then what the rest of the e-mail says (e.g. weight on the packing list picture)
 const facts={...c.res.facts};for(const o of M.cands)if(o!==c)for(const [k,v] of Object.entries(o.res.facts||{}))if(facts[k]==null&&!['equipment','mode','wm'].includes(k))facts[k]=v;
 qaUseDoc({...c.res,facts});QA.drafts=null;$('#qaDraft').hidden=true;
 const ticked=c.res.lines.filter(l=>l.use).length;
 $('#qaFileInfo').textContent=`${M.fname} · e-mail from ${M.from||M.fromEmail||'supplier'} · quote read from ${c.kind==='text'?'the e-mail text':c.kind==='ai'?'the e-mail by the AI (Claude) — adds up to the printed total, check every amount':c.name}${c.ocr?` (picture read by ${M.ocr?.engine==='windows'?'Windows OCR':M.ocr?.engine==='tesseract'?'Tesseract':'OCR'}${c.res.readings>1?`, best of ${c.res.readings} readings`+(c.res.check.some(x=>x.ok)?' — adds up to the printed total':''):''} — check every amount)`:''} · ${c.res.lines.length} fee lines, ${ticked} ticked`;
 $('#qaFileInfo').className='';qaFillTargets(false);
}
function qaUseDraft(i){const d=QA.drafts?.[i];if(!d)return;QA.doc=null;QA.lines=(d.lines||[]).map(qaLineFromDraft);if(d.supplier&&!QA.supplierHintManual)QA.supplierHint=d.supplier;qaFillTargets(false);}
function qaDialog(){
 let m=$('#qaDialog');if(m)return m;
 m=document.createElement('div');m.id='qaDialog';m.className='qx-modal qa-modal';m.hidden=true;
 m.innerHTML=`<div class="qa-card" role="dialog" aria-modal="true" aria-labelledby="qaTitle">
  <header class="qa-head"><div><span class="qa-eyebrow">SUPPLIER QUOTE ALIGNER</span><h3 id="qaTitle">Map a supplier’s quote onto this sheet</h3>
   <p>Pick a quote kept in Quote Data. Not there yet? Upload the supplier’s PDF, Excel, e-mail (.msg, .eml) or picture, or paste its text. Each line is matched to your fee rows by meaning (O/F = Ocean freight, B/L fee = Bill of Lading…). Check the matches, then apply them to one supplier column.</p></div>
   <button type="button" class="qa-x" data-qa-close aria-label="Close">×</button></header>
  <div class="qa-body">
   <aside class="qa-src">
    <div class="qa-step"><b>1</b>Supplier’s quote</div>
    <div class="qa-tabs" role="tablist"><button type="button" role="tab" data-qa-src="record" aria-selected="true" title="The suppliers’ quotes kept in Quote Data: Quote records and the hauliers’ Lorry Quotes">Quote Data</button><button type="button" role="tab" data-qa-src="file" aria-selected="false" title="PDF, Excel, e-mail (.msg, .eml) or a picture">Upload file</button><button type="button" role="tab" data-qa-src="paste" aria-selected="false">Paste text</button></div>
    <div class="qa-paste" hidden><textarea id="qaText" spellcheck="false" placeholder="Paste the quote, e.g.&#10;Ocean Freight USD 350/20GP&#10;THC RM 450/20GP x 2&#10;B/L fee RM 200&#10;Trucking RM 1,350 per trip x 2&#10;Insurance: excluded"></textarea></div>
    <div class="qa-file" hidden><label class="qa-drop"><input type="file" id="qaFile" accept=".pdf,.xlsx,.xlsm,.xls,.csv,.msg,.eml,.png,.jpg,.jpeg"><b>Choose the supplier’s quote</b><span>PDF · Excel · e-mail (.msg, .eml) · picture — read on the server, nothing is saved</span></label><select id="qaDraft" hidden aria-label="Supplier in the file"></select><select id="qaMailSrc" hidden aria-label="Which part of the e-mail is the quote"></select><p id="qaFileInfo"></p></div>
    <div class="qa-record"><p class="qa-rec-note">Type a supplier, a place, a project number or a lorry. A comma is the next thing to look for: <i>trucking, kulim, 20t</i></p><input id="qaRecFind" type="search" placeholder="Supplier, place, project or lorry" autocomplete="off" aria-label="Search Quote Data"><div id="qaRecChips" class="qa-rec-chips"></div><div id="qaRecList" class="qa-rec-list" role="list"></div></div>
    <div class="qa-step"><b>2</b>Supplier column</div>
    <label class="qa-field">Apply to<select id="qaTarget"></select></label>
    <label class="qa-field">Supplier name<input id="qaNewName" maxlength="80" autocomplete="off"></label>
    <div class="qa-fx" id="qaFxWrap" hidden></div>
    <label class="qa-check"><input type="checkbox" id="qaReplace" checked><span>Replace rates already in this column</span></label>
    <label class="qa-check"><input type="checkbox" id="qaLearn" checked><span>Remember my matches for next time</span></label>
    <div class="qa-learned" id="qaLearned"></div>
   </aside>
   <section class="qa-main">
    <div class="qa-step"><b>3</b>Check the matches<span id="qaSummary"></span></div>
    <div class="qa-docinfo" id="qaDocInfo" hidden></div>
    <div class="qa-table-wrap"><table class="qa-table"><thead><tr><th></th><th>Supplier’s line</th><th>Rate</th><th>QTY</th><th>UOM</th><th>Goes to your fee row</th></tr></thead><tbody id="qaRows"></tbody></table></div>
    <div class="qa-gaps" id="qaGaps"></div>
   </section>
  </div>
  <datalist id="qaUoms">${['20GP','40GP','40HC','CBM','W/M','BL','SET','TRIP','CNTR','TON','KG','LOT','LUMP SUM','SHIPMENT','UNIT','DAY','DECLARATION','ALL IN'].map(u=>`<option value="${u}">`).join('')}</datalist>
  <footer class="qa-foot"><span>Nothing changes until you apply · <kbd>Ctrl</kbd><kbd>Z</kbd> undoes it</span><div><button type="button" class="qa-ghost" data-qa-close>Cancel</button><button type="button" class="primary" id="qaApply" disabled>Apply</button></div></footer>
 </div>`;
 document.body.append(m);
 m.addEventListener('click',e=>{if(e.target===m||e.target.closest('[data-qa-close]')){qaClose();return;}
  const fg=e.target.closest('[data-qa-forget]');if(fg){qaForget(fg);return;}
  const fl=e.target.closest('[data-qa-fill]');if(fl&&e.target.matches('input')){QA.fill[fl.dataset.qaFill]=fl.checked;if(qaFromRecord())setTimeout(()=>{qaRenderDoc();qaSummary()},0);return;}
  const ai=e.target.closest('[data-qa-addign]');if(ai){qaAddIgnored(Number(ai.dataset.qaAddign));return;}
  const eq=e.target.closest('[data-qa-eq]');if(eq){qaSetEqMode(eq.dataset.qaEq);return;}
  const t=e.target.closest('[data-qa-src]');if(t){QA.src=t.dataset.qaSrc;m.querySelectorAll('[data-qa-src]').forEach(b=>b.setAttribute('aria-selected',String(b===t)));m.querySelector('.qa-paste').hidden=QA.src!=='paste';m.querySelector('.qa-file').hidden=QA.src!=='file';m.querySelector('.qa-record').hidden=QA.src!=='record';if(QA.src==='paste')$('#qaText').focus();if(QA.src==='record')qaLoadRecords();}
  const lb=e.target.closest('[data-qa-load]');if(lb&&QA.recordWhole){const had={};for(const k of ['source','sourceOk','contentOk','dupBlock','supplierHint','supplierHintManual'])had[k]=QA[k];   // 1D22: another load of the same quotation
   qaUseRecord(QA.recordWhole,true,lb.dataset.qaLoad);Object.assign(QA,had);qaRender();return}
  const av=e.target.closest('[data-qa-air]');if(av&&QA.recordWhole){const had={};for(const k of ['source','sourceOk','contentOk','dupBlock','supplierHint','supplierHintManual'])had[k]=QA[k];
   QA.airVol=av.dataset.qaAir==='1';qaUseRecord(QA.recordWhole,true,QA.recordLoad);Object.assign(QA,had);qaRender();return}
  if(e.target.closest('[data-qa-other]')){QA.pickMore=true;qaRenderRecords();$('#qaRecFind')?.focus();return}
  const rb=e.target.closest('[data-qa-rec]');if(rb){QA.pickMore=false;QA.airFor='';const id=rb.dataset.qaRec;const lq=(QA.lorry||[]).find(x=>x.id===id);if(lq){qaUseLorry(lq);return}const r=[...(QA.records||[]),...(QA.ended||[])].find(x=>x.id===id);if(r)qaUseRecord(r,false,qaLoadTyped(r)||undefined);}});
 m.addEventListener('input',e=>{if(e.target&&e.target.id==='qaRecFind'){QA.pickMore=true;qaRenderRecords()}});
 m.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();e.stopPropagation();qaClose();}else if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();if(!$('#qaApply').disabled)qaApply();}});
 // focus can land on <body> (e.g. after a list re-renders) — Escape must still close the dialog
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!m.hidden&&!m.contains(document.activeElement)){e.preventDefault();qaClose();}});
 $('#qaText').addEventListener('input',()=>{clearTimeout(QA.timer);QA.timer=setTimeout(qaParseNow,220);});
 $('#qaFile').addEventListener('change',e=>{qaReadFile(e.target.files[0]);e.target.value='';});
 $('#qaDraft').addEventListener('change',e=>qaUseDraft(Number(e.target.value)));
 $('#qaMailSrc').addEventListener('change',e=>qaUseMailSrc(Number(e.target.value)));
 m.addEventListener('dragover',e=>{if([...(e.dataTransfer?.types||[])].includes('Files')){e.preventDefault();m.classList.add('qa-dragging');}});
 m.addEventListener('dragleave',e=>{if(e.target===m)m.classList.remove('qa-dragging');});
 m.addEventListener('drop',e=>{const f=e.dataTransfer?.files?.[0];if(!f)return;e.preventDefault();m.classList.remove('qa-dragging');m.querySelector('[data-qa-src="file"]').click();qaReadFile(f);});
 $('#qaTarget').addEventListener('change',()=>{QA.targetManual=true;qaTargetChanged();});
 $('#qaNewName').addEventListener('input',()=>{QA.supplierHintManual=true;qaSummary();});
 $('#qaReplace').addEventListener('change',()=>{qaRenderGaps();qaSummary();if(qaFromRecord())qaRenderDoc();});
 $('#qaRows').addEventListener('change',e=>{const tr=e.target.closest('tr[data-i]');if(!tr)return;const i=Number(tr.dataset.i),p=QA.plan[i];
  if(e.target.matches('[data-qa-use]')){p.use=e.target.checked;p.edited.use=true;}
  else if(e.target.dataset.qaF==='row'){const v=e.target.value;p.edited.rowId=p.edited.action=true;
   if(v==='skip'){p.action='skip';p.use=false;p.edited.use=true;}
   else if(v.startsWith('new:')){p.action='new';p.newSec=v.slice(4);p.edited.newSec=true;p.use=true;}
   else{p.action='match';p.rowId=v.slice(2);p.use=true;
    // another line already pointing at this row gives it up (one supplier price per fee row)
    QA.plan.forEach((q,j)=>{if(j!==i&&q.action==='match'&&q.rowId===p.rowId){q.action=QA.lines[j].rate!=null?'new':'skip';q.use=q.action!=='skip';}});
    const prev={...p,edited:{rate:true,qty:false,uom:false}};qaFillDefaults(p,QA.lines[i],qaTargetSid(),prev);}
   qaRender();return;}
  qaRenderGaps();qaSummary();});
 $('#qaRows').addEventListener('input',e=>{const tr=e.target.closest('tr[data-i]');if(!tr||!e.target.dataset.qaF||e.target.dataset.qaF==='row')return;const p=QA.plan[Number(tr.dataset.i)];p[e.target.dataset.qaF]=e.target.value;p.edited[e.target.dataset.qaF]=true;qaSummary();});
 $('#qaRows').addEventListener('click',e=>{const b=e.target.closest('[data-qa-qty]');if(!b)return;const tr=b.closest('tr[data-i]');const p=QA.plan[Number(tr.dataset.i)];p.qty=b.dataset.qaQty;p.edited.qty=true;qaRender();});
 $('#qaRows').addEventListener('change',()=>qaRenderDoc());
 $('#qaRows').addEventListener('input',()=>{clearTimeout(QA.docT);QA.docT=setTimeout(qaRenderDoc,250);});
 $('#qaGaps').addEventListener('change',e=>{const g=e.target.closest('[data-qa-gap]');if(g)QA.gap.set(g.dataset.qaGap,g.value);});
 $('#qaFxWrap').addEventListener('input',e=>{const c=e.target.dataset.qaFx;if(c){QA.fx[c]=String(BMCur.toFx(c,e.target.value)||'');const b=$('#qaApply');const curs=[...$('#qaFxWrap').querySelectorAll('[data-qa-fx]')].map(x=>x.dataset.qaFx);b.disabled=curs.some(x=>!(Number(QA.fx[x])>0));if(!b.disabled){qaSummary();if(qaFromRecord())qaRenderDoc();}}});
 $('#qaApply').addEventListener('click',qaApply);
 return m;
}
async function qaOpen(){
 if(!doc)return;if(cantEdit())return toast(holdSay());
 const m=qaDialog();QA.lines=[];QA.plan=[];QA.drafts=null;QA.doc=null;QA.mail=null;QA.fill={};$('#qaMailSrc')&&($('#qaMailSrc').hidden=true);QA.gap=new Map();QA.supplierHint='';QA.supplierHintManual=false;QA.targetManual=false;
 $('#qaText').value='';$('#qaFileInfo').textContent='';$('#qaDraft').hidden=true;
 QA.source=null;QA.dupBlock=null;QA.dupWarn=null;QA.dupWarnOk=false;QA.contentOk=false;QA.sourceOk=false;QA.records=null;QA.ended=null;QA.pickMore=false;QA.recordId='';QA.recordSst=0;QA.sstShare=1;QA.lorry=null;QA.qdErr='';QA.record=null;QA.fromRecord=null;QA.recordDiscount=0;QA.recordDiscountSstBase=0;QA.recordDiscountOf=[];if($('#qaRecFind'))$('#qaRecFind').value='';m.querySelector('[data-qa-src="record"]').click();prepareDialog('#qaDialog');document.body.classList.add('qa-open');
 qaFillTargets(false);qaRender();
 await qaLoadAliases();qaRenderLearned();
 if(QA.lines.length)qaBuildPlan(true);
 setTimeout(()=>{if(QA.src==='record')$('#qaRecFind')?.focus();else if(QA.src==='paste')$('#qaText').focus()},30);   // 1D25: Quote Data comes first
}
// 1C54 · a quote record (Request → Quote records) as the supplier's quote: its rates are matched to the fee rows like a
// pasted or uploaded quotation, then applied to one supplier column. Records for this quotation's route come first.
const qaKey=v=>String(v||'').toUpperCase().replace(/\b(PORT|SDN|BHD|MALAYSIA)\b/g,' ').replace(/[^A-Z0-9]+/g,' ').trim();
function qaSamePlace(a,b){a=qaKey(a);b=qaKey(b);return !!a&&!!b&&(a===b||a.includes(b)||b.includes(a));}
async function qaLoadRecords(){
 const box=$('#qaRecList');if(!box)return;
 // 1C89 · Quote Data: the quote records and the hauliers' rate cards (Lorry Quotes) — one list, one search
 if(!QA.records){box.innerHTML='<p class="qa-rec-empty">Loading Quote Data…</p>';
  const lq=async()=>{const r=await fetch('/api/quotation-lorry-quotes',{credentials:'same-origin',cache:'no-store'});let j={};try{j=await r.json()}catch(_){}if(!r.ok)throw Error(j.error||'Lorry Quotes could not be read');return j};
  const [a,b]=await Promise.allSettled([api('/../quote-records'),lq()]);
  if(a.status==='rejected'&&b.status==='rejected'){box.innerHTML=`<p class="qa-rec-empty">${esc(a.reason?.message||'Quote Data could not be loaded')}</p>`;return;}
  const open=st=>a.status==='fulfilled'?((a.value.records||[]).filter(r=>r.state===st&&(r.lines||[]).length)).flatMap(r=>window.BMQuoteCalc&&BMQuoteCalc.trips?BMQuoteCalc.trips(r):[r]):[];QA.records=open('Valid');QA.ended=open('Expired');   // 1D53: an ended one is found too, and says that it has ended
     // 1D45: each place of a haulier's list
  QA.lorry=b.status==='fulfilled'?qaLorryEntries(b.value.quotes||[],b.value.used):[];
  QA.qdErr=[a,b].filter(x=>x.status==='rejected').map(x=>x.reason?.message||'').filter(Boolean).join(' · ');}
 qaRenderRecords();
}
/** 1C89 · a haulier's rate card (Lorry Quotes), route by route: one entry for each route it prices (or any route) */
function qaLorryEntries(quotes,used){const out=[];
 for(const q of quotes||[]){const st=String(q.state||'valid');if(st==='expired')continue;   // 1D25: a quotation renewed or replaced keeps its place with the new rates (it was left out here ever since)

  const by=new Map();(q.lines||[]).forEach((l,i)=>{if(!(Number(l.rate)>0))return;const f=String(l.from||'').trim(),t=String(l.to||'').trim();const k=f.toUpperCase()+' → '+t.toUpperCase();
   let g=by.get(k);if(!g){g={from:f,to:t,lines:[]};by.set(k,g)}g.lines.push({...l,i,use:((used||{})[q.id]||{})[l.id]||null})});
  for(const [k,g] of by)out.push({kind:'lq',id:'lq:'+q.id+':'+k,quoteId:q.id,supplier:String(q.supplier||'').trim(),ref:String(q.ref||'').trim(),contact:q.contact||'',
   from:g.from,to:g.to,any:!g.from&&!g.to,lines:g.lines,validFrom:q.validFrom||'',validUntil:q.validUntil||'',state:st,quoteDate:q.quoteDate||'',createdAt:q.createdAt||''})}
 return out}
/** 1D25 · of a haulier's lorries, how many the jobs have left (null: it is not said how many it has) */
const qaLorryLeft=l=>l.units!=null&&l.units!==''?Math.max(0,Number(l.units)-(l.use?l.use.used:0)):null;
/** how many lorries a QTY is: 6 trips of a job of 3 trips are 2 lorries */
function qaLorriesOf(bid){const n=v=>parseFloat(String(v??'').replace(/,/g,''))||0,u=String(bid&&bid.uom||'').toUpperCase(),base=u==='TRIP'?n(doc?.meta?.trips)||1:u==='DAY'?n(doc?.meta?.days)||1:1,k=n(bid&&bid.qty)/base;return k>=1&&Number.isInteger(k)&&k<=999?k:1}
/** what the search box understood (bm_smart_search.js): a comma is the next thing looked for */
function qaQdRec(x){return x.kind==='lq'?{origin:x.from,destination:x.to,anyRoute:x.any,date:localDay(x.quoteDate||x.validFrom||x.createdAt),text:[x.supplier,x.ref,x.contact,'lorry',...x.lines.map(l=>l.vehicle)]}
 :{origin:x.origin||'',destination:x.destination||'',date:localDay(x.quoteDate||x.validFrom||x.createdAt),text:[x.supplier,x.recordNo,x.quoteRef,x.project,x.mode,x.term,x.direction,x.consignee,...(x.alsoFor||[]),...(x.lines||[]).map(l=>l.type),...(x.lines||[]).map(l=>window.BMQuoteCalc&&BMQuoteCalc.lorryWords?BMQuoteCalc.lorryWords(l):'')]}}
/** 1D53: the lorry or the container typed in the search box: "nhs, 20t", "orion, low loader" -> {sizes, kind, bed} */
function qaTyped(){let P=null;const SS=window.BMSmartSearch,C=window.BMQuoteCalc,raw=($('#qaRecFind')?.value||'').trim();try{P=raw&&SS?SS.parse(raw,{status:false,own:'quote'}):null}catch(_){P=null}
 const kind=C&&C.hardOf?C.hardOf(raw)||(/\bcrane\b/i.test(raw)?'crane':'')||C.softOf(raw):'';
 return {sizes:P?(P.terms||[]).filter(w=>/^\d+(?:\.\d+)?(?:t|ft|hc|gp)$/i.test(w)):[],kind,bed:kind==='low loader'&&C.isBed?C.isBed({type:raw}):null}}
/** the fees of a quotation that are of the size typed: a lorry by its class (40 ft, below 22T is a 20T), a container by its name; a plain lorry before a low loader of that size */
function qaHits(L,W){const C=window.BMQuoteCalc,SS=window.BMSmartSearch;if(!C||!C.lorryWords||!SS||!SS.hasWord||!W.sizes.length&&!W.kind)return [];
 const at=L.filter(l=>(!W.kind||C.bodyOf(l)===W.kind)&&(!W.sizes.length||W.sizes.some(w=>SS.hasWord([String(l.type||''),C.lorryWords(l)],w))));
 const best=W.kind?W.bed==null?at:at.filter(l=>C.isBed(l)===W.bed):at.filter(l=>!C.hardOf(l.type));return best.length?best:at}
/** the load of the quotation that was looked for: "nhs, 20t" takes its 20T, not all of its lorries */
function qaLoadTyped(r){const C=window.BMQuoteCalc,W=qaTyped();if(!C||!C.loads||!W.sizes.length&&!W.kind)return '';const L=C.loads(r);if(L.length<2)return '';
 const P=(r.lines||[]).filter(l=>!l.cond&&(C.lorryOf(l.type)||C.boxes(l.type).length)),H=new Set(qaHits(P,W).map(l=>P.indexOf(l)));
 const same=(a,b)=>a.type===b.type&&Number(a.rate)===Number(b.rate),on=L.filter(k=>((C.forLoad(r,k)||{}).lines||[]).some(l=>[...H].some(i=>same(P[i],l))));return on.length&&on.length<L.length?on.join('+'):''}
function qaRenderRecords(){
 const box=$('#qaRecList');if(!box||!QA.records)return;
 const M=doc?.meta||{},raw=($('#qaRecFind')?.value||'').trim();
 const near=(a,b)=>qaSamePlace(a,b)||samePlace(a,b);   // 1D14: Shanghai is China
 const pj=r=>r.kind!=='lq'&&!!window.BMJobLorryPick?.sameProject&&BMJobLorryPick.sameProject(r,M.project);   // 1D41: the project number first
 // 1D45: then those to the same place or for the same customer, however the supplier writes it, then those close by
 const F=window.BMQuoteFind,J=F?pjqOfDoc(doc):null,seen=new Map(),of=r=>{if(!F||r.kind==='lq')return null;if(!seen.has(r))seen.set(r,F.of(J,r));return seen.get(r)};
 const fit=r=>pj(r)?2:r.kind==='lq'?(r.any?0.5:near(r.from,M.origin)&&near(r.to,M.destination)?1:0):of(r)?(of(r).n>=70?1:.4):near(r.origin,M.origin)&&near(r.destination,M.destination)?1:0;
 const why=r=>pj(r)?'this project':of(r)?(of(r).k==='trip'?'this route':of(r).say):fit(r)?'this route':'';
 const all=[...QA.records,...(QA.lorry||[])];const SS=window.BMSmartSearch;let list=all,P=null,back=0,ended=[],without='';
 // 1D53: valid ones first, then those that ended; and when no quotation has all that was typed, those that have all but one of the words
 const old=new Set(QA.ended||[]),look=t=>{const f=SS.filter([...all,...old],t,qaQdRec,{own:'quote'});return {rows:f.rows.filter(r=>!old.has(r)),ended:f.rows.filter(r=>old.has(r)),P:f.P,back:f.back}};
 if(raw&&SS){let f=look(raw);
  if(!f.rows.length&&!f.ended.length){const parts=raw.includes(',')?raw.split(',').map(x=>x.trim()).filter(Boolean):raw.split(/\s+/),sep=raw.includes(',')?', ':' ';let best=null;if(parts.length>1&&parts.length<8)parts.forEach((w,i)=>{const g=look(parts.filter((_,k)=>k!==i).join(sep)),n=g.rows.length+g.ended.length;if(n&&(!best||n<best.n))best={g,n,w}});if(best){f=best.g;without=best.w}}
  list=f.rows;P=f.P;back=f.back;ended=f.ended}
 else if(raw){const q=raw.toLowerCase();list=all.filter(r=>qaQdRec(r).text.concat([r.origin,r.destination,r.from,r.to]).join(' ').toLowerCase().includes(q))}
 if(!raw)ended=(QA.ended||[]).filter(pj);
 const rank=r=>r.state==='future'||r.future?1:0;   // 1D19: a quote record that starts later too
 list=list.slice().sort((a,b)=>(fit(b)-fit(a))||(rank(a)-rank(b))||String(b.quoteDate||b.createdAt||'').localeCompare(String(a.quoteDate||a.createdAt||'')));
 ended=ended.slice().sort((a,b)=>(fit(b)-fit(a))||String(b.validUntil||'').localeCompare(String(a.validUntil||''))).slice(0,20);
 const ch=$('#qaRecChips');if(ch)ch.innerHTML=P&&SS&&SS.chips?SS.chips(P,back):'';
 if(!list.length&&!ended.length){box.innerHTML=`<p class="qa-rec-empty">${all.length?`Nothing in Quote Data matches “${esc(raw)}”.`:'No valid quote yet — add them in Quote Data (Quote records or Lorry Quotes).'}</p>${QA.qdErr?`<p class="qa-rec-empty">${esc(QA.qdErr)}</p>`:''}`;return;}
 const sizes=P?(P.terms||[]).filter(w=>/^\d+(?:\.\d+)?(?:t|ft|hc|gp)$/i.test(w)):[];
 const veh=x=>{const has=l=>sizes.length&&SS&&SS.hasWord?sizes.some(w=>SS.hasWord(l.vehicle,w)):false;
  const ls=x.lines.slice().sort((a,b)=>has(b)-has(a)||Number(a.rate)-Number(b.rate));return ls.slice(0,4).map(l=>`<i${has(l)?' class="hit"':''}>${esc(l.vehicle)} RM ${MONEY(Number(l.rate))}<small>/${esc(String(l.per||'trip').toLowerCase())}${qaLorryLeft(l)!=null?`, ${qaLorryLeft(l)||'none'} left`:''}</small></i>`).join('')+(ls.length>4?`<i>+${ls.length-4} more</i>`:'')};
 // 1D53: once one is picked, only that one stands here, so that the next step is in sight
 const mine=QA.recordId&&!QA.pickMore?[...list,...ended,...all,...(QA.ended||[])].find(r=>r.id===QA.recordId):null;if(mine){list=mine.state==='Expired'?[]:[mine];ended=mine.state==='Expired'?[mine]:[];without='';if(ch)ch.innerHTML=''}
 const sized=qaTyped(),C=window.BMQuoteCalc,lorries=r=>{if(!C||!C.lorryWords||r.mode&&r.mode!=='Land')return '';const L=(r.lines||[]).filter(l=>Number(l.rate)>0&&!(l.cond==='if')&&C.lorryWords(l));if(!L.length)return '';const H=new Set(qaHits(L,sized)),hit=l=>H.has(l),S=L.slice().sort((a,b)=>hit(b)-hit(a)),name=l=>{const x=C.factsOf(l.type),c=C.lorryClass(x.f,x.t);return !x.kind&&!C.softOf(l.type)&&C.LORRY_SIZE['LORRY '+c]||String(l.type).replace(/^(?:transportation|transport|lorry)[\s,:-]+/i,'')};
   return `<span class="qa-rec-v">${S.slice(0,4).map(l=>`<i${hit(l)?' class="hit"':''}>${esc(name(l))} ${l.currency&&l.currency!=='MYR'?esc(l.currency):'RM'} ${MONEY(Number(l.rate))}</i>`).join('')}${S.length>4?`<i>+${S.length-4} more</i>`:''}</span>`};
 box.innerHTML=(without?`<p class="qa-rec-empty">No quotation has all of it. These are without <b>${esc(without)}</b>:</p>`:'')+[...list.slice(0,60),...ended].map(r=>r.kind==='lq'
  ?`<button type="button" class="qa-rec lq${fit(r)>=1?' fit':''}${QA.recordId===r.id?' on':''}" data-qa-rec="${esc(r.id)}" role="listitem">
   <span class="qa-rec-k" title="A haulier's rate card in Quote Data › Lorry Quotes">LQ</span><b>${esc(r.supplier||'Supplier')}</b><span>${r.any?'Any route':`${esc(r.from||'Anywhere')} → ${esc(r.to||'Anywhere')}`}</span>
   <span class="qa-rec-v">${veh(r)}</span>
   <small>${esc(r.ref||'Lorry quote')} · ${r.lines.length} lorry rate${r.lines.length>1?'s':''}${r.validUntil?' · valid to '+esc(String(r.validUntil).slice(0,10)):''}${r.state==='future'?' · <em class="warn">not valid yet</em>':r.state==='soon'?' · <em class="warn">ends soon</em>':''}${fit(r)>=1?' · <em>this route</em>':''}</small></button>`
  :`<button type="button" class="qa-rec${fit(r)>=1?' fit':''}${QA.recordId===r.id?' on':''}" data-qa-rec="${esc(r.id)}" role="listitem">
   <span class="qa-rec-k qr" title="A supplier's quotation in Quote Data › Quote records">QR</span><b>${esc(r.supplier||'Supplier')}</b><span>${esc(r.origin||'?')} → ${esc(r.destination||'?')}</span>${lorries(r)}
   <small>${esc(r.recordNo||'')}${pjqNo(r)?' · '+esc(pjqNo(r)):''}${r.mode?' · '+esc(r.mode):''} · ${window.BMQuoteCalc&&BMQuoteCalc.loads&&BMQuoteCalc.loads(r).length>1&&!lorries(r)?esc(BMQuoteCalc.loads(r).map(k=>BMQuoteCalc.loadName(k)).join(', '))+' · ':''}${(r.lines||[]).length} rate${(r.lines||[]).length>1?'s':''}${r.state==='Expired'?` · <em class="warn">ended ${esc(String(r.validUntil||'').slice(0,10))}</em>`:r.validUntil?' · valid to '+esc(String(r.validUntil).slice(0,10)):''}${r.future?` · <em class="warn">not valid yet, from ${esc(String(r.validFrom).slice(0,10))}</em>`:''}${why(r)?` · <em>${esc(why(r))}</em>`:''}</small></button>`).join('')
  +(list.length>60?`<p class="qa-rec-empty">${list.length-60} more — type more to narrow the list.</p>`:'')+(mine?'<button type="button" class="qa-rec-other" data-qa-other>Pick another quotation</button>':'');
}
/** 1C89 · a haulier's rates for one route (Lorry Quotes) as the supplier's quote: every lorry it prices, per trip (the
 *  job's trips × its lorries as the QTY) or per day; the sizes typed in the search come ticked, the others not — and the
 *  sizes the job's lorry rows ask for are ticked by the usual lorry fit */
const QA_PER={TRIP:'TRIP',TRIPS:'TRIP',DAY:'DAY',DAYS:'DAY',HOUR:'HOUR',HR:'HOUR',HRS:'HOUR',HOURS:'HOUR',TON:'TON',TONNE:'TON',MT:'TON',MONTH:'MONTH',LOT:'LOT','LUMP SUM':'LOT',CBM:'CBM',KG:'KG',UNIT:'UNIT',SET:'SET'};
function qaUseLorry(e){
 QA.doc=null;QA.drafts=null;QA.mail=null;QA.recordId=e.id;QA.recordSst=0;QA.recordDiscount=0;QA.recordDiscountSstBase=0;QA.recordDiscountOf=[];QA.fill={};
 QA.record={...e,recordNo:e.ref||'Lorry quote'};QA.recordCargo=null;QA.recordEst=null;
 const trips=parseInt(String(doc?.meta?.trips||'').replace(/[^\d]/g,''),10)||0;const SS=window.BMSmartSearch,L=window.BMLorry;
 let P=null;const raw=($('#qaRecFind')?.value||'').trim();try{P=raw&&SS?SS.parse(raw,{status:false,own:'quote'}):null}catch(_){P=null}
 const sizes=P?(P.terms||[]).filter(w=>/^\d+(?:\.\d+)?(?:t|ft|hc|gp)$/i.test(w)):[];
 QA.lines=e.lines.map(l=>{const per=String(l.per||'Trip').trim().toUpperCase().replace(/^PER\s+/,'');const uom=QA_PER[per]||'TRIP';
  let spec=null;try{spec=L?L.parse(String(l.vehicle||'')):null}catch(_){spec=null}
  let desc='';try{desc=spec&&spec.known&&L.rowName?L.rowName(spec):''}catch(_){desc=''}if(!desc)desc='Transportation — '+String(l.vehicle||'lorry');
  // 1D25: "Lorries" on the rate card is how many the haulier can give, not how many this job needs (a job took all 5): one, until more are typed in QTY
  const lorries=1,qty=uom==='TRIP'&&trips?trips:null,left=qaLorryLeft(l);
  const asked=!sizes.length||!SS||sizes.some(w=>SS.hasWord(String(l.vehicle||''),w));
  const na=String(l.availability||'')==='Not available';
  return {description:desc.slice(0,300),rate:Number(l.rate),qty,qtyFromCargo:null,qtyFromDoc:qty!=null,
   qtyNote:qty!=null&&uom==='TRIP'&&trips?`QTY ${trips} trip${trips===1?'':'s'}, this job’s trips. Two lorries: type ${trips*2}`:'',
   uom,total:null,currency:'MYR',status:'',docUse:asked&&!na,section:'Lorry transport',family:QAE.family(desc),
   raw:[e.ref,String(l.vehicle||''),e.any?'any route':`${e.from||'anywhere'} → ${e.to||'anywhere'}`,l.note].filter(Boolean).join(' · ').slice(0,300),
   warnings:na?['The supplier says this lorry is not available']:left===0?[`None left: all ${l.units} are used by other jobs`]:[],reasons:asked||!sizes.length?[]:[`Not the size searched (${sizes.join(', ')}) — tick it to use it`],
   page:0,sheet:'',confidence:'high',optional:false,excluded:false,sst:false,lqLine:String(l.id||l.i),vehicle:String(l.vehicle||''),lorries,per:per.charAt(0)+per.slice(1).toLowerCase(),quoted:''}});
 QA.fromRecord=QA.lines;
 // a rate card is meant to be used again: no "already used" check, nothing registered
 QA.source=null;QA.sourceOk=true;QA.contentOk=true;QA.dupBlock=null;
 QA.supplierHint=String(e.supplier||'').slice(0,80);QA.supplierHintManual=false;
 qaFillTargets(false);const nm=$('#qaNewName');if(nm&&!nm.value.trim())nm.value=QA.supplierHint;
 qaBuildPlan(false);qaRender();qaRenderRecords();
 toast(`${e.ref||'Lorry quote'} · ${e.supplier||''}: check the lorries and the matches, then apply`);
}
/** 1C87 · the cargo a quote record is used for in this job: the job's CBM, weight and trips where it says them, else
 *  the record's own — its CBM and weight, and the QTY printed on each fee ("crane × 2 days") */
/** 1D26 · how many containers of the quotation's size this job ships (its equipment): the seal per container came in as 1 beside
 *  2 x 40HC, and the check said that the fees do not add up */
function qaJobConts(r){const C=window.BMQuoteCalc;if(!C||!C.boxes)return null;const me=qsNorm(r.supplier);
 const plan=(doc?.suppliers||[]).slice().sort((a,b)=>(qsNorm(b.name)===me)-(qsNorm(a.name)===me)).map(s=>Array.isArray(s.equipmentPlan)?s.equipmentPlan:[]).concat([qaFeeShips().filter(e=>!/lorr|truck|trailer|flat|low/i.test(e.type))]).find(p=>p.some(e=>C.boxes(e.type)[0]&&Number(e.qty)>0));if(!plan)return null;
 const by={};let n=0;for(const e of plan){const b=C.boxes(e.type)[0],q=Number(e.qty)||0;if(!b||!(q>0))continue;const k=b==='40GP'||b==='40'?'40FT':b;by[k]=(by[k]||0)+q;n+=q}
 const L=String(r.load||(C.loads?C.loads(r).join('+'):'')).split('+').filter(k=>by[k]);return L.length?L.reduce((t,k)=>t+by[k],0):n||null}
function qaRecordCargo(r){const C=window.BMQuoteCalc;const own=C?C.cargoOf(r):{};const M=doc?.meta||{};
 const n=v=>{const x=parseFloat(String(v==null?'':v).replace(/,/g,''));return x>0?x:null};const cbm=n(M.cbm),kg=n(M.weight),trips=n(M.trips);
 const conts=qaJobConts(r);
 if(!cbm&&!kg&&!trips&&!conts)return own;
 const vol=QA.airVol?qaAirVol(r,cbm,kg):null;
 return {cbm:cbm||kg?cbm:own.cbm,kg:vol||(cbm||kg?kg:own.kg),trips:trips?Math.min(Math.round(trips),999):null,conts,mine:r.id||true,job:!!(cbm||kg)}}
const qaN3=v=>String(Math.round(Number(v)*1000)/1000);
/** 1D34 · air freight: a light, big cargo priced on its weight alone came in too low. Only said, with a button: the user decides */
const qaAirVol=(r,cbm,kg)=>window.BMQuoteCalc&&BMQuoteCalc.airKg?BMQuoteCalc.airKg(r,cbm,kg):null;
function qaAirHtml(){const n=v=>{const x=parseFloat(String(v==null?'':v).replace(/,/g,''));return x>0?x:null},M=doc?.meta||{},kg=n(M.weight),cbm=n(M.cbm),v=qaAirVol(QA.recordWhole||QA.record,cbm,kg);if(!v)return '';
 const f=x=>Number(x).toLocaleString('en-MY',{maximumFractionDigits:1});
 return QA.airVol?`<div class="qa-check-row qa-ok qa-air"><b>✓</b><span>Priced on the size: ${f(cbm)} CBM = <b>${f(v)} kg</b>, not the ${f(kg)} kg it weighs.</span><button type="button" data-qa-air="0">Use ${f(kg)} kg</button></div>`
  :`<div class="qa-check-row qa-bad qa-air"><b>⚠</b><span>Big but light: ${f(cbm)} CBM counts as <b>${f(v)} kg</b> by air, more than the ${f(kg)} kg it weighs. Airlines charge the bigger one.</span><button type="button" data-qa-air="1">Use ${f(v)} kg</button></div>`}
/** the cargo in words: "3.4 CBM · 1,200 kg" */
function qaCargoWords(c){if(!c)return '';const f=v=>Number(v).toLocaleString('en-MY',{maximumFractionDigits:3});
 return [c.cbm?f(c.cbm)+' CBM':'',c.kg?f(c.kg)+' kg':''].filter(Boolean).join(' · ')}
/** 1D22 · a quotation with a price for several loads (LCL, 20ft, 40HC …, a lorry of 10 tonnes): what this job ships — the equipment planned
 *  for this supplier, else for another ('20FT+40HC' for both sizes), else what the quotation was quoted for. It can be changed in the dialog */
/** 1D26 · a job whose equipment is not filled in: its fees say what it ships ("Ocean freight 40HC", QTY 2). The 20ft price of a paper with
 *  a price for each size went onto the 40HC fee */
function qaFeeShips(){const C=window.BMQuoteCalc,box=new Map(),road=new Map(),num=v=>{const x=parseFloat(String(v??'').replace(/,/g,''));return x>0?x:0};if(!C||!C.boxes)return [];
 for(const sec of doc?.sections||[])for(const r of sec.rows||[]){const t=String(r.name||''),lorry=/lorr|truck|trailer|flat\s*bed|low\s*-?(?:bed|loader)|\b\d{1,2}\s*(?:t|ton)\b/i.test(t),b=lorry?'':C.boxes(t)[0];if(!b&&!lorry)continue;
  const q=Math.max(0,...Object.values(r.bids||{}).filter(x=>x&&!x.notApplicable&&/^(?:cont|cntr|container|unit|trip|20|40|45)/i.test(String(x.uom||'').trim())).map(x=>num(x.qty)));const m=lorry?road:box,k=b||t;m.set(k,Math.max(m.get(k)||0,q||1))}
 return [...(box.size?box:road)].map(([type,qty])=>({type,qty}))}
function qaJobLoad(r,L){
 // 1D47: a job by road has a row for each lorry: the quotation comes in for all of them, each price to its own row
 {const C0=window.BMQuoteCalc,names=typeof flatRows==='function'&&doc&&C0&&C0.sameLorry?flatRows().map(x=>(x.r||x.row||x).name).filter(n=>n&&C0.lorryOf(n)):[],on=names.length?L.filter(k=>/^LORRY ./.test(k)&&names.some(n=>C0.sameLorry(C0.loadName(k,true),n))):[];if(on.length)return on.sort((a,b)=>C0.loadOrder(a)-C0.loadOrder(b)).join('+')}
 const C=window.BMQuoteCalc,me=qsNorm(r.supplier),plans=(doc?.suppliers||[]).slice().sort((a,b)=>(qsNorm(b.name)===me)-(qsNorm(a.name)===me)).map(s=>Array.isArray(s.equipmentPlan)?s.equipmentPlan:[]);plans.push(qaFeeShips());
 for(const p of plans){const on=new Set();for(const e of p){if(!(Number(e.qty)>0))continue;const t=String(e.type||''),b=C.boxes(t)[0],k=b?(b==='40'||b==='40GP'?'40FT':b):/\bLCL\b/i.test(t)?'LCL':'LORRY '+(C.lorryOf?C.lorryOf(t):C.vehicleOf({type:t},'LORRY'));if(L.includes(k))on.add(k)}
  if(on.size)return [...on].sort((a,b)=>C.loadOrder(a)-C.loadOrder(b)).join('+')}
 return C.quotedLoad(r)}
function qaUseRecord(whole,quiet,load){
 if(QA.airFor!==whole.id){QA.airVol=false;QA.airFor=whole.id}
 const LC=window.BMQuoteCalc,loads=LC&&LC.loads?LC.loads(whole):[],on=loads.length>1?(load&&load.split('+').every(k=>loads.includes(k))?load:qaJobLoad(whole,loads)):'',load1=on?LC.forLoad(whole,on)||whole:whole,r=LC&&LC.forCargo?LC.forCargo(load1,qaRecordCargo(load1)):load1;
 const at=l=>{const L0=whole.lines||[],i=L0.indexOf(l);return i>=0?i:L0.findIndex(x=>x.type===l.type&&x.rate===l.rate&&x.uom===l.uom&&(x.section||'')===(l.section||''))};   // the fee's place in the whole quotation
 QA.doc=null;QA.drafts=null;QA.mail=null;QA.recordId=r.id;QA.recordSst=Number(r.sstPercent)||0;QA.sstShare=Number(r.sstShare)>0&&Number(r.sstShare)<1?Number(r.sstShare):1;QA.record=r;QA.recordWhole=whole;QA.recordLoad=on;QA.fill={};
 // 1C87: every fee of the record, as the quotation says it: a fee included in another price, at cost or to be advised
 // keeps that status; a fee charged only if incurred and an alternative come unticked (tick one to use it); a percentage
 // comes as what it amounts to; a rate per CBM, W/M, kg or ton for this job's cargo (else the cargo quoted), with its
 // minimum charge; the printed QTY is kept; a discount goes to the supplier's discount and the SST to its SST amount
 const C=window.BMQuoteCalc;const cargo=qaRecordCargo(r);const est=C?C.estimate(r,cargo):null;const rowOf=new Map();
 if(est)for(const sec of est.sections)for(const row of sec.rows)rowOf.set(row.line,row);
 QA.recordCargo=cargo;QA.recordEst=est;const pct=QA.recordSst;
 const isDisc=l=>!l.cond&&!l.alt&&Number(l.rate)<0;const amt=l=>C?(C.amount(l,cargo,false,r)||0):0;const r2=v=>Math.round(v*100)/100;
 QA.recordDiscount=r2(-(r.lines||[]).filter(isDisc).reduce((a,l)=>a+amt(l),0));
 QA.recordDiscountSstBase=r2(-(r.lines||[]).filter(l=>isDisc(l)&&l.sst).reduce((a,l)=>a+amt(l),0));
 QA.recordDiscountOf=(r.lines||[]).filter(isDisc).map(l=>String(l.type||'Discount'));
 const OF={freight:'of the freight',all:'of all the fees',value:'of the cargo value'};
 const cw=qaCargoWords(cargo),whose=cargo&&cargo.job?'this job’s':'the quoted';
 const has=u=>u==='CBM'?cargo&&cargo.cbm!=null:u==='KG'||u==='TON'?cargo&&cargo.kg!=null:u==='W/M'?cargo&&(cargo.cbm!=null||cargo.kg!=null):false;
 QA.lines=(r.lines||[]).map(l=>[l,at(l)]).filter(([l])=>!isDisc(l)).map(([l,i])=>{const u=String(l.uom||'').toUpperCase(),pc=u==='%';const rate=Number(l.rate);const row=rowOf.get(l);
  const pa=pc&&row&&row.counted?row.amount:undefined;
  const status=l.alt?'alt':l.cond==='incl'?'included':l.cond==='if'?'if':l.cond==='cost'?'at-cost':l.cond==='tba'||(pc&&pa==null)?'tba':'';
  const cur=l.currency||'MYR';   // 1D27: a fee that names no currency is in RM: B/L RM 180 of a paper in USD went into the job as USD 180 x 4.40
  if(cur!=='MYR'&&Number(l.fx)>0&&!(Number(QA.fx[cur])>0))QA.fx[cur]=String(l.fx);   // the record's exchange rate
  let outRate=pc?(pa!=null?pa:null):rate>0&&l.cond!=='incl'&&l.cond!=='tba'?rate:null,qty=null,qtyFromCargo=null,qtyNote='',uom=pc?'LOT':QAE.normUom(l.uom||'TRIP'),qtyFromDoc=false,quoted='';const reasons=[];
  if(pc){qty=pa!=null?1:null;if(pa!=null)quoted=`${rate}%${OF[l.pctOf]?' '+OF[l.pctOf]:' of the freight'}`}
  else if(row&&rate>0&&(row.counted||!l.cond&&!l.alt&&cur!=='MYR'&&!(Number(l.fx)>0))){const q=row.qty,mn=Number(l.min)||0;   // 1D33: a price in USD whose rate is typed here later: for the job's CBM and containers too (it came in as 1)
   if(mn>0&&rate*q<mn){outRate=mn;qty=1;uom='LOT';qtyFromDoc=true;reasons.push(`Minimum charge ${cur!=='MYR'?cur+' ':''}${MONEY(mn)} — ${qaN3(q)} ${C.unitWord(u)} × ${MONEY(rate)} is less`);
    quoted=`${cur!=='MYR'?cur+' ':''}${MONEY(rate)} / ${C.unitWord(u)}, minimum ${cur!=='MYR'?cur+' ':''}${MONEY(mn)}`}
   else if(QA_MEASURE.has(u)){if(has(u)){qtyFromCargo=q;qtyNote=`QTY ${qaN3(q)} ${C.unitWord(u)} for ${whose} cargo${cw?' ('+cw+')':''}`}}
   else if(Number(l.qty)>0||u==='TRIP'&&cargo&&cargo.trips||u==='CONT'&&cargo&&cargo.conts&&cargo.mine){qty=q;qtyFromDoc=true}}   // printed (or this job's trips)
  else if(Number(l.qty)>0)qty=Number(l.qty);
  const inc=(Array.isArray(l.incl)?l.incl:[]).map(x=>String(x).replace(/[,;]/g,' ')).filter(Boolean);   // 1D00: what the price covers goes along ("What's in it?")
  return {description:String(l.type||'').slice(0,300)+(pc&&rate>0?` (${rate}%${OF[l.pctOf]?' '+OF[l.pctOf]:''})`:''),incl:inc,
   rate:outRate,qty,qtyFromCargo,qtyNote,qtyFromDoc,uom,total:null,currency:pc?'MYR':cur,status,docUse:(!['if','alt'].includes(status)||typeof stopWanted==='function'&&stopWanted(l,r.lines))&&!(status==='at-cost'&&rate>0),
   section:l.from==='terms'?'From the terms':String(l.section||'').slice(0,60),family:QAE.family(l.type||''),raw:[r.recordNo,l.note,inc.length?'inclusive of: '+inc.join(', '):''].filter(Boolean).join(' · ').slice(0,300),
   warnings:[],reasons,sst:!!l.sst,recLine:l.at??i,quoted}});
 QA.fromRecord=QA.lines;
 // a quote record is meant to be used again: no "already used" check, nothing registered
 QA.source=null;QA.sourceOk=true;QA.contentOk=true;QA.dupBlock=null;
 QA.supplierHint=String(r.supplier||'').slice(0,80);QA.supplierHintManual=false;
 qaFillTargets(false);const nm=$('#qaNewName');if(nm&&!nm.value.trim())nm.value=QA.supplierHint;
 qaBuildPlan(false);qaRender();qaRenderRecords();
 if(!quiet)toast(whole.state==='Expired'?`${r.recordNo||'Quote record'} · ${r.supplier||''}: this quotation ended on ${String(whole.validUntil||'').slice(0,10)}. Ask for new rates, or check the prices before you apply`:`${r.recordNo||'Quote record'} · ${r.supplier||''}: check the matches, then apply`);
}
/** 1D00 · one price for the whole job: said so, with what it covers and what it does not */
function qaLumpHtml(r){if(!r)return '';const l=(r.lines||[]).filter(x=>Number(x.rate)>0&&!x.cond&&!x.alt),inc=[...new Set(l.flatMap(x=>x.incl||[]))],ex=r.excludes||[],un=r.unread||[],np=r.unprinted||[],us=r.unsure||[];
 const rows=[];
 const ck=[];   // 1D04: one short line, the full note as its tip
 if(r.blur&&l.length)ck.push(['Photo not clear','The picture is out of focus: compare the prices with the original, or take the photo again closer']);
 for(const u of us)ck.push([`${u.amount} ${u.text}${(u.other||[]).length?' — or '+u.other.join(' / '):''}`,'Not read the same way twice']);
 for(const u of un)ck.push([`${u.amount} is in no line`,u.text]);
 for(const x of np)ck.push([`${x} — not found in the file`,'']);
 if(ck.length)rows.push(`<div class="qa-ck" role="status"><b>Please check</b>${ck.map(([t,why])=>`<span${why?` title="${esc(why)}"`:''}>${esc(t)}</span>`).join('')}</div>`);
 if(r.lump&&l.length)rows.push(`<div class="qa-lump"><b>Lump sum — one price for the whole job</b><span>${inc.length?`It covers: ${esc(inc.join(', '))}.`:'The quotation does not say what it covers — ask the supplier before you compare it.'}${ex.length?` Not included: ${esc(ex.join(', '))}.`:''}</span></div>`);
 else if(ex.length&&r.read)rows.push(`<div class="qa-lump plain"><b>Not included</b><span>${esc(ex.join(', '))}</span></div>`);
 return rows.join('')}
/** 1D22 · the loads the quotation has a price for: one of them goes into the job */
function qaLoadsHtml(){const w=QA.recordWhole,C=window.BMQuoteCalc,L0=w&&QA.recordLoad&&C?C.loads(w):[];if(L0.length<2)return '';
 const L=[...new Set([C.shippedLoads(w).join('+'),QA.recordLoad].filter(k=>k.includes('+'))),...L0];   // two sizes together first
 return `<div class="qa-loads" role="group" aria-label="What this job ships"><b>This job ships</b>${L.map(k=>{const v=C.forLoad(w,k),e=C.estimate(v,qaRecordCargo(v)),t=e.noFx.length?0:e.total;return `<button type="button" data-qa-load="${esc(k)}" aria-pressed="${k===QA.recordLoad}">${esc(C.loadName(k))}${t>0?` <small>RM ${MONEY(t)}</small>`:''}</button>`}).join('')}</div>`}
/** 1C87 · a quote record in the dialog: what it is, what the ticked fees come to against what the quotation comes to for
 *  this cargo, and its SST and discount for this supplier (each can be left out) */
function qaRecordBoxHtml(){
 if(QA.record&&QA.record.kind==='lq')return qaLorryBoxHtml();
 const r=QA.record||{},c=QA.recordCargo||{},e=QA.recordEst,S=qaRecordSums(),pct=QA.recordSst;
 const sup=doc&&doc.suppliers.find(x=>x.id===qaTargetSid()),replace=!!$('#qaReplace')?.checked;
 const cw=qaCargoWords(c),whose=c.job?'this job’s':'its';
 const chips=[[r.read?'Read from':'Quote record',r.recordNo],['Route',[r.origin,r.destination].filter(Boolean).join(' → ')],['Mode',[r.mode,r.term].filter(Boolean).join(' · ')],
  ['Cargo',cw?cw+(c.job?' — this job':' — as quoted'):''],['Valid until',r.validUntil?String(r.validUntil).slice(0,10):'']].filter(x=>x[1]);
 // the quotation's own fees for this cargo (what is charged always — not the discount, nothing only if incurred)
 const want=e?Math.round(e.sections.flatMap(x=>x.rows).filter(x=>x.counted&&x.amount>0).reduce((a,x)=>a+x.amount,0)*100)/100:0;
 const blind=QA.lines.some(l=>QA_MEASURE.has(String(l.uom||'').toUpperCase())&&l.rate!=null&&!l.status&&!l.qtyFromCargo&&!l.qtyFromDoc);
 const tail=`${S.disc?` · less discount RM ${MONEY(S.disc)}`:''}${pct>0&&QA.fill.sst!==false?` · SST RM ${MONEY(S.sst)}`:''}${S.disc||pct>0&&QA.fill.sst!==false?` → <b>RM ${MONEY(S.total)}</b>`:''}`;
 const ok=want>0&&Math.abs(S.fees-want)<=Math.max(0.05,want*0.0005);
 const check=blind?`<div class="qa-check-row qa-bad"><b>⚠</b><span>Some rates are per CBM, W/M, kg or ton and neither this job nor the quote record has the CBM and the weight — type them in the project details, or check each QTY.</span></div>`
  :e&&e.noFx&&e.noFx.length?(e.noFx.every(k=>Number(QA.fx[k])>0)?`<div class="qa-check-row qa-ok"><b>✓</b><span>Ticked fees RM ${MONEY(S.fees)} with the rate you typed for ${esc(e.noFx.join(', '))}${tail}</span></div>`:`<div class="qa-check-row qa-bad"><b>⚠</b><span>Some prices are in ${esc(e.noFx.join(' and '))}. Type the exchange rate (${esc(BMCur.ask(e.noFx[0]))}), on the left.</span></div>`)
  :want>0?`<div class="qa-check-row ${ok?'qa-ok':'qa-bad'}"><b>${ok?'✓':'⚠'}</b><span>${ok?`Ticked fees RM ${MONEY(S.fees)} — this quotation’s fees for ${whose} cargo${tail}`:`Ticked fees RM ${MONEY(S.fees)}, but this quotation’s fees come to RM ${MONEY(want)} for ${whose} cargo — a fee is unticked, changed or added.${tail}`}</span></div>`:'';
 const had=amount(sup?.sstAmount)||0,hadD=Number(sup?.discount)||0;
 const rows=[pct>0?`<label><input type="checkbox" data-qa-fill="sst" ${QA.fill.sst!==false?'checked':''}><span>SST ${esc(String(pct))}% on the ticked fees that carry it: <b>RM ${MONEY(S.sst)}</b> → this supplier’s SST amount${had>0&&!replace?` <small>(added to its RM ${MONEY(had)})</small>`:''}</span></label>`:'',
  QA.recordDiscount>0?`<label><input type="checkbox" data-qa-fill="disc" ${QA.fill.disc!==false?'checked':''}><span>Discount <b>RM ${MONEY(QA.recordDiscount)}</b>${QA.recordDiscountOf.length?' ('+esc(QA.recordDiscountOf.join(', ').slice(0,80))+')':''} → this supplier’s discount${hadD>0&&!replace?` <small>(it has RM ${MONEY(hadD)} — kept)</small>`:''}</span></label>`:''].filter(Boolean);
 return `${chips.length?`<div class="qa-meta">${chips.map(([k,v])=>`<span><small>${esc(k)}</small>${esc(String(v).slice(0,60))}</span>`).join('')}</div>`:''}${qaLoadsHtml()}${qaLumpHtml(r)}${qaAirHtml()}${check}${rows.length?`<div class="qa-fill"><b>${r.read?'Also from the quotation':'Also from the quote record'}</b>${rows.join('')}</div>`:''}`;
}
/** 1C89 · a haulier's rate card in the dialog: whose, which route, until when, and what the ticked lorries come to */
function qaLorryBoxHtml(){const r=QA.record||{},S=qaRecordSums();const trips=parseInt(String(doc?.meta?.trips||'').replace(/[^\d]/g,''),10)||0;
 const on=QA.plan.filter((p,i)=>p&&p.use&&p.action!=='skip').length,n=QA.lines.length;
 const chips=[['Lorry quote',r.ref||r.recordNo],['Supplier',r.supplier],['Route',r.any?'Any route':[r.from||'Anywhere',r.to||'Anywhere'].join(' → ')],['Valid until',r.validUntil?String(r.validUntil).slice(0,10):''],['Quoted',r.quoteDate?String(r.quoteDate).slice(0,10):'']].filter(x=>x[1]);
 const tripLine=QA.lines.some(l=>l.uom==='TRIP')?(trips?`Per-trip rates × this job’s ${trips} trip${trips===1?'':'s'} for one lorry. For more, type them in QTY.`:'No. of trips is not typed in the job — per-trip rates take QTY 1 (type the trips in the project details and they follow).'):'';
 return `<div class="qa-meta">${chips.map(([k,v])=>`<span><small>${esc(k)}</small>${esc(String(v).slice(0,60))}</span>`).join('')}</div>
  <div class="qa-check-row ${on?'qa-ok':'qa-bad'}"><b>${on?'✓':'!'}</b><span>${on?`${on} of ${n} lorr${n===1?'y':'ies'} ticked — RM ${MONEY(S.fees)}. `:`No lorry ticked — tick the ones this job needs. `}${esc(tripLine)}</span></div>`}
/** 1C87 · the lines read from a quote record are still the ones in the dialog */
const qaFromRecord=()=>!!QA.fromRecord&&QA.fromRecord===QA.lines;
/** what the ticked lines of a quote record come to: fees (MYR), the fees with SST, the SST, the discount, the total */
function qaRecordSums(){
 let fees=0,sstBase=0;QA.plan.forEach((p,i)=>{const l=QA.lines[i];if(!p||!p.use||p.action==='skip')return;const r=Number(String(p.rate).replace(/,/g,''));if(!(r>0))return;
  const cur=l.currency||'MYR',fx=cur==='MYR'?1:Number(QA.fx[cur])||0;const a=r*(Number(p.qty)||1)*fx;fees+=a;if(l.sst)sstBase+=a;});
 const disc=QA.fill.disc!==false?QA.recordDiscount||0:0,dBase=disc?QA.recordDiscountSstBase||0:0;
 const base=Math.max(0,sstBase-dBase)*(QA.sstShare||1),sst=Math.round(base*QA.recordSst)/100;   // 1D41: their SST may be on a part of the price only
 const r2=v=>Math.round(v*100)/100;return {fees:r2(fees),sstBase:r2(base),sst:r2(sst),disc:r2(disc),total:r2(fees-disc+(QA.fill.sst!==false?sst:0))};
}
async function qaRenderLearned(){
 const box=$('#qaLearned');if(!box)return;let list=[];
 try{list=(await api('/fee-aliases')).aliases||[];}catch(_){}
 if(!list.length){box.innerHTML='';return;}
 box.innerHTML=`<details><summary>${list.length} supplier wording${list.length>1?'s':''} learned</summary><ul>${list.slice(0,200).map(a=>`<li><span><b>${esc(a.phrase)}</b> → ${esc(a.label||a.target)}${a.uses>1?` <small>×${a.uses}</small>`:''}</span><button type="button" data-qa-forget="${esc(a.phrase)}" data-qa-target="${esc(a.target)}" title="Forget this match" aria-label="Forget ${esc(a.phrase)}">×</button></li>`).join('')}</ul></details>`;
}
async function qaForget(btn){
 try{await api('/fee-aliases/forget',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({phrase:btn.dataset.qaForget,target:btn.dataset.qaTarget})});
  await qaLoadAliases(true);const open=btn.closest('details')?.open;await qaRenderLearned();if(open)$('#qaLearned details')?.setAttribute('open','');($('#qaLearned li button')||$('#qaLearned summary')||$('#qaText'))?.focus();if(QA.lines.length)qaBuildPlan(true);toast('Forgotten: '+btn.dataset.qaForget);}
 catch(err){toast(err.message);}
}
function qaClose(){const m=$('#qaDialog');if(m)m.hidden=true;document.body.classList.remove('qa-open');if(QA.queue&&QA.queue.length)setTimeout(qaNextQueued,350);}
// 1C33: Ask AI → "create a quotation from these supplier quotations": a new quotation, then each file in turn in
// "Map supplier quote" (the user checks and applies each one; Cancel skips that file)
function qaNextQueued(){const f=QA.queue&&QA.queue.shift();if(!f)return;QA.queueAt=(QA.queueAt||0)+1;
 qaOpen().then(()=>{const t=document.querySelector('#qaDialog [data-qa-src="file"]');if(t)t.click();toast(`Supplier quotation ${QA.queueAt} of ${QA.queueTotal}: ${f.name}`);return qaReadFile(f);}).catch(e=>toast(e.message||String(e)));}
window.bmQuotationFromFiles=async function(files){
 files=[...(files||[])].slice(0,6);if(!files.length)return;
 if(window.BM_QUOTATION_CAN_EDIT===false)throw Error('Job edit access is required');
 await create();if(!doc)throw Error('The new job could not be opened');
 QA.queue=files;QA.queueAt=0;QA.queueTotal=files.length;qaNextQueued();
};
// 1C37: the same supplier quotation already put into another quotation is also found by its content — the same
// supplier and the same fee lines at the same rates (another file of it, a photo of it, or used before the register)
async function qaContentCheck(lines,supplierName){
 const L2=(lines||[]).filter(l=>l&&l.rate!=null&&Number(l.rate)>0&&!l.status).map(l=>({description:String(l.description||l.descRaw||'').slice(0,200),rate:Number(l.rate)}));
 if(!L2.length||!doc)return {block:[],warn:[]};
 try{return await api('/../quotation-trips/check-content',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({quotationId:doc.id,supplier:supplierName||'',lines:L2})})}
 catch(_){return {block:[],warn:[]}}
}
function qaDupHtml(u,kind){return `<b>${kind==='block'?'⛔ Duplicate quotation — it cannot be used again':'⚠ Looks like a quotation already used'}</b><span>${esc(u.supplier||'This supplier')}: ${esc(u.match)} are already in <b>${esc(u.quotationNumber||'another job')}</b>${u.project?' · '+esc(u.project):''}.${kind==='block'?' Each supplier quotation can be used for one job only.':' Make sure this is a new quotation from the supplier before you apply it.'}</span>`}
function qaShowDup(res){
 const info=$('#qaFileInfo');if(!info)return false;
 if(res.block&&res.block.length){QA.dupBlock=res.block[0];info.className='qa-bad qa-dup';info.innerHTML=qaDupHtml(res.block[0],'block');try{$('#qaApply').disabled=true}catch(_){}toast(`Duplicate quotation — already used in ${res.block[0].quotationNumber||'another job'}`);return true}
 QA.dupBlock=null;
 if(res.warn&&res.warn.length){QA.dupWarn=res.warn[0];const w=document.createElement('div');w.className='qa-dup qa-dup-warn';w.innerHTML=qaDupHtml(res.warn[0],'warn');info.after(w);QA.dupWarnEl=w}
 return false}
async function qaRegisterSource(supplierName){
 // 1C36: the supplier quotation now belongs to this quotation; refused when another quotation took it meanwhile
 const src=QA.source;if(!src||!doc)return true;
 try{await api('/../quotation-trips/register',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({quotationId:doc.id,tripId:doc.meta?.tripId||'',quotes:[{sha:src.sha,ref:src.ref,supplier:supplierName||''}]})});return true}
 catch(e){toast(e.message);return false}
}
// the supplier's own quotation number printed on it (same rule as trip_requests.quote_ref on the server)
function qaQuoteRef(text){const t=String(text||'');for(const re of [/(?:ref(?:erence)?\s*no|quot(?:ation|e)\s*(?:no|number|ref)|our\s*ref|q(?:uote|tn)\s*#)\s*\.?\s*[:#.]?\s*([A-Z0-9][A-Z0-9/\-().]{3,30})/i,/\bquotation\s*[:#]\s*([A-Z0-9][A-Z0-9/\-().]{3,30})/i]){const m=re.exec(t);if(m){const r=m[1].replace(/^[ .()]+|[ .()]+$/g,'');if(/\d/.test(r)&&!/^\d{1,2}[./-]\d{1,2}[./-]\d{2,4}$/.test(r))return r}}return ''}
/* 1C65: "Validity: 31 Dec 2026", "valid till 31/12/2026", "30 days" (from the quote's date) → YYYY-MM-DD, or '' */
function qaValidUntil(text,base){const t=String(text||'').trim();if(!t)return '';const MON={jan:1,feb:2,mar:3,apr:4,may:5,jun:6,jul:7,aug:8,sep:9,oct:10,nov:11,dec:12};
 const iso=(y,m,d)=>{y=+y;if(y<100)y+=2000;const dt=new Date(Date.UTC(y,m-1,+d));return dt.getUTCFullYear()===y&&dt.getUTCMonth()===m-1&&dt.getUTCDate()===+d&&y>=2020&&y<=2100?dt.toISOString().slice(0,10):''};
 let m=/(\d{4})-(\d{1,2})-(\d{1,2})/.exec(t);if(m)return iso(m[1],+m[2],m[3]);
 m=/(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{2,4})/.exec(t);if(m)return iso(m[3],+m[2],m[1]);
 m=/(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3})[a-z]*[\s,-]+(\d{2,4})/.exec(t);if(m&&MON[m[2].toLowerCase()])return iso(m[3],MON[m[2].toLowerCase()],m[1]);
 m=/([A-Za-z]{3})[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})/.exec(t);if(m&&MON[m[1].toLowerCase()])return iso(m[3],MON[m[1].toLowerCase()],m[2]);
 m=/(\d{1,3})\s*(days?|weeks?|months?)/i.exec(t);if(m){const b0=qaValidUntil(base,'')||todayIso();const d=new Date(b0+'T00:00:00Z');const n=+m[1];
  if(/day/i.test(m[2]))d.setUTCDate(d.getUTCDate()+n);else if(/week/i.test(m[2]))d.setUTCDate(d.getUTCDate()+7*n);else d.setUTCMonth(d.getUTCMonth()+n);return d.toISOString().slice(0,10)}
 return ''}
/* 1D57 · the job stops on the way: the haulier's price for a stop is ticked, when it has only one (by the size of the lorry: the sheet takes the right one itself) */
function stopWanted(l,all){const V=window.BMJobStops;if(!V||!doc||jobDir(doc.meta)!=='Local'||l.cond!=='if')return false;const C=V.count(doc.meta.via),K=V.kinds(l.type).filter(k=>C[k]);return K.length>0&&(all||[]).filter(x=>x.cond==='if'&&V.kinds(x.type).some(k=>K.includes(k))).length===1}
function qaApply(){
 if(!doc||qxLocked())return;
 if(QA.dupBlock)return toast('Duplicate quotation — already used in '+(QA.dupBlock.quotationNumber||'another job'));
 if(!QA.contentOk){
  const nm=($('#qaNewName')?.value||'').trim()||(doc.suppliers.find(s=>s.id===qaTargetSid())||{}).name||QA.supplierHint||'';
  const use=QA.plan.map((p,i)=>p.use&&p.action!=='skip'?{description:QA.lines[i].description,rate:p.rate}:null).filter(Boolean);
  qaContentCheck(use,nm).then(async res=>{
   if(qaShowDup({block:res.block,warn:[]}))return;
   if(res.warn&&res.warn.length&&!QA.dupWarnOk){const u=res.warn[0];if(!(await askYes({title:'Use this quotation again?',text:`It looks like one that is used already: ${u.match} are in ${u.quotationNumber}${u.project?' · '+u.project:''} (${u.supplier}).`,button:'Use it anyway',no:'Go back'})))return;QA.dupWarnOk=true}
   QA.contentOk=true;qaApply()});
  return}
 if(!QA.source&&!QA.sourceOk){const ref=qaQuoteRef($('#qaText')?.value||'');const n=ref.toUpperCase().replace(/[^A-Z0-9]/g,'');if(n.length>=6&&/[A-Z]/.test(n)&&/\d/.test(n))QA.source={sha:'',ref,name:'pasted text'}}
 if(QA.source&&!QA.sourceOk){const nm=($('#qaNewName')?.value||'').trim()||(doc.suppliers.find(s=>s.id===qaTargetSid())||{}).name||'';
  qaRegisterSource(nm).then(ok=>{if(ok){QA.sourceOk=true;qaApply()}});return}
 const P=QA.plan.map((p,i)=>({p,l:QA.lines[i]})).filter(x=>x.p.use&&x.p.action!=='skip');
 if(!P.length)return toast('Choose at least one line to apply');
 // 1C89: a haulier's lorry beside the comparison (Lorry transport): one line per lorry ticked — the haulier's lines there are
 // replaced (unless "Replace" is off); the lowest haulier is counted in every supplier's grand total
 if(qaToLeg()){const who=($('#qaNewName').value||'').trim().slice(0,200);if(!who)return toast('Type the haulier');const r=QA.record||{};
  qxSnapshot('map supplier quote',true);const L=svcList();const k=QAE.norm(who);
  if($('#qaReplace').checked)doc.services=L.filter(x=>!(x.kind==='Lorry transport'&&QAE.norm(x.supplier)===k));
  const add=P.slice(0,QX_SVC_MAX).map(x=>({id:uuid(),kind:'Lorry transport',name:String(x.l.description||'Lorry').slice(0,200),supplier:who,rate:String(x.p.rate||''),qty:String(x.p.qty||'1'),uom:String(x.p.uom||'TRIP').toUpperCase(),
   note:[r.ref||r.recordNo,'Lorry Quotes',r.any?'any route':[r.from,r.to].filter(Boolean).join(' → '),r.validUntil?'valid until '+r.validUntil:''].filter(Boolean).join(' · ').slice(0,700),src:'lq',srcId:String(r.quoteId||''),srcRef:String(r.ref||'').slice(0,120),srcLine:String(x.l.lqLine||''),srcVehicle:String(x.l.vehicle||'').slice(0,120)}));
  const room=QX_SVC_MAX-svcList().length;if(room<=0)return toast(`Up to ${QX_SVC_MAX} lines beside the comparison`);
  doc.services=[...svcList(),...add.slice(0,room)];
  qaClose();renderSections();renderTotals();try{qxServicesRender();updateGrandTotals()}catch(_){}changed();
  return toast(`${who}: ${Math.min(add.length,room)} lorr${Math.min(add.length,room)===1?'y':'ies'} beside the comparison (Lorry transport) — the lowest haulier is counted. Ctrl+Z to undo.`)}
 const curs=[...new Set(P.map(x=>x.l.currency).filter(c=>c&&c!=='MYR'))];
 if(curs.some(c=>!(Number(QA.fx[c])>0)))return toast('Enter the exchange rate first');
 let sid=qaTargetSid(),sup=doc.suppliers.find(s=>s.id===sid);
 const name=$('#qaNewName').value.trim().slice(0,80);
 if(!sup&&doc.suppliers.length>=MAX_SUPPLIERS)return toast(`Up to ${MAX_SUPPLIERS} suppliers per job`);
 const newRows=P.filter(x=>x.p.action==='new');
 qxSnapshot('map supplier quote',true);
 if(!sup){sup={id:uuid(),name,discount:'0',...newSst(jobDir(doc.meta)),equipmentPlan:[]};doc.suppliers.push(sup);sid=sup.id;}
 else if(name&&name!==String(sup.name||'').trim())sup.name=name;   // 1D32: the name typed here is the column's name
 const fromRec=qaFromRecord();
 if(fromRec&&QA.recordSst&&!(Number(sup.tax)>0))sup.tax=String(QA.recordSst);   // 1C54: the record's SST %
 const replace=$('#qaReplace').checked;let written=0,kept=0,added=0,na=0,fxUsed=false,sstBase=0;
 // 1C87: the record's discount is the supplier's discount (the job has no fee below zero)
 let discSet=0;if(fromRec&&QA.fill.disc!==false&&QA.recordDiscount>0&&(replace||!(Number(sup.discount)>0))){sup.discount=String(QA.recordDiscount);discSet=QA.recordDiscount}
 // the MYR amount of a line written, for the SST of the fees that carry it
 const myr=x=>{const r=Number(String(x.p.rate||'').replace(/,/g,'')),cur=x.l.currency||'MYR',fx=cur==='MYR'?1:Number(QA.fx[cur])||0;return r>0?r*(Number(x.p.qty)||1)*fx:0};
 const bidFor=(x)=>{const raw=String(x.p.rate||'').replace(/,/g,'').trim(),cur=x.l.currency||'MYR',qty=String(x.p.qty||'').trim()||'1',uom=String(x.p.uom||'').trim().toUpperCase().slice(0,40)||'LOT';
  if(!raw&&x.l.status==='included')return {rate:'',qty:'',uom:'',fx:'1',notApplicable:true};
  if(!raw)return null;
  if(cur!=='MYR'){const fx=Number(QA.fx[cur]);if(QA_FX_NATIVE.has(cur)){fxUsed=true;return {rate:`${cur} ${raw}`.slice(0,48),qty,uom,fx:String(fx)};}
   const q=Number(qty)||1,one=Math.round(Number(raw)*fx*100)/100,all=Math.round(Number(raw)*fx*q*100)/100;if(Math.abs(one*q-all)>Math.max(.5,all*.002))return {rate:String(all),qty:'1',uom:'LOT',fx:'1'};   // 1D41: IDR 350 per kg is no RM 0.09
   return {rate:String(one),qty,uom,fx:'1'};}
  return {rate:raw.slice(0,48),qty,uom,fx:'1'};};
 // 1C87: a rate from a quote record keeps where it came from (the QR mark in its cell: the record, until when it is
 // valid, changed since or not) — the record's own rate for this job, as the bid has it (ringgit, or the currency kept)
 const qaSst=(Number(QA.recordSst)||0)*(QA.sstShare||1);
 const qsrc=(x,bid)=>{const r=QA.record,l=x.l;if(!fromRec||!r||r.read||!bid||bid.notApplicable||!(Number(l.rate)>0))return null;
  // 1C89: a haulier's rate (Lorry Quotes) keeps where it came from too — the LQ mark in its cell
  if(r.kind==='lq')return {src:'lq',id:r.quoteId,lineId:String(l.lqLine||''),ref:r.ref||'Lorry quote',where:'Lorry Quotes',vehicle:String(l.vehicle||l.description||'').slice(0,120),rate:Number(l.rate),per:String(l.per||'Trip'),lorries:qaLorriesOf(bid),
   validUntil:r.validUntil||'',state:r.state==='soon'?'soon':r.state==='future'?'future':'valid',route:r.any?'any route':`${r.from||''} → ${r.to||''}`,at:todayIso()};
  const cur=l.currency||'MYR',fx=Number(QA.fx[cur])||0,tax={sst:l.sst?qaSst:0};
  const v=cur==='MYR'||QA_FX_NATIVE.has(cur)?Number(l.rate):bid.uom==='LOT'?Number(bid.rate):Math.round(Number(l.rate)*fx*100)/100;
  return {src:'qr',id:r.paperId||r.id,lineId:String(l.recLine??''),ref:r.recordNo||'Quote record',where:'Quote records',vehicle:String(l.description||'').slice(0,120),rate:v,per:String(bid.uom||''),lorries:1,...tax,
   validUntil:r.validUntil||'',state:r.state==='Valid'?'valid':'expired',route:`${r.origin||''} → ${r.destination||''}`,at:todayIso(),...(cur!=='MYR'?{currency:cur,fx}:{}),
   ...(l.quoted||cur!=='MYR'&&!QA_FX_NATIVE.has(cur)?{quoted:[l.quoted||`${cur} ${MONEY(Number(l.rate))}`,cur!=='MYR'&&!QA_FX_NATIVE.has(cur)?'at '+(BMCur.per(cur)?BMCur.words(cur,fx):fx):''].filter(Boolean).join(' ')}:{})}};
 const learn=[];
 /** several lines for one row: their amounts added up, each kept with the price (the invoice and the work order go by the fees themselves) */
 const sumBid=X=>{const r2=v=>Math.round((v+1e-9)*100)/100,Y=X.filter(x=>bidFor(x)&&!bidFor(x).notApplicable);if(!Y.length)return null;const rec=fromRec&&QA.record&&!QA.record.read&&QA.record.kind!=='lq'?QA.record:null;
  const parts=Y.map(x=>{const n=Number(x.p.qty)||1,cur=x.l.currency||'MYR',a=r2(myr(x)),rt=Math.round(Number(String(x.p.rate).replace(/,/g,''))*(cur==='MYR'?1:Number(QA.fx[cur])||0)*1e4)/1e4,ok=Math.abs(rt*n-a)<.006;return {d:String(x.l.description).slice(0,200),a,r:ok?rt:a,q:ok?n:1,u:String(x.p.uom||''),...(rec?{s:x.l.sst?qaSst:0}:{})}});
  const sum=r2(parts.reduce((a,x)=>a+x.a,0)),k=rec&&window.BMSstFollow?BMSstFollow.ofParts(parts):null;
  return {rate:String(sum),qty:'1',uom:'LOT',fx:'1',quote:{src:rec?'qr':'file',...(k?{sst:k.pct,...(k.mix?{sstMix:k.mix}:{})}:{}),id:rec?rec.paperId||rec.id:'',lineId:'',ref:rec?(rec.recordNo||'Quote record'):String(QA.record&&QA.record.recordNo||QA.source&&QA.source.name||'Supplier’s quotation').slice(0,120),where:rec?'Quote records':'Supplier’s quotation',
   vehicle:parts.map(x=>`${x.d} ${MONEY(x.a)}`).join(' · ').slice(0,300),rate:sum,per:'LOT',lorries:1,validUntil:rec&&rec.validUntil||'',state:rec&&rec.state!=='Valid'?'expired':'valid',route:rec?`${rec.origin||''} → ${rec.destination||''}`:'',at:todayIso(),parts}}};
 const kindIds=new Set([...(QA.kindRows||new Map()).values()].map(x=>x.id)),byRow=new Map();for(const x of P)if(x.p.action==='match')byRow.set(x.p.rowId,[...(byRow.get(x.p.rowId)||[]),x]);
 for(const [rowId,X] of byRow){if(X.length<2&&!kindIds.has(rowId))continue;const hit=flatRows().find(f=>f.r.id===rowId),bid=sumBid(X);X.forEach(x=>x.done=true);if(!hit||!bid)continue;
  const own=hit.r.bids?.[sid];if(!replace&&own&&(String(own.rate||'').trim()||own.notApplicable)){kept+=X.length;continue}
  hit.r.bids=hit.r.bids||{};hit.r.bids[sid]=bid;written+=X.length;for(const x of X)if(x.l.sst)sstBase+=myr(x)}
 for(const x of P.filter(x=>x.p.action==='match'&&!x.done)){
  const hit=flatRows().find(f=>f.r.id===x.p.rowId);if(!hit)continue;const r=hit.r;const bid=bidFor(x);
  if(!bid){continue;}
  const own=r.bids?.[sid];if(!replace&&own&&(String(own.rate||'').trim()||own.notApplicable)){kept++;continue;}
  r.bids=r.bids||{};r.bids[sid]=bid;if(bid.notApplicable)na++;else{written++;if(x.l.sst)sstBase+=myr(x);const q=qsrc(x,bid);if(q)bid.quote=q}
  // learn what the reviewer chose, and confident automatic matches they accepted (not the doubtful ones)
  if(QAE.norm(x.l.description)!==QAE.norm(r.name)&&(x.p.edited.rowId||x.p.score>=.55))learn.push({phrase:x.l.description,target:r.name,label:(r.name||'').split('\n')[0],supplier:sup.name||name});
 }
 // a kind of fee the job has no row for yet: one row for it
 for(const nm of new Set(newRows.filter(x=>x.p.asName&&!x.p.edited.rowId).map(x=>x.p.asName))){const X=newRows.filter(x=>x.p.asName===nm&&!x.p.edited.rowId),bid=sumBid(X),sec=doc.sections.find(s=>s.id===X[0].p.newSec);if(!bid||!sec)continue;X.forEach(x=>x.done=true);
  const row=rowFactory(nm);row.bids[sid]=bid;sec.rows.push(row);added++;for(const x of X)if(x.l.sst)sstBase+=myr(x)}
 for(const x of newRows.filter(x=>!x.done)){
  const bid=bidFor(x);if(!bid||bid.notApplicable)continue;
  let sec=null;const key=x.p.newSec||'';
  if(key.startsWith('name:')){const nm=key.slice(5);sec=doc.sections.find(s=>QAE.norm(s.name)===QAE.norm(nm));if(!sec){sec=sectionFactory(nm.slice(0,100));doc.sections.push(sec);}}
  else sec=doc.sections.find(s=>s.id===key)||doc.sections[doc.sections.length-1];
  if(!sec){sec=sectionFactory('Other charges');doc.sections.push(sec);}
  if(sec.rows.length>=200){toast(`“${sec.name}” already has 200 fees — ${x.l.description} skipped`);continue;}
  const q=qsrc(x,bid);if(q)bid.quote=q;
  // 1D47: a new row for a lorry has the name of its class ("Lorry 40ft"), so that the next haulier's price for it comes to the same row
  const lo=(()=>{const C=window.BMQuoteCalc,T=window.BMFeeTypes,v=C&&C.lorryOf&&T&&T.classify(x.l.description).types.join()==='TRANSPORT'&&!/ x /.test(C.lorryOf(x.l.description))?C.lorryOf(x.l.description):'';return v?C.loadName('LORRY '+v,true):''})();
  const row=rowFactory((lo||x.l.description).slice(0,300));row.bids[sid]=bid;if(lo&&!(x.l.raw&&x.l.raw!==x.l.description))row.evidence=('Supplier quote: '+x.l.description).slice(0,300);if(x.l.raw&&x.l.raw!==x.l.description)row.evidence=('Supplier quote: '+x.l.raw).slice(0,300);sec.rows.push(row);added++;if(x.l.sst)sstBase+=myr(x);
 }
 for(const [rowId,choice] of QA.gap){if(choice!=='na')continue;const hit=flatRows().find(f=>f.r.id===rowId);if(!hit)continue;const own=hit.r.bids?.[sid];if(own&&String(own.rate||'').trim()&&!replace)continue;hit.r.bids[sid]={rate:'',qty:'',uom:'',fx:'1',notApplicable:true};na++;}
 // V165A: equipment / empty project fields / SST printed on the quote
 let filled=[];
 if(QA.doc){const P=qaFillPlan(QA.doc),on=k=>QA.fill?.[k]!==false&&!(k==='equip'&&P.equip&&P.equip.has&&QA.fill?.[k]!==true);
  if(P.equip&&on('equip')){sup.equipmentPlan=P.equip.items.map(e=>({qty:String(e.qty),type:String(e.type)}));filled.push('equipment');}
  if(P.details&&on('details')){for(const [k,v] of P.details.fields)if(!String(doc.meta[k]||'').trim())doc.meta[k]=String(v).slice(0,120);filled.push(P.details.fields.map(([k])=>QA_FIELD[k]).join(', '));syncProjectInputs(doc.meta);}
  if(P.sst&&on('sst')){sup.sstAmount=String(P.sst.amount);if(P.sst.percent)sup.sstPercent=String(P.sst.percent);filled.push('SST');}}
 // 1C87: a quote record's SST — its rate on the fees written that carry SST (less the discount's share): this supplier's
 // SST amount (added to the SST already there for its other fees, unless its rates are replaced)
 let sstSet=null;
 if(fromRec&&QA.fill.sst!==false&&QA.recordSst>0&&(sstBase>0||discSet)){
  const base=Math.max(0,round((sstBase-(discSet?QA.recordDiscountSstBase||0:0))*(QA.sstShare||1))),pct=QA.recordSst,sst=round(base*pct/100);
  const had=amount(sup.sstAmount)||0;
  if(replace||!(had>0)){sup.sstAmount=String(sst);sup.sstPercent=String(pct);sup.sstCalcBase=String(base);sstSet=sst}
  else{const ob=amount(sup.sstCalcBase),op=amount(sup.sstPercent),same=ob!==null&&op===pct&&Math.abs(round(ob*op/100)-had)<0.011;
   sup.sstAmount=String(round(had+sst));sup.sstCalcBase=same?String(round(ob+base)):'';if(same)sup.sstPercent=String(pct);sstSet=sst}}
 // 1D57: a Local job starts with 6% for a haulier typed by hand; a quotation that charges no SST brings none, as when the job is started from it
 else if(fromRec&&QA.recordSst===0&&jobDir(doc.meta)==='Local'&&!String(sup.sstAmount??'').trim()&&written&&flatRows().every(({r})=>{const b=r.bids?.[sid];return !b||!String(b.rate||'').trim()||b.quote&&b.quote.src==='qr'}))sup.sstAmount='0';
 if(fxUsed&&!doc.meta.showFx){doc.meta.showFx=true;if($('#showFxColumn'))$('#showFxColumn').checked=true;}
 // 1C65: the supplier's printed validity becomes the quotation's when it has none (the earliest one is pointed out)
 try{const vm=QA.doc&&QA.doc.meta||{},vu=fromRec&&QA.record&&/^\d{4}-\d{2}-\d{2}/.test(String(QA.record.validUntil||''))?String(QA.record.validUntil).slice(0,10):qaValidUntil(vm.validity,vm.date);   // 1C87: a quote record's too
  if(vu&&vu<todayIso())setTimeout(()=>toast(`This supplier’s rates ended on ${vu} — ask them for new rates`),1600);   // 1C87: not as the job's validity
  else if(vu&&!doc.meta.validUntil){doc.meta.validUntil=vu;syncProjectInputs(doc.meta);setTimeout(()=>toast(`Validity ${vu} taken from the supplier’s quotation`),1600)}
  else if(vu&&doc.meta.validUntil&&vu<doc.meta.validUntil)setTimeout(()=>toast(`This supplier’s rates are only valid until ${vu} — earlier than the job’s ${doc.meta.validUntil}`.replace(/\d{4}-\d\d-\d\d/g,x=>fmtDay(x)||x)),1600)}catch(_){}
 try{if((doc.meta.via||[]).length)viaSync(doc,sid)}catch(_){}
 qaClose();renderSupplierBar();renderSections();renderTotals();scheduleSupplierFit();changed();pjqPaint();
 if($('#qaLearn').checked&&learn.length)api('/fee-aliases',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pairs:learn.slice(0,200)})}).then(()=>qaLoadAliases(true)).catch(()=>{});
 const gaps=[...document.querySelectorAll('#qaGaps [data-qa-gap]')].filter(s=>s.value==='blank').length;
 toast(`${sup.name||'Supplier'}: ${written} rate${written===1?'':'s'} filled${added?` · ${added} new fee${added>1?'s':''}`:''}${discSet?` · discount RM ${MONEY(discSet)}`:''}${sstSet!=null?` · SST RM ${MONEY(sstSet)}`:''}${filled.length?' · '+filled.join(', ')+' filled':''}${na?` · ${na} marked N/A`:''}${kept?` · ${kept} kept`:''}${gaps?` · ${gaps} gap${gaps>1?'s':''} left blank`:''}. Ctrl+Z to undo.`);
}
/* Like-for-like: the same scope for every supplier (fees only, before discount and SST). */
function qaLikeForLike(){
 if(!doc||!QAE)return;
 let host=$('#qaLikeForLike');
 if(!host){const st=$('#supplierTotals');if(!st)return;host=document.createElement('div');host.id='qaLikeForLike';host.className='qa-lfl';st.after(host);}
 const ids=doc.suppliers.map(s=>s.id);
 const rows=flatRows().map(({r})=>({name:(r.name||'').split('\n')[0],cells:Object.fromEntries(ids.map(id=>{const b=r.bids?.[id];return [id,{price:price(b,excelSum()),na:!!b?.notApplicable}];}))}));
 const L=QAE.likeForLike(rows,ids);
 if(L.active.length<2){host.hidden=true;host.innerHTML='';return;}
 host.hidden=false;
 const name=(id)=>{const i=ids.indexOf(id);return doc.suppliers[i].name||'Supplier '+(i+1);};
 host.innerHTML=`<header><div><span class="qa-eyebrow">LIKE-FOR-LIKE CHECK</span><h3>Same scope, fair comparison</h3><p>Fees only, before discount &amp; SST. A fee one supplier did not quote is estimated with the median of the others — ask them to confirm before you choose.</p></div></header>
 <div class="qa-lfl-wrap"><table><thead><tr><th>Supplier</th><th>Quoted fees</th><th>Priced</th><th>Not quoted</th><th>+ Estimated gaps</th><th>= Comparable total</th><th>Common scope<small>${L.commonRows} fee${L.commonRows===1?'':'s'} all quoted</small></th></tr></thead><tbody>${L.active.map(id=>{const o=L.suppliers[id];const i=ids.indexOf(id);
  return `<tr class="qx-s${i%4+1}${id===L.bestComparable?' qa-best':''}"><td><i class="qa-dot"></i><b>${esc(name(id))}</b>${id===L.bestComparable?'<span class="qa-crown">Lowest like-for-like</span>':''}</td><td>${o.count}</td><td>RM ${MONEY(o.priced)}</td>
   <td>${o.missing.length?`<details><summary>${o.missing.length} fee${o.missing.length>1?'s':''}</summary><ul>${o.missing.slice(0,25).map(x=>`<li>${esc(x.name)} <small>≈ RM ${MONEY(x.estimate)}</small></li>`).join('')}</ul></details>`:'<span class="qa-okay">✓ full scope</span>'}</td>
   <td>${o.gap?'+ RM '+MONEY(o.gap):'—'}</td><td class="qa-strong">RM ${MONEY(o.comparable)}</td><td${id===L.bestCommon?' class="qa-best-cell"':''}>${L.commonRows?'RM '+MONEY(o.common):'—'}</td></tr>`;}).join('')}</tbody></table></div>`;
}
// 1C64d: the like-for-like table is no longer shown (the price change panel answers "is this a fair price?")
/* ── 1C64 · Price change vs earlier invoices ──────────────────────────────────────────────────────────────────────────
   For every fee line and supplier, the rate quoted now against the same supplier's last invoice for the same fee,
   route, unit and equipment (the History check's strict rule: fee-level verified ACTUAL invoices only), with the
   difference in RM and % and the invoice it is compared with. No own invoice: the latest invoice of any supplier, said
   so. No verified invoice: said so — never a guess. Worked out by itself (one call for all the lines) when the fees,
   suppliers, units or route change; typing a rate only recomputes the difference. */
const PC={data:null,key:'',want:'',busy:false,timer:0,err:'',errKey:'',
 any:(()=>{try{return localStorage.getItem('bm-qx-pc-anyroute')==='1'}catch(_){return false}})()};   // 1C67: same route only, or any route
const PC_ODD=3;   // 1C64d: three times (or a third of) the earlier price is not a price change — most likely another charge or unit
function pcUnit(b){if(!b||b.notApplicable)return null;const p=rateAmount(b.rate),fx=amount(b.fx||'1');if(!p||!(p.value>0)||fx===null||fx<=0)return null;if(p.currency!=='MYR'&&p.currency!=='RM'&&!(fx>1))return null;return Math.round(p.value*fx*100)/100}
function pcLines(){const out=[];if(!doc)return out;
 for(const {r} of flatRows()){const fee=String(r.name||'').split('\n')[0].trim();if(!fee)continue;
  const suppliers=doc.suppliers.map(sp=>{const b=r.bids?.[sp.id],u=pcUnit(b);return u==null?null:{id:sp.id,name:String(sp.name||'').trim(),uom:String(b.uom||'').trim(),now:u,qty:amount(b.qty)||1}}).filter(Boolean);
  if(!suppliers.length)continue;
  out.push({key:r.id,fee,tonnage:r.tonnage||'',lengthFt:r.lengthFt||'',container:r.container||'',equipment:String(r.container||[r.tonnage,r.lengthFt].filter(Boolean).join(' ')||''),suppliers})}
 return out}
function pcKey(){return doc?JSON.stringify([doc.id,PC.any,doc.meta.origin||'',doc.meta.destination||'',pcLines().map(l=>[l.key,l.fee,l.tonnage,l.lengthFt,l.container,l.suppliers.map(s=>[s.id,s.name,s.uom.toUpperCase()])])]):''}
async function pcLoad(force){if(!doc)return;const key=pcKey();if(!force&&(key===PC.key||key===PC.want))return;PC.want=key;PC.busy=true;PC.err='';qxPriceChange();
 try{const lines=pcLines().map(({key,fee,tonnage,lengthFt,container,suppliers})=>({key,fee,tonnage,lengthFt,container,suppliers:suppliers.map(({id,name,uom})=>({id,name,uom}))}));
  let csrf=window.BM_CSRF||'';try{if(!csrf&&window.parent!==window)csrf=window.parent.BM_CSRF||''}catch(_){}
  const r=await fetch('/api/quotation-history/batch',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-BM-CSRF':csrf},
   body:JSON.stringify({docId:doc.id||'',origin:doc.meta.origin||'',destination:doc.meta.destination||'',lines,anyRoute:!!PC.any})});
  const j=await r.json().catch(()=>({}));if(!r.ok)throw Error(j.error||'The earlier invoices could not be read');
  if(PC.want===key){PC.data=j;PC.key=key}}
 catch(e){if(PC.want===key){PC.err=e.message||'The earlier invoices could not be read';PC.errKey=key}}
 finally{if(PC.want===key){PC.busy=false;PC.want=''}qxPriceChange()}}
/** the verdict for one supplier on one fee line */
function pcVerdict(l,s){const line=PC.data&&PC.data.lines&&PC.data.lines[l.key],h=line&&line.suppliers&&line.suppliers[s.id];
 if(!h)return {kind:'none',why:'Not checked yet'};
 // 1C64c: each supplier against ITS OWN earlier prices only — the latest of its verified invoices and its earlier quotations
 const own=(h.own||[]).filter(x=>x.unitRate>0),quotes=(h.quotes||[]).filter(x=>x.unitRate>0);
 const uom=h.unitLabel?h.unitLabel.replace(/^per /,''):(h.uom||s.uom);
 const ref=[own[0],quotes[0]].filter(Boolean).sort((x,y)=>String(y.date).localeCompare(String(x.date))||(x.kind==='quote'?1:-1))[0];
 if(!ref){
  const g=(h.guideOwn||[])[0];      // its own invoice, not verified at fee level yet: a guide, never a conclusion
  if(g&&g.guideRate>0){const d=Math.round((s.now-g.guideRate)*100)/100;return {kind:'guide',why:h.why,ref:{...g,unitRate:g.guideRate},d,p:d/g.guideRate*100,base:'guide',own:[],quotes:[],h,uom}}
  return {kind:'none',why:h.why||'No earlier invoice or quotation of this supplier',h}}
 const d=Math.round((s.now-ref.unitRate)*100)/100,p=d/ref.unitRate*100,x=s.now/ref.unitRate;
 const odd=x>=PC_ODD||x<=1/PC_ODD;
 return {kind:Math.abs(p)<0.5?'same':odd?'odd':d>0?'up':'down',base:ref.kind==='quote'?'quote':'invoice',ref,d,p,x,own,quotes,h,uom}}
/* 1C79: the "Price change vs earlier invoices & quotations" table under the totals is gone (asked). The earlier prices are
   still read in the background — the supplier dashboard above the worksheet uses them. */
function qxPriceChange(){
 if(!doc)return;const old=$('#qxPriceChange');if(old)old.remove();
 if(!pcLines().length)return;const key=pcKey(),fresh=PC.data&&PC.key===key,failed=!!PC.err&&PC.errKey===key;
 if(!fresh&&!PC.busy&&!failed){clearTimeout(PC.timer);PC.timer=setTimeout(()=>pcLoad(),900)}}
{const _rt=renderTotals;renderTotals=function(){_rt.apply(this,arguments);try{qxPriceChange()}catch(e){console.warn('price change',e)}}}
// 1C65: the approval's supplier list follows the totals (its labels show each total; the recommendation moves with it)
{const _rt=renderTotals;renderTotals=function(){_rt.apply(this,arguments);try{qxWinnerLabels()}catch(_){}}}
function qxWinnerLabels(){const sel=$('#finalSupplierSelect');if(!doc||!sel||document.activeElement===sel)return;const rec=qxRecommended();
 for(const o of sel.options){const s=doc.suppliers.find(x=>x.id===o.value);if(!s)continue;const i=doc.suppliers.indexOf(s),t=tot(s);
  o.textContent=`${s.name||'Supplier '+(i+1)}${t.priced?` · RM ${MONEY(t.gross)}${t.complete?'':' · '+t.priced+'/'+t.total+' priced'}`:''}${rec&&rec.id===s.id?' · lowest complete':''}`}
 const locked=doc.managementDecision?.status==='Finalized';
 if(!sel.dataset.picked&&!locked&&rec&&sel.value!==rec.id)sel.value=rec.id;
 const why=$('#finalSupplierWhy');if(why)why.textContent=locked?'':rec?(sel.value===rec.id?`Chosen for you: ${rec.name} has the lowest total of the suppliers that priced every fee (RM ${MONEY(rec.gross)}). Pick another if the scope differs.`:`Lowest complete total: ${rec.name} · RM ${MONEY(rec.gross)}.`):'No supplier has priced every fee yet.'}
/* V1C·7 — Supplier dashboard (quote_dashboard.js): one line per supplier across the fees, tiles and the same numbers
   as a table. It sits in step 03 under the totals and is redrawn with them. */
function qdRender(){
 if(!doc||!window.BMQuoteDash)return;
 let host=$('#qdDash');
 if(!host){const w=$('#comparisonWarning');if(!w)return;host=document.createElement('section');host.id='qdDash';host.setAttribute('aria-label','Supplier dashboard');w.before(host);}
 const ids=doc.suppliers.map(s=>s.id);const rows=[];let no=0;
 // 1C69: each supplier's own earlier price for the fee (Price change data: last verified invoice or earlier quotation)
 const pl=pcLines(),byKey=new Map(pl.map(l=>[l.key,l])),fresh=!!(PC.data&&PC.key===pcKey());QD.pcData=PC.data;
 const hist=(rid,sid)=>{if(!fresh)return null;const l=byKey.get(rid),sp=l&&l.suppliers.find(x=>x.id===sid);if(!sp)return null;
  const v=pcVerdict(l,sp);if(!v||v.kind==='none'||!v.ref||!(v.ref.unitRate>0)||!(sp.now>0))return null;
  return {kind:v.kind,base:v.base,rate:v.ref.unitRate,ratio:v.ref.unitRate/sp.now,date:String(v.ref.date||'').slice(0,10),ref:v.ref.invoice||'',uom:v.uom||sp.uom||'',p:v.p,other:!!(PC.any&&v.ref.sameRoute===false)}};
 for(const sec of doc.sections)for(const r of sec.rows){no++;rows.push({no,id:r.id,name:(r.name||'').split('\n')[0].trim()||'Fee '+no,section:sec.name,
   cells:Object.fromEntries(ids.map(id=>{const b=r.bids?.[id];return [id,{price:price(b,excelSum()),na:!!b?.notApplicable,hist:hist(r.id,id)}];}))});}
 window.BMQuoteDash.render(host,{rows,suppliers:doc.suppliers.map((s,i)=>({id:s.id,name:s.name||'Supplier '+(i+1)})),money:MONEY,
  hist:true,histState:fresh?'ready':PC.err&&PC.errKey===pcKey()?'error':pl.length?'loading':'none',anyRoute:!!PC.any,
  open:id=>{try{JA.open(id)}catch(e){console.warn('analysis',e)}},
  jump:id=>{const tr=document.querySelector(`#sectionList tr[data-fee-row="${CSS.escape(String(id))}"]`);if(!tr)return;tr.scrollIntoView({block:'center',behavior:'smooth'});tr.classList.add('qd-flash');setTimeout(()=>tr.classList.remove('qd-flash'),1600);}});
}
{const _rt=renderTotals;renderTotals=function(){_rt.apply(this,arguments);try{qdRender();}catch(e){console.warn('supplier dashboard',e);}};}
// 1C69: when the earlier prices arrive (or are switched to any route), the dashboard is drawn again with them
const QD={pcData:null};
{const _pc=qxPriceChange;qxPriceChange=function(){_pc.apply(this,arguments);try{if(QD.pcData!==PC.data&&$('#qdDash'))qdRender()}catch(e){console.warn('supplier dashboard',e)}}}
(function qdInstall(){
 return;   // 1C69: no Dashboard button in the worksheet any more — the Analysis button opens the analysis page
 const add=()=>{const ex=$('#worksheetExpand');if(!ex||$('#qdJump'))return !!ex;
  const b=document.createElement('button');b.type='button';b.id='qdJump';b.title='Supplier dashboard: every supplier fee by fee, as horizontal bars';b.textContent='Dashboard';
  b.addEventListener('click',()=>{if(document.body.classList.contains('worksheet-focus'))$('#worksheetExit')?.click();setTimeout(()=>{try{qdRender();}catch(_){}$('#qdDash')?.scrollIntoView({block:'start',behavior:'smooth'});},60);});
  ex.after(b);return true;};
 if(!add())document.addEventListener('DOMContentLoaded',add);
})();
(function qaInstall(){
 const tryAdd=()=>{const bar=$('#qxPowerBar');if(!bar||$('#qaOpenBtn'))return !!bar;
  const b=document.createElement('button');b.type='button';b.id='qaOpenBtn';b.className='qa-open-btn';b.title='Paste or upload a supplier’s own quote — lines are matched to your fee rows';
  b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h11M11 3l4 4-4 4M20 17H9M13 13l-4 4 4 4"/></svg><span>Map supplier quote</span>';
  const less=$('#removeSupplier'),tools=bar.querySelector('.qx-power-actions')||bar;if(less)less.after(b);else tools.prepend(b);b.addEventListener('click',qaOpen);return true;};   // 1D86: in the main bar: a supplier's paper is how the rates come in
 if(!tryAdd()){const mo=new MutationObserver(()=>{if(tryAdd())mo.disconnect();});mo.observe(document.body,{childList:true,subtree:true});}
 document.addEventListener('keydown',e=>{if(e.altKey&&!e.ctrlKey&&!e.metaKey&&e.key.toLowerCase()==='m'&&doc&&!$('#quoteEditor')?.hidden&&$('#qaDialog')?.hidden!==false){e.preventDefault();qaOpen();}});
})();

// V164E: inclusive prices (quote_inclusions.js) — record what a supplier's price covers (FOB incl. THC, B/L …)
if(typeof window.BMInclusionsInstall==='function'){try{const qi=window.BMInclusionsInstall({get doc(){return doc},esc,toast,MONEY,price,qxSnapshot,isFinalLocked:cantEdit,
  changed:()=>changed(),renderTotals:()=>renderTotals(),renderSections:()=>renderSections(),QA:()=>QA,qaTargetSid:()=>qaTargetSid()});
 {const _rs=renderSections;renderSections=function(){const o=_rs.apply(this,arguments);qi.afterRender();return o}}
 {const _uc=updateComputed;updateComputed=function(r,s){const o=_uc.apply(this,arguments);qi.afterCell(r,s);return o}}
 {const _qa=qaApply;qaApply=function(){const c=qi.beforeQa();const o=_qa.apply(this,arguments);qi.afterQa(c);return o}}
 {const _im=qxApplyImport;qxApplyImport=function(){const o=_im.apply(this,arguments);qi.afterImport();return o}}
}catch(err){console.warn('inclusive prices unavailable',err)}}
// ═════════════ 1C69 · Analysis page, arranging fees into sections ═════════════
// the frame over the whole hub page (the same as the full-screen table) while the Analysis page is open
function qxHostFull(on){try{const host=window.parent!==window?window.parent.document:null,frame=window.frameElement;if(!host||!frame)return;
  if(on)hostScrollBeforeFull=window.parent.scrollY;
  host.documentElement.classList.toggle('bm-quote-fullscreen',!!on);host.body.classList.toggle('bm-quote-fullscreen',!!on);frame.classList.toggle('bm-quote-fullscreen-frame',!!on);
  if(!on&&hostScrollBeforeFull!=null){const y=hostScrollBeforeFull;hostScrollBeforeFull=null;requestAnimationFrame(()=>requestAnimationFrame(()=>{try{window.parent.scrollTo(0,y)}catch(_){}}))}}catch(_){}}
const JA_FX=new Map();
const jaEditable=()=>!!doc&&!isFinalLocked()&&!doc.finalizedAt&&doc.managementDecision?.status!=='Manager Approved'&&window.BM_QUOTATION_CAN_EDIT!==false&&!!document.querySelector('#sectionList input[data-bid]:not(:disabled)');
let JA=null,JA_QUIET=false;   // 1C77: JA_QUIET — a price typed in Analysis redraws Analysis itself, not twice
// 1C69 · the manager's / the COO's tick on one fee (Analysis page): saved on the server at once, never moves the job
async function qxFeeCheck(rowId,as,on){if(!doc)return null;
 if(!doc._dbRevision&&!dirty)return toast('Save the job first, then tick its fees'),null;
 if(dirty&&window.BM_QUOTATION_CAN_EDIT!==false&&!isFinalLocked()){const ok=await save();if(!ok)return null}
 if(!doc._dbRevision)return toast('Save the job first, then tick its fees'),null;
 const j=await api('/'+encodeURIComponent(doc.id)+'/fee-tick',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({rowId,as,on:!!on})});
 doc.feeChecks=j.feeChecks||{};qxFeeCheckSummary();return j}
function qxFeeCheckCounts(){const ids=new Set(flatRows().filter(({r})=>Object.values(r.bids||{}).some(b=>b&&!b.notApplicable&&String(b.rate??'').trim())).map(({r})=>r.id));
 const fc=doc&&doc.feeChecks||{};const n=k=>[...ids].filter(id=>fc[id]&&fc[id][k]).length;return {total:ids.size,manager:n('manager'),coo:n('coo')}}
// 1C72: the ticks are optional — nothing ticked is a quiet line, not "0 / 14" waiting to be filled; approving never needs them
/** 1D50 (asked) · a fee the manager or the COO has ticked in Analysis has a tick beside its name here. Changed after the tick: an orange mark, it was not looked at as it is now */
function qxFeeTickMarks(){if(!doc||!JA||!JA.ticksOf)return;const by=new Map(flatRows().map(({r})=>[r.id,r]));
 for(const tr of document.querySelectorAll('#sectionList tr[data-fee-row]')){const box=tr.querySelector('.fee-cell-inside'),r=by.get(tr.dataset.feeRow);if(!box||!r)continue;const T=JA.ticksOf(r),ok=T.filter(t=>!t.changed),say=T.map(t=>`${t.who}: ${t.changed?'the fee was changed after the tick':'checked'}${t.by?', '+t.by:''}${t.at?', '+t.at:''}`).join('\n');let el=box.querySelector('.fee-ok');
  if(!T.length){el&&el.remove();continue}if(!el){el=document.createElement('span');el.className='fee-ok';el.setAttribute('role','img');box.querySelector('.fee-editor').append(el)}
  if(el.title!==say){el.title=say;el.setAttribute('aria-label',say)}const w=ok.length?'\u2713':'!';if(el.textContent!==w)el.textContent=w;el.classList.toggle('chg',!ok.length)}}
function qxFeeCheckSummary(){try{qxFeeTickMarks()}catch(_){}const panel=$('#approvalPanel');if(!panel||!doc)return;let el=$('#qxFeeChecks');
 if(!el){el=document.createElement('div');el.id='qxFeeChecks';el.className='qx-feechecks';el.setAttribute('role','status');(panel.querySelector('.final-review-grid')||panel.lastElementChild)?.before(el)}
 const c=qxFeeCheckCounts(),none=!c.manager&&!c.coo;if(!c.total||none&&(window.BM_ME||{}).role==='user'){el.hidden=true;return}el.hidden=false;el.classList.toggle('none',none);
 el.innerHTML=none?`<span class="qx-fc-t">Fee-by-fee ticks</span><span class="qx-fc-opt">Optional — the manager and the COO can tick the fees they have checked. Approving does not need them.</span><button type="button" class="qx-fc-open" data-fc-open>Open Analysis</button>`
  :`<span class="qx-fc-t">Ticked fee by fee <small>optional</small></span><span class="qx-fc manager"><i>M</i>Manager ${c.manager} of ${c.total}</span><span class="qx-fc coo"><i>C</i>COO ${c.coo} of ${c.total}</span><button type="button" class="qx-fc-open" data-fc-open>Open Analysis</button>`}
document.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('[data-fc-open]')){try{JA&&JA.open()}catch(_){}}});
if(typeof window.BMJobAnalysisInstall==='function'){try{JA=window.BMJobAnalysisInstall({get doc(){return doc},esc,toast,MONEY,price:b=>price(b,excelSum()),amount,hgItems,hostFull:qxHostFull,today:todayIso,
  // 1C83: each supplier's grand total (with discount, SST and fumigation & insurance), and those services themselves
  grand:sid=>{const s=doc&&doc.suppliers.find(x=>x.id===sid);if(!s)return null;const t=tot(s);const v=svcTotal();return {priced:t.priced,missing:t.missing||0,net:t.net,discount:amount(s.discount)||0,sst:t.sst||0,gross:t.gross,svc:v,grand:round(t.gross+v)}},
  services:()=>doc&&Array.isArray(doc.services)?doc.services:[],svcAmount:x=>svcAmount(x),svcCounted:x=>svcCounted(x),useService:i=>svcUse(i),
  goFee:(rid,sid)=>focusFee(rid,sid),   // 1D00: "See details" of a price of this job
  role:()=>myRole(),approver:()=>amApprover(),feeCheck:qxFeeCheck,kinds:names=>qxKinds(names),get kindOrder(){return QX_KINDS},
  // the km and the trips of this job's quote for one fee — the same rules as the per-km history check (quoteMeasures)
  itemOf:(name,o)=>hgItemOf(name,o),read:(it,o)=>hgRead(it,o),url:(it,o)=>hgUrl(it,o),   // 1D45: the earlier prices of a fee
  measure:(rid,sid,known,as)=>{const f=flatRows().find(x=>x.r.id===rid);let b=f&&f.r.bids?.[sid];if(!b||b.notApplicable)return null;if(as){if(!(as.rate>0))return null;b={rate:String(as.rate),qty:String(as.qty||1),uom:as.uom||'',fx:'1'}}   // 1D45: one fee of a row that is a kind of fee
   return quoteMeasures({row:as?{name:as.name}:f.r,sec:f.sec},b,known)},
  // 1C77: the prices can be typed in Analysis too — the same change as typing in the worksheet (saved the same way)
  // 1C79: an approved (locked) job is read-only here as in the worksheet — and setBid itself refuses, whoever calls it
  canEdit:()=>jaEditable(),locked:()=>!!doc&&(isFinalLocked()||!!doc.finalizedAt||doc.managementDecision?.status==='Manager Approved'),
  readRate:v=>{const e=qxEvaluate(v,'rate'),x=e?e.value:String(v).trim();return rateAmount(x)?x:null},
  setBid:(rid,sid,key,value)=>{if(!jaEditable())return false;const f=findFee(rid);const supplier=doc.suppliers.find(s=>s.id===sid);if(!f||!supplier||!['rate','qty','uom'].includes(key))return false;
   const bid=f.row.bids[sid]||(f.row.bids[sid]={rate:'',qty:'',uom:'',fx:'1'});
   // 1D32: a price in RM typed over one in USD: the Ex Rate of the old one (it is not seen in Analysis) does not count for it
   if(key==='rate'){const k=doc.id+'|'+rid+'|'+sid,far=v=>{const a=rateAmount(v);return a?!['MYR','RM'].includes(a.currency):null};if(!JA_FX.has(k)&&far(bid.rate))JA_FX.set(k,bid.fx||'1');const now=far(value);if(JA_FX.has(k)&&now!==null)bid.fx=now?JA_FX.get(k):'1'}
   bid[key]=String(value??'');if(String(value??'').trim()){bid.notApplicable=false;delete bid.includedIn}
   const el=document.querySelector(`#sectionList [data-bid="${CSS.escape(rid)}"][data-sid="${CSS.escape(sid)}"][data-key="${key}"]`);if(el&&el.value!==bid[key])el.value=bid[key];
   JA_QUIET=true;try{updateComputed(f.row,supplier)}finally{JA_QUIET=false}changed();return true},
  // the worksheet is drawn again when Analysis closes after prices were typed there (N/A, units, totals all follow)
  edited:()=>{try{renderSections();renderTotals();applyFeeSearch()}catch(_){}}});
 window.BMJobAnalysis=JA}catch(err){console.warn('analysis unavailable',err)}}
{const _oe=openEditor;openEditor=function(){const o=_oe.apply(this,arguments);try{qxFeeCheckSummary()}catch(_){}return o}}
/* 1D14 · Export, Import or Local on the job page: which one, and the words that go with it (Customer / Shipper) */
function paintJobDir(){const box=$('#jobDirPick');if(!box||!doc)return;const dir=jobDir(doc.meta);box.innerHTML=dirPick('job',dir);
 const locked=cantEdit()||window.BM_QUOTATION_CAN_EDIT===false;box.querySelectorAll('button').forEach(b=>b.disabled=locked);
 const w=$('#partyLabel');if(w)w.textContent=partyWord(dir);const i=$('[data-meta="customer"]');if(i)i.placeholder=PARTY_PH[dir];
 // 1D17: a Local job asks for a lorry trip — what it does not need is out of the way (never when something is written there)
 const local=dir==='Local';for(const lab of $$('#projectPanel [data-for-dir]')){const inp=lab.querySelector('[data-meta]');lab.hidden=(lab.dataset.forDir==='Local')!==local&&!String(doc.meta[inp.dataset.meta]??'').trim()}
 const ll=$('#lorryLabel');if(ll)ll.textContent=local?'Lorry':'Lorry / vessel';const li=$('[data-meta="lorry"]');if(li)li.placeholder=local?'e.g. 20T 40ft × 1 · 40ft low loader':'e.g. 20T 40ft × 1 · barge 300ft · 40HC · 50T crane';
 const di=$('[data-meta="destination"]');if(di)di.placeholder=local?'e.g. Penang':'Destination / Port';
 const ti=$('[data-meta="term"]');if(ti)ti.placeholder=local?'e.g. Door to door':'e.g. CIF / FOB / D2D';
 const h=$('#editorDirTag');if(h){h.textContent=dir;h.className='lib-dirtag '+dir.toLowerCase()}if(!$('#jobVia')?.contains(document.activeElement))viaPaint()}
document.addEventListener('click',e=>{const b=e.target.closest?.('#jobDirPick [data-dir-pick]');if(!b||!doc||cantEdit())return;const dir=b.dataset.dirPick.split(':')[1];if(jobDir(doc.meta)===dir)return;
 const was=jobDir(doc.meta);doc.meta.direction=dir;const o=String(doc.meta.origin||'').trim(),d=String(doc.meta.destination||'').trim();
 if((was==='Import'||dir==='Import')&&((o===HOME_PLACE&&!d)||(d===HOME_PLACE&&!o))){doc.meta.origin=d;doc.meta.destination=o;const g=doc.meta.originGeo;doc.meta.originGeo=doc.meta.destinationGeo||null;doc.meta.destinationGeo=g||null;syncProjectInputs(doc.meta)}
 paintJobDir();try{qxServicesRender()}catch(_){}changed();tellDir()});
{const _oe=openEditor;openEditor=function(){const o=_oe.apply(this,arguments);try{paintJobDir();tellDir()}catch(_){}return o}}
{const _rm=refreshManagementStatus;refreshManagementStatus=function(){const o=_rm.apply(this,arguments);try{paintJobDir()}catch(_){}return o}}
{const _sl=showLibrary;showLibrary=function(){const o=_sl.apply(this,arguments);try{tellDir()}catch(_){}return o}}
/* 1D13 · the budget of the job: a small card under its title (job_budget.js); what is left can go to another job */
if(typeof window.BMJobBudgetInstall==='function'){try{BUDGET=window.BMJobBudgetInstall({esc,toast,MONEY,call:api,jobs:()=>items,saved:()=>!!(doc&&doc._dbRevision),
  keep:async()=>{if(!(await save()))throw Error('Save the job first')},canEdit:()=>window.BM_QUOTATION_CAN_EDIT!==false,
  // nothing approved yet: the lowest supplier that priced every fee, as the worksheet stands now
  expected:()=>{if(!doc)return null;let best=null;doc.suppliers.forEach((x,i)=>{const t=tot(x);if(t.complete&&t.gross>0&&(!best||t.gross<best.gross))best={gross:t.gross,name:String(x.name||'').trim()||'Supplier '+(i+1)}});
   return best?{amount:round(best.gross+svcTotal()),name:best.name}:null},
  painted:()=>libAgain()});
 {const _oe=openEditor;openEditor=function(){const o=_oe.apply(this,arguments);try{BUDGET.open(doc)}catch(_){}return o}}
 {const _sl=showLibrary;showLibrary=function(){try{BUDGET.close()}catch(_){}return _sl.apply(this,arguments)}}
 {const _gt=updateGrandTotals;updateGrandTotals=function(){const o=_gt.apply(this,arguments);try{BUDGET.live()}catch(_){}return o}}}catch(err){console.warn('budget unavailable',err)}}
{const _rt=renderTotals;renderTotals=function(){_rt.apply(this,arguments);try{qxFeeCheckSummary()}catch(_){}
  // 1C77: Analysis follows the job — a change made anywhere else (the job read again, a draft restored, another tab's save) shows there at once
  if(!JA_QUIET)try{JA&&JA.isOpen()&&JA.refresh()}catch(_){}}}
const JA_ICON='<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 3v18h18"/><path d="m7 15 4-5 3 3 5-7"/></svg>';
(function jaButton(){const add=()=>{const ex=$('#worksheetExpand');if(!ex||$('#jaOpenBtn'))return !!ex;
  const b=document.createElement('button');b.type='button';b.id='jaOpenBtn';b.title='Analysis — every supplier per unit side by side, and each fee over time (earlier quotes and invoices)';
  b.innerHTML=JA_ICON+'<span>Analysis</span>';
  b.addEventListener('click',()=>{if(!doc||!JA)return;const tr=document.activeElement&&document.activeElement.closest&&document.activeElement.closest('#sectionList tr[data-fee-row]');JA.open(tr&&tr.dataset.feeRow)});
  ex.before(b);return true};if(!add())document.addEventListener('DOMContentLoaded',add)})();

/* 1C73 · the sections by kind — the same names and order as backend/fee_sections.py (a test keeps them the same) — and
   where one fee goes. A job whose fees are sorted by kind (one of its sections is one of these) keeps them sorted: a fee
   typed with Quick add (or "Sort by kind" in Add fee) goes straight to the section of its kind. */
const QX_KINDS=['All-in / Package','Transport / Haulage','Customs / Forwarding','THC / Port / Terminal','B/L / Documents','Ocean / Air Freight','Freight Surcharges','Crane / Lifting / Labour','Insurance','Fumigation / Survey','Storage / Waiting / Demurrage','Duties & Taxes','Other charges'];
const qxKindOf=new Map();
const qxCsrf=()=>window.BM_CSRF||(()=>{try{return window.parent.BM_CSRF||''}catch(_){return ''}})();
async function qxKinds(names){const clean=names.map(n=>String(n||'').split('\n')[0].trim()).filter(Boolean);const want=[...new Set(clean)].filter(n=>!qxKindOf.has(n)).slice(0,400);
 if(want.length){const res=await fetch('/api/quotation-board/fee-kinds',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-BM-CSRF':qxCsrf()},body:JSON.stringify({names:want})});
  const j=await res.json().catch(()=>({}));if(!res.ok)throw Error(j.error||'The fee kinds could not be read');for(const [n,v] of Object.entries(j.map||{}))qxKindOf.set(n,v)}
 const out={};for(const n of clean)out[n]=qxKindOf.get(n)||{section:'Other charges',label:''};return out}
const qxSortedByKind=()=>!!doc&&doc.sections.some(s=>s.rows.length&&QX_KINDS.includes(String(s.name||'').trim()));
async function qxPlaceByKind(rowId){if(!doc||cantEdit())return null;const f=flatRows().find(x=>x.r.id===rowId);if(!f)return null;
 const nm=String(f.r.name||'').split('\n')[0].trim();if(!nm)return null;
 let to;try{to=(await qxKinds([nm]))[nm].section}catch(_){return null}
 const now=flatRows().find(x=>x.r.id===rowId);if(!now||!to||cantEdit())return null;   // removed or locked meanwhile
 if(String(now.sec.name||'').trim().toLowerCase()===to.toLowerCase())return to;
 let sec=doc.sections.find(s=>String(s.name||'').trim().toLowerCase()===to.toLowerCase());
 if(!sec){sec=sectionFactory(to);const rank=n=>{const i=QX_KINDS.indexOf(String(n||'').trim());return i<0?QX_KINDS.length:i};
  const at=doc.sections.findIndex(s=>rank(s.name)>QX_KINDS.indexOf(to));if(at<0)doc.sections.push(sec);else doc.sections.splice(at,0,sec)}
 if(sec.rows.length>=200)return null;
 now.sec.rows=now.sec.rows.filter(r=>r.id!==rowId);sec.rows.push(now.r);
 // the neutral "Fees" section Quick add opened goes once it is empty (unless a supplier's SST is worked out on it)
 if(!now.sec.rows.length&&/^fees$/i.test(String(now.sec.name||'').trim())&&!doc.suppliers.some(sp=>sp.taxBasis==='section:'+now.sec.id))doc.sections=doc.sections.filter(s=>s!==now.sec);
 renderSections();renderTotals();changed();return to}

/* Arrange fees: every fee goes to the section of its kind (Insurance → Insurance, B/L fee → B/L / Documents …).
   The server reads the names (fee_sections.py: the rules, the Master List mapping, Claude for names nothing knows). */
const QX_ARR={busy:false};
async function qxArrangePlan(){const names=flatRows().map(({r})=>String(r.name||'').split('\n')[0].trim()).filter(Boolean);
 if(!names.length)throw Error('No fees to arrange yet');
 const res=await fetch('/api/quotation-board/arrange-fees',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-BM-CSRF':window.BM_CSRF||(()=>{try{return window.parent.BM_CSRF||''}catch(_){return ''}})()},body:JSON.stringify({names})});
 const j=await res.json().catch(()=>({}));if(!res.ok)throw Error(j.error||'The fees could not be read');
 const order=j.order||[];const groups=new Map(order.map(n=>[n,[]]));
 for(const sec of doc.sections)for(const r of sec.rows){const nm=String(r.name||'').split('\n')[0].trim();const m=(j.map||{})[nm];const to=m?m.section:'Other charges';if(!groups.has(to))groups.set(to,[]);groups.get(to).push({r,from:sec.name,type:m&&m.label||'',how:m&&m.how||''})}
 const plan=[...groups].filter(([,l])=>l.length).map(([name,rows])=>({name,rows}));
 const moved=plan.reduce((a,g)=>a+g.rows.filter(x=>x.from!==g.name).length,0);
 // a supplier whose SST is worked out on one section: that section may go
 const keep=new Set(plan.map(g=>g.name.toLowerCase()));
 const sst=doc.suppliers.filter(sp=>String(sp.taxBasis||'').startsWith('section:')).filter(sp=>{const sec=doc.sections.find(x=>x.id===String(sp.taxBasis).slice(8));return sec&&!keep.has(String(sec.name||'').toLowerCase())});
 return {plan,moved,ai:j.ai||0,sst}}
function qxArrangeApply(P,how){if(!doc||cantEdit())return;qxSnapshot('arrange fees',true);
 const byName=new Map(doc.sections.map(sec=>[String(sec.name||'').trim().toLowerCase(),sec]));
 doc.sections=P.plan.map(g=>{const old=byName.get(g.name.toLowerCase());const sec=old?{...old,rows:[]}:sectionFactory(g.name);sec.rows=g.rows.map(x=>x.r);return sec});
 for(const sp of P.sst)sp.taxBasis='subtotal';
 renderSections();renderTotals();changed();
 toast(`${how==='auto'?'The supplier\'s fees were arranged':'Arranged'} into ${P.plan.length} section${P.plan.length===1?'':'s'}${P.moved?` · ${P.moved} fee${P.moved===1?'':'s'} moved`:''} — Ctrl Z puts them back`)}
function qxArrangeDialog(P){let dlg=$('#qxArrange');
 if(!dlg){dlg=document.createElement('div');dlg.id='qxArrange';dlg.className='qx-modal';dlg.hidden=true;document.body.append(dlg);
  dlg.addEventListener('click',e=>{if(e.target===dlg||e.target.closest('[data-arr="close"]')){dlg.hidden=true;return}if(e.target.closest('[data-arr="apply"]')){dlg.hidden=true;qxArrangeApply(dlg._plan,'manual')}});
  dlg.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();dlg.hidden=true}})}
 dlg._plan=P;
 dlg.innerHTML=`<section class="qx-modal-card qx-arr" role="dialog" aria-modal="true" aria-labelledby="qxArrT"><header><div><span class="qa-eyebrow">ARRANGE FEES</span><h3 id="qxArrT">${P.plan.length} section${P.plan.length===1?'':'s'} · ${P.moved} fee${P.moved===1?'':'s'} move</h3>
   <p>Each fee goes to the section of its kind — the fee names are read like everywhere else in the system${P.ai?` (${P.ai} unknown name${P.ai===1?' was':'s were'} read by AI)`:''}. Prices, quantities and suppliers stay with their fee.</p></div><button type="button" class="qx-x" data-arr="close" aria-label="Close">✕</button></header>
  <div class="qx-arr-list">${P.plan.map(g=>`<div class="qx-arr-sec"><h4>${esc(g.name)} <small>${g.rows.length}</small></h4><ul>${g.rows.map(x=>`<li class="${x.from!==g.name?'moved':''}"><span>${esc(String(x.r.name||'').split('\n')[0]||'Fee')}</span>${x.from!==g.name?`<small>from ${esc(x.from||'—')}</small>`:''}</li>`).join('')}</ul></div>`).join('')}</div>
  ${P.sst.length?`<p class="qx-arr-warn">${P.sst.map(sp=>esc(sp.name||'A supplier')).join(', ')}: SST was worked out on a section that is re-arranged — it will be worked out on the subtotal.</p>`:''}
  <footer><button type="button" data-arr="close">Cancel</button><button type="button" class="primary" data-arr="apply">Arrange</button></footer></section>`;
 dlg.hidden=false;try{syncEmbeddedDialogPosition()}catch(_){}setTimeout(()=>dlg.querySelector('[data-arr="apply"]')?.focus(),30)}
async function qxArrange(auto){if(!doc||QX_ARR.busy)return;if(cantEdit()){if(!auto)toast(holdSay());return}
 QX_ARR.busy=true;const b=$('#qxArrangeBtn');if(b){b.disabled=true;b.setAttribute('aria-busy','true')}
 try{const P=await qxArrangePlan();if(auto){if(P.plan.length>1)qxArrangeApply(P,'auto')}else if(!P.moved&&P.plan.length===doc.sections.length)toast('The fees are already in their sections');else qxArrangeDialog(P)}
 catch(e){if(!auto)toast(e.message)}
 finally{QX_ARR.busy=false;if(b){b.disabled=false;b.removeAttribute('aria-busy')}}}
(function arrangeButton(){const tryAdd=()=>{const bar=$('#qxPowerBar');if(!bar||$('#qxArrangeBtn'))return !!bar;
  const b=document.createElement('button');b.type='button';b.id='qxArrangeBtn';b.className='qx-arrange-btn';b.title='Sort the fees into sections by kind — Transport, Customs, THC / Port, B/L / Documents, Insurance …';
  b.innerHTML='<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h10M4 12h7M4 18h4M17 4v16M14 17l3 3 3-3"/></svg><span>Arrange fees</span>';
  const tools=bar.querySelector('.qx-power-actions')||bar;const qa=$('#qaOpenBtn');if(qa&&qa.parentNode===tools)qa.after(b);else tools.prepend(b);b.addEventListener('click',()=>qxArrange(false));return true};
 if(!tryAdd()){const mo=new MutationObserver(()=>{if(tryAdd())mo.disconnect()});mo.observe(document.body,{childList:true,subtree:true})}})();
// a supplier quote mapped into a job without sections (one list): its fees are arranged at once (Ctrl Z undoes it)
{const _qa=qaApply;qaApply=function(){const before={sec:doc?doc.sections.filter(x=>x.rows.length).length:0,rows:doc?flatRows().length:0};const o=_qa.apply(this,arguments);
  try{const after=doc?flatRows().length:0;if(doc&&before.sec<=1&&after-before.rows>=3)setTimeout(()=>qxArrange(true),300)}catch(_){}return o}}
{const _rs=renderSections;renderSections=function(){const o=_rs.apply(this,arguments);try{JA&&JA.refresh();qxFeeTickMarks()}catch(_){}return o}}
{const _sl=showLibrary;showLibrary=function(){try{JA&&JA.close()}catch(_){}return _sl.apply(this,arguments)}}
{const _oe=openEditor;openEditor=function(){const o=_oe.apply(this,arguments);try{qxValidityCheck()}catch(_){}return o}}
// two places written differently ("Port of X" / "X"): used by the start dialog's "earlier job on this route"
const samePlace=(a,b)=>{const S=window.BMSmartSearch;if(!a||!b)return false;if(!S)return qaSamePlace(a,b);return S.placeMatch(a,b,{box:true})||S.placeMatch(b,a,{box:true})};
// 1C38: Origin / Destination like a map app, and the road distance worked out by the system (bm_places.js).
// meta.originGeo / meta.destinationGeo keep the picked places, meta.route the distance (never typed).
if(window.BMPlaces){try{
 const P=window.BMPlaces,io=$('[data-meta="origin"]'),id_=$('[data-meta="destination"]'),fields=$('#projectPanel .project-fields');
 const box=document.createElement('div');box.className='qroute';box.id='quoteRoute';if(fields)fields.after(box);
 let line=null,turn=0;
 const GK={origin:'originGeo',destination:'destinationGeo'};
 const shown=()=>({a:doc?.meta?.originGeo||box._a||null,b:doc?.meta?.destinationGeo||box._b||null});
 function paint(){
  // 1C69: the small map / road-distance card is not shown any more — Origin and Destination still offer the places,
  // and the distance is still worked out and kept with the job (lists, exports), just not drawn
  box.hidden=true;box.innerHTML='';if(box)return;
  if(!doc){box.innerHTML='';return}
  const {a,b}=shown();const r=(doc.meta.originGeo&&doc.meta.destinationGeo?doc.meta.route:null)||box._r||null;
  if(a&&b){box.innerHTML=P.routeCard(r?{...r,line:line||r.line,legs:box._legs||r.legs}:null,a,b,{w:760,h:380,dark:P.isDark(box)})+(doc.meta.originGeo&&doc.meta.destinationGeo?'':'<div class="qroute-note">Shown for the places named — pick Origin and Destination from the suggestions to keep the distance with the job.</div>');}
  else box.innerHTML=`<div class="qroute-hint"><b>Road distance</b><span>Pick ${[!a&&'Origin',!b&&'Destination'].filter(Boolean).join(' and ')} from the suggestions (town, port, estate or postcode) — the distance and driving time are worked out for you.</span></div>`;
  const c=box.querySelector('.bmp-card');if(c&&P.isDark(box))c.classList.add('dark');P.fit(box);
 }
 async function compute(save){
  const {a,b}=shown();const t=++turn;if(!a||!b){paint();return}
  const prev=doc.meta.route;if(save&&!(prev&&prev.estimated)){doc.meta.route=null;line=null;paint()}
  const r=await P.route(a,b);if(t!==turn||!doc)return;
  line=r.line;box._legs=r.legs||null;
  if(save&&prev&&prev.estimated&&r.estimated)save=false;   // still no road service: keep the estimate, nothing to save
  if(save){doc.meta.route={...r,line:undefined,legs:r.legs?r.legs.map(l=>({...l,line:undefined})):undefined};doc.meta.distanceKm=r.km!=null?r.km:'';changed()}else box._r=r;
  paint();
 }
 function wire(input,k){
  if(!input)return;
  P.attach(input,{
   onPick:p=>{if(!doc||input.disabled)return;doc.meta[k]=p.name;doc.meta[GK[k]]=p;box._a=box._b=box._r=null;compute(true);setTimeout(qxDropKm,0)},
   onClear:()=>{if(!doc)return;doc.meta[GK[k]]=null;doc.meta.route=null;doc.meta.distanceKm='';box._r=null;line=null;paint()}});
 }
 wire(io,'origin');wire(id_,'destination');
 // an opened quotation: its places are marked as picked; older quotations show the distance of the places they name
 async function sync(){
  if(!doc)return;line=null;box._legs=null;box._a=box._b=box._r=null;
  for(const [input,k] of [[io,'origin'],[id_,'destination']]){if(!input)continue;const g=doc.meta[GK[k]];
   if(g&&g.name===input.value){input._bmPlace=g;input._bmPicked=input.value;input.classList.add('bmp-picked')}
   else{input._bmPlace=null;input._bmPicked='';input.classList.remove('bmp-picked');if(g)doc.meta[GK[k]]=null;
    const r=await P.resolve(input.value);if(r)box[k==='origin'?'_a':'_b']=r}}
  // 1C56: an older quotation (made before the map) gets its places kept — only when both names clearly name a
  // place and the quotation can still be edited; a locked one just shows them
  const editable=io&&id_&&!io.disabled&&!id_.disabled&&!(cantEdit());
  if(editable&&box._a&&box._b&&!doc.meta.originGeo&&!doc.meta.destinationGeo){
   doc.meta.originGeo={...box._a};doc.meta.destinationGeo={...box._b};
   for(const [input,g] of [[io,box._a],[id_,box._b]]){input._bmPlace=g;input._bmPicked=input.value;input.classList.add('bmp-picked')}
   box._a=box._b=box._r=null;paint();compute(true);return;
  }
  paint();const {a,b}=shown();
  // an estimate (road service was not reachable then) is worked out again; a locked quotation only shows it
  const fresh=doc.meta.route&&P.stale(doc.meta.route)&&doc.meta.originGeo&&doc.meta.destinationGeo&&!(cantEdit());
  if(a&&b&&(!doc.meta.route||!line))compute(!!fresh);
 }
 {const _oe=openEditor;openEditor=function(){const o=_oe.apply(this,arguments);setTimeout(sync,0);return o}}
}catch(err){console.warn('places unavailable',err)}}
window.BM_QUOTE_TEST={addFee,price,tot,docFactory,sectionFactory,rowFactory,get:()=>doc,types:CATS,historyMonthly,historyChart,buildFromTemplate,qtOpen,qaOpen,qaApply,qaLikeForLike,QA};
loadLibrary();tellDir();
/* 1C77 · "Open J-41" in Analysis opens that job at the fee the price came from: #quote=<job>&fee=<fee row>&sup=<supplier>.
   The fee is scrolled to the middle of the worksheet and lit up, with that supplier's rate cell (a fee filter that
   hides it is cleared). A fee that is no longer in the job says so. */
const QUOTE_HASH=/^#quote=([a-f0-9-]{36})(?:&fee=([A-Za-z0-9_-]{1,64}))?(?:&sup=([A-Za-z0-9_-]{1,64}))?$/i;
function focusFee(rid,sid){if(!doc||!rid)return false;const f=findFee(rid);if(!f){toast('That fee is no longer in this job');return false}
 const q=$('#feeQuickSearch');if(q&&q.value){q.value='';applyFeeSearch()}
 const tr=document.querySelector(`#sectionList tr[data-fee-row="${CSS.escape(rid)}"]`);if(!tr)return false;
 const cell=sid&&tr.querySelector(`[data-bid="${CSS.escape(rid)}"][data-sid="${CSS.escape(sid)}"][data-key="rate"]`);
 const target=cell||tr;target.scrollIntoView({block:'center',inline:cell?'center':'nearest',behavior:'smooth'});
 // 1C78: parts of the job above the worksheet still arrive after this (the earlier jobs found, the work orders …) and
 // push the fee down off the screen — keep it in the middle while the page settles, unless the user scrolls meanwhile
 {let moved=false;const stop=()=>{moved=true};const evs=['wheel','touchstart','keydown','pointerdown'];
  const wins=[window];try{if(window.parent!==window&&window.parent.document)wins.push(window.parent)}catch(_){}
  wins.forEach(w=>evs.forEach(ev=>w.addEventListener(ev,stop,{capture:true,passive:true})));
  const where=()=>{const r=target.getBoundingClientRect();let top=r.top+r.height/2,vh=innerHeight;
   try{if(window.frameElement&&window.parent!==window){top+=window.frameElement.getBoundingClientRect().top;vh=window.parent.innerHeight}}catch(_){}return top/vh};
  [500,1100,1900,3000,4500].forEach(ms=>setTimeout(()=>{if(moved||!target.isConnected)return;const y=where();if(y<.2||y>.8)target.scrollIntoView({block:'center',inline:'nearest',behavior:'auto'})},ms));
  setTimeout(()=>wins.forEach(w=>evs.forEach(ev=>w.removeEventListener(ev,stop,{capture:true}))),4600)}
 document.querySelectorAll('#sectionList .qx-goto,#sectionList .qx-goto-cell').forEach(x=>x.classList.remove('qx-goto','qx-goto-cell'));
 tr.classList.add('qx-goto');const td=cell&&cell.closest('td');if(td)td.classList.add('qx-goto-cell');
 setTimeout(()=>tr.classList.remove('qx-goto'),6500);   // the row glows a while; the supplier's cell stays ringed until you click somewhere
 if(td){const off=()=>{td.classList.remove('qx-goto-cell');document.removeEventListener('pointerdown',off,true)};setTimeout(()=>document.addEventListener('pointerdown',off,true),400);setTimeout(off,30000)}
 const name=String(f.row.name||'').split('\n')[0].trim();const sup=sid&&doc.suppliers.find(s=>s.id===sid);
 toast(`${name||'The fee'}${sup&&sup.name?' · '+sup.name:''}`);return true}
async function openAtFee(id,rid,sid){if(doc&&doc.id===id&&!$('#quoteEditor').hidden){try{JA&&JA.isOpen()&&JA.close()}catch(_){}}else{if(doc&&dirty)await save();await openById(id)}
 if(doc?.id===id&&rid)setTimeout(()=>focusFee(rid,sid),120)}
addEventListener('hashchange',()=>{const m=QUOTE_HASH.exec(location.hash);if(!m)return;if(m[2])openAtFee(m[1],m[2],m[3]).catch(()=>{});else if(doc?.id!==m[1])openById(m[1]).catch(()=>{});});
// 1C75: back from its work order (issued, signed …) to the job that is open already — where the work order has got to is read again
addEventListener('message',e=>{if(e.origin!==location.origin||!e.data||e.data.type!=='BM_QUOTE_SHOWN')return;
 if(doc&&doc.id===e.data.id&&!$('#quoteEditor').hidden){try{refreshWorkOrders()}catch(_){}}});   // V1C·20: the Approvals bell while this page is open
const returnQuote=QUOTE_HASH.exec(location.hash);
if(returnQuote)openById(returnQuote[1]).then(()=>{
 if(doc?.id!==returnQuote[1])return;
 if(returnQuote[2]){try{history.replaceState(history.state,'','#quote='+returnQuote[1])}catch(_){}setTimeout(()=>focusFee(returnQuote[2],returnQuote[3]),200);return}   // 1C77: opened at a fee
 // 1D29: only a job that waits for the manager opens at its approval; any other one at its top (a job found with the search opened at the end of the page)
 if(doc.status==='Manager Review')$('#approvalPanel').scrollIntoView({block:'start',behavior:'instant'});
});

api('/presets').then(data=>refreshPresetLists(data.presets)).catch(()=>{});
})();

/* V54A: role-scoped approval panels with server-enforced action authorization. */
(window.BM_AUTH_READY || fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'}).then(async response=>{if(!response.ok)throw Error('Sign in required');return (await response.json()).user;})).then(user=>{
 const role=user.role;
 const quoteEdit=role==='admin'||user.permissions?.quotation==='edit';
 // V157A: Administrator can restore any missing LCL 2026 Excel quotation (create-only).
 if(role==='admin'){
  const btn=document.getElementById('importLcl2026');
  const refresh=()=>fetch('/api/quotation-board/lcl2026-import',{credentials:'same-origin',cache:'no-store'}).then(r=>r.ok?r.json():null).then(st=>{
   if(!btn||!st)return;btn.hidden=!(st.missing>0);btn.textContent=`Import LCL 2026 Excel (${st.missing} of ${st.total})`;btn.dataset.missing=String(st.missing);
  }).catch(()=>{});
  refresh();
  if(btn)btn.onclick=async()=>{
   const n=Number(btn.dataset.missing||0);
   if(!confirm(`Create ${n} job draft(s) from LCL_Sea_Freight_Year_2026.xlsx?\n\nOnly jobs that are not in the database yet are created. Existing jobs are not changed.`))return;
   btn.disabled=true;const old=btn.textContent;btn.textContent='Importing…';
   try{
    let csrf=window.BM_CSRF||'';try{if(!csrf&&window.parent!==window)csrf=window.parent.BM_CSRF||'';}catch(_){}
    if(!csrf){const a=await fetch('/api/auth/me',{credentials:'same-origin',cache:'no-store'});csrf=(await a.json()).csrf;}
    const r=await fetch('/api/quotation-board/lcl2026-import',{method:'POST',credentials:'same-origin',headers:{'X-BM-CSRF':csrf}});
    const j=await r.json().catch(()=>({}));
    if(!r.ok||!j.ok)throw Error(j.error||'Import failed; nothing was saved');
    const c=j.created||[];
    (window.bmQuoteToast||alert)(c.length?`Created ${c.length} job(s): ${c[0].quotationNumber} … ${c[c.length-1].quotationNumber}`:'All LCL 2026 jobs are already in the database');
    if(typeof window.bmReloadQuotationLibrary==='function')await window.bmReloadQuotationLibrary();
   }catch(e){alert(e.message);btn.textContent=old;}
   finally{btn.disabled=false;refresh();}
  };
 }
 window.BM_QUOTATION_CAN_DELETE=quoteEdit;window.BM_ME={id:String(user.id||''),username:String(user.username||'').toLowerCase(),role};
 // V164A: the supplier quote aligner writes rates — only for Quotation edit access.
 window.BM_QUOTATION_CAN_EDIT=quoteEdit;if(!quoteEdit)try{window.bmQuoteHold&&window.bmQuoteHold()}catch(_){}   // 1D21
 document.documentElement.classList.toggle('bm-quote-view-only',!quoteEdit);
 document.querySelectorAll('#quotationList [data-del]').forEach(button=>{const yes=window.bmMayDelete?window.bmMayDelete(button.dataset.del):false;button.hidden=!yes;button.disabled=!yes;});
 const permitted={
  // 1C65: the 1C36 flow — the user sends it to the manager; the manager approves it (picks the supplier, finalizes and
  // locks) or sends it back; the COO only reviews (its own button). The older two-level gate disabled the manager's
  // "Approve · Finalize & Lock" ("Not authorized for this role").
  user:['sendManager','draftManagerEmail'],
  manager:['sendManager','finalizeQuotation','returnPrepare','draftManagerEmail','sendCoo','draftCooEmail'],
  coo:['draftCooEmail'],
  admin:['sendManager','sendCoo','returnPrepare','cooSendBack','finalizeQuotation','draftManagerEmail','draftCooEmail']
 };
 // 1C91: the manager's buttons go with the Approve right (managers unless an administrator took it away, or anyone given
 // it in User Management); a manager without it prepares and sends, as a user does
 // (this block runs outside the page's main function: its own copy of the rule, as the server decides it)
 const approver=(u=>{if(u.role==='admin')return true;const p=u.permissions||{};return p.approve==null?u.role==='manager':p.approve==='edit'})(user||{});
 if(role!=='admin'){
  const own=role==='manager'?['sendManager','draftManagerEmail']:(permitted[role]||[]);
  permitted[role]=approver?[...new Set([...own,...permitted.manager])]:own;
 }
 const actionIds=['sendManager','sendCoo','returnPrepare','cooSendBack','finalizeQuotation','draftManagerEmail','draftCooEmail'];
 const cards=document.querySelectorAll('#approvalPanel [data-approval-role]');
 for(const card of cards){const r=card.dataset.approvalRole;card.hidden=role!=='admin'&&r!=='review'&&!(r==='manager'?approver:r==='user'?(role==='user'||(role==='manager'&&!approver)):r===role);}   // 1C52: everyone sees the Review card
 const grid=document.querySelector('#approvalPanel .final-review-grid');
 if(grid)grid.classList.toggle('bm-single-role',role!=='admin');
 let guard=false;
 function lockButtons(){
  if(guard)return;guard=true;
  try{
   const stage=document.querySelector('#finalStatus')?.textContent||'';
   for(const id of actionIds){
    const el=document.getElementById(id);if(!el)continue;
    const allowed=quoteEdit&&(permitted[role]||[]).includes(id);
    const stageAllowed=id==='sendManager'?stage.includes('Preparing'):
      id==='sendCoo'?(stage.includes('Manager Review')||(stage.includes('Preparing')&&approver)):
      id==='finalizeQuotation'?(/Manager Review|COO Review|Manager Approved/.test(stage)||(stage.includes('Preparing')&&approver)):
      id==='returnPrepare'&&stage.includes('Finalized')?(approver||role==='admin'):   // 1D05
      (id==='returnPrepare'||id==='cooSendBack')?(!stage.includes('Finalized')&&((approver&&(stage.includes('Manager Review')||stage.includes('Manager Approved')))||(role==='coo'&&stage.includes('COO Review'))||role==='admin')):
      true;
    el.disabled=!allowed||!stageAllowed;
    if(!allowed)el.title='Not authorized for this role';
   }
   const create=document.getElementById('createQuotation');
   if(create&&!quoteEdit){create.disabled=true;create.title='Job edit permission required';}
  }finally{guard=false;}
 }
 const obs=new MutationObserver(()=>lockButtons());
 obs.observe(document.querySelector('#approvalPanel')||document.body,{subtree:true,childList:true,characterData:true});
 lockButtons();
}).catch(()=>{});
/* V164F: the quotation list scrolls sideways. The page itself is as tall as the list, so the list's own
   scrollbar sits at the very bottom — a rail above the table keeps left/right scrolling one drag away
   (drawn by hand so it is visible even where the system hides scrollbars). Shift + wheel also works. */
(function(){
 const sc=document.querySelector('#quoteLibrary .library-list-scroller');if(!sc)return;
 const rail=document.createElement('div');rail.className='qlib-rail';rail.title='Drag to see the other columns';rail.innerHTML='<i></i>';sc.before(rail);
 const th=rail.firstChild;
 const fit=()=>{const max=sc.scrollWidth-sc.clientWidth;rail.hidden=max<=1;if(rail.hidden)return;const W=rail.clientWidth,tw=Math.max(40,W*sc.clientWidth/sc.scrollWidth);th.style.width=tw+'px';th.style.transform=`translateX(${(W-tw)*(sc.scrollLeft/max)}px)`;};
 sc.addEventListener('scroll',fit,{passive:true});
 const to=x=>{const r=rail.getBoundingClientRect(),tw=th.offsetWidth,max=sc.scrollWidth-sc.clientWidth;sc.scrollLeft=Math.max(0,Math.min(1,(x-r.left-tw/2)/Math.max(1,r.width-tw)))*max;};
 let drag=null;
 rail.addEventListener('pointerdown',e=>{e.preventDefault();if(e.target===th){drag={x:e.clientX,left:sc.scrollLeft};}else{to(e.clientX);drag={x:e.clientX,left:sc.scrollLeft};}rail.setPointerCapture(e.pointerId);rail.classList.add('on');});
 rail.addEventListener('pointermove',e=>{if(!drag)return;const r=rail.getBoundingClientRect(),tw=th.offsetWidth,max=sc.scrollWidth-sc.clientWidth;sc.scrollLeft=drag.left+(e.clientX-drag.x)*max/Math.max(1,r.width-tw);});
 const end=()=>{drag=null;rail.classList.remove('on');};rail.addEventListener('pointerup',end);rail.addEventListener('pointercancel',end);
 new ResizeObserver(fit).observe(sc);const tb=sc.querySelector('tbody');if(tb)new MutationObserver(()=>requestAnimationFrame(fit)).observe(tb,{childList:true});fit();
})();

// 1C26: "Details" opens the fee's full source detail (the same panel as in the Journey / Data table) when the record
// is in the ledger; otherwise the short details open here
document.addEventListener('click',e=>{const sm=e.target.closest('.history-details>summary');if(!sm)return;const box=sm.parentElement;if(box.open)return;
 const id=box.dataset.feeRecord;try{if(id&&window.parent!==window&&typeof window.parent.BMOpenFeeRecord==='function'&&window.parent.BMOpenFeeRecord(id)){e.preventDefault();}}catch(_){}},true);

// 1C60: Ctrl K / ⌘ K inside this page opens the workspace Search of the main window
document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&!e.altKey&&!e.shiftKey&&String(e.key).toLowerCase()==='k'){try{const top=window.parent!==window&&window.parent.BMFind;if(top){e.preventDefault();e.stopPropagation();top.open()}}catch(_){}}},true);

/* 1C87 · the worksheet on a phone (asked: only up-and-down scrolling, nothing that stays put while the page moves):
   the grid fits the screen and shows one supplier at a time — "Previous supplier" / "Next supplier" step through them,
   the bar between says which one (2 of 3 · its name); the fee column and the headings are not pinned any more. */
(function phoneOne(){
 const mq=window.matchMedia?matchMedia('(max-width: 640px)'):{matches:false,addEventListener(){}};let N=1;
 const st=document.createElement('style');st.id='qxPhoneOne';(document.head||document.documentElement).append(st);
 const heads=()=>[...document.querySelectorAll('#sectionList .quote-grid thead th.supplier-heading')];
 function lab(n){const nav=document.querySelector('.sheet-navigation');if(!nav)return;const sp=nav.querySelector(':scope>span');if(!sp)return;
  if(!sp.dataset.desk)sp.dataset.desk=sp.textContent;
  if(mq.matches&&n){const h=heads()[N-1];const name=h?String(h.querySelector('input')?.value||'').trim():'';sp.textContent=`Supplier ${N} of ${n}${name&&!/^Supplier \d+$/i.test(name)?' · '+name:''}`;nav.classList.add('qx-one')}
  else{sp.textContent=sp.dataset.desk;nav.classList.remove('qx-one')}
  const l=document.getElementById('sheetMoveLeft'),r=document.getElementById('sheetMoveRight');
  if(l)l.disabled=!!(mq.matches&&N<=1);if(r)r.disabled=!!(mq.matches&&N>=n)}
 function apply(){const n=heads().length;
  if(!mq.matches||!n){st.textContent='';lab(0);return}
  N=Math.max(1,Math.min(N,n));
  st.textContent=`#sectionList .quote-grid :is(th,td)[class*="qx-s"]:not(.qx-s${N}){display:none!important}
#sectionList .quote-grid tfoot tr>td:not(:nth-child(1)):not(:nth-child(2)):not(:nth-child(${N+2})){display:none!important}
#sectionList .quote-grid colgroup col:nth-child(n+7){display:none!important}`;
  lab(n)}
 window.QXPhoneOne={on:()=>mq.matches&&heads().length>0,step(d){N+=d;apply();const g=document.querySelector('#sectionList .quote-grid');if(g&&g.getBoundingClientRect().top<0)g.scrollIntoView({block:'start'})},apply};
 try{mq.addEventListener('change',apply)}catch(_){try{mq.addListener(apply)}catch(__){}}
 try{const _rs=renderSections;renderSections=function(){const o=_rs.apply(this,arguments);try{apply()}catch(_){}return o}}catch(_){}
 new MutationObserver(()=>{if(mq.matches)apply()}).observe(document.getElementById('sectionList')||document.body,{childList:true});
 apply();
})();
