"""Fuentes oficiales de acceso abierto (sin API key)."""

OWID = "https://ourworldindata.org/grapher/{slug}.{ext}?v=1&csvType=full&useColumnShortNames=false"

FUENTES = {
    # FAOSTAT (QCL, item 656 'Coffee, green'), procesado por Our World in Data. Toneladas, 1961-último año.
    "owid_produccion": {
        "url": OWID.format(slug="coffee-bean-production", ext="csv"),
        "metadata": OWID.format(slug="coffee-bean-production", ext="metadata.json"),
        "archivo": "owid_coffee_bean_production.csv",
        "cita": "FAO (2025) – with major processing by Our World in Data. Coffee bean production.",
    },
    # FAOSTAT rendimiento (t/ha). Con producción / rendimiento se obtiene el área cosechada.
    "owid_rendimiento": {
        "url": OWID.format(slug="coffee-yields", ext="csv"),
        "metadata": OWID.format(slug="coffee-yields", ext="metadata.json"),
        "archivo": "owid_coffee_yields.csv",
        "cita": "FAO (2025) – with major processing by Our World in Data. Coffee bean yields.",
    },
    # USDA FAS, Production, Supply and Distribution (PSD) — café. Miles de bolsas de 60 kg, por año de mercado.
    "usda_psd_cafe": {
        "url": "https://apps.fas.usda.gov/psdonline/downloads/psd_coffee_csv.zip",
        "metadata": None,
        "archivo": "psd_coffee_csv.zip",
        "cita": "USDA Foreign Agricultural Service, PSD Online (Coffee), descargado de apps.fas.usda.gov/psdonline.",
    },
}

# Países del operativo de la práctica + los grandes productores como contexto
PAISES_FOCO = {"COL": "Colombia", "HND": "Honduras", "GTM": "Guatemala", "PER": "Perú"}
PAISES_CONTEXTO = {"BRA", "VNM", "IDN", "ETH", "MEX", "NIC", "CRI", "SLV", "ECU", "BOL"}

# Atributos PSD que se cargan (nombre USDA -> columna)
ATRIBUTOS_PSD = {
    "Production": "produccion_t",
    "Arabica Production": "produccion_arabica_t",
    "Robusta Production": "produccion_robusta_t",
    "Exports": "exportaciones_t",
    "Domestic Consumption": "consumo_interno_t",
    "Ending Stocks": "existencias_finales_t",
}

# Nombres de país de USDA que no coinciden con los de OWID/FAO
USDA_A_ISO3 = {
    "Vietnam": "VNM", "Burma": "MMR", "Laos": "LAO", "Congo (Kinshasa)": "COD",
    "Congo (Brazzaville)": "COG", "Cote d'Ivoire": "CIV", "Tanzania, United Republic of": "TZA",
    "Bolivia": "BOL", "Venezuela": "VEN", "Central African Republic": "CAF",
    "Korea, South": "KOR", "Russia": "RUS", "Turkey": "TUR", "Timor-Leste": "TLS",
}
