"""
Company ATS and target configurations.
Allows decoupling board IDs and provider endpoints from scraper logic.
"""

COMPANIES = {
    "Freshworks": {
        "provider": "smartrecruiters", "board": "freshworks",
        "source": "Freshworks SmartRecruiters",
        "apply_template": "https://jobs.smartrecruiters.com/Freshworks/{id}",
    },
    "ServiceNow": {
        "provider": "smartrecruiters", "board": "servicenow",
        "source": "ServiceNow Careers",
        "apply_template": "https://careers.servicenow.com/jobs/{id}",
        "options": {
            "country": "in", "limit": 50, "max_results": 200,
            "queries": ["software", "engineer", "developer", "backend", "frontend", "cloud", "qa", "full stack"],
        },
    },
    # Greenhouse boards (Active & Verified)
    "Groww": {
        "provider": "greenhouse",
        "board": "groww",
    },
    "Razorpay": {
        "provider": "greenhouse",
        "board": "razorpaysoftwareprivatelimited",
        "india_only": True,
    },
    "Rubrik": {
        "provider": "greenhouse",
        "board": "rubrik",
        "india_only": True,   # Global board — pre-filter to India offices only
    },
    "Zenoti": {
        "provider": "greenhouse",
        "board": "zenoti",
        "india_only": True,
    },
    "HighRadius": {
        "provider": "greenhouse",
        "board": "highradius",
        "india_only": True,
    },
    "Harness": {
        "provider": "greenhouse",
        "board": "harnessinc",
        "india_only": True,
    },
    "InMobi": {
        "provider": "greenhouse",
        "board": "inmobi",
        "india_only": True,
    },
    "Glance": {
        "provider": "greenhouse",
        "board": "glance",
        "india_only": True,
    },
    "Sprinklr": {
        "provider": "workday",
        "host": "https://sprinklr.wd1.myworkdayjobs.com",
        "tenant": "sprinklr",
        "site": "careers",
        "search_queries": ["software", "engineer", "developer", "backend", "frontend", "full stack", "devops"]
    },
    "BrowserStack": {
        "provider": "workday",
        "host": "https://browserstack.wd3.myworkdayjobs.com",
        "tenant": "browserstack",
        "site": "External",
        "search_queries": ["software", "engineer", "developer", "backend", "frontend", "full stack", "sdet"]
    },

    # Lever boards (Active & Verified)
    "CRED": {
        "provider": "lever",
        "board": "cred",
    },
    "Paytm": {
        "provider": "lever",
        "board": "paytm",
    },
    "Meesho": {
        "provider": "lever",
        "board": "meesho",
    },
    "FiMoney": {
        "provider": "lever",
        "board": "epifi",
    },

    # Kula ATS portals (Active & Verified)
    "Slice": {
        "provider": "kula",
        "board": "slice",
    },
    "Acko": {
        "provider": "kula",
        "board": "acko",
    },

    # Workday portals (Active & Verified)
    "Walmart": {
        "provider": "workday",
        "host": "https://walmart.wd504.myworkdayjobs.com",
        "tenant": "walmart",
        "site": "WalmartExternal",
        "country_facets": ["bc33aa3152ec42d4995f4791a106ed09"],  # India country facet in Walmart Workday
        "search_queries": [
            "software engineer",
            "software development engineer",
            "backend",
            "frontend",
            "full stack"
        ]
    },
    "Nvidia": {
        "provider": "workday",
        "host": "https://nvidia.wd5.myworkdayjobs.com",
        "tenant": "nvidia",
        "site": "NVIDIAExternalCareerSite",
        "country_facets": [],
        "search_queries": ["software engineer", "software developer", "backend", "systems engineer", "devops"]
    },
    "Salesforce": {
        "provider": "workday",
        "host": "https://salesforce.wd12.myworkdayjobs.com",
        "tenant": "salesforce",
        "site": "External_Career_Site",
        "facet_param": "CF_-_REC_-_LRV_-_Job_Posting_Anchor_-_Country_from_Job_Posting_Location_Extended",
        "country_facets": ["c4f78be1a8f14da0ab49ce1162348a5e"],  # India country facet in Salesforce Workday
        "search_queries": [
            "software engineer",
            "software development engineer",
            "software developer",
            "backend",
            "frontend",
            "full stack",
            "developer",
            "devops",
            "sdet"
        ]
    },
    "Stripe": {
        "provider": "greenhouse",
        "board": "stripe",
        "india_only": True,
    },
    "Databricks": {
        "provider": "greenhouse",
        "board": "databricks",
        "india_only": True,
    },
    "Intel": {
        "provider": "workday",
        "host": "https://intel.wd1.myworkdayjobs.com",
        "tenant": "intel",
        "site": "External",
        "search_queries": [
            "software engineer India",
            "software development engineer India",
            "software developer India",
            "full stack India",
            "backend India",
            "frontend India",
            "system software India",
            "firmware India",
            "cloud India"
        ]
    },
    "Workday": {
        "provider": "workday",
        "host": "https://workday.wd5.myworkdayjobs.com",
        "tenant": "workday",
        "site": "Workday",
        "facet_param": "Location_Country",
        "country_facets": ["c4f78be1a8f14da0ab49ce1162348a5e"],  # India country facet in Workday
        "search_queries": [
            "software engineer",
            "software development engineer",
            "software developer",
            "backend",
            "frontend",
            "full stack",
            "developer",
            "devops"
        ]
    },
    "Twilio": {
        "provider": "greenhouse",
        "board": "twilio",
        "india_only": True,
    },
    "Visa": {
        "provider": "workday",
        "host": "https://visa.wd5.myworkdayjobs.com",
        "tenant": "visa",
        "site": "Visa",
        "search_queries": [
            "software engineer",
            "software development engineer",
            "software developer",
            "backend",
            "frontend",
            "full stack",
            "developer",
            "data engineer",
            "ai engineer",
            "devops"
        ]
    },
    "Mastercard": {
        "provider": "workday",
        "host": "https://mastercard.wd1.myworkdayjobs.com",
        "tenant": "mastercard",
        "site": "CorporateCareers",
        "search_queries": [
            "software engineer",
            "software development engineer",
            "software developer",
            "backend",
            "frontend",
            "full stack",
            "developer",
            "data engineer",
            "ai engineer",
            "devops"
        ]
    },
    "MongoDB": {
        "provider": "greenhouse",
        "board": "mongodb",
        "india_only": True,
    },
    "Postman": {
        "provider": "workday",
        "host": "https://postman.wd108.myworkdayjobs.com",
        "tenant": "postman",
        "site": "careers",
        "search_queries": [
            "software engineer",
            "software developer",
            "backend",
            "frontend",
            "full stack",
            "platform",
            "devops",
            "India"
        ]
    },
    "Samsung R&D": {
        "provider": "workday",
        "host": "https://sec.wd3.myworkdayjobs.com",
        "tenant": "sec",
        "site": "Samsung_Careers",
        "search_queries": [
            "software engineer India",
            "software developer India",
            "backend India",
            "frontend India",
            "android India",
            "devops India",
            "India"
        ]
    },
    # SAP SuccessFactors portals (Active & Verified)
    "Wipro": {
        "provider": "successfactors",
        "host": "https://careers.wipro.com",
        "location": "India",
    },
    "HCLTech": {
        "provider": "successfactors",
        "host": "https://careers.hcltech.com",
        "location": "",
        "facet_filters": {"custCountryRegion": ["India"]},
    },
    # LinkedIn Guest Jobs API targets (India)
    "OYO": {
        "provider": "linkedin_guest",
        "match_tokens": ["oyo"],
    },
    "NoBroker": {
        "provider": "linkedin_guest",
        "match_tokens": ["nobroker"],
    },
    "MakeMyTrip": {
        "provider": "linkedin_guest",
        "match_tokens": ["makemytrip"],
    },
    "Practo": {
        "provider": "linkedin_guest",
        "match_tokens": ["practo"],
    }
}



