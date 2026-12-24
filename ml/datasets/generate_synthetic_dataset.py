"""Synthetic multilingual payment intent dataset generator (English, Shona, Ndebele).

All generated records are explicitly labelled `source_type="synthetic"` and `is_synthetic=True`.
Never confuse synthetic evaluation results with live real-world production accuracy.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


DATASET_VERSION = "v1.3.0-synthetic"

CANONICAL_INTENTS = [
    "CHECK_BALANCE",
    "PAY_SCHOOL_FEES",
    "PAY_COUNCIL_RATES",
    "PAY_ELECTRICITY",
    "PAY_WATER",
    "PAY_WIFI",
    "PAY_INSURANCE",
    "PAY_BUSINESS_INVOICE",
    "LIST_BILLERS",
    "VIEW_TRANSACTIONS",
    "GET_RECEIPT",
    "SCHEDULE_REMINDER",
    "VIEW_REMINDERS",
    "VIEW_OUTSTANDING_BILLS",
    "CANCEL_PAYMENT_REQUEST",
    "PAY_PARTIAL_AMOUNT",
    "PAY_FULL_AMOUNT",
    "CHECK_PAYMENT_STATUS",
]


def _build_templates() -> list[tuple[str, str, list[str]]]:
    """Return (intent, language, utterances) tuples across en, sn, nd."""
    return [
        # CHECK_BALANCE
        ("CHECK_BALANCE", "en", [
            "Check my outstanding school fees",
            "Check my council rates",
            "Check my Harare City Council rates",
            "What do I owe for council rates?",
            "How much do I owe the municipality?",
            "What is my current balance for council rates?",
            "Check balance for student STU-2026-001",
            "How much school fees is remaining for Tendai?",
            "Check my water balance at Harare City Council",
            "Tell me how much I owe St. George's College",
            "What is the balance on property account HCC-992014?",
            "Check my ZESA account balance",
            "How much do I still owe on my school account?",
        ]),
        ("CHECK_BALANCE", "sn", [
            "Ndine chikwereti chakawanda sei kuchikoro?",
            "Tarisa mari yechikoro yasara pamwana wangu",
            "Tarisa mari yekanzuru",
            "Tarisa marates angu ekanzuru",
            "Ndinokwereta kanzuru marii?",
            "Tarisa bharansi yekanzuru yemusha wangu",
            "Mari yechikoro yaKudzai yasara yakawanda sei?",
            "Ndiudze chikwereti changu cheHarare City Council",
            "Tarisa mari yemvura yasara",
            "Ndinoda kuziva kuti chikwereti changu chakadii",
            "Ndine chikwereti chei kuchikoro chaRutendo?",
            "Checka mari yekanzuru yangu paHCC-992014",
        ]),
        ("CHECK_BALANCE", "nd", [
            "Ngikweleda malini ekhansilini?",
            "Hlola ibhalansi yemali yesikolo somntwana wami",
            "Hlola imali yekhansili",
            "Hlola irayithi yami yekhansili",
            "Kusale malini ezindlekweni zesikolo?",
            "Ngitshela ukuthi ngikweleda malini kumasipala",
            "Hlola isikwelede sami seHarare City Council",
            "Imali yamanzi eseleyo yimalini?",
            "Ngifuna ukwazi ibhalansi yami yesikolo",
            "Ngikweleda malini ngesikolo sikaKudzai?",
            "Hlola ibhalansi ye-akhawunti HCC-992014",
            "Imali yesikolo eseleyo yimalini?",
        ]),
        # PAY_SCHOOL_FEES
        ("PAY_SCHOOL_FEES", "en", [
            "Pay my child's school fees",
            "I want to pay fees for two children",
            "Pay school fees at St. George's College for Tendai Moyo",
            "Pay $150 tuition for student STU-2026-001",
            "Settle school fees using EcoCash",
            "Pay termly school levy for Rutendo",
            "Pay 200 USD school fees at Arundel School",
            "I need to pay tuition and levies for my kids",
            "Make a school fee payment in ZiG",
            "Pay school fees for student number SG-4412",
        ]),
        ("PAY_SCHOOL_FEES", "sn", [
            "Bhadhara mari yechikoro",
            "Bhadhara mari yechikoro yemwana wangu",
            "Ndinoda kubhadhara mari yechikoro yevana vaviri",
            "Bhadhara fizi yaKudzai kuSt. George's College",
            "Bhadhara madhora 150 emari yechikoro neEcoCash",
            "Ndibhadharirewo mari yechikoro yemwana",
            "Ndinoda kubhadhara chikoro chaRutendo",
            "Bhadhara mari yechikoro neZiG",
            "Ndibhadharire fizi yevana vangu kuchikoro",
            "Bhadhara school fees dzemwana wangu STU-2026-001",
            "Isa mari yechikoro $100 kuchikoro",
            "Ndinoda kubhadhara levy nemari yechikoro",
        ]),
        ("PAY_SCHOOL_FEES", "nd", [
            "Bhadala imali yesikolo",
            "Bhadala imali yesikolo somntwana wami",
            "Ngifuna ukubhadala imbadalo yesikolo yabantwana ababili",
            "Bhadala amafizi kaKudzai eSt. George's College",
            "Bhadala amadola angu 150 esikolo ngeEcoCash",
            "Ngibhadalele imali yesikolo somntwana",
            "Ngifuna ukubhadala isikolo sikaRutendo",
            "Bhadala imbadalo yesikolo ngeZiG",
            "Ngicela ukubhadala amafizi esikolo",
            "Bhadala imali yesikolo ye-STU-2026-001",
            "Faka imali yesikolo $100 esikolweni",
            "Ngifuna ukubhadala i-tuition lemali yesikolo",
        ]),
        # PAY_COUNCIL_RATES
        ("PAY_COUNCIL_RATES", "en", [
            "Pay my City Council rates",
            "Pay Harare City Council property rates",
            "Settle municipality rates for account HCC-992014",
            "Pay $80 toward my council rates",
            "Pay Bulawayo City Council rates using ZimSwitch",
            "I want to pay property rates for stand 4512",
            "Pay municipal service charges and rates",
            "Pay my council bill now",
            "Settle 50 USD for council rates",
            "Pay Mutare City Council rates",
        ]),
        ("PAY_COUNCIL_RATES", "sn", [
            "Bhadhara mutero wekanzuru",
            "Ndinoda kubhadhara rates dzekanzuru yeHarare",
            "Bhadhara mari yekanzuru paakaunti HCC-992014",
            "Bhadhara madhora 80 emutero wemba",
            "Ndibhadharirewo marates ekanzuru",
            "Bhadhara chikwereti chekanzuru neEcoCash",
            "Ndinoda kubhadhara mutero weimba yangu",
            "Bhadhara mutero weBulawayo City Council",
            "Bhadhara rates dzekanzuru yeHarare izvozvi",
            "Isa mari pamutero wekanzuru",
        ]),
        ("PAY_COUNCIL_RATES", "nd", [
            "Bhadala imithelo yekhansili",
            "Ngifuna ukubhadala amafizi ekhansili yeHarare",
            "Bhadala irayithi yekhansili ku-akhawunti HCC-992014",
            "Bhadala amadola angu 80 omthelo wendlu",
            "Ngibhadalele imali yekhansili",
            "Bhadala isikwelede sekhansili ngeEcoCash",
            "Ngifuna ukubhadala irayithi yendlu yami",
            "Bhadala imithelo yeBulawayo City Council",
            "Bhadala ikhansili yeHarare khathesi",
            "Faka imali emthelweni wekhansili",
        ]),
        # PAY_ELECTRICITY
        ("PAY_ELECTRICITY", "en", [
            "Purchase electricity worth $20",
            "Buy ZESA prepaid electricity token for $30",
            "Pay electricity for meter 14253647586",
            "Buy 50 ZiG electricity units",
            "Top up my ZETDC prepaid power meter",
            "Purchase $15 electricity using EcoCash",
            "I need to buy electricity tokens for meter MTR-884210",
            "Pay my electricity bill",
            "Get me a $25 ZESA token",
            "Recharge power for meter 37102938475",
        ]),
        ("PAY_ELECTRICITY", "sn", [
            "Tenga magetsi eZESA emadhora 20",
            "Ndinoda kutenga magetsi e$30",
            "Tenga magetsi e$20 pamita 14253647586",
            "Bhadhara magetsi pamita 14253647586",
            "Tenga maunits emagetsi e50 ZiG",
            "Nditengerewo token yemagetsi neEcoCash",
            "Isa magetsi pamita yangu",
            "Ndinoda magetsi eZETDC emadhora 15",
            "Tenga magetsi emadhora 25",
            "Ndinoda kutenga token yeZESA ye$20",
        ]),
        ("PAY_ELECTRICITY", "nd", [
            "Thenga ugesi weZESA wamadola angu 20",
            "Ngifuna ukuthenga ugesi we$30",
            "Thenga ugesi we$20 kumitha 14253647586",
            "Bhadala ugesi kumitha 14253647586",
            "Thenga ama-units kagesi we 50 ZiG",
            "Ngithengele itokheni kagesi ngeEcoCash",
            "Faka ugesi kumitha yami",
            "Ngifuna ugesi weZETDC wamadola angu 15",
            "Thenga ugesi wamadola angu 25",
            "Ngifuna ukuthenga itokheni yeZESA ye$20",
        ]),
        # PAY_WATER
        ("PAY_WATER", "en", [
            "Pay my water bill",
            "Pay Harare Water $25",
            "Settle water account WTR-44019",
            "Pay municipal water charges",
            "I want to pay for water supply",
            "Pay $40 towards my water bill",
            "Pay Bulawayo water bill using Paynow",
            "Clear my overdue water bill",
        ]),
        ("PAY_WATER", "sn", [
            "Bhadhara bhiri remvura",
            "Ndinoda kubhadhara mari yemvura kuHarare Water",
            "Bhadhara mvura madhora 25",
            "Bhadhara akaunti yemvura WTR-44019",
            "Ndibhadharirewo mari yemvura",
            "Bhadhara chikwereti chemvura yese",
            "Ndinoda kubhadhara mvura neEcoCash",
            "Bhadhara bhiri remvura yemumba",
            "Isa madhora 20 pamari yemvura",
            "Bhadhara mvura yekanzuru",
        ]),
        ("PAY_WATER", "nd", [
            "Bhadala ibhili lamanzi",
            "Ngifuna ukubhadala imali yamanzi eHarare Water",
            "Bhadala amanzi amadola angu 25",
            "Bhadala i-akhawunti yamanzi WTR-44019",
            "Ngibhadalele imali yamanzi",
            "Bhadala isikwelede samanzi sonke",
            "Ngifuna ukubhadala amanzi ngeEcoCash",
            "Bhadala ibhili lamanzi lendlu",
            "Faka amadola angu 20 emalini yamanzi",
            "Bhadala amanzi ekhansili",
        ]),
        # PAY_BUSINESS_INVOICE
        ("PAY_BUSINESS_INVOICE", "en", [
            "Pay business invoice INV-2026-881",
            "Settle supplier invoice from TechServe Solutions",
            "Pay merchant invoice for $320",
            "Pay my service provider invoice",
            "Clear vendor invoice INV-9042",
            "Pay business bill to ZimNet Fiber",
            "Settle corporate invoice via bank transfer",
            "Pay supplier TechServe $180",
        ]),
        ("PAY_BUSINESS_INVOICE", "sn", [
            "Bhadhara inivoisi yebhizimisi INV-2026-881",
            "Bhadhara mutengesi TechServe Solutions",
            "Bhadhara bhiri rekambani yemadhora 320",
            "Ndinoda kubhadhara inivoisi yeZimNet Fiber",
            "Bhadhara inivoisi yevendor",
            "Bhadhara mari yemutengesi kubhanga",
            "Bhadhara inivoisi yaTechServe",
            "Ndibhadharire bhiri rebizinesi INV-2026-881",
        ]),
        ("PAY_BUSINESS_INVOICE", "nd", [
            "Bhadala i-invoyisi yebhizinisi INV-2026-881",
            "Bhadala umthengisi TechServe Solutions",
            "Bhadala ibhili lenkampani yamadola angu 320",
            "Ngifuna ukubhadala i-invoyisi yeZimNet Fiber",
            "Bhadala i-invoyisi yomthengisi",
            "Bhadala imali yomthengisi ngebhanga",
            "Bhadala i-invoyisi yeTechServe",
            "Ngibhadalele ibhili lebhizinisi INV-2026-881",
        ]),
        # VIEW_TRANSACTIONS
        ("VIEW_TRANSACTIONS", "en", [
            "Show my last five transactions",
            "View my payment history",
            "List recent payments I made",
            "Show all transactions from this month",
            "What payments did I make recently?",
            "Show my last 10 transactions",
            "Display my transaction log",
            "Find my recent school fee transactions",
        ]),
        ("VIEW_TRANSACTIONS", "sn", [
            "Ndiratidze mabhadharo angu mashanu ekupedzisira",
            "Ndione nhoroondo yemabhadharo angu",
            "Ndeapi mabhadharo andakaita nguva pfupi yapfuura?",
            "Ratidza matransactions angu emwedzi uno",
            "Ndiratidze mari dzandakabhadhara",
            "Taridza list yemabhadharo ose",
            "Ndiratidze mabhadharo andakaita",
            "Ndione history yemabhadharo angu",
        ]),
        ("VIEW_TRANSACTIONS", "nd", [
            "Ngikhombise ukubhadala kwami okuhlanu okwedlule",
            "Ngibone umlando wokubhadala kwami",
            "Yikuphi ukubhadala engikwenzile kamuva?",
            "Khombisa ama-transactions ami alenyanga",
            "Ngikhombise imali engiyibhadalile",
            "Bonisa uhlu lokubhadala kwami",
            "Ngikhombise umlando wemali engiyibhadalile",
            "Ngibonise ama-transactions ami okugcina",
        ]),
        # GET_RECEIPT
        ("GET_RECEIPT", "en", [
            "Download my receipt for the last payment",
            "Get receipt for transaction SHN-20261218-001",
            "Send me the proof of payment",
            "Show my ZESA electricity token receipt",
            "I need a school fee receipt for Tendai",
            "Fetch receipt number RCP-1004",
            "Give me the receipt for my council payment",
            "Where is my payment confirmation receipt?",
        ]),
        ("GET_RECEIPT", "sn", [
            "Ndipe risiti yebhadharo rangu rekupedzisira",
            "Tumira risiti yetransaction SHN-20261218-001",
            "Ndinoda humbowo hwekubhadhara",
            "Ratidza risiti yetoken yemagetsi",
            "Ndipewo risiti yemari yechikoro",
            "Ndowana sei risiti yekanzuru?",
            "Ndiratidze risiti yangu yekupedzisira",
            "Ndipe risiti yeripoti yebhadharo",
        ]),
        ("GET_RECEIPT", "nd", [
            "Ngiphe irisithi yokubhadala kwami kokugcina",
            "Thumela irisithi ye-transaction SHN-20261218-001",
            "Ngifuna ubufakazi bokubhadala",
            "Khombisa irisithi yetokheni kagesi",
            "Ngicela irisithi yemali yesikolo",
            "Ngithola njani irisithi yekhansili?",
            "Ngikhombise irisithi yami yokugcina",
            "Ngiphe ubufakazi bokubhadala kwami",
        ]),
        # SCHEDULE_REMINDER
        ("SCHEDULE_REMINDER", "en", [
            "Remind me to pay my rates next month",
            "Schedule a reminder for school fees on January 10",
            "Set a monthly reminder to pay water bill",
            "Remind me next week to buy ZESA electricity",
            "Create a payment reminder for council rates",
            "Alert me every month before school fees due date",
            "Remind me tomorrow at 9am to pay Tendai's fees",
            "Set up a recurring reminder for municipal rates",
        ]),
        ("SCHEDULE_REMINDER", "sn", [
            "Ndiyeuchidze kubhadhara rates mwedzi unouya",
            "Isa yeuchidzo yemari yechikoro musi wa10 Ndira",
            "Ndiyeuchidze mwedzi wega wega kubhadhara mvura",
            "Ndiyeuchidze svondo rinouya kutenga magetsi",
            "Gadzira yeuchidzo yekubhadhara kanzuru",
            "Ndinyorere reminder yekubhadhara chikoro",
            "Ndiyeuchidze mangwana kubhadhara mari yechikoro",
            "Isa reminder yemutero wekanzuru mwedzi unouya",
        ]),
        ("SCHEDULE_REMINDER", "nd", [
            "Ngikhumbuze ukubhadala irayithi ngenyanga ezayo",
            "Beka isikhumbuzo semali yesikolo ngoMasingana 10",
            "Ngikhumbuze nyanga zonke ukubhadala amanzi",
            "Ngikhumbuze ngeviki elizayo ukuthenga ugesi",
            "Yenza isikhumbuzo sokubhadala ikhansili",
            "Ngibekele i-reminder yokubhadala isikolo",
            "Ngikhumbuze kusasa ukubhadala imali yesikolo",
            "Faka isikhumbuzo semithelo yekhansili ngenyanga ezayo",
        ]),
        # VIEW_OUTSTANDING_BILLS
        ("VIEW_OUTSTANDING_BILLS", "en", [
            "Show me all my outstanding bills",
            "What bills do I need to pay?",
            "List every unpaid bill across my accounts",
            "Show all pending invoices and bills",
            "What is due this month?",
            "Show my unpaid school, council, and utility bills",
            "Give me a summary of all outstanding bills",
            "Which bills are overdue right now?",
        ]),
        ("VIEW_OUTSTANDING_BILLS", "sn", [
            "Ndiratidze mabhiri angu ose asina kubhadharwa",
            "Ndiratidze mabhiri angu ose",
            "Ndeapi mabhiri andinofanira kubhadhara?",
            "Ratidza zvikwereti zvose zviripo",
            "Ndeipi mari inoda kubhadharwa mwedzi uno?",
            "Ndiratidze mabhiri echikoro neekanzuru asara",
            "Chii chasara kubhadharwa?",
            "Mabhiri angu ose akamira sei?",
        ]),
        ("VIEW_OUTSTANDING_BILLS", "nd", [
            "Ngikhombise zonke izikwelede zami ezingabhadalwanga",
            "Ngikhombise wonke amabhili ami",
            "Yiziphi izikwelede okumele ngizibhadale?",
            "Bonisa wonke amabhili ami angakabhadalwa",
            "Yini okumele ibhadalwe kulenyanga?",
            "Ngikhombise amabhili esikolo lawekhansili asele",
            "Kukhona yini izikwelede ezisele?",
            "Ngibonise zonke izikwelede zami",
        ]),
        # CANCEL_PAYMENT_REQUEST
        ("CANCEL_PAYMENT_REQUEST", "en", [
            "Cancel that payment request",
            "Stop, do not pay that bill",
            "Abort the pending transaction",
            "Cancel my current payment",
            "Never mind, cancel this payment",
            "Please cancel the school fees payment request",
            "Do not proceed with the payment",
            "Cancel the scheduled payment",
        ]),
        ("CANCEL_PAYMENT_REQUEST", "sn", [
            "Kanzura bhadharo iroro",
            "Mira, usabhadhara bhiri iroro",
            "Rega kubhadhara mari iyi",
            "Kanzura chikumbiro chekubhadhara",
            "Bvisa bhadharo randakakumbira",
            "Usapfuurira mberi nekubhadhara",
            "Kanzura izvozvi",
            "Mira kubhadhara",
        ]),
        ("CANCEL_PAYMENT_REQUEST", "nd", [
            "Khansela leso sicelo sokubhadala",
            "Yekela, ungabhadali lelo bhili",
            "Misa ukubhadala lokhu",
            "Khansela ukubhadala kwami kwamanje",
            "Susa isicelo sokubhadala",
            "Ungaqhubeki ngokubhadala",
            "Khansela khathesi",
            "Yekela ukubhadala",
        ]),
        # PAY_PARTIAL_AMOUNT
        ("PAY_PARTIAL_AMOUNT", "en", [
            "Pay $100 towards my school fees",
            "Pay 50 dollars toward the council bill",
            "Make a partial payment of $75",
            "Pay half of the outstanding balance",
            "Pay $40 towards my rates right now",
            "I want to pay only $100 of the total fees",
            "Pay part of the invoice, $120",
            "Put 50 USD towards the water balance",
        ]),
        ("PAY_PARTIAL_AMOUNT", "sn", [
            "Bhadhara madhora 50",
            "Bhadhara madhora 100 kuchikamu chemari yechikoro",
            "Bhadhara $50 chete pachikwereti chekanzuru",
            "Ndinoda kubhadhara chidimbu chemadhora 75",
            "Bhadhara hafu yemari yasara",
            "Isa $40 pamutero wekanzuru izvozvi",
            "Ndinoda kubhadhara chikamu che$100 chete",
            "Bhadhara 50 USD chete",
        ]),
        ("PAY_PARTIAL_AMOUNT", "nd", [
            "Bhadala amadola angu 50",
            "Bhadala amadola angu 100 enxenyeni yemali yesikolo",
            "Bhadala u-$50 kuphela esikweledeni sekhansili",
            "Ngifuna ukubhadala ingxenye yamadola angu 75",
            "Bhadala uhhafu wemali eseleyo",
            "Faka u-$40 emithelweni yekhansili khathesi",
            "Ngifuna ukubhadala u-$100 kuphela kwesikwelede",
            "Bhadala u-50 USD kuphela",
        ]),
        # PAY_FULL_AMOUNT
        ("PAY_FULL_AMOUNT", "en", [
            "Pay all my outstanding bills",
            "Pay the full amount now",
            "Clear the entire school fees balance",
            "Pay everything I owe in full",
            "Settle all unpaid bills completely",
            "Pay the full council rates balance",
            "Clear 100% of my due bills",
            "Pay all balances right now",
        ]),
        ("PAY_FULL_AMOUNT", "sn", [
            "Bhadhara mabhiri angu ose akasara",
            "Bhadhara mari yose izvozvi",
            "Pedza chikwereti chose chemari yechikoro",
            "Bhadhara zvikwereti zvose zvakakwana",
            "Cleara mabhiri ose asina kubhadharwa",
            "Bhadhara mutero wose wekanzuru",
            "Bhadhara mari yose yakasara",
            "Pedza kubhadhara mabhiri ose",
        ]),
        ("PAY_FULL_AMOUNT", "nd", [
            "Bhadala wonke amabhili ami asele",
            "Bhadala imali yonke khathesi",
            "Qeda sonke isikwelede semali yesikolo",
            "Bhadala zonke izikwelede ngokugcwele",
            "Sula wonke amabhili angakabhadalwa",
            "Bhadala yonke imali yekhansili",
            "Bhadala imali yonke eseleyo",
            "Qeda wonke amabhili ami",
        ]),
        # PAY_WIFI
        ("PAY_WIFI", "en", [
            "Pay my TelOne WiFi bill",
            "Pay Liquid Home internet $49",
            "Pay ZOL fibre bill",
            "Pay my lquis wifi",
            "Settle TelOne fibre account TEL-263-88412",
            "Pay $45 for ZOL internet",
            "Top up my WiFi subscription",
            "Pay Liquid Telecom home internet",
        ]),
        ("PAY_WIFI", "sn", [
            "Bhadhara WiFi yangu yeTelOne",
            "Bhadhara internet yeLiquid Home $49",
            "Bhadhara ZOL fibre yangu",
            "Ndinoda kubhadhara mari yeWiFi",
            "Bhadhara lquis wifi madhora 49",
            "Isa mari painternet yeTelOne",
        ]),
        ("PAY_WIFI", "nd", [
            "Bhadala i-WiFi yami yeTelOne",
            "Bhadala i-internet yeLiquid Home $49",
            "Bhadala i-ZOL fibre yami",
            "Ngifuna ukubhadala imali ye-WiFi",
            "Bhadala lquis wifi amadola angu 49",
            "Faka imali ku-internet yeTelOne",
        ]),
        # PAY_INSURANCE
        ("PAY_INSURANCE", "en", [
            "Pay my CIMAS medical aid",
            "Pay Moonlight insurance $18",
            "Pay Nyaradzo funeral policy",
            "Pay nyarazdo policy $25",
            "Pay Doves funeral cover $20",
            "Settle my insurance premium",
            "Pay CIMAS policy CIM-901244",
            "Pay Nyaradzo policy NYR-773105",
        ]),
        ("PAY_INSURANCE", "sn", [
            "Bhadhara CIMAS medical aid yangu",
            "Bhadhara inishuwarenzi yeMoonlight $18",
            "Bhadhara Nyaradzo yangu",
            "Bhadhara Doves madhora 20",
            "Ndinoda kubhadhara policy yeNyaradzo",
            "Bhadhara mari yeinishuwarenzi",
        ]),
        ("PAY_INSURANCE", "nd", [
            "Bhadala i-CIMAS medical aid yami",
            "Bhadala i-insurance yeMoonlight $18",
            "Bhadala i-Nyaradzo yami",
            "Bhadala i-Doves amadola angu 20",
            "Ngifuna ukubhadala i-policy yeNyaradzo",
            "Bhadala imali ye-insurance",
        ]),
        # LIST_BILLERS
        ("LIST_BILLERS", "en", [
            "List all schools I can pay",
            "Show me the list of schools",
            "List all city councils",
            "Which councils are supported?",
            "Show WiFi providers",
            "List insurance companies",
            "What bills can I pay on Shawn?",
            "Pick a school from the list",
        ]),
        ("LIST_BILLERS", "sn", [
            "Ndiratidze zvikoro zvose zviripo",
            "Ndezvipi zvikoro zvandingabhadhara?",
            "Ndiratidze makanzuru ose",
            "Ndeapi makambani eWiFi aripo?",
            "Ndiratidze makambani einishuwarenzi",
            "Ndeapi mabhiri andinogona kubhadhara?",
        ]),
        ("LIST_BILLERS", "nd", [
            "Ngikhombise zonke izikolo ezikhona",
            "Yiziphi izikolo engingazibhadala?",
            "Ngikhombise wonke amakhansili",
            "Yiziphi izinkampani ze-WiFi ezikhona?",
            "Ngikhombise izinkampani ze-insurance",
            "Yimaphi amabhili engingawabhadala?",
        ]),
        # VIEW_REMINDERS
        ("VIEW_REMINDERS", "en", [
            "Show my reminders",
            "What payment reminders do I have?",
            "List my scheduled reminders",
            "Remind me what reminders are active",
            "Check my upcoming reminders",
            "View all my payment alerts and reminders",
        ]),
        ("VIEW_REMINDERS", "sn", [
            "Ndiratidze mayeuchidzo angu",
            "Ndeapi mareminders andinawo?",
            "Tarisa mayeuchidzo angu akarongeka",
            "Ndine yeuchidzo dzipi dziripo?",
            "Ratidza list yemareminders angu",
            "Ndiudze mayeuchidzo ari kuuya",
        ]),
        ("VIEW_REMINDERS", "nd", [
            "Ngikhombise izikhumbuzo zami",
            "Yiziphi izikhumbuzo engilazo?",
            "Hlola izikhumbuzo zami ezihleliweyo",
            "Ngilaziphi i-reminders ezikhona?",
            "Bonisa uhlu lwezikhumbuzo zami",
            "Ngitshela izikhumbuzo ezizayo",
        ]),
        # CHECK_PAYMENT_STATUS
        ("CHECK_PAYMENT_STATUS", "en", [
            "Check status of transaction SHN-20261218-001",
            "Did my school fees payment go through?",
            "What is the status of my last payment?",
            "Is my EcoCash payment still processing?",
            "Track payment reference SHN-99210",
            "Verify if my council payment succeeded",
            "Has my electricity transaction completed?",
            "Check whether my payment failed or succeeded",
        ]),
        ("CHECK_PAYMENT_STATUS", "sn", [
            "Tarisa kuti bhadharo rangu SHN-20261218-001 rakapfuura here",
            "Mari yechikoro yandabhadhara yasvika here?",
            "Bhadharo rangu rekupedzisira riri papi?",
            "EcoCash payment yangu ichiri kuita process here?",
            "Ongorora transaction reference SHN-99210",
            "Tarisa kana bhadharo rakabudirira",
            "Bhadharo rangu rakapfuura here?",
            "Ongorora kuti mari yasvika here",
        ]),
        ("CHECK_PAYMENT_STATUS", "nd", [
            "Hlola ukuthi ukubhadala kwami SHN-20261218-001 kuphumelele yini",
            "Imali yesikolo engiyibhadalile isifikile yini?",
            "Siyini isimo sokubhadala kwami kokugcina?",
            "Ukubhadala kwami kweEcoCash kusasebenza yini?",
            "Landelela i-reference yokubhadala SHN-99210",
            "Hlola ukuthi ukubhadala kuphumelele noma kwehlulekile",
            "Ukubhadala kwami kuphumelele yini?",
            "Hlola isimo setransaction yami",
        ]),
    ] + _build_extended_language_templates()


def _build_extended_language_templates() -> list[tuple[str, str, list[str]]]:
    """Return synthetic utterances for Swahili (sw), French (fr), Portuguese (pt), and German (de)."""
    return [
        # CHECK_BALANCE
        ("CHECK_BALANCE", "sw", [
            "Angalia salio langu la ada ya shule",
            "Angalia salio la baraza la jiji",
            "Ninadaiwa kiasi gani na manispaa?",
            "Angalia bili yangu ya umeme wa ZESA",
            "Salio langu la Harare City Council ni kiasi gani?",
            "Angalia deni langu la maji",
        ]),
        ("CHECK_BALANCE", "fr", [
            "Vérifier le solde de mes frais scolaires",
            "Vérifier mes taxes municipales",
            "Combien dois-je à la municipalité ?",
            "Quel est mon solde pour Harare City Council ?",
            "Vérifier le solde de mon compteur ZESA",
            "Combien reste-t-il à payer pour l'école ?",
        ]),
        ("CHECK_BALANCE", "pt", [
            "Verificar o saldo das propinas escolares",
            "Verificar minhas taxas municipais",
            "Quanto devo ao conselho municipal?",
            "Qual é o meu saldo de Harare City Council?",
            "Verificar o saldo da minha conta ZESA",
            "Quanto falta pagar na escola?",
        ]),
        ("CHECK_BALANCE", "de", [
            "Kontostand meiner Schulgebühren prüfen",
            "Meine Gemeindegebühren prüfen",
            "Wie viel schulde ich der Stadtverwaltung?",
            "Wie hoch ist mein Saldo bei Harare City Council?",
            "Meinen ZESA Stromzählerstand prüfen",
            "Wie viel muss ich noch für die Schule bezahlen?",
        ]),
        # PAY_SCHOOL_FEES
        ("PAY_SCHOOL_FEES", "sw", [
            "Lipa ada ya shule ya mtoto wangu",
            "Lipa ada ya NUST $200",
            "Nataka kulipa karo ya shule kwa EcoCash",
            "Lipa ada ya shule UZ kwa STU-2026-001",
            "Lipa ada ya shule kwa watoto wawili",
            "Lipa ada ya shule MSU",
        ]),
        ("PAY_SCHOOL_FEES", "fr", [
            "Payer les frais scolaires de mon enfant",
            "Payer les frais de NUST 200 dollars",
            "Je veux payer la scolarité via EcoCash",
            "Payer les frais universitaires UZ pour STU-2026-001",
            "Payer les frais de scolarité à Arundel School",
            "Payer les frais de scolarité MSU",
        ]),
        ("PAY_SCHOOL_FEES", "pt", [
            "Pagar as propinas escolares do meu filho",
            "Pagar propinas da NUST 200 dólares",
            "Quero pagar a escola com EcoCash",
            "Pagar taxas escolares UZ para STU-2026-001",
            "Pagar mensalidade escolar em Arundel School",
            "Pagar propinas da MSU",
        ]),
        ("PAY_SCHOOL_FEES", "de", [
            "Schulgebühren für mein Kind bezahlen",
            "NUST Studiengebühren 200 Dollar bezahlen",
            "Ich möchte das Schulgeld mit EcoCash bezahlen",
            "UZ Schulgebühren für STU-2026-001 bezahlen",
            "Schulgebühren an der Arundel School bezahlen",
            "MSU Gebühren bezahlen",
        ]),
        # PAY_COUNCIL_RATES
        ("PAY_COUNCIL_RATES", "sw", [
            "Lipa kodi ya baraza la mji",
            "Lipa baraza la Harare $50",
            "Lipa bili ya halmashauri ya Bulawayo",
            "Nataka kulipa kodi ya nyumba HCC-992014",
            "Lipa baraza la Mutare kwa EcoCash",
            "Lipa kodi ya manispaa ya Bindura",
        ]),
        ("PAY_COUNCIL_RATES", "fr", [
            "Payer les taxes du conseil municipal",
            "Payer la mairie de Harare 50 dollars",
            "Payer les taxes de Bulawayo City Council",
            "Je veux payer ma taxe foncière HCC-992014",
            "Payer la municipalité de Mutare par EcoCash",
            "Payer le conseil de Bindura",
        ]),
        ("PAY_COUNCIL_RATES", "pt", [
            "Pagar taxas da câmara municipal",
            "Pagar ao município de Harare 50 dólares",
            "Pagar impostos do conselho de Bulawayo",
            "Quero pagar a taxa de propriedade HCC-992014",
            "Pagar município de Mutare por EcoCash",
            "Pagar conselho municipal de Bindura",
        ]),
        ("PAY_COUNCIL_RATES", "de", [
            "Gemeindesteuern bezahlen",
            "Stadtverwaltung Harare 50 Dollar bezahlen",
            "Ratsgebühren für Bulawayo bezahlen",
            "Grundsteuer für Konto HCC-992014 bezahlen",
            "Gemeinde Mutare mit EcoCash bezahlen",
            "Stadtverwaltung Bindura bezahlen",
        ]),
        # PAY_ELECTRICITY
        ("PAY_ELECTRICITY", "sw", [
            "Nunua umeme wa ZESA wa $20",
            "Lipa umeme kwa mita 14253647586",
            "Nataka kununua tokeni ya umeme ya dola 30",
            "Lipa ZESA",
            "Nunua umeme wa ZESA",
        ]),
        ("PAY_ELECTRICITY", "fr", [
            "Acheter de l'électricité ZESA pour 20 dollars",
            "Payer l'électricité pour le compteur 14253647586",
            "Je veux acheter un jeton ZESA de 30 dollars",
            "Payer ZESA",
            "Acheter du courant ZESA",
        ]),
        ("PAY_ELECTRICITY", "pt", [
            "Comprar eletricidade ZESA no valor de 20 dólares",
            "Pagar energia elétrica para o contador 14253647586",
            "Quero comprar um token ZESA de 30 dólares",
            "Pagar ZESA",
            "Comprar energia da ZESA",
        ]),
        ("PAY_ELECTRICITY", "de", [
            "ZESA Strom im Wert von 20 Dollar kaufen",
            "Strom für Zähler 14253647586 bezahlen",
            "Ich möchte einen ZESA Stromtoken für 30 Dollar kaufen",
            "ZESA bezahlen",
            "Strom bei ZESA kaufen",
        ]),
        # PAY_WATER
        ("PAY_WATER", "sw", [
            "Lipa bili yangu ya maji",
            "Lipa maji ya Harare $25",
            "Lipa akaunti ya maji WTR-1002",
        ]),
        ("PAY_WATER", "fr", [
            "Payer ma facture d'eau",
            "Payer l'eau de Harare 25 dollars",
            "Régler mon compte d'eau WTR-1002",
        ]),
        ("PAY_WATER", "pt", [
            "Pagar minha conta de água",
            "Pagar água de Harare 25 dólares",
            "Liquidar conta de água WTR-1002",
        ]),
        ("PAY_WATER", "de", [
            "Meine Wasserrechnung bezahlen",
            "Harare Wasser 25 Dollar bezahlen",
            "Wasserkonto WTR-1002 begleichen",
        ]),
        # PAY_WIFI
        ("PAY_WIFI", "sw", [
            "Lipa bili yangu ya WiFi ya TelOne",
            "Lipa intaneti ya Liquid Home $40",
            "Lipa kifurushi cha ZOL WiFi",
        ]),
        ("PAY_WIFI", "fr", [
            "Payer mon abonnement WiFi TelOne",
            "Payer Internet Liquid Home 40 dollars",
            "Régler ma facture fibre ZOL",
        ]),
        ("PAY_WIFI", "pt", [
            "Pagar minha internet WiFi da TelOne",
            "Pagar fibra Liquid Home 40 dólares",
            "Pagar fatura WiFi da ZOL",
        ]),
        ("PAY_WIFI", "de", [
            "Meine TelOne WLAN Rechnung bezahlen",
            "Liquid Home Internet 40 Dollar bezahlen",
            "ZOL Glasfaser Rechnung begleichen",
        ]),
        # PAY_INSURANCE
        ("PAY_INSURANCE", "sw", [
            "Lipa bima yangu ya CIMAS",
            "Lipa sera ya Nyaradzo $25",
            "Lipa bima ya Moonlight au Doves",
        ]),
        ("PAY_INSURANCE", "fr", [
            "Payer mon assurance CIMAS",
            "Payer ma police Nyaradzo 25 dollars",
            "Régler mon assurance Moonlight ou Doves",
        ]),
        ("PAY_INSURANCE", "pt", [
            "Pagar meu seguro CIMAS",
            "Pagar minha apólice Nyaradzo 25 dólares",
            "Pagar seguro funerário Moonlight ou Doves",
        ]),
        ("PAY_INSURANCE", "de", [
            "Meine CIMAS Versicherung bezahlen",
            "Meine Nyaradzo Police 25 Dollar bezahlen",
            "Moonlight oder Doves Versicherung bezahlen",
        ]),
        # PAY_BUSINESS_INVOICE
        ("PAY_BUSINESS_INVOICE", "sw", [
            "Lipa ankara ya biashara INV-2026-881",
            "Lipa msambazaji TechServe Solutions",
        ]),
        ("PAY_BUSINESS_INVOICE", "fr", [
            "Payer la facture commerciale INV-2026-881",
            "Payer le fournisseur TechServe Solutions",
        ]),
        ("PAY_BUSINESS_INVOICE", "pt", [
            "Pagar fatura comercial INV-2026-881",
            "Pagar ao fornecedor TechServe Solutions",
        ]),
        ("PAY_BUSINESS_INVOICE", "de", [
            "Geschäftsrechnung INV-2026-881 bezahlen",
            "Lieferanten TechServe Solutions bezahlen",
        ]),
        # LIST_BILLERS
        ("LIST_BILLERS", "sw", [
            "Orodhesha shule zote ninazoweza kulipa",
            "Ni mabaraza gani ya miji yanayopatikana?",
            "Onyesha kampuni za bima na WiFi",
        ]),
        ("LIST_BILLERS", "fr", [
            "Lister toutes les écoles que je peux payer",
            "Quelles municipalités sont disponibles ?",
            "Afficher les fournisseurs WiFi et assurance",
        ]),
        ("LIST_BILLERS", "pt", [
            "Listar todas as escolas que posso pagar",
            "Quais conselhos municipais estão disponíveis?",
            "Mostrar operadoras de WiFi e seguradoras",
        ]),
        ("LIST_BILLERS", "de", [
            "Alle verfügbaren Schulen auflisten",
            "Welche Stadtverwaltungen kann ich bezahlen?",
            "Welche WLAN und Versicherungsanbieter gibt es?",
        ]),
        # VIEW_TRANSACTIONS
        ("VIEW_TRANSACTIONS", "sw", [
            "Onyesha miamala yangu mitano ya mwisho",
            "Onyesha historia yangu ya malipo",
            "Nililipa nini hivi karibuni?",
        ]),
        ("VIEW_TRANSACTIONS", "fr", [
            "Afficher mes cinq dernières transactions",
            "Voir mon historique de paiements",
            "Qu'ai-je payé récemment ?",
        ]),
        ("VIEW_TRANSACTIONS", "pt", [
            "Mostrar minhas últimas cinco transações",
            "Ver meu histórico de pagamentos",
            "O que paguei recentemente?",
        ]),
        ("VIEW_TRANSACTIONS", "de", [
            "Zeige meine letzten fünf Transaktionen",
            "Meinen Zahlungsverlauf anzeigen",
            "Was habe ich kürzlich bezahlt?",
        ]),
        # GET_RECEIPT
        ("GET_RECEIPT", "sw", [
            "Nipatie risiti yangu ya mwisho",
            "Pakua risiti yangu ya malipo",
            "Onyesha uthibitisho wa malipo ya Nyaradzo",
        ]),
        ("GET_RECEIPT", "fr", [
            "Obtenir mon dernier reçu",
            "Télécharger mon reçu de paiement",
            "Afficher le reçu de Nyaradzo",
        ]),
        ("GET_RECEIPT", "pt", [
            "Obter meu último recibo",
            "Baixar meu recibo de pagamento",
            "Mostrar recibo da Nyaradzo",
        ]),
        ("GET_RECEIPT", "de", [
            "Meine letzte Quittung abrufen",
            "Zahlungsbeleg herunterladen",
            "Quittung für Nyaradzo anzeigen",
        ]),
        # SCHEDULE_REMINDER
        ("SCHEDULE_REMINDER", "sw", [
            "Nikumbushe kulipa kodi ya baraza mwezi ujao",
            "Weka ukumbusho wa ada ya shule mwezi ujao",
        ]),
        ("SCHEDULE_REMINDER", "fr", [
            "Rappelle-moi de payer les taxes le mois prochain",
            "Programmer un rappel pour les frais scolaires demain",
        ]),
        ("SCHEDULE_REMINDER", "pt", [
            "Lembre-me de pagar as taxas no próximo mês",
            "Agendar lembrete para propinas escolares amanhã",
        ]),
        ("SCHEDULE_REMINDER", "de", [
            "Erinnere mich nächsten Monat die Gemeindesteuern zu bezahlen",
            "Zahlungserinnerung für Schulgebühren morgen planen",
        ]),
        # VIEW_REMINDERS
        ("VIEW_REMINDERS", "sw", [
            "Onyesha vikumbusho vyangu",
            "Nina vikumbusho gani vilivyopangwa?",
        ]),
        ("VIEW_REMINDERS", "fr", [
            "Afficher mes rappels programmés",
            "Quels sont mes rappels de paiement ?",
        ]),
        ("VIEW_REMINDERS", "pt", [
            "Mostrar meus lembretes agendados",
            "Quais são os meus lembretes de pagamento?",
        ]),
        ("VIEW_REMINDERS", "de", [
            "Meine geplanten Erinnerungen anzeigen",
            "Welche Zahlungserinnerungen habe ich?",
        ]),
        # VIEW_OUTSTANDING_BILLS
        ("VIEW_OUTSTANDING_BILLS", "sw", [
            "Nionyeshe bili zangu zote ambazo hazijalipwa",
            "Nina bili zipi ambazo sijamaliza kulipa?",
        ]),
        ("VIEW_OUTSTANDING_BILLS", "fr", [
            "Afficher toutes mes factures impayées",
            "Quelles sont toutes mes factures en attente ?",
        ]),
        ("VIEW_OUTSTANDING_BILLS", "pt", [
            "Mostrar todas as minhas contas pendentes",
            "Quais são todas as minhas faturas em aberto?",
        ]),
        ("VIEW_OUTSTANDING_BILLS", "de", [
            "Alle meine offenen Rechnungen anzeigen",
            "Welche unbezahlten Rechnungen habe ich?",
        ]),
        # CANCEL_PAYMENT_REQUEST
        ("CANCEL_PAYMENT_REQUEST", "sw", [
            "Ghairi ombi hili la malipo",
            "Simamisha malipo haya sasa",
        ]),
        ("CANCEL_PAYMENT_REQUEST", "fr", [
            "Annuler cette demande de paiement",
            "Annuler le paiement en cours",
        ]),
        ("CANCEL_PAYMENT_REQUEST", "pt", [
            "Cancelar este pedido de pagamento",
            "Cancelar o pagamento pendente",
        ]),
        ("CANCEL_PAYMENT_REQUEST", "de", [
            "Diese Zahlungsanforderung abbrechen",
            "Ausstehende Zahlung stornieren",
        ]),
        # PAY_PARTIAL_AMOUNT
        ("PAY_PARTIAL_AMOUNT", "sw", [
            "Lipa dola 50 pekee",
            "Lipa $100 kuelekea ada yangu ya shule",
        ]),
        ("PAY_PARTIAL_AMOUNT", "fr", [
            "Payer 50 dollars seulement",
            "Payer 100 dollars pour mes frais scolaires",
        ]),
        ("PAY_PARTIAL_AMOUNT", "pt", [
            "Pagar apenas 50 dólares",
            "Pagar 100 dólares para as propinas escolares",
        ]),
        ("PAY_PARTIAL_AMOUNT", "de", [
            "Nur 50 Dollar bezahlen",
            "100 Dollar auf meine Schulgebühren anzahlen",
        ]),
        # PAY_FULL_AMOUNT
        ("PAY_FULL_AMOUNT", "sw", [
            "Lipa bili zangu zote kikamilifu",
            "Lipa kiasi chote sasa",
        ]),
        ("PAY_FULL_AMOUNT", "fr", [
            "Payer toutes mes factures en totalité",
            "Régler le montant total maintenant",
        ]),
        ("PAY_FULL_AMOUNT", "pt", [
            "Pagar todas as minhas contas por completo",
            "Liquidar o valor total agora",
        ]),
        ("PAY_FULL_AMOUNT", "de", [
            "Alle offenen Rechnungen vollständig bezahlen",
            "Den gesamten Betrag jetzt begleichen",
        ]),
        # CHECK_PAYMENT_STATUS
        ("CHECK_PAYMENT_STATUS", "sw", [
            "Angalia hali ya muamala SHN-20261218-001",
            "Je, malipo yangu yamefanikiwa?",
        ]),
        ("CHECK_PAYMENT_STATUS", "fr", [
            "Vérifier le statut de la transaction SHN-20261218-001",
            "Mon paiement a-t-il réussi ?",
        ]),
        ("CHECK_PAYMENT_STATUS", "pt", [
            "Verificar o status da transação SHN-20261218-001",
            "Meu pagamento foi aprovado?",
        ]),
        ("CHECK_PAYMENT_STATUS", "de", [
            "Status der Transaktion SHN-20261218-001 prüfen",
            "Wurde meine Zahlung erfolgreich ausgeführt?",
        ]),
    ]


def generate_dataset(output_dir: Path | None = None) -> dict[str, Any]:
    """Generate versioned synthetic JSONL dataset and return metadata summary."""
    target_dir = output_dir or (Path(__file__).resolve().parent / "synthetic")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_file = target_dir / f"shawn_intents_{DATASET_VERSION}.jsonl"

    records: list[dict[str, Any]] = []
    for intent, language, utterances in _build_templates():
        for idx, text in enumerate(utterances, start=1):
            records.append(
                {
                    "id": f"syn-{intent.lower()}-{language}-{idx:03d}",
                    "text": text,
                    "intent": intent,
                    "language": language,
                    "source_type": "synthetic",
                    "is_synthetic": True,
                    "dataset_version": DATASET_VERSION,
                }
            )

    payload_bytes = "\n".join(json.dumps(r, ensure_ascii=False) for r in records).encode("utf-8") + b"\n"
    out_file.write_bytes(payload_bytes)
    checksum = hashlib.sha256(payload_bytes).hexdigest()

    manifest = {
        "dataset_name": "shawn_multilingual_payment_intents",
        "version_tag": DATASET_VERSION,
        "source_type": "synthetic",
        "is_synthetic": True,
        "languages": ["en", "sn", "nd", "sw", "fr", "pt", "de"],
        "intents": CANONICAL_INTENTS,
        "sample_count": len(records),
        "file_path": str(out_file),
        "checksum_sha256": checksum,
    }
    (target_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    summary = generate_dataset()
    print(json.dumps(summary, indent=2))
