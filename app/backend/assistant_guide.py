"""1C99 · What the system knows by itself about using BoilerMech Logistics and about logistics (no AI needed).

HOWTO  — how to do things in this app, with the button names as they are on the pages (each entry: the words that must be
         in the question, a title, the steps, and the page it belongs to)
TERMS  — charges, documents, Incoterms, containers and lorries in plain words
Figures of containers and lorries are the usual ones; the carrier's or the haulier's own sheet always decides."""
import re

# (key, page, patterns — any of them, title, steps)
HOWTO = [
    ('job_create', 'quotation', (r'\b(create|make|start|open|new)\b.{0,24}\bjobs?\b', r'\badd\b(?!.{0,16}\bquot).{0,24}\bjobs?\b', r'\b(create|make|start)\b.{0,16}\bquotations?\b', r'\bhow\b.{0,20}\bquot(e|ation)s?\b.{0,12}\bstart\b'),
     'Create a job', (
        'Open **Jobs** in the left menu and press **+ Create Job**.',
        'Choose **Export**, **Import** or **Local** (a lorry inside Malaysia) and type the project number. Its quotations in Quote Data come in by themselves, with the places.',
        'Every supplier has a column and the lowest price is marked. Take the tick away at a supplier you do not want, then press **Create job**.',
        'No quotation in Quote Data yet? Scan it there first (**Quote Data** → **Scan quotations**), or type the prices in the job: **+ Supplier** makes a column, **+ Add fee** a line.',
        'Check the totals, then press **Send to Manager** at the end of the job.')),
    ('job_supplier', 'quotation', (r'\b(add|new|another|insert|remove|delete)\b.{0,20}\bsuppliers?\b', r'\bsuppliers?\b.{0,12}\bcolumn\b'),
     'Add a supplier to a job', (
        'Open the job and go to step 02, **Enter supplier rates**.',
        'Press **+ Supplier** — a new column appears; type the supplier\'s name at its top. (On an empty job add a fee first with **+ Add fee**; the columns show with it.)',
        'Type the rates, or press **Map supplier quote** to read them from the supplier\'s file.',
        '**− Supplier** takes the last column away again.')),
    ('job_map', 'quotation', (r'\bmap\b.{0,30}\b(suppliers?|quot\w*)\b', r'\b(scan|read|upload|import|attach|add|put|get)\b.{0,40}\bquot\w*\b.{0,24}\b(jobs?|columns?|worksheet)\b'),
     'Put a quotation into a job that is open', (
        'Open the job and press **Map supplier quote** above the table (step 02).',
        'Choose the quotation from Quote Data, or give it the supplier\'s PDF, photo, Excel or e-mail, and choose the supplier column it belongs to.',
        'Check on which line each price goes, correct what is wrong, then apply it.',
        'A new job does not need this: it takes the quotations of its project number by itself.')),
    ('quote_scan', 'lorry', (r'\b(scan|read|upload|import|add|drop|enter|key in|type in|put in)\b.{0,30}\bquot\w*\b(?!.{0,24}\b(?:jobs?|columns?|worksheet)\b)',
                             r'\b(scan|read|upload|import)\b.{0,30}\bsuppliers?\b.{0,20}\b(prices?|rates?|offers?|pdf|files?|excel|e-?mails?)\b'),
     'Scan a supplier\'s quotation', (
        'Open **Quote Data** and press **Scan quotations**. Choose the files, one or several: PDF, Excel, a photo or the whole e-mail.',
        'Check what was read beside the paper: the supplier, from and to, the project number and every fee. The total says whether it is the same as on the paper.',
        'A price is wrong? Click it and type the right one over it. Something else? **Show all fields**.',
        'Press **Save quote record**, or **Save and open the next** when there are more. A job with this project number takes the prices by itself.')),
    ('quote_compare', 'lorry', (r'\bcompare\b.{0,30}\b(suppliers?|quot\w*|offers?)\b', r'\b(how|where)\b.{0,30}\b(cheapest|lowest)\b.{0,12}\b(suppliers?|prices?)\b'),
     'Compare the suppliers of a project', (
        'Open **Quote Data** → **Compare** and choose the project number. The lowest total is green and at the top; every fee stands side by side below it.',
        'Take the tick away at a supplier to leave it out. **Start a job** takes them into a job.')),
    ('quote_delete', 'lorry', (r'\b(delete|remove|withdraw|restore|bring back|put back)\b.{0,30}\bquot\w*\b', r'\b(delete|remove)\b.{0,16}\bprojects?\b', r'\bdeleted\b.{0,24}\bquot\w*\b'),
     'Delete a quotation, or bring it back', (
        'In **Quote Data**, open the project: **Delete project** takes all its quotations away. Inside a quotation **Withdraw** takes only that one. Your jobs stay as they are.',
        'Deleted by mistake? It stays under the list for 2 days: **Put back**.')),
    ('job_fee', 'quotation', (r'\b(add|new|insert|remove|delete)\b.{0,16}\b(fees?|fee lines?|sections?|cost sections?|rows?)\b',),
     'Add a fee line to a job', (
        'Open the job, step 02.',
        'Press **+ Add fee** and pick it from the fee list, or type your own. **+ Add section** makes a new group.',
        '**↕ Move fees** changes the order, **More tools → Arrange fees** sorts them by kind; the ⋯ at a line removes or duplicates it. One fee on two rows: click **↕ Move fees**, then the price, then the row it belongs to.')),
    ('job_send', 'quotation', (r'\b(send|submit|forward)\b.{0,30}\b(manager|approv\w+|review)\b', r'\bget\b.{0,20}\bapproved\b', r'\bask for approval\b'),
     'Send a job for approval', (
        'Open the job and go to step 04, **Approval**.',
        'Press **Send to Manager**. Everyone with the Approve right gets it in their notifications and by e-mail.',
        'The manager chooses the supplier and presses **✓ Approve · Finalize & Lock**, or **Send back** and says what has to change.',
        'A job that came back says at the top what has to change. Change it, then press **Send it again**.',
        'An invoice is sent for approval in **AI Verification** with **Send to the Manager**.')),
    ('job_services', 'quotation', (r'\b(add|put|type|enter|where|include)\b.{0,24}\b(fumigation|insurance|survey|other services?)\b', r'\b(fumigation|insurance|survey|other services?)\b.{0,24}\b(in|to|into) (?:a|the|my) job\b'),
     'Fumigation, insurance and other services in a job', (
        'Open the job in **Jobs**. Under the price table press **+ Fumigation**, **+ Insurance** or **+ Other**.',
        'Type who charges it, the price and how many. It is added to the total of every supplier, because it comes from another company.',
        'After the approval its supplier gets a work order of his own, and his invoice is checked in **AI Verification** like the others.')),
    ('job_back', 'quotation', (r'\b(send|sent|give|gave)\b.{0,24}\bback\b', r'\breject\w*\b', r'\breturn\b.{0,24}\b(jobs?|invoices?|user)\b'),
     'Send a job or an invoice back, and send it again', (
        'Open it from **Approvals** and press **Send back** (in a job at step 04).',
        'Click what has to change, for example the price is too high or a fee is missing, and the supplier it is about. Write a few words.',
        'Whoever prepared it is told, and reads it at the top of the job. They change it, press **Send it again** and say what was changed.')),
    ('job_budget', 'quotation', (r'\b(set|change|give|enter|type|transfer|move|where)\b.{0,24}\bbudgets?\b', r'\bbudgets?\b.{0,24}\b(set|change|transfer|move|how)\b'),
     'The budget of a job', (
        'Open the job: **Set budget** stands under its totals. Type the amount and press **Save budget**. You see at once what would be left with the lowest supplier.',
        '**Change budget** corrects it, **Transfer balance** gives what is left to another job.')),
    ('job_approve', 'quotation', (r'\bhow\b.{0,24}\bapprove\b', r'\bapprove\b.{0,24}\b(a|the|this|my)\b.{0,12}\b(jobs?|quotations?|invoices?)\b', r'\bwho can approve\b', r'\bcan\b.{0,24}\bapprove\b', r'\bset\b.{0,14}\bapprover\b', r'\bapprov\w* right'),
     'Approve a job or an invoice', (
        'The **Approvals** button at the top of every page lists what waits for you.',
        'Open the job, choose the supplier under step 04 and press **✓ Approve · Finalize & Lock**. It is locked and a draft work order is made from it.',
        'An invoice: the Manager approves first. The blue button approves the fees that agree, **Open the next fee** shows the others one by one, then **Approve the invoice**. After him the COO reads what is not as quoted and presses **Approve the invoice**. Then **Review & add to Journey**.',
        'To give it back (the Manager and the COO can), press **Send back**, click what has to change and write a few words. Whoever prepared it is told, and sees it at the top of the job.',
        'Who may approve is set by an admin: **User Management → Edit** the account → the Approve right. It does not have to be a manager.')),
    ('job_edit_locked', 'quotation', (r'\b(edit|change|unlock|reopen|re-open|modify)\b.{0,30}\b(approved|locked|finali[sz]ed)\b', r'\b(can ?not|can\'?t|unable to)\b.{0,12}\b(edit|change)\b.{0,20}\b(jobs?|quotations?|rates?|prices?)\b', r'\bwhy\b.{0,20}\blocked\b'),
     'Change a job that is approved and locked', (
        'An approved job is locked so its figures stay as they were approved.',
        'Ask someone with the Approve right to open it and press **Send back** under step 04. You can then edit it and send it for approval again.',
        'To keep the approved job as it is, use **More actions** → **Duplicate job** and change the copy instead.')),
    ('job_history', 'quotation', (r'\b(check|compare|see|where)\b.{0,30}\b(price history|past prices?|earlier prices?|old prices?|last price)\b', r'\bprice history\b.{0,16}\b(page|where|how)\b'),
     'Compare a rate with earlier prices', ('In the job, press **More tools → Last Price** above the worksheet: every fee shows what was invoiced or quoted before.',
                                            '**Compare with history** checks one fee line, with the route, the size and the unit you choose. In **AI Verification** the tab **Price history** does the same for any fee.')),
    ('similar_trip', 'request', (r'\bsimilar (?:trip|route|shipment|job|quotation)s?\b', r'\bquoted\b.{0,30}\bbefore\b'),
     'Find an earlier trip like this one', ('**Quote Data** → type the route in the search and click it: its own page compares every supplier, the lowest first, with how long each is valid and how the prices moved.',
                                            'In a job, **Lorry rates for this route →** opens the ones that fit. You can also ask me, for example "haulage from [place] to [place]".')),
    ('job_duplicate', 'quotation', (r'\b(duplicate|copy|clone|repeat|reuse)\b.{0,24}\b(jobs?|quotations?)\b',),
     'Copy a job', ('In **Jobs**, press **Duplicate** on the job\'s line (or open it → **More actions** → **Duplicate job**).',
                    'The copy has its own job number and starts at Preparing; the first one stays as it is.')),
    ('job_delete', 'quotation', (r'\b(delete|remove|cancel)\b.{0,16}\b(a |the |my |this )?jobs?\b',),
     'Delete a job', ('In **Jobs**, press **Delete** on the job\'s line and confirm. You can delete only the jobs you created yourself; an administrator can delete any.',
                      'Its invoices and work orders are not deleted. The job number may be given to a later job.')),
    ('job_print', 'quotation', (r'\b(print|pdf|export|download)\b.{0,24}\b(jobs?|quotations?|comparison)\b', r'\b(jobs?|quotations?)\b.{0,20}\b(to|as|in|into)\b.{0,6}\b(pdf|excel)\b'),
     'Print or export a job', ('Open the job. **Print / PDF** gives the comparison sheet; choose "Save as PDF" in the print window for a file.',
                               '**Export Excel** gives the same comparison as a workbook. **↓ Export jobs** (top right of Jobs) gives the whole list.')),
    ('job_ask_rates', 'quotation', (r'\b(ask|request|email|e-mail|send)\b.{0,24}\bsuppliers?\b.{0,24}\b(rates?|prices?|quot\w*)\b', r'\bre-?quote\b'),
     'Ask suppliers for their rates', ('Open the job and press **More tools → ✉ Ask suppliers for rates** (step 02).',
                                       'Tick the suppliers; the e-mail has the shipment, the cargo and the fee list. Check it, then send it from your own mail.',
                                       'Without a job: **Quote Data** → **Price Requests** → **Ask for a price** makes a link, and the supplier types the prices there.')),
    ('job_work_order', 'workorder', (r'\b(create|make|new|start|issue|generate|do)\b.{0,24}\bwork ?-?orders?\b', r'\bwork ?-?orders?\b.{0,24}\bfrom\b.{0,12}\b(jobs?|quotations?)\b'),
     'Make a work order', (
        'When a job is approved, a draft work order is made from it by itself. You find it under **Work Orders → Draft**.',
        'To make one yourself: **Work Orders → From approved job** (fills in the supplier, lines, rates and SST), **Blank work order**, or **Import Excel / PDF**.',
        'Check it, press **Save draft**, then **Issue** — it is locked then, ready to print and sign.',
        'After signing, press **Upload the signed copy** on it.')),
    ('wo_send', 'workorder', (r'\b(send|e-?mail|forward|give)\b.{0,24}\bwork ?-?orders?\b',),
     'Send a work order to the supplier', (
        'Open the work order and press **Issue** — a draft cannot be sent.',
        'Press **Print / PDF** and save it as a PDF (or print and sign it), then attach that file to your e-mail to the supplier.',
        'When the signed copy comes back, press **Upload the signed copy** so it is kept with the work order.')),
    ('wo_revise', 'workorder', (r'\b(revise|change|edit|amend|correct)\b.{0,24}\bwork ?-?orders?\b',),
     'Change an issued work order', ('Open it and press **Revise**, and write the reason. The issued copy is kept under Earlier issued copies.',
                                     'Change what is needed and press **Issue** again — "REVISED" is printed on it.')),
    ('wo_signed', 'workorder', (r'\bafter\b.{0,24}\bsigned\b', r'\bupload\b.{0,20}\bsigned\b', r'\bsigned copy\b.{0,20}\b(where|how|upload|put)\b', r'\b(where|how)\b.{0,30}\bsigned copy\b'),
     'Keep the signed copy of a work order', ('Open the issued work order and press **Upload the signed copy** — a PDF or a phone photo.',
                                              'It stays with the revision it signs; **Replace** changes it.')),
    ('packing_import', 'packing', (r'\b(import|upload|add|scan|read|new|create)\b.{0,16}\bpacking ?-?lists?\b',),
     'Bring in a packing list', (
        'Open **Packing List** and press **Upload packing list** — Excel, PDF or a scan (PDF, JPG, PNG), several at once if you like.',
        'It reads every package: number, sizes, weight, CBM and contents. Lines it is not sure of are marked for you to check.',
        'Correct them there and save. The shipment is then under **Shipments**; **Add files** adds more to it.')),
    ('packing_combine', 'packing', (r'\b(combine|merge|put together|join|consolidate)\b.{0,24}\b(packages?|crates?|boxes|pallets?|packing)\b', r'\b(packages?|crates?|boxes)\b.{0,16}\b(combine|merge|together)\b', r'\breduce\b.{0,12}\b(cbm|volume|packages)\b'),
     'Combine packages', (
        'Open the shipment under **Packing List** and go to the **Combine** tab.',
        'It lists packages that travel half full and can share one crate, with the CBM saved and how it was worked out.',
        'Tick the ones you agree with → **Add to plan**. **See in 3D** shows how it is packed; **Not this one** puts it aside.',
        '**Print for the packer** gives the list for the packing crew.')),
    ('packing_load', 'packing', (r'\bload(ing)? ?-?plan\b', r'\b(plan|which|how many)\b.{0,20}\b(lorr(y|ies)|trailers?|trucks?|containers?)\b.{0,24}\b(need|for|packing|shipment|cargo)\b', r'\bfit\b.{0,20}\b(lorr(y|ies)|containers?)\b.{0,16}\b(shipment|packing)\b'),
     'Plan the lorries or containers', (
        'Open the shipment under **Packing List**. **AI advice** says how many containers it needs, **Load plan** how many lorries.',
        'Every package is placed within the size, the weight and the axle limits, and you can turn it in 3D. While the page is open, the system goes on looking for a better plan.',
        '**Save this plan** keeps it for everybody, **Undo save** takes it off again. Other lorries, other container sizes, or the plan after combining: open the blue line that begins with **Choose** under the answer.',
        '**Print load sheet** is for the loading crew. For one lorry without a packing list use **Deliveries → Load planner**.')),
    ('packing_edit', 'packing', (r'\b(edit|change|correct|fix|update)\b.{0,24}\b(packages?|packing ?-?lists?|crates?|sizes?|dimensions?)\b',),
     'Correct a package', ('Open the shipment → **Analysis** → **All packages** and press **✎** on the line of the package. Change the size, weight, count or contents and save.',
                           '**+ Add a package** adds one that is missing, **Remove package** takes one out. The totals, Combine and Load plan are worked out again.')),
    ('packing_photo', 'packing', (r'\bphotos?\b.{0,24}\b(packages?|packing|crates?)\b', r'\b(packages?|packing|crates?)\b.{0,24}\bphotos?\b'),
     'Photos of the packages', ('Open the shipment → **Packages** and add photos to a package, or to a container or lorry of the shipment.',
                                'They are printed with the packing report.')),
    ('packing_compare', 'packing', (r'\bcompare\b.{0,24}\b(packing|shipments?|drafts?)\b',),
     'Compare packing lists', ('Under **Packing List**, tick two or more shipments and press **Compare**.',
                               'It shows the volume, the packages and the crate sizes side by side, item by item.')),
    ('invoice_scan', 'verification', (r'\b(scan|upload|check|verify|read|import|add|new|process)\b.{0,20}\binvoices?\b(?!.{0,16}\b(?:several|many|different|various|two|three)\b.{0,12}\b(?:jobs|projects|trips)\b)', r'\binvoices?\b.{0,16}\b(scan|scanning|verify)\b', r'\bhow\b.{0,12}\binvoice check\b'),
     'Check a supplier\'s invoice', (
        'Open **AI Verification** and press **+ Scan new invoice**. Type the project number or the job number and click the job, then the supplier who sent the invoice.',
        'Drop the PDF or the photo there, one or several. A PDF with many pages is fine: the invoice in it is found by itself, the other papers are left alone.',
        'Look at what was read, beside the paper. The page says whether the project number and the supplier on it are those you chose. Then press **Continue →**.',
        'The fees of the job and of the invoice stand side by side. One beside the wrong fee? Drag it to the right one. A fee that is not as quoted needs a reason: **Explain the next fee**. A lorry trip needs its delivery order; when it is in the same PDF the system finds it, and you only look at it.',
        'Press **Send to the Manager**. After him the COO approves it, then its fees can go into Journey.')),
    ('invoice_jobs', 'verification', (r'\b(several|many|different|various|more than one|two|three|few)\b.{0,12}\b(jobs|projects|trips)\b.{0,24}\binvoices?\b', r'\binvoices?\b.{0,24}\b(several|many|different|various|more than one|two|three|few)\b.{0,12}\b(jobs|projects|trips)\b',
                                       r'\b(split|share|divide)\b.{0,14}\b(an |the |one |this |my )?invoices?\b', r'\b(haulier|lorry|transport)\W?s?\b.{0,10}\binvoices?\b', r'\binvoices?\b.{0,20}\b(of|from|by)\b.{0,12}\b(haulier|lorry company|transporter)\b'),
     'One invoice for several jobs', (
        'Scan it in **AI Verification** and press **It is for several jobs**: under the list of the jobs, or beside what was read. The job stands under each fee then.',
        'Where it says **Choose the job**, choose it; a trip that has no job: **No job yet: leave it out**. Then press the blue button: every job gets its own check.',
        'The line at the top opens the next one (**Open it**).',
        'Chosen wrongly? Under **More about this invoice** press **Share it differently** before you send the first one.')),
    ('invoice_parts', 'verification', (r'(?<!scan )(?<!upload )(?<!read )(?<!import )\b(several|two|three|second|another|part(?:ial)?|more than one|twice|double|duplicate)\b.{0,30}\binvoices?\b(?!.{0,24}\b(?:at once|same time|in one go)\b)', r'\binvoices?\b.{0,40}\b(twice|same job|one job|in parts|already (?:invoiced|billed|paid))\b',
                                        r'\b(billed|charged|invoiced|paid)\b.{0,12}\btwice\b', r'\b(fumigation|insurance|survey|other service)s?\b.{0,30}\binvoices?\b', r'\binvoices?\b.{0,30}\b(fumigation|insurance|survey)\b'),
     'Several invoices for one job', (
        'Scan each of them in **AI Verification**. A part of the quantity at the quoted rate needs no reason from you.',
        'Charged more than quoted for the job, all invoices together, or a fee that was on another invoice already: the check says so. Ask the supplier before you go on.',
        'The fumigation or insurance company sends its own invoice: scan it the same way. It is compared with its price under **Other services** in the job.',
        'In the job, **Linked invoices** shows every invoice, its amount, and all of them against what was approved.')),
    ('invoice_print', 'verification', (r'\b(print|export|download)\b.{0,24}\binvoices?\b', r'\binvoices?\b.{0,20}\b(to|as|in|into|for)\b.{0,10}\b(pdf|excel|finance)\b'),
     'An invoice check on paper, or the list for Excel', (
        'Open the invoice in **AI Verification** and press **Print / PDF**: one page with every fee, the reason and who approved it.',
        '**Export invoices** at the top gives the invoices of the list as a file for Excel.')),
    ('invoice_returned', 'verification', (r'\breturned\b.{0,20}\binvoices?\b.{0,30}\b(what|how|do)\b', r'\b(what|how)\b.{0,30}\b(returned|sent back)\b.{0,16}\binvoices?\b'),
     'An invoice that came back to you', ('Open **AI Verification** → **Open my next task**; what has to change is at the top of the check.',
                                          'Correct the lines or add the reason and proof, then press **Send to the Manager** again and say what you changed.')),
    ('invoice_photo', 'verification', (r'\b(blur\w*|unclear|wrong|cannot read|can\'?t read|not reading|bad)\b.{0,24}\b(scan\w*|photo|invoice|pdf|ocr)\b', r'\bscan\w*\b.{0,20}\b(wrong|fail\w*|not work\w*|error|slow)\b'),
     'When a scan is not read well', ('Use the supplier\'s original PDF when you can — its text is read exactly.',
                                      'For a photo: the whole page, straight from above, in good light, without a finger or shadow on the figures.',
                                      'A wrong page was taken? Click the page number under the job, type the right one and press **Read it**. Correct a wrong amount with **Edit** next to the picture of the page.',
                                      'Scanning also works without Claude: the system reads the page itself, so check the lines a little more closely then.')),
    ('delivery_new', 'delivery', (r'\b(create|make|add|new|record|start)\b.{0,16}\b(deliver(y|ies)|trips?)\b',),
     'Record a delivery', ('Open **Deliveries** → **New delivery**. Fill in From and To (the road distance is worked out), the lorry ordered and the one that came.',
                           'Add the photos stage by stage; the times fill in from the photos.',
                           '**Driver link** gives the driver a page for this delivery\'s photos and times only.')),
    ('delivery_driver', 'delivery', (r'\bdrivers?\b.{0,20}\blinks?\b', r'\blinks?\b.{0,16}\bdrivers?\b'),
     'Give the driver a link', ('Open the delivery → **Driver link** and copy the link or send it by WhatsApp.',
                                'The driver sees only this delivery\'s photo list and times. You can stop the link at any time.')),
    ('fee_match', 'verification', (r'\b(match|map|link|choose|change|pick)\b.{0,40}\b(invoice)\b.{0,20}\bfees?\b', r'\bfees?\b.{0,30}\b(match(?:ed|es)?|mapp(?:ed|ing))\b.{0,24}\b(wrong\w*|myself|by hand|manual\w*|not right)\b'),
     'Choose which fee of the job an invoice fee is', ('Open the invoice in **AI Verification**: the fees of the job stand at the left, the fees of the invoice at the right. Drag a fee of the invoice to the fee of the job it belongs to; the difference is worked out at once and it is saved.',
                                                       'On a phone: tap its handle, then the right fee. Or click the fee and choose under **Fee of the job**. Your choice shows your name and is kept when the fees are matched again.')),
    ('quote_quantity', 'lorry', (r'\b(quantity|qty|how many (?:containers?|trips?|cbm))\b.{0,60}\b(quote data|quote records?)\b', r'\b(quote data|quote records?)\b.{0,60}\b(quantity|qty|how many)\b'),
     'Prices for several containers, trips or CBM', ('Open **Quote Data** → **Compare** and the project. **−** and **+** beside **Quantity** change how many containers or trips every total is for; for LCL type the CBM.',
                                                     'In a quotation you scan, every fee has its own **Qty**: click it and type the right one. Under **Show all fields** you find how many containers or trips it is for.')),
    ('lorries_left', 'lorry', (r'\b(how many|number of)\b.{0,24}\b(lorry|lorries|trucks?)\b.{0,30}\b(left|used|free|remain\w*|still)\b', r'\b(lorry|lorries|trucks?)\b.{0,20}\b(left|used up|used by)\b.{0,30}\b(jobs?|haulier|supplier|quot\w*)\b'),
     'How many of a haulier\'s lorries are left', ('Open **Quote Data** → **Local Quotes**, then **Open** at the old lorry price lists under the table. Beside each lorry it says how many there are, how many approved jobs use and how many are left, with the jobs.',
                                                    'It follows the jobs by itself. A job gives its lorries back after its delivery date, or when the haulier\'s invoice for it is approved. A job not approved yet is shown apart.')),
    ('quote_overwrite', 'lorry', (r'\b(overwrite|replace|update|edit|change|correct)\b.{0,30}\b(supplier(?:\'?s)? quot\w*|lorry quot\w*|quote records?|quotation in quote data)\b', r'\b(overwrite|replace|update|edit|change|correct)\b.{0,16}\bquotations?\b'),
     'Change or replace a quotation in Quote Data', ('Open the quotation → **Edit**, change it and save. The supplier sent a new one? Just scan it, or press **Replace with a new quotation**.',
                                                     'You see which fees went up and which went down, and write why. Then **Overwrite**: the new prices count, and the old ones stay in the history with who changed them.')),
    ('quote_record', 'lorry', (r'\bquote records?\b', r'\b(add|save|store|keep|record)\b.{0,24}\b(lorry|supplier|haulage)\b.{0,12}\b(rates?|quot\w*)\b'),
     'Keep a supplier\'s quotation in Quote Data', ('Open **Quote Data** → **Scan quotations** and choose the supplier\'s files, one or several. Each opens in turn: check what was read, then save.',
                                                     'To type one yourself press **New quote record**. Every project is one line in the list, with its suppliers, the lowest price today and how long it is good.',
                                                     '**Ask for new rates** writes the message for a quotation that ends soon or has ended; **Export to Excel** gives the list with every fee.',
                                                     'In a job, **Lorry rates for this route →** shows the records that fit.')),
    ('password_forgot', '', (r'\b(forgot|forget|forgotten|lost|reset)\b.{0,16}\bpassword\b', r'\bpassword\b.{0,16}\b(forgot\w*|lost|reset|not work\w*)\b', r'\b(can ?not|can\'?t|unable to)\b.{0,10}\b(log ?in|sign ?in)\b', r'\blocked out\b'),
     'Forgot the password', ('On the sign-in page press **Forgot password?** and type your e-mail address — a code is sent to it.',
                             'No e-mail after a few minutes? Look in Junk, or ask an admin: **User Management → Reset code** gives a code directly.')),
    ('password_change', '', (r'\b(change|update|new)\b.{0,12}\bpassword\b',),
     'Change your password', ('Open **My Profile** (bottom of the left menu) → **Password** → **Change password**.',)),
    ('user_add', '', (r'\b(add|create|invite|new|register)\b.{0,16}\b(users?|accounts?|colleagues?|staff|member)\b',),
     'Add a user', ('An admin opens **User Management** → **+ Add user**, and gives the name, e-mail address, role and the pages the person may use.',
                    'Somebody can also register from the sign-in page; the request then waits under **Registration queue** for the admin.')),
    ('user_rights', '', (r'\b(permissions?|access|rights?)\b.{0,30}\b(change|give|set|how|edit|user|page)\b', r'\b(change|give|set|edit)\b.{0,24}\b(permissions?|access|rights?|roles?)\b', r'\bcan ?not see\b.{0,16}\bpage\b'),
     'What an account may see and do', ('An admin opens **User Management → Edit** on the account → **Module permissions**: None, View or Edit for each page, plus the Approve and Review rights.',
                                        'It works from the person\'s next page load.')),
    ('dark_mode', '', (r'\bdark ?-?mode\b', r'\blight ?-?mode\b', r'\btheme\b'), 'Dark mode', ('Press **Dark mode** at the top of the page; the choice is kept on this device.',)),
    ('export_any', '', (r'\bexport\b', r'\bdownload\b.{0,20}\b(excel|csv|list|data)\b'),
     'Export to Excel', ('Each page has its export at the top right (**↓ Export jobs**, **↓ Export work orders**, **↓ Export invoices**, **↓ Export deliveries**, **Export filtered CSV** for fees). Quote Data has **Export to Excel** in its list.',
                         'The list is exported with the filters you have set.')),
    ('notifications', '', (r'\b(notifications?|e-?mails?)\b.{0,24}\b(stop|turn off|not (get|receiv)\w*|where|how|missing)\b', r'\b(not|never|no)\b.{0,12}\b(get|got|receiv\w*)\b.{0,16}\be-?mails?\b'),
     'Notifications and e-mails', ('**Approvals** at the top of every page lists what waits for you, and under it what happened to your jobs and invoices.',
                                   'E-mails go to the person who has to act. If none arrives, look in Junk first; an admin sees every e-mail and any error under **User Management → E-mail notifications → Recent e-mails**.')),
    ('journey_use', 'journey', (r'\b(what|how)\b.{0,20}\b(journey|cost map)\b.{0,12}(page|work|use|mean|for)?',),
     'The Journey page', ('It shows each shipment from the factory to the site, stage by stage, with the fees paid at each stage.',
                          'Type a project number in the search to see one shipment; click a fee to see its record and its invoice.')),
]
HOWTO = [(k, page, tuple(re.compile(p, re.I) for p in pats), title, steps) for k, page, pats, title, steps in HOWTO]

