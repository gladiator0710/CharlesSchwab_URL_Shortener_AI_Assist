import secrets
import re
from typing import Dict, Tuple, Optional

# Base62 alphabet
ALPHABET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

def generate_random_code(length: int = 6) -> str:
    """
    Generates a cryptographically secure random alphanumeric code of specified length.
    Probability of collision with length=6 is extremely low (62^6 = 56.8 billion combinations).
    """
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

def parse_user_agent(user_agent_str: Optional[str]) -> Tuple[str, str]:
    """
    Parses User-Agent header string to return a tuple of (Browser, OS).
    Uses robust regular expression matching to categorise major browsers and OS platforms.
    """
    if not user_agent_str:
        return "Unknown", "Unknown"

    ua = user_agent_str.strip()

    # Determine Operating System
    os_name = "Unknown"
    if "Windows NT 10.0" in ua:
        os_name = "Windows 10/11"
    elif "Windows NT 6.3" in ua:
        os_name = "Windows 8.1"
    elif "Windows NT 6.2" in ua:
        os_name = "Windows 8"
    elif "Windows NT 6.1" in ua:
        os_name = "Windows 7"
    elif "Android" in ua:
        # Extract android version if possible
        android_match = re.search(r"Android\s+([0-9\.]+)", ua)
        os_name = f"Android {android_match.group(1)}" if android_match else "Android"
    elif "iPhone" in ua or "iPad" in ua:
        ios_match = re.search(r"OS\s+([0-9_]+)", ua)
        version = ios_match.group(1).replace("_", ".") if ios_match else ""
        os_name = f"iOS {version}".strip()
    elif "Macintosh" in ua:
        os_name = "macOS"
    elif "Linux" in ua:
        os_name = "Linux"

    # Determine Browser
    browser_name = "Unknown"
    if "OPR/" in ua or "Opera" in ua:
        browser_name = "Opera"
    elif "Edg/" in ua:
        browser_name = "Edge"
    elif "Chrome/" in ua:
        # Edge and Opera also contain 'Chrome', so check those first
        browser_name = "Chrome"
    elif "Safari/" in ua:
        # Chrome also contains 'Safari', so check Chrome first
        browser_name = "Safari"
    elif "Firefox/" in ua:
        browser_name = "Firefox"
    elif "MSIE" in ua or "Trident/" in ua:
        browser_name = "Internet Explorer"

    return browser_name, os_name
