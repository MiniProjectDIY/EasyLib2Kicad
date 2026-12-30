"""
Information that EasyEDA gives about a component, on its symbol or on its footprint.
"""

import urllib.parse

SHOP = "https://item.szlcsc.com"
# Attributes that can have the address of the datasheet, by order of preference
DATASHEET_ATTRIBUTES = (
    "链接",
    "link",
    "Datasheet",
    "datasheet",
    "BOM_Datasheet",
    "Datasheet_URL",
    "URL",
    "url",
)


def get_attributes(component):
    """Return the attributes ("c_para") of a symbol or of a footprint"""
    for key in ("dataStr", "head", "c_para"):
        component = (component or {}).get(key)
    return component or {}


def get_datasheet(component, fallback=""):
    """
    Return the address of the datasheet of a component, that can be None.

    This is the page of the shop if possible, or else an address from the attributes.
    """
    component = component or {}
    shops = [component.get(shop) or {} for shop in ("szlcsc", "lcsc")]

    product_id = next(filter(None, (shop.get("id") for shop in shops)), None)
    if product_id:
        title = urllib.parse.quote(component.get("title") or "", safe="")
        folder = f"datasheet/{title}/" if title else ""
        return f"{SHOP}/{folder}{product_id}.html"

    attributes = get_attributes(component)
    addresses = [attributes.get(name) for name in DATASHEET_ATTRIBUTES]
    addresses += [shop.get("url") for shop in shops]
    addresses = (str(address or "").strip() for address in addresses)
    return next((a for a in addresses if a.startswith("http")), fallback)


def get_description(component):
    """Return the kind of component and its characteristics, on a single line"""
    title, *texts = (
        " ".join((text or "").split())
        for text in (
            component.get("title"),
            *(component.get("tags") or []),
            component.get("description"),
        )
    )
    # The title is already the name of the symbol
    return ", ".join(text for text in texts if text not in ("", title))