# asked like a question about doing something ("how do I…", "where can I…", "I want to…") — or simply the command itself
ASKS_HOW = re.compile(r'\b(how|where|steps?|guide|teach|tutorial|instructions?|show me how|want to|need to|help me|can (?:i|we|an?|the)|could i|may i|have we|way to|what (?:do|should) i do|'
                      r'who can|who may|cannot|can ?not|can\'?t|unable|by mistake|by accident|accidentally|forgot|forget|not working|does ?n.t work|did ?n.t get|not (?:get|receiv)\w*|why is\b.{0,24}\blocked|trouble|problem)\b', re.I)
COMMAND = re.compile(r'^\s*(?:please\s+|pls\s+)?(?:create|make|add|new|import|upload|scan|combine|merge|issue|revise|duplicate|copy|delete|export|print|send|submit|invite|change|reset|compare)\b', re.I)


def howto(question, view=''):
    """The guide entry that fits a question, or None. view: the page the person is on (breaks a tie)."""
    q = str(question or '')
    best = None
    for key, page, pats, title, steps in HOWTO:
        for p in pats:
            m = p.search(q)
            if m:
                # the closest pair of words wins: "add a supplier to a quotation" is about the supplier, not a new quotation
                score = len(m.group(0)) - (8 if page and page == view else 0)
                if best is None or score < best[0]:
                    best = (score, key, page, title, steps)
                break
    return None if best is None else {'key': best[1], 'page': best[2], 'title': best[3], 'steps': best[4]}