# One row per public board. Only the first group also accepts India office roles.
STARTUP_BOARDS = {
    "Plane": ("ashby", "plane", "INDIA_OR_REMOTE"),
    "Sarvam": ("ashby", "sarvam", "INDIA_OR_REMOTE"),
    "Bolna": ("ashby", "bolna", "INDIA_OR_REMOTE"),
    "SpotDraft": ("ashby", "spotdraft", "INDIA_OR_REMOTE"),
    "Meraki Labs": ("ashby", "Meraki-Labs", "INDIA_OR_REMOTE"),
    "Fam": ("lever", "fampay", "INDIA_OR_REMOTE"),
    "Gushwork": ("lever", "gushwork", "INDIA_OR_REMOTE"),
    "Hevo Data": ("lever", "hevodata", "INDIA_OR_REMOTE"),
    "Mindtickle": ("lever", "mindtickle", "INDIA_OR_REMOTE"),
    "Pocket FM": ("lever", "pocketfm", "INDIA_OR_REMOTE"),
    "Zeta": ("lever", "zeta", "INDIA_OR_REMOTE"),
    "HackerRank": ("greenhouse", "hackerrank", "INDIA_OR_REMOTE"),
    "Atlan": ("ashby", "atlan", "REMOTE_FROM_INDIA"),
    "SigNoz": ("ashby", "signoz", "REMOTE_FROM_INDIA"),
    "Sardine": ("ashby", "sardine", "REMOTE_FROM_INDIA"),
    "Secfix": ("ashby", "secfix", "REMOTE_FROM_INDIA"),
    "FirstWork": ("ashby", "firstwork", "REMOTE_FROM_INDIA"),
    "Apollo.io": ("ashby", "apollo", "REMOTE_FROM_INDIA"),
    "Oscilar": ("ashby", "oscilar", "REMOTE_FROM_INDIA"),
    "Level AI": ("ashby", "Level-AI", "REMOTE_FROM_INDIA"),
    "ElevenLabs": ("ashby", "elevenlabs", "REMOTE_FROM_INDIA"),
    "BJAK": ("ashby", "bjakcareer", "REMOTE_FROM_INDIA"),
    "Axelera AI": ("ashby", "axelera", "REMOTE_FROM_INDIA"),
    "Kong": ("ashby", "kong", "REMOTE_FROM_INDIA"),
    "ClickHouse": ("ashby", "clickhouse", "REMOTE_FROM_INDIA"),
    "Loopio": ("ashby", "loopio", "REMOTE_FROM_INDIA"),
    "qlub": ("ashby", "qlub", "REMOTE_FROM_INDIA"),
    "Outmarket": ("ashby", "outmarket", "REMOTE_FROM_INDIA"),
    "Freehand": ("ashby", "freehand", "REMOTE_FROM_INDIA"),
    "Playpower Labs": ("ashby", "playpowerlabs", "REMOTE_FROM_INDIA"),
    "Kantiv": ("ashby", "kantiv", "REMOTE_FROM_INDIA"),
    "Bidgely": ("ashby", "bidgely-inc", "REMOTE_FROM_INDIA"),
    "OpenObserve": ("ashby", "openobserve-careers", "REMOTE_FROM_INDIA"),
    "Quadric": ("ashby", "quadric", "REMOTE_FROM_INDIA"),
    "Temporal": ("ashby", "temporal", "REMOTE_FROM_INDIA"),
    "Sprinto": ("lever", "Sprinto", "REMOTE_FROM_INDIA"),
    "Onehouse": ("lever", "Onehouse", "REMOTE_FROM_INDIA"),
    "JumpCloud": ("lever", "jumpcloud", "REMOTE_FROM_INDIA"),
    "HighLevel": ("lever", "gohighlevel", "REMOTE_FROM_INDIA"),
    "Drivetrain": ("lever", "drivetrain", "REMOTE_FROM_INDIA"),
    "Chainguard": ("greenhouse", "chainguard", "REMOTE_FROM_INDIA"),
    "AlphaSense": ("greenhouse", "alphasenseindia", "REMOTE_FROM_INDIA"),
    "Dscout": ("greenhouse", "dscout", "REMOTE_FROM_INDIA"),
    "YipitData": ("greenhouse", "yipitdata", "REMOTE_FROM_INDIA"),
    "Karat": ("greenhouse", "karat", "REMOTE_FROM_INDIA"),
    "Gather AI": ("greenhouse", "gatherai", "REMOTE_FROM_INDIA"),
    "FourKites": ("greenhouse", "fourkites", "REMOTE_FROM_INDIA"),
    "ShipBob": ("greenhouse", "shipbobinc", "REMOTE_FROM_INDIA"),
    "StarTree": ("greenhouse", "startree", "REMOTE_FROM_INDIA"),
    "EnCharge AI": ("greenhouse", "enchargeai36", "REMOTE_FROM_INDIA"),

    # Batch 2: India internships/fresher openings, then remote-from-India boards.
    "Atlys": ("ashby", "atlys", "INDIA_OR_REMOTE"),
    "Human Archive": ("ashby", "humanarchive", "INDIA_OR_REMOTE"),
    "Reo.Dev": ("ashby", "reo-dev", "INDIA_OR_REMOTE"),
    "Interview Kickstart": ("ashby", "interview-kickstart", "INDIA_OR_REMOTE"),
    "CynLr": ("ashby", "cynlr", "INDIA_OR_REMOTE"),
    "Certa": ("ashby", "certa", "INDIA_OR_REMOTE"),
    "Airbound": ("ashby", "airbound", "INDIA_OR_REMOTE"),
    "SPAN": ("ashby", "span", "INDIA_OR_REMOTE"),
    "Wayground": ("lever", "Wayground", "INDIA_OR_REMOTE"),
    "Stable Money": ("lever", "stable-money1", "INDIA_OR_REMOTE"),
    "Dozee": ("lever", "dozee", "INDIA_OR_REMOTE"),
    "CloudSEK": ("greenhouse", "cloudsek", "INDIA_OR_REMOTE"),
    "Enterpret": ("greenhouse", "enterpret", "INDIA_OR_REMOTE"),
    "Prodigal": ("greenhouse", "prodigal", "INDIA_OR_REMOTE"),
    "Forma.ai": ("greenhouse", "formaaiinc3", "INDIA_OR_REMOTE"),
    "Instawork": ("greenhouse", "instawork", "INDIA_OR_REMOTE"),
    "Karya": ("greenhouse", "karya", "INDIA_OR_REMOTE"),
    "CertifyOS": ("ashby", "certifyos", "REMOTE_FROM_INDIA"),
    "Commure": ("ashby", "commure", "REMOTE_FROM_INDIA"),
    "Ema": ("ashby", "ema", "REMOTE_FROM_INDIA"),
    "Clipbook": ("ashby", "clipbook", "REMOTE_FROM_INDIA"),
    "Diagrid": ("ashby", "Diagrid", "REMOTE_FROM_INDIA"),
    "Saaf AI": ("ashby", "ahl-saafai", "REMOTE_FROM_INDIA"),
    "Masabi": ("ashby", "masabi", "REMOTE_FROM_INDIA"),
    "Hopper": ("ashby", "hopper", "REMOTE_FROM_INDIA"),
    "Symmetry": ("ashby", "symmetry", "REMOTE_FROM_INDIA"),
    "Statisfy": ("ashby", "statisfy", "REMOTE_FROM_INDIA"),
    "DehazeLabs": ("ashby", "DehazeLabs", "REMOTE_FROM_INDIA"),
    "Interface.ai": ("ashby", "interface-ai", "REMOTE_FROM_INDIA"),
    "Abnormal AI": ("ashby", "Abnormal.ai", "REMOTE_FROM_INDIA"),
    "Singular": ("ashby", "singular", "REMOTE_FROM_INDIA"),
    "Juniper Square": ("ashby", "junipersquare", "REMOTE_FROM_INDIA"),
    "Deepgram": ("ashby", "deepgram", "REMOTE_FROM_INDIA"),
    "Acceldata": ("lever", "acceldata", "REMOTE_FROM_INDIA"),
    "Zimperium": ("lever", "zimperium", "REMOTE_FROM_INDIA"),
    "Portcast": ("lever", "portcast", "REMOTE_FROM_INDIA"),
    "Netomi": ("lever", "netomi", "REMOTE_FROM_INDIA"),
    "Mapsted": ("lever", "mapsted", "REMOTE_FROM_INDIA"),
    "Kayzen": ("greenhouse", "kayzen", "REMOTE_FROM_INDIA"),
    "Epic Kids": ("greenhouse", "epickids", "REMOTE_FROM_INDIA"),
    "Jumio": ("greenhouse", "jumio", "REMOTE_FROM_INDIA"),
    "Particle41": ("greenhouse", "particle41llc", "REMOTE_FROM_INDIA"),
    "GRVT": ("ashby", "grvt", "REMOTE_FROM_INDIA"),
    "Tessera Labs": ("ashby", "tessera-labs", "REMOTE_FROM_INDIA"),
    "LiteLLM": ("ashby", "litellm", "REMOTE_FROM_INDIA"),
    "Wand AI": ("ashby", "wand-ai", "REMOTE_FROM_INDIA"),
    "Korza": ("ashby", "korza", "REMOTE_FROM_INDIA"),
    "DualEntry": ("ashby", "dualentry", "REMOTE_FROM_INDIA"),
    "Alpaca": ("greenhouse", "alpaca", "REMOTE_FROM_INDIA"),
    "MinIO": ("greenhouse", "minio", "REMOTE_FROM_INDIA"),
}

def company_key(name):
    return "".join(c for c in name.casefold() if c.isalnum())


_names = {company_key(name) for name in COMPANIES}
_boards = {(cfg["provider"], cfg["board"].casefold()) for cfg in COMPANIES.values() if cfg.get("board")}
for name, (provider, board, geography) in STARTUP_BOARDS.items():
    key = (provider, board.casefold())
    if company_key(name) in _names or key in _boards:
        raise ValueError(f"Duplicate company or board: {name} ({provider}/{board})")
    _names.add(company_key(name))
    _boards.add(key)
    COMPANIES[name] = {
        "provider": provider, "board": board, "geography": geography,
        "domain": "Startups", "tags": ["startup"],
    }
