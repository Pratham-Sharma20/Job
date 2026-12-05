"""
Company ATS and target configurations.
Allows decoupling board IDs and provider endpoints from scraper logic.
"""

COMPANIES = {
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
    # LinkedIn Guest Jobs API targets (India)
    "TCS": {
        "provider": "linkedin_guest",
        "match_tokens": ["tata consultancy services", "tcs"],
    },
    "Infosys": {
        "provider": "linkedin_guest",
        "match_tokens": ["infosys"],
    },
    "Wipro": {
        "provider": "linkedin_guest",
        "match_tokens": ["wipro"],
    },
    "Accenture": {
        "provider": "linkedin_guest",
        "match_tokens": ["accenture"],
    },
    "Capgemini": {
        "provider": "linkedin_guest",
        "match_tokens": ["capgemini"],
    },
    "HCLTech": {
        "provider": "linkedin_guest",
        "match_tokens": ["hcltech", "hcl technologies", "hcl"],
    },
    "LTIMindtree": {
        "provider": "linkedin_guest",
        "match_tokens": ["ltimindtree", "l&t infotech", "mindtree"],
    },
    "Tech Mahindra": {
        "provider": "linkedin_guest",
        "match_tokens": ["tech mahindra"],
    },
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