# ── words of the trade ───────────────────────────────────────────────────────────────────────────
TERMS = {
    'thc': ('THC — Terminal Handling Charge', 'What the port terminal charges to move a container between the yard and the ship. It is charged per container and depends on the size (20\' or 40\'). Origin THC and destination THC are two different fees.'),
    'b/l': ('B/L — Bill of Lading', 'The shipping line\'s document for the cargo: the receipt, the contract and the title to the goods. The B/L fee is per set; a telex release or an amendment is charged on its own.'),
    'seaway bill': ('Sea waybill', 'Like a B/L but not a title document: the consignee gets the cargo without handing in an original. Quicker when the two parties trust each other.'),
    'telex': ('Telex release', 'The shipping line releases the cargo without the paper original B/L. A small fixed fee per B/L.'),
    'awb': ('AWB — Air Waybill', 'The transport document for air freight. It is not a title document.'),
    'd/o': ('D/O — Delivery Order', 'The paper that lets the haulier collect the cargo from the line or the warehouse. The D/O fee is per B/L at the destination.'),
    'edi': ('EDI fee', 'For sending the shipping and customs data electronically. A small fixed fee per shipment or declaration.'),
    'smk': ('SMK fee', 'For submitting the declaration to the Malaysian customs system (Sistem Maklumat Kastam). Usually per declaration.'),
    'vgm': ('VGM — Verified Gross Mass', 'The verified weight of the packed container (SOLAS rule). Without it the container is not loaded on the ship. Some suppliers charge for submitting it.'),
    'lss': ('LSS / LSF — Low Sulphur Surcharge', 'The shipping line\'s surcharge for low-sulphur fuel. It moves with the fuel price, so it can differ between the quotation and the invoice.'),
    'baf': ('BAF — Bunker Adjustment Factor', 'A fuel surcharge on sea freight that follows the bunker price. FAF is the same idea.'),
    'caf': ('CAF — Currency Adjustment Factor', 'A surcharge, usually a percentage of the freight, for exchange-rate changes.'),
    'pss': ('PSS — Peak Season Surcharge', 'An extra charge from the line in busy months.'),
    'cmc': ('CMC — Container Maintenance Charge', 'What the line charges for the upkeep and cleaning of its container, per container.'),
    'isps': ('ISPS', 'A port-security charge, per container or per B/L.'),
    'seal': ('Seal fee', 'The numbered bolt seal on the container door, per container.'),
    'oog': ('OOG — Out of Gauge', 'Cargo larger than the container frame. It travels on a flat rack or in an open top, takes the place of neighbouring containers, and costs more. Give the exact size and weight when asking for a rate.'),
    'demurrage': ('Demurrage', 'The charge for a full container that stays in the port longer than the free days. It runs per container per day and rises with time.'),
    'detention': ('Detention', 'The charge for keeping the line\'s container outside the port longer than the free days, until it is returned empty. For a lorry it means waiting time beyond the free hours.'),
    'storage': ('Storage', 'What the port or the warehouse charges for the space after the free days. It is separate from demurrage, which goes to the shipping line.'),
    'wharfage': ('Wharfage', 'The port authority\'s charge for cargo that crosses the wharf, by container or by weight / volume.'),
    'rot': ('ROT — Removal of cargo / overtime', 'Port overtime or removal charges; ask the supplier what the line covers, because the word is used differently.'),
    'lolo': ('LOLO — Lift on / lift off', 'Putting a container on or off the lorry at the depot. Charged per lift.'),
    'haulage': ('Haulage', 'Moving the container by prime mover and trailer between the depot, the factory and the port. Usually per container per round trip; toll, fuel and waiting time may be extra.'),
    'lashing': ('Lashing', 'Securing the cargo in the container or on the trailer with chains, belts or wire, and the wedges and timber used with it.'),
    'fumigation': ('Fumigation', 'Treating wooden packing against pests, with a certificate. Many countries ask for it, or for ISPM 15 stamped timber.'),
    'ispm': ('ISPM 15', 'The international rule for wooden packing: heat-treated or fumigated, and stamped. Untreated wood can be refused at the destination.'),
    'k1': ('K1', 'The Malaysian customs form for imported goods.'),
    'k2': ('K2', 'The Malaysian customs form for exported goods.'),
    'k3': ('K3', 'The Malaysian customs form for goods moved within Malaysia, for example from Peninsular Malaysia to Sabah or Sarawak.'),
    'k8': ('K8', 'The Malaysian customs form for goods in transit or moved between customs areas before duty is settled.'),
    'k9': ('K9', 'The Malaysian customs permit to take dutiable goods out after payment.'),
    'form d': ('Form D', 'The certificate of origin for ASEAN trade (ATIGA). With it the buyer pays a lower import duty.'),
    'coo doc': ('Certificate of Origin', 'Shows where the goods were made. Some buyers and customs offices ask for it; some versions lower the duty.'),
    'sst': ('SST — Sales and Service Tax', 'The Malaysian tax added on top of the NET price. Compare NET with NET: a gross invoice is always above a NET quotation.'),
    'net': ('NET and GROSS', 'NET is the price before SST; GROSS includes it. The system compares NET with NET.'),
    'fcl': ('FCL — Full Container Load', 'You book the whole container and pay per container.'),
    'lcl': ('LCL — Less than Container Load', 'Your cargo shares a container. You pay per W/M — the larger of CBM and tonnes — often with a minimum of 1.'),
    'w/m': ('W/M — Weight or Measurement', 'The billing unit for LCL: the larger of the weight in tonnes and the volume in CBM. 2.3 t and 5 CBM is charged as 5 W/M.'),
    'cbm': ('CBM', 'Cubic metre: length × width × height in metres. For sizes in cm, divide the product by 1,000,000.'),
    'pol': ('POL', 'Port of loading — where the cargo goes on the ship.'),
    'pod': ('POD', 'Port of discharge on a shipping document; on a transport document it can mean proof of delivery, the signed delivery order.'),
    'etd': ('ETD / ETA', 'Estimated time of departure and of arrival.'),
    'cy': ('CY and CFS', 'CY is the container yard, for full containers. CFS is the container freight station, where shared (LCL) cargo is packed and unpacked.'),
    'exw': ('EXW — Ex Works', 'The buyer collects at the seller\'s factory and pays for everything from there, including export customs.'),
    'fca': ('FCA — Free Carrier', 'The seller clears export and hands the goods to the buyer\'s carrier at the named place. The usual choice for containers.'),
    'fob': ('FOB — Free On Board', 'The seller pays until the goods are on the ship at the loading port. The buyer pays the sea freight, the insurance and everything after.'),
    'cfr': ('CFR — Cost and Freight', 'The seller pays the sea freight to the destination port. The risk passes when the goods are on board; the buyer arranges insurance.'),
    'cif': ('CIF — Cost, Insurance and Freight', 'The seller pays the sea freight and the insurance to the destination port. The risk passes when the goods are on board.'),
    'dap': ('DAP — Delivered At Place', 'The seller delivers to the named place, ready for unloading. The buyer pays import duty and clearance.'),
    'ddp': ('DDP — Delivered Duty Paid', 'The seller pays everything to the named place, including import duty and tax.'),
    'packing list': ('Packing list', 'The list of packages in a shipment: number, contents, size, gross and net weight and CBM. Customs, the line and the site all work from it.'),
    'work order': ('Work order', 'BoilerMech\'s order to the subcontractor: what to do, at which price and on which terms. In the system it is made from an approved job, issued, signed and kept.'),
    'low loader': ('Low loader', 'A trailer with a very low deck for tall or heavy pieces. The deck is about 0.9 m high (a normal trailer about 1.5 m), so cargo about 3 m tall can stay under the usual road height. A permit and an escort are needed when it is too wide, long or heavy.'),
    'flat rack': ('Flat rack', 'A container without a roof and side walls, for pieces that are too wide or too high. It is loaded by crane from above or the side.'),
    'open top': ('Open top', 'A container with a cover instead of a roof, for tall pieces and loading by crane. Its walls are as strong as those of a normal container.'),
    'review stage': ('The stages of an invoice review', '**With the user** — the invoice is scanned and compared; differences need a reason. **With the manager** — sent with Send to the Manager; the manager approves the fees and the invoice, or sends it back with a reason. **With the COO** — the last approval: the COO approves it or sends it back with a reason. **Sent back** — the user corrects it and sends it to the manager again. **Approved** — its fees can be added to Journey.'),
    'job status': ('Where a job stands', '**Preparing** — being filled in; anyone with edit rights can change it. **Manager review** — sent for approval. **Approved & locked** — approved by the manager; its work order is made and it can no longer be edited (duplicate it for a new version). **Waiting for invoice** — only on older jobs: approved, but not locked until the supplier\'s invoice is approved.'),
    'work order status': ('Where a work order stands', '**Draft** — can be changed. **To sign** — issued and locked, the signed copy is not kept yet. **To deliver** — signed, no lorry planned yet. **On the road** and **Delivered** follow the deliveries made from it.'),
    'cost map': ('The cost map', 'It is on **Insights**: every route is drawn from its origin to its destination, thicker where more was paid. Set the filters (project, supplier, period) and it follows; click a route for its fees.'),
    'side loader': ('Side loader', 'A trailer with its own cranes that puts the container on the ground — for a site without a forklift or a crane.'),
}
ALIASES = {
    'review stages': 'review stage', 'each review stage': 'review stage', 'the review stages': 'review stage', 'invoice stages': 'review stage', 'invoice stage': 'review stage', 'each stage of the review': 'review stage', 'each invoice stage': 'review stage',
    'job statuses': 'job status', 'each job status': 'job status', 'the job statuses': 'job status', 'job stages': 'job status', 'approved & locked': 'job status', 'waiting for invoice': 'job status', 'work order statuses': 'work order status',
    'terminal handling': 'thc', 'terminal handling charge': 'thc', 'bill of lading': 'b/l', 'bl': 'b/l', 'bol': 'b/l', 'b l': 'b/l', 'sea waybill': 'seaway bill', 'seaway': 'seaway bill',
    'swb': 'seaway bill', 'telex release': 'telex', 'air waybill': 'awb', 'airway bill': 'awb', 'delivery order': 'd/o', 'do': 'd/o', 'd o': 'd/o', 'verified gross mass': 'vgm', 'lsf': 'lss',
    'low sulphur': 'lss', 'low sulphur surcharge': 'lss', 'low sulfur': 'lss', 'faf': 'baf', 'bunker': 'baf', 'fuel surcharge': 'baf', 'out of gauge': 'oog', 'over dimension': 'oog', 'peak season': 'pss',
    'lift on lift off': 'lolo', 'lift on': 'lolo', 'lift off': 'lolo', 'ispm 15': 'ispm', 'ispm15': 'ispm', 'certificate of origin': 'coo doc', 'service tax': 'sst', 'sales tax': 'sst', 'gross': 'net',
    'full container load': 'fcl', 'less than container load': 'lcl', 'wm': 'w/m', 'w m': 'w/m', 'revenue ton': 'w/m', 'revenue tonne': 'w/m', 'cubic metre': 'cbm', 'cubic meter': 'cbm', 'm3': 'cbm',
    'eta': 'etd', 'cfs': 'cy', 'container yard': 'cy', 'ex works': 'exw', 'ex-works': 'exw', 'free on board': 'fob', 'free carrier': 'fca', 'cnf': 'cfr', 'c&f': 'cfr', 'cost and freight': 'cfr',
    'delivered at place': 'dap', 'dap/ddp': 'dap', 'delivered duty paid': 'ddp', 'wo': 'work order', 'lowloader': 'low loader', 'low bed': 'low loader', 'lowbed': 'low loader',
    'flatrack': 'flat rack', 'sideloader': 'side loader', 'inland haulage': 'haulage', 'port of loading': 'pol', 'port of discharge': 'pod', 'proof of delivery': 'pod',
}
# length, width, height inside (m), door width × height (m), payload (t), usable CBM, 1.0×1.2 m pallets on the floor
BOXES = {
    '20gp': ("20' standard (20GP)", 5.90, 2.35, 2.39, 2.34, 2.28, 28.0, 33.2, 10),
    '40gp': ("40' standard (40GP)", 12.03, 2.35, 2.39, 2.34, 2.28, 26.7, 67.7, 21),
    '40hc': ("40' high cube (40HC)", 12.03, 2.35, 2.69, 2.34, 2.58, 26.5, 76.3, 21),
    '45hc': ("45' high cube (45HC)", 13.56, 2.35, 2.69, 2.34, 2.58, 27.6, 86.0, 24),
    '20ot': ("20' open top (20OT)", 5.89, 2.35, 2.35, 2.34, 2.28, 28.1, 32.5, 10),
    '40ot': ("40' open top (40OT)", 12.03, 2.35, 2.35, 2.34, 2.28, 26.6, 66.4, 21),
    '20fr': ("20' flat rack (20FR)", 5.64, 2.23, 2.23, None, None, 30.0, None, None),
    '40fr': ("40' flat rack (40FR)", 11.65, 2.23, 1.96, None, None, 39.0, None, None),
}


