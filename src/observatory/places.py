"""Country names, regions, and the country of a company that only gave a city."""

from __future__ import annotations

REGIONS = {
    "Americas": "US CA MX BR AR CL CO PE UY PR PA CR GT DO EC VE SV BO PY JM BS BB TT CW",
    "Offshore centres": "BM KY VG JE GG IM MH GI MU SC LI MC",
    "Europe": "GB IE FR DE NL BE LU CH AT ES PT IT GR CY MT SE NO DK FI IS PL CZ HU RO BG RS HR SI SK EE LV LT UA ME GE KZ TR RU AM AZ",
    "Middle East and Africa": "IL AE SA QA KW BH OM JO LB EG ZA NG KE GH MA TN TZ UG ZM ZW BW NA MZ CI SN CM",
    "Asia Pacific": "CN HK MO TW JP KR SG MY TH VN ID PH IN PK BD LK MM KH LA MN NP AU NZ FJ PG",
}
NAMES = {
    "US": "United States", "CA": "Canada", "CN": "China", "IL": "Israel", "GB": "United Kingdom", "HK": "Hong Kong", "SG": "Singapore", "BM": "Bermuda", "KY": "Cayman Islands",
    "CH": "Switzerland", "MY": "Malaysia", "IE": "Ireland", "BR": "Brazil", "GR": "Greece", "TW": "Taiwan", "JP": "Japan", "DE": "Germany", "LU": "Luxembourg", "FR": "France",
    "AU": "Australia", "NL": "Netherlands", "MX": "Mexico", "PR": "Puerto Rico", "ES": "Spain", "AR": "Argentina", "CL": "Chile", "SE": "Sweden", "KR": "South Korea", "DK": "Denmark",
    "BE": "Belgium", "ID": "Indonesia", "CY": "Cyprus", "PE": "Peru", "JE": "Jersey", "UY": "Uruguay", "IT": "Italy", "ZA": "South Africa", "MC": "Monaco", "GI": "Gibraltar",
    "AE": "United Arab Emirates", "KZ": "Kazakhstan", "VG": "British Virgin Islands", "CO": "Colombia", "FI": "Finland", "IN": "India", "TH": "Thailand", "PH": "Philippines", "NO": "Norway",
    "TR": "Turkey", "PA": "Panama", "NZ": "New Zealand", "VN": "Vietnam", "MO": "Macau", "GG": "Guernsey", "PT": "Portugal", "AT": "Austria", "MT": "Malta", "CR": "Costa Rica", "MH": "Marshall Islands",
}  # fmt: skip

# The SEC leaves the business country blank for hundreds of companies. Where the city makes it plain, it is filled in from here. The first match wins.
CITIES = {
    "HK": "HONG KONG,KOWLOON,SHEUNG WAN,WANCHAI,WAN CHAI,CAUSEWAY BAY,FO TAN,TSUEN WAN,HUNGHOM,DES VOEUX,ADMIRALTY",
    "KY": "GRAND CAYMAN,CAYMAN ISLANDS,GEORGE TOWN,CARMANA BAY",
    "VG": "TORTOLA",
    "CN": "BEIJING,SHANGHAI,GUANGZHOU,GUANGDONG,SHENZHEN,HANGZHOU,CHAOYANG,NANJING,TAIYUAN,XIAMEN,FUJIAN,FUZHOU,CHENGDU,SICHUAN,WUHAN,WUXI,JIANGSU,JIANGXI,SHANDONG,HEFEI,JIAXING,JINHUA,HOHHOT,CHONGQING,JILIN,NANKAI",
    "CA": "VANCOUVER,TORONTO,CALGARY,MONTREAL,BURNABY,SURREY,WINNIPEG,ABBOTSFORD,ACHESON,EDMONTON,MARKHAM,OTTAWA,NEPEAN,PORT MOODY,SASKATOON,VALCOURT,WHITE ROCK,NORTH YORK,SAINT-LAURENT",
    "GB": "LONDON,CAMBRIDGE,CRAWLEY,CARDIFF,BERKSHIRE,UXBRIDGE,BASILDON,WATFORD,ABERDEEN,CUPAR",
    "SG": "SINGAPORE,SUNTEC TOWER,EUNOS TECHPARK,MAPLETREE BUSINESS",
    "IL": "TEL AVIV,TEL-AVIV,BNEI BRAK,HAIFA,JERUSALEM,MIGDAL HAEMEK,NESS ZIONA,AZOUR,BEIT-YITZHAK,CAESAREA,GEDERA,GIVATAYIM,HERTZLIYA,HERZILIYA,HOD-HASHARON,ISFIYA,ISRAEL,KFAR SABA,LOD,MODI-IN,MENASHE,OR AKIVA,PETAH TIKVA,RA'ANANA,RAMAT GAN,RISHON LEZION,ROSH HA,ROSH-HA,YAVNE,ASHDOD",
    "BM": "HAMILTON,PEMBROKE",
    "GR": "ATHENS,GLYFADA,MAROUSSI,PIRAEUS",
    "IE": "DUBLIN,GALWAY,CORK,WICKLOW",
    "KR": "SEOUL,CHEONGJU,NAJU,KOREA",
    "JP": "TOKYO,OSAKA,KOBE,SHINJUKU,KASUKABE",
    "TW": "TAIPEI,TAIWAN,TAICHUNG,KAOHSIUNG,HSINCHU,CHIAYI",
    "MY": "KUALA LUMPUR,SELANGOR,BUKIT MERTAJAM",
    "AE": "DUBAI,ABU DHABI",
    "LU": "LUXEMBOURG",
    "FR": "PARIS,MARSEILLE",
    "BR": "SAO PAULO,RIO DE JAN,BELO HORIZONTE,CAMPINAS,CAMACARI",
    "NL": "AMSTERDAM,AMSTELVEEN,SCHIPHOL,LEIDEN,VENLO",
    "AR": "BUENOS AIRES",
    "CL": "SANTIAGO",
    "CH": "ZUG,ZURICH,SCHAFFHAUSEN,BASEL,BAAR",
    "AU": "BRISBANE,SYDNEY,ADELAIDE,PERTH,NORWEST NSW",
    "DE": "HAMBURG,BERLIN,MAINZ,FREUDENSTADT",
    "CY": "LIMASSOL",
    "SE": "MALMO,STOCKHOLM",
    "MX": "MEXICO,GUADALAJARA,MONTERREY",
    "JE": "HELIER",
    "BE": "ANTWERPEN,BRUSSELS,LEUVEN,ZWIJNAARDE,MONT-SAINT-GUIBERT",
    "CO": "BOGOTA,MEDELLIN",
    "IN": "BANGALORE,KARNATAKA,CHENNAI,GURUGRAM,HYDERABAD",
    "DK": "HELLERUP,HOERSHOLM",
    "TR": "ISTANBUL",
    "ZA": "JOHANNESBURG",
    "IT": "ITALY,LUCCA,PADUA",
    "PH": "MAKATI,BULACAN",
    "ES": "BARCELONA,VALENCIA",
    "MO": "MACAU",
    "MC": "MONACO",
    "PA": "PANAMA",
}
BLANK = "Not given"


def region(code: str | None) -> str:
    return next((r for r, codes in REGIONS.items() if code and code in codes.split()), BLANK)


def name(code: str | None) -> str:
    return NAMES.get(code, code) if code else BLANK


def from_city(city: str | None) -> str | None:
    text = (city or "").upper()
    return next((code for code, words in CITIES.items() if any(w in text for w in words.split(","))), None)
