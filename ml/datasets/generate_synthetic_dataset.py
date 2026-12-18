"""Synthetic multilingual payment intent dataset generator (English, Shona, Ndebele).

All generated records are explicitly labelled `source_type="synthetic"` and `is_synthetic=True`.
Never confuse synthetic evaluation results with live real-world production accuracy.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


DATASET_VERSION = "v1.0.0-synthetic"

# All 14 canonical payment intents + clarification/confirmation/greeting support
CANONICAL_INTENTS = [
    "CHECK_BALANCE",
    "PAY_SCHOOL_FEES",
    "PAY_COUNCIL_RATES",
    "PAY_ELECTRICITY",
    "PAY_WATER",
    "PAY_BUSINESS_INVOICE",
    "VIEW_TRANSACTIONS",
    "GET_RECEIPT",
    "SCHEDULE_REMINDER",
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
            "Ndinokwereta kanzuru marii?",
            "Tarisa bharansi yekanzuru yemusha wangu",
            "Mari yechikoro yaTendai yasara yakawanda sei?",
            "Ndiudze chikwereti changu cheHarare City Council",
            "Tarisa mari yemvura yasara",
            "Ndinoda kuziva kuti chikwereti changu chakadii",
        ]),
        ("CHECK_BALANCE", "nd", [
            "Ngikweleda malini ekhansilini?",
            "Hlola ibhalansi yemali yesikolo somntwana wami",
            "Kusale malini ezindlekweni zesikolo?",
            "Ngitshela ukuthi ngikweleda malini kumasipala",
            "Hlola isikwelede sami seHarare City Council",
            "Imali yamanzi eseleyo yimalini?",
            "Ngifuna ukwazi ibhalansi yami yesikolo",
            "Ngikweleda malini ngekhansili?",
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
            "Bhadhara mari yechikoro yemwana wangu",
            "Ndinoda kubhadhara mari yechikoro yevana vaviri",
            "Bhadhara fizi yaTendai kuSt. George's College",
            "Bhadhara madhora 150 emari yechikoro neEcoCash",
            "Ndibhadharirewo mari yechikoro yemwana",
            "Ndinoda kubhadhara chikoro chaRutendo",
            "Bhadhara mari yechikoro neZiG",
            "Ndibhadharire fizi yevana vangu kuchikoro",
        ]),
        ("PAY_SCHOOL_FEES", "nd", [
            "Bhadala imali yesikolo somntwana wami",
            "Ngifuna ukubhadala imbadalo yesikolo yabantwana ababili",
            "Bhadala amafizi kaTendai eSt. George's College",
            "Bhadala amadola angu 150 esikolo ngeEcoCash",
            "Ngibhadalele imali yesikolo somntwana",
            "Ngifuna ukubhadala isikolo sikaRutendo",
            "Bhadala imbadalo yesikolo ngeZiG",
            "Ngicela ukubhadala amafizi esikolo",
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
        ]),
        ("PAY_COUNCIL_RATES", "nd", [
            "Bhadala imithelo yekhansili",
            "Ngifuna ukubhadala amafizi ekhansili yeHarare",
            "Bhadala irayithi yekhansili ku-akhawunti HCC-992014",
            "Bhadala amadola angu 80 omthelo wendlu",
            "Ngibhadalele imali yekhansili",
            "Bhadala isikwelede sekansili ngeEcoCash",
            "Ngifuna ukubhadala irayithi yendlu yami",
            "Bhadala imithelo yeBulawayo City Council",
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
            "Bhadhara magetsi pamita 14253647586",
            "Tenga maunits emagetsi e50 ZiG",
            "Nditengerewo token yemagetsi neEcoCash",
            "Isa magetsi pamita yangu",
            "Ndinoda magetsi eZETDC emadhora 15",
            "Tenga magetsi emadhora 25",
        ]),
        ("PAY_ELECTRICITY", "nd", [
            "Thenga ugesi weZESA wamadola angu 20",
            "Ngifuna ukuthenga ugesi we$30",
            "Bhadala ugesi kumitha 14253647586",
            "Thenga ama-units kagesi we 50 ZiG",
            "Ngithengele itokheni kagesi ngeEcoCash",
            "Faka ugesi kumitha yami",
            "Ngifuna ugesi weZETDC wamadola angu 15",
            "Thenga ugesi wamadola angu 25",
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
        ]),
        ("PAY_BUSINESS_INVOICE", "nd", [
            "Bhadala i-invoyisi yebhizinisi INV-2026-881",
            "Bhadala umthengisi TechServe Solutions",
            "Bhadala ibhili lenkampani yamadola angu 320",
            "Ngifuna ukubhadala i-invoyisi yeZimNet Fiber",
            "Bhadala i-invoyisi yomthengisi",
            "Bhadala imali yomthengisi ngebhanga",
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
        ]),
        ("VIEW_TRANSACTIONS", "nd", [
            "Ngikhombise ukubhadala kwami okuhlanu okwedlule",
            "Ngibone umlando wokubhadala kwami",
            "Yikuphi ukubhadala engikwenzile kamuva?",
            "Khombisa ama-transactions ami alenyanga",
            "Ngikhombise imali engiyibhadalile",
            "Bonisa uhlu lokubhadala kwami",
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
        ]),
        ("GET_RECEIPT", "nd", [
            "Ngiphe irisithi yokubhadala kwami kokugcina",
            "Thumela irisithi ye-transaction SHN-20261218-001",
            "Ngifuna ubufakazi bokubhadala",
            "Khombisa irisithi yetokheni kagesi",
            "Ngicela irisithi yemali yesikolo",
            "Ngithola njani irisithi yekhansili?",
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
        ]),
        ("SCHEDULE_REMINDER", "nd", [
            "Ngikhumbuze ukubhadala irayithi ngenyanga ezayo",
            "Beka isikhumbuzo semali yesikolo ngoMasingana 10",
            "Ngikhumbuze nyanga zonke ukubhadala amanzi",
            "Ngikhumbuze ngeviki elizayo ukuthenga ugesi",
            "Yenza isikhumbuzo sokubhadala ikhansili",
            "Ngibekele i-reminder yokubhadala isikolo",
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
            "Ndeapi mabhiri andinofanira kubhadhara?",
            "Ratidza zvikwereti zvose zviripo",
            "Ndeipi mari inoda kubhadharwa mwedzi uno?",
            "Ndiratidze mabhiri echikoro neekanzuru asara",
            "Chii chasara kubhadharwa?",
        ]),
        ("VIEW_OUTSTANDING_BILLS", "nd", [
            "Ngikhombise zonke izikwelede zami ezingabhadalwanga",
            "Yiziphi izikwelede okumele ngizibhadale?",
            "Bonisa wonke amabhili ami angakabhadalwa",
            "Yini okumele ibhadalwe kulenyanga?",
            "Ngikhombise amabhili esikolo lawekhansili asele",
            "Kukhona yini izikwelede ezisele?",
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
        ]),
        ("CANCEL_PAYMENT_REQUEST", "nd", [
            "Khansela leso sicelo sokubhadala",
            "Yekela, ungabhadali lelo bhili",
            "Misa ukubhadala lokhu",
            "Khansela ukubhadala kwami kwamanje",
            "Susa isicelo sokubhadala",
            "Ungaqhubeki ngokubhadala",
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
            "Bhadhara madhora 100 kuchikamu chemari yechikoro",
            "Bhadhara $50 chete pachikwereti chekanzuru",
            "Ndinoda kubhadhara chidimbu chemadhora 75",
            "Bhadhara hafu yemari yasara",
            "Isa $40 pamutero wekanzuru izvozvi",
            "Ndinoda kubhadhara chikamu che$100 chete",
        ]),
        ("PAY_PARTIAL_AMOUNT", "nd", [
            "Bhadala amadola angu 100 enxenyeni yemali yesikolo",
            "Bhadala u-$50 kuphela esikweledeni sekhansili",
            "Ngifuna ukubhadala ingxenye yamadola angu 75",
            "Bhadala uhhafu wemali eseleyo",
            "Faka u-$40 emithelweni yekhansili khathesi",
            "Ngifuna ukubhadala u-$100 kuphela kwesikwelede",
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
        ]),
        ("PAY_FULL_AMOUNT", "nd", [
            "Bhadala wonke amabhili ami asele",
            "Bhadala imali yonke khathesi",
            "Qeda sonke isikwelede semali yesikolo",
            "Bhadala zonke izikwelede ngokugcwele",
            "Sula wonke amabhili angakabhadalwa",
            "Bhadala yonke imali yekhansili",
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
        ]),
        ("CHECK_PAYMENT_STATUS", "nd", [
            "Hlola ukuthi ukubhadala kwami SHN-20261218-001 kuphumelele yini",
            "Imali yesikolo engiyibhadalile isifikile yini?",
            "Siyini isimo sokubhadala kwami kokugcina?",
            "Ukubhadala kwami kweEcoCash kusasebenza yini?",
            "Landelela i-reference yokubhadala SHN-99210",
            "Hlola ukuthi ukubhadala kuphumelele noma kwehlulekile",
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
        "languages": ["en", "sn", "nd"],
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