# the usual lorries: name, deck or box length, what it carries, good for
LORRIES = (('1T van', '9 ft', '1 t', 'documents, small parts, a pallet or two'), ('3T box van', '14 ft', '3 t', 'a few crates that must stay dry'), ('5T lorry', '17 ft', '5 t', 'crates, valves, ducting'),
           ('10T lorry', '24 ft', '10 t', 'tube bundles and crates up to about 7 m'), ('20T lorry', '33 ft', '20 t', 'long pieces up to about 10 m'), ('40ft trailer', '40 ft', '25 t', 'long loads up to 12 m, or one 40\' container'),
           ('Low loader', '30 ft', '35 t', 'tall or very heavy pieces, about 3 m high; permit and escort when over size'))


def term_key(text):
    t = re.sub(r'\s+', ' ', str(text or '').lower()).strip(" ?.!'\"")
    t = re.sub(r'^(?:an?|the)\s+', '', t)
    for x in (t, re.sub(r'\s*(?:fees?|charges?|surcharges?|terms?|forms?|documents?|cost)$', '', t), t.replace('-', ' '), t.rstrip('s')):
        x = ALIASES.get(x, x)
        if x in TERMS:
            return x
    return ''


def box_keys(text):
    """The container types named in a question ('40ft' alone → standard and high cube)."""
    t = ' ' + re.sub(r"(\d)\s*(?:'|ft\b|feet\b|foot\b|-foot\b|footer\b)", r'\1ft', str(text or '').lower()) + ' '
    out = []
    for m in re.finditer(r'\b(20|40|45)\s*(ft)?\s*-?\s*(gp|dc|dv|std|standard|hc|hq|high ?cube|ot|open ?top|fr|flat ?rack)?(?:s|er|ers)?\b', t):
        size, ft, kind = m.groups()
        if not (ft or kind):
            continue
        kind = (kind or '').replace(' ', '')
        k = 'hc' if kind in ('hc', 'hq', 'highcube') else 'ot' if kind in ('ot', 'opentop') else 'fr' if kind in ('fr', 'flatrack') else 'gp'
        for x in ([size + k] if kind or size != '40' else ['40gp', '40hc']):
            x = '45hc' if x.startswith('45') else x
            if x in BOXES and x not in out:
                out.append(x)
    return out


