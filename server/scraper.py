import re
import json
from typing import Optional, Tuple
from bs4 import BeautifulSoup

def parse_values(html: str) -> Tuple[Optional[float], Optional[float]]:
    try:
        data = json.loads(html)
        tkey = "Temprature" if "Temprature" in data else "Temperature"
        t = float(data.get(tkey)) if data.get(tkey) is not None else None
        h = float(data.get("Humidity")) if data.get("Humidity") is not None else None
        return h, t
    except Exception:
        pass
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)
    h = None
    t = None
    hm = re.search(r"(湿度|humidity)[^0-9\-]*([0-9]+(?:\.[0-9]+)?)", text, flags=re.IGNORECASE)
    tm = re.search(r"(温度|temperature|temprature)[^0-9\-]*(-?[0-9]+(?:\.[0-9]+)?)", text, flags=re.IGNORECASE)
    if hm:
        try:
            h = float(hm.group(2))
        except Exception:
            h = None
    if tm:
        try:
            t = float(tm.group(2))
        except Exception:
            t = None
    if h is not None and t is not None:
        return h, t
    nums = re.findall(r"-?[0-9]+(?:\.[0-9]+)?", text)
    if nums:
        try:
            if len(nums) >= 2:
                h = h if h is not None else float(nums[0])
                t = t if t is not None else float(nums[1])
            elif len(nums) == 1:
                h = h if h is not None else float(nums[0])
        except Exception:
            pass
    return h, t