# ── messages people often need, ready to send ────────────────────────────────────────────────────
DRAFTS = (
    ('requote', r'\b(re-?quote|revis\w+ (?:quot\w+|rate|price)|better (?:rate|price)|discount|reduce|lower (?:rate|price)|negotiat\w+|best (?:rate|price)|cheaper)\b', 'Ask for a better rate', 'Revised quotation – {ref}',
     'Dear {supplier},\n\nThank you for your quotation for {what}.\n\nWe are comparing offers for this shipment and your price is above our target. Could you look at it again and send us your best revised rate, with these points stated:\n\n- the rate and billing unit of every charge\n- what is included and what is not\n- how long the rates are valid\n- SST, if any\n\nPlease reply by [date], so that we can confirm the booking in time.\n\nThank you and regards,\n[your name]'),
    ('difference', r'\b(difference|dispute|overcharg\w+|wrong (?:amount|charge|invoice)|higher than|not in the quotation|extra charge|credit note|explain the)\b', 'Ask about a difference on an invoice', 'Invoice query – {ref}',
     'Dear {supplier},\n\nWe are checking your invoice for {what} and found charges that differ from your quotation:\n\n- [fee]: invoiced RM [amount], quoted RM [amount]\n\nCould you explain the difference or send a corrected invoice? If there is a document that supports the charge (a line notice, a receipt, a trip record), please attach it.\n\nWe will go on with the payment as soon as this is settled.\n\nThank you and regards,\n[your name]'),
    ('documents', r'\b(documents?|b/l|bill of lading|delivery order|proof|receipts?|supporting|paperwork)\b', 'Ask for missing documents', 'Documents needed – {ref}',
     'Dear {supplier},\n\nFor {what} we still need these documents:\n\n- [document]\n- [document]\n\nCould you send them by [date]? We need them to finish the checking on our side.\n\nThank you and regards,\n[your name]'),
    ('pickup', r'\b(pick ?-?up|collect\w*|lorry|truck|schedule|booking|arrange|delivery|transport)\b', 'Confirm a pick-up', 'Pick-up arrangement – {ref}',
     'Dear {supplier},\n\nPlease arrange the transport for {what}:\n\n- Pick-up: [place], on [date] at [time]\n- Deliver to: [place]\n- Cargo: [packages], [kg], [CBM]\n- Vehicle: [type and size]\n\nPlease confirm, and send us the lorry number and the driver\'s name and phone number the day before.\n\nThank you and regards,\n[your name]'),
    ('rates', r'\b(quotation|quote|rates?|prices?|supplier)\b', 'Ask for a quotation', 'Request for quotation – {ref}',
     'Dear {supplier},\n\nPlease quote for {what}:\n\n- From: [place]\n- To: [place]\n- Cargo: [packages], [kg], [CBM], biggest piece [L × W × H]\n- Ready on: [date]\n\nPlease list every charge with its rate and unit, say what is not included, and state how long the rates are valid.\n\nPlease reply by [date].\n\nThank you and regards,\n[your name]'),
)
DRAFTS = tuple((k, re.compile(p, re.I), t, s, b) for k, p, t, s, b in DRAFTS)
